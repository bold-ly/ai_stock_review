"""
暗盘资金数据访问层（Repository）

负责 dark_pool_batches 与 dark_pool_items 的会话锁、事务发布、批量入库及历史查询。
表结构 DDL 统一由 stock_ai_system/db_manager_async.py 的 init_database() 维护。
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime
import logging
from typing import Any, Dict, List, Optional

from asyncmy.cursors import DictCursor

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

_INSERT_ITEM_SQL = """
INSERT INTO dark_pool_items (
    tab, trade_date, version, code, market, name, source_time,
    price, change_pct, dark_net, regular_net, main_net, activity,
    inflow_count, outflow_count, inflow_ratio,
    leader_name, leader_code, leader_market, source_rank, quadrant
) VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s,
    %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
    market = VALUES(market),
    name = VALUES(name),
    source_time = VALUES(source_time),
    price = VALUES(price),
    change_pct = VALUES(change_pct),
    dark_net = VALUES(dark_net),
    regular_net = VALUES(regular_net),
    main_net = VALUES(main_net),
    activity = VALUES(activity),
    inflow_count = VALUES(inflow_count),
    outflow_count = VALUES(outflow_count),
    inflow_ratio = VALUES(inflow_ratio),
    leader_name = VALUES(leader_name),
    leader_code = VALUES(leader_code),
    leader_market = VALUES(leader_market),
    source_rank = VALUES(source_rank),
    quadrant = VALUES(quadrant)
"""

_INSERT_INTRADAY_SQL = """
INSERT INTO dark_pool_intraday_points (
    tab, trade_date, code, sample_time, source_time, session, dark_net, regular_net, main_net
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    session = IF(VALUES(source_time) >= COALESCE(source_time, ''), VALUES(session), session),
    dark_net = IF(VALUES(source_time) >= COALESCE(source_time, ''), VALUES(dark_net), dark_net),
    regular_net = IF(VALUES(source_time) >= COALESCE(source_time, ''), VALUES(regular_net), regular_net),
    main_net = IF(VALUES(source_time) >= COALESCE(source_time, ''), VALUES(main_net), main_net),
    source_time = IF(VALUES(source_time) >= COALESCE(source_time, ''), VALUES(source_time), source_time)
"""

_BATCH_INSERT_SIZE = 500


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _to_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _format_date(val: Any) -> str:
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val or "")[:10]


def _normalize_batch_row(row: Dict[str, Any]) -> Dict[str, Any]:
    fetched_at = row.get("fetched_at")
    return {
        "tab": row["tab"],
        "tradeDate": _format_date(row["trade_date"]),
        "activeVersion": int(row["active_version"]),
        "sourceTime": str(row.get("source_time") or ""),
        "fetchedAt": (
            fetched_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(fetched_at, datetime)
            else str(fetched_at or "")
        ),
        "totalExpected": int(row.get("total_expected") or 0),
        "totalSaved": int(row.get("total_saved") or 0),
        "isFinal": bool(row.get("is_final")),
        "sourceName": str(row.get("source_name") or "eastmoney_darktrade"),
    }


def _normalize_item_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "code": str(row["code"]),
        "market": _to_int(row.get("market")),
        "name": str(row["name"]),
        "sourceTime": row.get("source_time") or None,
        "price": _to_float(row.get("price")),
        "changePct": _to_float(row.get("change_pct")),
        "darkNet": _to_float(row.get("dark_net")),
        "regularNet": _to_float(row.get("regular_net")),
        "mainNet": _to_float(row.get("main_net")),
        "activity": _to_float(row.get("activity")),
        "inflowCount": _to_int(row.get("inflow_count")),
        "outflowCount": _to_int(row.get("outflow_count")),
        "inflowRatio": _to_float(row.get("inflow_ratio")),
        "leaderName": row.get("leader_name") or None,
        "leaderCode": row.get("leader_code") or None,
        "leaderMarket": _to_int(row.get("leader_market")),
        "sourceRank": _to_int(row.get("source_rank")),
        "quadrant": str(row.get("quadrant") or "unknown"),
        "tradeDate": _format_date(row.get("trade_date")),
    }


# 一致的分时有效点过滤规则：
# - 排除已确认的存量脏点：11:30 且 source_time 为空或超出上午结算窗（11:30:00–11:35:59）
# - 排除任何带非空非法/午休 source_time 的记录，同时保留修复前午后合法点（source_time IS NULL 且 sample_time != '11:30'）
_VALID_INTRADAY_POINT_SQL = """
    AND (
        sample_time <> '11:30'
        OR (
            source_time IS NOT NULL
            AND source_time <> ''
            AND source_time >= '11:30:00'
            AND source_time <= '11:35:59'
        )
    )
    AND (
        source_time IS NULL
        OR source_time = ''
        OR (source_time >= '09:30:00' AND source_time <= '11:35:59')
        OR (source_time >= '13:00:00' AND source_time <= '15:59:59')
    )
"""


class DarkPoolRepository:
    """暗盘资金快照 MySQL 数据访问封装。"""

    @asynccontextmanager
    async def collection_lock(self, scope: str = "all"):
        """使用 MySQL 会话锁避免多任务或多 worker 并发抓取同一暗盘数据集。"""
        lock_key = f":dark-pool:{scope}"
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute("SELECT GET_LOCK(CONCAT(DATABASE(), %s), 0)", (lock_key,))
                row = await cursor.fetchone()
                acquired = bool(row and row[0] == 1)
                try:
                    yield acquired
                finally:
                    if acquired:
                        try:
                            await cursor.execute(
                                "SELECT RELEASE_LOCK(CONCAT(DATABASE(), %s))",
                                (lock_key,),
                            )
                            await cursor.fetchone()
                        except BaseException:
                            conn.close()
                            raise

    async def get_batch(
        self,
        tab: str,
        trade_date: Optional[str] = None,
        allow_previous: bool = True,
    ) -> Optional[Dict[str, Any]]:
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                if trade_date:
                    op = "<=" if allow_previous else "="
                    await cursor.execute(
                        f"""
                        SELECT tab, trade_date, active_version, source_time, fetched_at,
                               total_expected, total_saved, is_final, source_name
                        FROM dark_pool_batches
                        WHERE tab = %s AND trade_date {op} %s
                        ORDER BY trade_date DESC
                        LIMIT 1
                        """,
                        (tab, trade_date),
                    )
                else:
                    await cursor.execute(
                        """
                        SELECT tab, trade_date, active_version, source_time, fetched_at,
                               total_expected, total_saved, is_final, source_name
                        FROM dark_pool_batches
                        WHERE tab = %s
                        ORDER BY trade_date DESC
                        LIMIT 1
                        """,
                        (tab,),
                    )
                row = await cursor.fetchone()
        return _normalize_batch_row(row) if row else None

    async def get_available_dates(self, limit: int = 60) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(
                    """
                    SELECT trade_date,
                           COUNT(*) AS tab_count,
                           MAX(CASE WHEN tab = 'stock' THEN total_saved ELSE 0 END) AS stock_count,
                           MAX(CASE WHEN tab = 'industry' THEN total_saved ELSE 0 END) AS industry_count,
                           MAX(CASE WHEN tab = 'concept' THEN total_saved ELSE 0 END) AS concept_count,
                           MAX(source_time) AS source_time,
                           MIN(is_final) AS all_final
                    FROM dark_pool_batches
                    GROUP BY trade_date
                    ORDER BY trade_date DESC
                    LIMIT %s
                    """,
                    (safe_limit,),
                )
                rows = await cursor.fetchall()
        return [
            {
                "date": _format_date(r["trade_date"]),
                "tabCount": int(r.get("tab_count") or 0),
                "stockCount": int(r.get("stock_count") or 0),
                "industryCount": int(r.get("industry_count") or 0),
                "conceptCount": int(r.get("concept_count") or 0),
                "sourceTime": str(r.get("source_time") or ""),
                "isFinal": bool(r.get("all_final")),
            }
            for r in rows
        ]

    async def load_snapshot(self, tab: str, trade_date: str, version: int) -> List[Dict[str, Any]]:
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(
                    """
                    SELECT trade_date, code, market, name, source_time,
                           price, change_pct, dark_net, regular_net, main_net, activity,
                           inflow_count, outflow_count, inflow_ratio,
                           leader_name, leader_code, leader_market, source_rank, quadrant
                    FROM dark_pool_items
                    WHERE tab = %s AND trade_date = %s AND version = %s
                    ORDER BY dark_net DESC, code ASC
                    """,
                    (tab, trade_date, int(version)),
                )
                rows = await cursor.fetchall()
        return [_normalize_item_row(r) for r in rows]

    async def publish_snapshot(
        self,
        *,
        tab: str,
        trade_date: str,
        version: int,
        items: List[Dict[str, Any]],
        source_time: str,
        fetched_at: datetime,
        total_expected: int,
        is_final: bool,
        source_name: str = "eastmoney_darktrade",
    ) -> bool:
        """
        将完整校验后的暗盘快照写入新版本号，并在同一事务中原子切换 active_version。
        若已有更新时间戳的收盘定稿快照，拒绝被更旧数据覆盖。
        """
        if not items:
            return False

        async with get_async_db().pool.acquire() as conn:
            was_autocommit = conn.get_autocommit()
            await conn.autocommit(False)
            tx_open = True
            conn_broken = False
            try:
                async with conn.cursor(DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT active_version, source_time, is_final, total_saved
                        FROM dark_pool_batches
                        WHERE tab = %s AND trade_date = %s
                        FOR UPDATE
                        """,
                        (tab, trade_date),
                    )
                    existing = await cursor.fetchone()
                    if existing:
                        existing_final = bool(existing.get("is_final"))
                        existing_time = str(existing.get("source_time") or "")
                        if existing_final and not is_final:
                            await conn.rollback()
                            tx_open = False
                            logger.info(
                                "暗盘跳过覆盖(%s %s): 已有定稿版本 time=%s",
                                tab, trade_date, existing_time,
                            )
                            return False
                        # 旧源时间拒绝规则独立于 is_final（防止历史盘中旧样本伪装定稿覆盖新样本）
                        if existing_time and source_time and source_time < existing_time:
                            await conn.rollback()
                            tx_open = False
                            logger.info(
                                "暗盘跳过旧样本(%s %s): new=%s < existing=%s",
                                tab, trade_date, source_time, existing_time,
                            )
                            return False

                    payload_rows = [
                        (
                            tab,
                            trade_date,
                            int(version),
                            item["code"],
                            item.get("market"),
                            item["name"],
                            item.get("sourceTime"),
                            item.get("price"),
                            item.get("changePct"),
                            item.get("darkNet"),
                            item.get("regularNet"),
                            item.get("mainNet"),
                            item.get("activity"),
                            item.get("inflowCount"),
                            item.get("outflowCount"),
                            item.get("inflowRatio"),
                            item.get("leaderName"),
                            item.get("leaderCode"),
                            item.get("leaderMarket"),
                            item.get("sourceRank"),
                            item.get("quadrant") or "unknown",
                        )
                        for item in items
                    ]
                    for i in range(0, len(payload_rows), _BATCH_INSERT_SIZE):
                        await cursor.executemany(_INSERT_ITEM_SQL, payload_rows[i:i + _BATCH_INSERT_SIZE])

                    await cursor.execute(
                        """
                        INSERT INTO dark_pool_batches (
                            tab, trade_date, active_version, source_time, fetched_at,
                            total_expected, total_saved, is_final, source_name
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            active_version = VALUES(active_version),
                            source_time = VALUES(source_time),
                            fetched_at = VALUES(fetched_at),
                            total_expected = VALUES(total_expected),
                            total_saved = VALUES(total_saved),
                            is_final = VALUES(is_final),
                            source_name = VALUES(source_name)
                        """,
                        (
                            tab,
                            trade_date,
                            int(version),
                            source_time,
                            fetched_at,
                            int(total_expected),
                            len(items),
                            1 if is_final else 0,
                            source_name,
                        ),
                    )

                    await cursor.execute(
                        """
                        DELETE FROM dark_pool_items
                        WHERE tab = %s AND trade_date = %s AND version <> %s
                        """,
                        (tab, trade_date, int(version)),
                    )

                await conn.commit()
                tx_open = False
                return True
            except BaseException:
                if tx_open:
                    try:
                        await asyncio.shield(conn.rollback())
                        tx_open = False
                    except BaseException:
                        conn_broken = True
                        try:
                            conn.close()
                        except BaseException:
                            pass
                raise
            finally:
                if not conn_broken and not tx_open:
                    try:
                        await conn.autocommit(was_autocommit)
                    except BaseException:
                        try:
                            conn.close()
                        except BaseException:
                            pass
                elif not conn_broken and tx_open:
                    try:
                        conn.close()
                    except BaseException:
                        pass

    async def get_item_history(
        self,
        tab: str,
        code: str,
        end_date: Optional[str] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """读取指定标的最近 N 个已发布交易日的暗盘资金记录。"""
        safe_limit = max(1, min(int(limit), 30))
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                if end_date:
                    await cursor.execute(
                        """
                        SELECT i.trade_date, i.code, i.market, i.name, i.source_time,
                               i.price, i.change_pct, i.dark_net, i.regular_net, i.main_net,
                               i.activity, i.inflow_count, i.outflow_count, i.inflow_ratio,
                               i.leader_name, i.leader_code, i.leader_market, i.source_rank, i.quadrant
                        FROM dark_pool_items i
                        INNER JOIN dark_pool_batches b
                            ON b.tab = i.tab
                           AND b.trade_date = i.trade_date
                           AND b.active_version = i.version
                        WHERE i.tab = %s AND i.code = %s AND i.trade_date <= %s
                        ORDER BY i.trade_date DESC
                        LIMIT %s
                        """,
                        (tab, code, end_date, safe_limit),
                    )
                else:
                    await cursor.execute(
                        """
                        SELECT i.trade_date, i.code, i.market, i.name, i.source_time,
                               i.price, i.change_pct, i.dark_net, i.regular_net, i.main_net,
                               i.activity, i.inflow_count, i.outflow_count, i.inflow_ratio,
                               i.leader_name, i.leader_code, i.leader_market, i.source_rank, i.quadrant
                        FROM dark_pool_items i
                        INNER JOIN dark_pool_batches b
                            ON b.tab = i.tab
                           AND b.trade_date = i.trade_date
                           AND b.active_version = i.version
                        WHERE i.tab = %s AND i.code = %s
                        ORDER BY i.trade_date DESC
                        LIMIT %s
                        """,
                        (tab, code, safe_limit),
                    )
                rows = await cursor.fetchall()
        return [_normalize_item_row(r) for r in reversed(rows)]

    async def save_intraday_points(
        self,
        *,
        tab: str,
        trade_date: str,
        sample_time: str,
        source_time: str,
        session: int,
        items: List[Dict[str, Any]],
    ) -> int:
        """幂等批量写入单个时间点的盘中分时快照，防旧源时间覆盖及取消后误提交。"""
        if not items or not sample_time or not source_time:
            return 0
        rows = [
            (
                tab,
                trade_date,
                item["code"],
                sample_time[:5],
                str(item.get("sourceTime") or source_time)[:16],
                int(session),
                item.get("darkNet"),
                item.get("regularNet"),
                item.get("mainNet"),
            )
            for item in items
            if item.get("code")
        ]
        if not rows:
            return 0
        async with get_async_db().pool.acquire() as conn:
            was_autocommit = conn.get_autocommit()
            await conn.autocommit(False)
            tx_open = True
            conn_broken = False
            try:
                async with conn.cursor() as cursor:
                    for i in range(0, len(rows), _BATCH_INSERT_SIZE):
                        await cursor.executemany(_INSERT_INTRADAY_SQL, rows[i:i + _BATCH_INSERT_SIZE])
                await conn.commit()
                tx_open = False
                return len(rows)
            except BaseException:
                if tx_open:
                    try:
                        await asyncio.shield(conn.rollback())
                        tx_open = False
                    except BaseException:
                        conn_broken = True
                        try:
                            conn.close()
                        except BaseException:
                            pass
                raise
            finally:
                if not conn_broken and not tx_open:
                    try:
                        await conn.autocommit(was_autocommit)
                    except BaseException:
                        try:
                            conn.close()
                        except BaseException:
                            pass
                elif not conn_broken and tx_open:
                    try:
                        conn.close()
                    except BaseException:
                        pass

    async def get_intraday_series(
        self,
        *,
        tab: str,
        trade_date: str,
        code: str,
    ) -> List[Dict[str, Any]]:
        """读取单个标的当日全部盘中真实采样点（按 sample_time 升序，过滤存量午休脏点）。"""
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(
                    f"""
                    SELECT sample_time, session, dark_net, regular_net, main_net
                    FROM dark_pool_intraday_points
                    WHERE tab = %s AND trade_date = %s AND code = %s
                    {_VALID_INTRADAY_POINT_SQL}
                    ORDER BY sample_time ASC
                    """,
                    (tab, trade_date, code),
                )
                rows = await cursor.fetchall()
        return [
            {
                "time": str(r["sample_time"]),
                "session": int(r.get("session") or 0),
                "darkNet": _to_float(r.get("dark_net")),
                "regularNet": _to_float(r.get("regular_net")),
                "mainNet": _to_float(r.get("main_net")),
            }
            for r in rows
        ]

    async def count_intraday_samples(self, tab: str, trade_date: str) -> Dict[str, Any]:
        """统计指定榜单某交易日已采集的不同有效分时时间点数及首尾时间。"""
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(
                    f"""
                    SELECT COUNT(DISTINCT sample_time) AS point_count,
                           MIN(sample_time) AS first_time,
                           MAX(sample_time) AS last_time
                    FROM dark_pool_intraday_points
                    WHERE tab = %s AND trade_date = %s
                    {_VALID_INTRADAY_POINT_SQL}
                    """,
                    (tab, trade_date),
                )
                row = await cursor.fetchone()
        if not row:
            return {"pointCount": 0, "firstTime": None, "lastTime": None}
        return {
            "pointCount": int(row.get("point_count") or 0),
            "firstTime": row.get("first_time") or None,
            "lastTime": row.get("last_time") or None,
        }

    async def get_intraday_sample_times(self, tab: str, trade_date: str) -> List[str]:
        """读取当日该榜单已存在的所有有效分时采样时间点（升序）。"""
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    f"""
                    SELECT DISTINCT sample_time
                    FROM dark_pool_intraday_points
                    WHERE tab = %s AND trade_date = %s
                    {_VALID_INTRADAY_POINT_SQL}
                    ORDER BY sample_time ASC
                    """,
                    (tab, trade_date),
                )
                rows = await cursor.fetchall()
        return [str(r[0]) for r in rows if r and r[0]]

    async def prune_intraday_before(self, cutoff_date: str) -> int:
        """清理早于 cutoff_date 的过期盘中分时采样记录。"""
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "DELETE FROM dark_pool_intraday_points WHERE trade_date < %s",
                    (cutoff_date,),
                )
                deleted = int(cursor.rowcount or 0)
            await conn.commit()
        return deleted


dark_pool_repository = DarkPoolRepository()
