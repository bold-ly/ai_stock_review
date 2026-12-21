"""
龙虎榜重构数据访问层（Repository）
负责 lhb_detail / lhb_stock_seats / lhb_jg_detail / lhb_dataset_status /
lhb_cycle_snapshot / stock_main_fund_flow_daily 的批量事务读写、服务端过滤分页与历史聚合。
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import asyncmy

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.eastmoney_lhb_client import (
    normalize_date_str,
    normalize_market,
    opt_float,
    opt_int,
)

from stock_ai_system.trading_utils import get_trading_days_between, shanghai_now

logger = logging.getLogger(__name__)
POST_HORIZONS = (1, 2, 3, 5, 10)


def _py_val(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    return val


def _row_to_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {k: _py_val(v) for k, v in row.items()}


# ═══════════════════════════════════════════════════════════════
#  1. 数据集元状态 (lhb_dataset_status)
# ═══════════════════════════════════════════════════════════════

async def upsert_dataset_status(
    dataset: str,
    trade_date: str,
    status: str,
    *,
    record_count: int = 0,
    unique_stock_count: int = 0,
    expected_count: Optional[int] = None,
    source: str = "eastmoney",
    error_message: Optional[str] = None,
) -> None:
    db = get_async_db()
    if not db or not db.pool:
        return
    cov = None
    if expected_count and expected_count > 0:
        cov = round(min(1.0, record_count / expected_count), 4)
    elif status == "ready" and record_count > 0:
        cov = 1.0
    last_success = datetime.now() if status in ("ready", "no_data") else None
    sql = """
        INSERT INTO lhb_dataset_status (
            dataset, trade_date, status, record_count, unique_stock_count,
            expected_count, coverage_ratio, source, last_success_at, error_message
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            status = VALUES(status),
            record_count = VALUES(record_count),
            unique_stock_count = VALUES(unique_stock_count),
            expected_count = COALESCE(VALUES(expected_count), expected_count),
            coverage_ratio = COALESCE(VALUES(coverage_ratio), coverage_ratio),
            source = VALUES(source),
            last_success_at = COALESCE(VALUES(last_success_at), last_success_at),
            error_message = VALUES(error_message)
    """
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    dataset,
                    trade_date,
                    status,
                    record_count,
                    unique_stock_count,
                    expected_count,
                    cov,
                    source,
                    last_success,
                    (error_message or "")[:490] if error_message else None,
                ),
            )
        await conn.commit()


async def get_dataset_status(dataset: str, trade_date: str) -> Optional[Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return None
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                "SELECT * FROM lhb_dataset_status WHERE dataset = %s AND trade_date = %s",
                (dataset, trade_date),
            )
            row = await cur.fetchone()
    return _row_to_dict(row) if row else None


async def get_dataset_status_range(dataset: str, start_date: str, end_date: str) -> Dict[str, Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return {}
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                "SELECT *, TIMESTAMPDIFF(SECOND, updated_at, CURRENT_TIMESTAMP) AS age_seconds "
                "FROM lhb_dataset_status WHERE dataset = %s AND trade_date BETWEEN %s AND %s",
                (dataset, start_date, end_date),
            )
            rows = await cur.fetchall()
    return {str(_py_val(r["trade_date"])): _row_to_dict(r) for r in rows}


async def get_latest_ready_date(dataset: str) -> Optional[str]:
    db = get_async_db()
    if not db or not db.pool:
        return None
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT MAX(trade_date) FROM lhb_dataset_status WHERE dataset = %s "
                "AND last_success_at IS NOT NULL AND record_count > 0 AND record_count = expected_count",
                (dataset,),
            )
            row = await cur.fetchone()
    if row and row[0]:
        return _py_val(row[0])
    return None


# ═══════════════════════════════════════════════════════════════
#  2. 龙虎榜主表 (lhb_detail) 标准化入库与查询
# ═══════════════════════════════════════════════════════════════

async def upsert_lhb_detail_from_eastmoney(raw_rows: List[Dict[str, Any]], source: str = "eastmoney") -> int:
    """将东财 RPT_DAILYBILLBOARD_DETAILSNEW 原始行批量幂等写入 lhb_detail（事务保护）。"""
    if not raw_rows:
        return 0
    db = get_async_db()
    if not db or not db.pool:
        return 0

    sql = """
        INSERT INTO lhb_detail (
            trade_date, `index`, code, name, analysis, close_price, change_pct,
            net_buy_amount, buy_amount, sell_amount, lhb_turnover, market_turnover,
            net_buy_ratio, turnover_ratio, turnover_rate, circulating_market_cap, reason,
            post_1d, post_2d, post_3d, post_5d, post_10d,
            trade_id, market, trade_market, source, source_post_returns
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            analysis = VALUES(analysis),
            close_price = VALUES(close_price),
            change_pct = VALUES(change_pct),
            net_buy_amount = VALUES(net_buy_amount),
            buy_amount = VALUES(buy_amount),
            sell_amount = VALUES(sell_amount),
            lhb_turnover = VALUES(lhb_turnover),
            market_turnover = VALUES(market_turnover),
            net_buy_ratio = VALUES(net_buy_ratio),
            turnover_ratio = VALUES(turnover_ratio),
            turnover_rate = VALUES(turnover_rate),
            circulating_market_cap = VALUES(circulating_market_cap),
            reason = VALUES(reason),
            post_1d = COALESCE(VALUES(post_1d), post_1d),
            post_2d = COALESCE(VALUES(post_2d), post_2d),
            post_3d = COALESCE(VALUES(post_3d), post_3d),
            post_5d = COALESCE(VALUES(post_5d), post_5d),
            post_10d = COALESCE(VALUES(post_10d), post_10d),
            trade_id = COALESCE(VALUES(trade_id), trade_id),
            market = COALESCE(VALUES(market), market),
            trade_market = COALESCE(VALUES(trade_market), trade_market),
            source = VALUES(source),
            source_post_returns = VALUES(source_post_returns)
    """

    grouped: Dict[str, List[tuple]] = defaultdict(list)
    seen_keys_by_date: Dict[str, set] = defaultdict(set)

    for idx, r in enumerate(raw_rows, start=1):
        td = normalize_date_str(r.get("TRADE_DATE") or r.get("上榜日") or r.get("trade_date"))
        code = str(r.get("SECURITY_CODE") or r.get("代码") or r.get("code") or "").strip().zfill(6)
        name = str(r.get("SECURITY_NAME_ABBR") or r.get("名称") or r.get("name") or "").strip()
        if not td or not code or code == "000000":
            continue
        reason_raw = r.get("EXPLANATION") if "EXPLANATION" in r else r.get("上榜原因")
        reason_str = str(reason_raw).strip() if reason_raw is not None else ""
        dedup_key = (code, reason_str[:100])
        if dedup_key in seen_keys_by_date[td]:
            continue
        seen_keys_by_date[td].add(dedup_key)

        market = normalize_market(code, r.get("MARKET"))
        trade_market = r.get("TRADE_MARKET") or r.get("trade_market")
        trade_id = r.get("TRADE_ID") or r.get("trade_id")

        post_returns = {
            str(h): opt_float(r.get(f"D{h}_CLOSE_ADJCHRATE", r.get(f"上榜后{h}日")))
            for h in POST_HORIZONS
        }
        grouped[td].append((
            td,
            opt_int(r.get("序号")) or idx,
            code,
            name or code,
            r.get("EXPLAIN") if "EXPLAIN" in r else r.get("解读"),
            opt_float(r.get("CLOSE_PRICE") if "CLOSE_PRICE" in r else r.get("收盘价")),
            opt_float(r.get("CHANGE_RATE") if "CHANGE_RATE" in r else r.get("涨跌幅")),
            opt_float(r.get("BILLBOARD_NET_AMT") if "BILLBOARD_NET_AMT" in r else r.get("龙虎榜净买额")),
            opt_float(r.get("BILLBOARD_BUY_AMT") if "BILLBOARD_BUY_AMT" in r else r.get("龙虎榜买入额")),
            opt_float(r.get("BILLBOARD_SELL_AMT") if "BILLBOARD_SELL_AMT" in r else r.get("龙虎榜卖出额")),
            opt_float(r.get("BILLBOARD_DEAL_AMT") if "BILLBOARD_DEAL_AMT" in r else r.get("龙虎榜成交额")),
            opt_float(r.get("ACCUM_AMOUNT") if "ACCUM_AMOUNT" in r else r.get("市场总成交额")),
            opt_float(r.get("DEAL_NET_RATIO") if "DEAL_NET_RATIO" in r else r.get("净买额占总成交比")),
            opt_float(r.get("DEAL_AMOUNT_RATIO") if "DEAL_AMOUNT_RATIO" in r else r.get("成交额占总成交比")),
            opt_float(r.get("TURNOVERRATE") if "TURNOVERRATE" in r else r.get("换手率")),
            opt_float(r.get("FREE_MARKET_CAP") if "FREE_MARKET_CAP" in r else r.get("流通市值")),
            reason_str if reason_raw is not None else None,
            *post_returns.values(),
            str(trade_id) if trade_id is not None else None,
            market,
            str(trade_market) if trade_market is not None else None,
            source,
            json.dumps(post_returns),
        ))

    if not grouped:
        return 0

    written = 0
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cur:
                for td, batch in grouped.items():
                    await cur.executemany(sql, batch)
                    written += len(batch)
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
    return written


async def query_lhb_detail_range(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return []
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                """
                SELECT id, trade_date, `index`, code, name, analysis, close_price, change_pct,
                       net_buy_amount, buy_amount, sell_amount, lhb_turnover, market_turnover,
                       net_buy_ratio, turnover_ratio, turnover_rate, circulating_market_cap, reason,
                       post_1d, post_2d, post_3d, post_5d, post_10d,
                       buy_seats, sell_seats, max_buy_amount,
                       trade_id, market, trade_market, inst_net_buy_amount, source, updated_at, source_post_returns
                FROM lhb_detail
                WHERE trade_date BETWEEN %s AND %s
                ORDER BY trade_date DESC, `index` ASC
                """,
                (start_date, end_date),
            )
            rows = await cur.fetchall()
    return [_row_to_dict(r) for r in rows]


async def get_lhb_dates_present(start_date: str, end_date: str) -> Dict[str, int]:
    db = get_async_db()
    if not db or not db.pool:
        return {}
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT trade_date, COUNT(*) FROM lhb_detail WHERE trade_date BETWEEN %s AND %s GROUP BY trade_date",
                (start_date, end_date),
            )
            rows = await cur.fetchall()
    return {str(_py_val(r[0])): int(r[1]) for r in rows}


async def query_lhb_stock_history_db(stock_code: str, limit: int = 50) -> List[Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return []
    code = str(stock_code or "").strip().zfill(6)
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                """
                SELECT trade_date, code, name, close_price, change_pct, turnover_rate,
                       buy_amount, sell_amount, net_buy_amount, lhb_turnover, market_turnover,
                       net_buy_ratio, circulating_market_cap, reason, analysis, trade_id,
                       post_1d, post_2d, post_3d, post_5d, post_10d, inst_net_buy_amount
                FROM lhb_detail
                WHERE code = %s
                ORDER BY trade_date DESC, id DESC
                LIMIT %s
                """,
                (code, int(limit)),
            )
            rows = await cur.fetchall()
    return [_row_to_dict(r) for r in rows]


async def update_lhb_inst_net_from_jg(start_date: str, end_date: str) -> int:
    """将 lhb_jg_detail 中按 (trade_date, code) 去重后的机构净买额同步回 lhb_detail.inst_net_buy_amount。"""
    db = get_async_db()
    if not db or not db.pool:
        return 0
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                """
                SELECT trade_date, code, buy_amount, sell_amount, net_buy_amount, reason
                FROM lhb_jg_detail
                WHERE trade_date BETWEEN %s AND %s
                """,
                (start_date, end_date),
            )
            jg_rows = await cur.fetchall()
    if not jg_rows:
        return 0

    # 按 (trade_date, code) 对机构明细去重（同日多原因单日优先 + 金额指纹去重）
    by_stock_day: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in jg_rows:
        td = str(_py_val(r["trade_date"]))
        code = str(r["code"]).zfill(6)
        by_stock_day[(td, code)].append(r)

    updates: List[Tuple[Optional[float], str, str]] = []
    for (td, code), items in by_stock_day.items():
        single = [x for x in items if not any(k in str(x.get("reason") or "") for k in ("连续", "三个交易日", "3个交易日", "严重异常"))]
        chosen = single if single else items
        # 按 (buy, sell) 指纹去重
        uniq: Dict[Tuple[float, float], float] = {}
        for x in chosen:
            if x.get("net_buy_amount") is None:
                continue
            b = round(float(x.get("buy_amount") or 0), 2)
            s = round(float(x.get("sell_amount") or 0), 2)
            uniq[(b, s)] = float(x["net_buy_amount"])
        if uniq:
            # 若仍有多个不同指纹，取第一条主记录的净买额（避免单日与多日混加）
            net_val = next(iter(uniq.values()))
            updates.append((net_val, td, code))

    if not updates:
        return 0
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cur:
                await cur.executemany(
                    "UPDATE lhb_detail SET inst_net_buy_amount = %s WHERE trade_date = %s AND code = %s",
                    updates,
                )
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
    return len(updates)


# ═══════════════════════════════════════════════════════════════
#  3. 个股席位前五明细 (lhb_stock_seats)
# ═══════════════════════════════════════════════════════════════

async def upsert_stock_seats(
    trade_date: str,
    stock_code: str,
    buy_rows: List[Dict[str, Any]],
    sell_rows: List[Dict[str, Any]],
    *,
    summary: Optional[Tuple[List[str], List[str], Optional[float]]] = None,
) -> int:
    db = get_async_db()
    if not db or not db.pool:
        return 0
    code = str(stock_code or "").strip().zfill(6)

    def _build_tuples(rows: List[Dict[str, Any]], side: str) -> List[tuple]:
        # 按 TRADE_ID 分组排名
        by_tid: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in rows:
            tid = str(r.get("TRADE_ID") or "")
            by_tid[tid].append(r)

        tuples = []
        for tid, group in by_tid.items():
            for rank_idx, r in enumerate(group[:5], start=1):
                yyb_code = str(r.get("OPERATEDEPT_CODE") or "").strip()
                yyb_name = str(r.get("OPERATEDEPT_NAME") or "").strip()
                if not yyb_name:
                    continue
                buy_amt = opt_float(r.get("BUY"))
                sell_amt = opt_float(r.get("SELL"))
                net_amt = opt_float(r.get("NET"))
                if net_amt is None and buy_amt is not None and sell_amt is not None:
                    net_amt = round(buy_amt - sell_amt, 2)
                b_rio = opt_float(r.get("TOTAL_BUYRIO"))
                s_rio = opt_float(r.get("TOTAL_SELLRIO"))
                # 东财 TOTAL_BUYRIO 为小数比例 (0.0518 = 5.18%)，统一转为百分比数值入库
                b_pct = round(b_rio * 100.0, 4) if b_rio is not None else None
                s_pct = round(s_rio * 100.0, 4) if s_rio is not None else None
                tuples.append((
                    trade_date,
                    code,
                    tid,
                    side,
                    rank_idx,
                    yyb_code,
                    yyb_name[:148],
                    buy_amt,
                    sell_amt,
                    net_amt,
                    b_pct,
                    s_pct,
                    str(r.get("EXPLANATION") or "")[:490] or None,
                    "eastmoney",
                ))
        return tuples

    buy_tuples = _build_tuples(buy_rows, "BUY")
    sell_tuples = _build_tuples(sell_rows, "SELL")
    if not buy_tuples or not sell_tuples:
        raise ValueError("买卖席位未全部就绪")
    all_tuples = buy_tuples + sell_tuples
    sql = """
        INSERT INTO lhb_stock_seats (
            trade_date, stock_code, trade_id, side, seat_rank,
            yyb_code, yyb_name, buy_amount, sell_amount, net_amount,
            buy_ratio, sell_ratio, explanation, source
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            yyb_name = VALUES(yyb_name),
            buy_amount = VALUES(buy_amount),
            sell_amount = VALUES(sell_amount),
            net_amount = VALUES(net_amount),
            buy_ratio = VALUES(buy_ratio),
            sell_ratio = VALUES(sell_ratio),
            explanation = VALUES(explanation),
            source = VALUES(source)
    """
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cur:
                await cur.execute(
                    "DELETE FROM lhb_stock_seats WHERE trade_date = %s AND stock_code = %s",
                    (trade_date, code),
                )
                await cur.executemany(sql, all_tuples)
                if summary is not None:
                    buy, sell, max_buy = summary
                    await cur.execute(
                        """UPDATE lhb_detail SET buy_seats=%s, sell_seats=%s, max_buy_amount=%s
                           WHERE trade_date=%s AND code=%s""",
                        (json.dumps(buy, ensure_ascii=False), json.dumps(sell, ensure_ascii=False),
                         max_buy, trade_date, code),
                    )
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise
    return len(all_tuples)


async def get_stock_seats_from_db(trade_date: str, stock_code: str) -> List[Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return []
    code = str(stock_code or "").strip().zfill(6)
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                """
                SELECT trade_date, stock_code, trade_id, side, seat_rank,
                       yyb_code, yyb_name, buy_amount, sell_amount, net_amount,
                       buy_ratio, sell_ratio, explanation, source, updated_at
                FROM lhb_stock_seats
                WHERE trade_date = %s AND stock_code = %s
                ORDER BY trade_id ASC, side ASC, seat_rank ASC
                """,
                (trade_date, code),
            )
            rows = await cur.fetchall()
    return [_row_to_dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════
#  4. 机构买卖每日明细 (lhb_jg_detail)
# ═══════════════════════════════════════════════════════════════

async def upsert_jg_detail_from_eastmoney(raw_rows: List[Dict[str, Any]], source: str = "eastmoney") -> int:
    if not raw_rows:
        return 0
    db = get_async_db()
    if not db or not db.pool:
        return 0

    sql = """
        INSERT INTO lhb_jg_detail (
            trade_date, code, name, market, close_price, change_pct,
            buy_org_count, sell_org_count, buy_amount, sell_amount, net_buy_amount,
            market_turnover, net_ratio, turnover_rate, circulating_market_cap, reason,
            post_1d, post_2d, post_3d, post_5d, post_10d, source
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            market = VALUES(market),
            close_price = VALUES(close_price),
            change_pct = VALUES(change_pct),
            buy_org_count = VALUES(buy_org_count),
            sell_org_count = VALUES(sell_org_count),
            buy_amount = VALUES(buy_amount),
            sell_amount = VALUES(sell_amount),
            net_buy_amount = VALUES(net_buy_amount),
            market_turnover = VALUES(market_turnover),
            net_ratio = VALUES(net_ratio),
            turnover_rate = VALUES(turnover_rate),
            circulating_market_cap = VALUES(circulating_market_cap),
            reason = VALUES(reason),
            post_1d = COALESCE(VALUES(post_1d), post_1d),
            post_2d = COALESCE(VALUES(post_2d), post_2d),
            post_3d = COALESCE(VALUES(post_3d), post_3d),
            post_5d = COALESCE(VALUES(post_5d), post_5d),
            post_10d = COALESCE(VALUES(post_10d), post_10d),
            source = VALUES(source)
    """
    tuples = []
    seen = set()
    for r in raw_rows:
        td = normalize_date_str(r.get("TRADE_DATE"))
        code = str(r.get("SECURITY_CODE") or "").strip().zfill(6)
        name = str(r.get("SECURITY_NAME_ABBR") or "").strip()
        if not td or not code or code == "000000":
            continue
        reason = str(r.get("EXPLANATION") or "").strip()
        k = (td, code, reason[:100])
        if k in seen:
            continue
        seen.add(k)
        # 注意: RPT_ORGANIZATION_TRADE_DETAILS 的 FREECAP 字段原始单位为“亿元”，入库统一换算为“元”
        freecap_yi = opt_float(r.get("FREECAP"))
        freecap_yuan = round(freecap_yi * 1e8, 2) if freecap_yi is not None else None
        tuples.append((
            td,
            code,
            name or code,
            normalize_market(code, r.get("MARKET")),
            opt_float(r.get("CLOSE_PRICE")),
            opt_float(r.get("CHANGE_RATE")),
            opt_int(r.get("BUY_TIMES")),
            opt_int(r.get("SELL_TIMES")),
            opt_float(r.get("BUY_AMT")),
            opt_float(r.get("SELL_AMT")),
            opt_float(r.get("NET_BUY_AMT")),
            opt_float(r.get("ACCUM_AMOUNT")),
            opt_float(r.get("RATIO")),
            opt_float(r.get("TURNOVERRATE")),
            freecap_yuan,
            reason or None,
            opt_float(r.get("D1_CLOSE_ADJCHRATE")),
            opt_float(r.get("D2_CLOSE_ADJCHRATE")),
            opt_float(r.get("D3_CLOSE_ADJCHRATE")),
            opt_float(r.get("D5_CLOSE_ADJCHRATE")),
            opt_float(r.get("D10_CLOSE_ADJCHRATE")),
            source,
        ))

    if not tuples:
        return 0
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cur:
                await cur.executemany(sql, tuples)
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
    return len(tuples)


async def query_jg_detail_range(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    db = get_async_db()
    if not db or not db.pool:
        return []
    async with db.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(
                """
                SELECT trade_date, code, name, market, close_price, change_pct,
                       buy_org_count, sell_org_count, buy_amount, sell_amount, net_buy_amount,
                       market_turnover, net_ratio, turnover_rate, circulating_market_cap, reason,
                       post_1d, post_2d, post_3d, post_5d, post_10d, source, updated_at
                FROM lhb_jg_detail
                WHERE trade_date BETWEEN %s AND %s
                ORDER BY trade_date DESC, net_buy_amount DESC
                """,
                (start_date, end_date),
            )
            rows = await cur.fetchall()
    return [_row_to_dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════
#  5. 周期统计快照 (lhb_cycle_snapshot)
# ═══════════════════════════════════════════════════════════════

async def upsert_cycle_snapshot(
    report_name: str,
    cycle_code: str,
    as_of_date: Optional[str],
    payload_list: List[Dict[str, Any]],
    source: str = "eastmoney",
) -> None:
    import base64
    import zlib

    db = get_async_db()
    if not db or not db.pool:
        return
    now = datetime.now()
    raw_json = json.dumps(payload_list, ensure_ascii=False, separators=(",", ":"))
    compressed = base64.b64encode(zlib.compress(raw_json.encode("utf-8"), level=6)).decode("ascii")
    stored_payload = f"gz:{compressed}"

    sql = """
        INSERT INTO lhb_cycle_snapshot (
            report_name, cycle_code, as_of_date, total_count, payload_json, source, fetched_at, verified
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 1)
        ON DUPLICATE KEY UPDATE
            as_of_date = VALUES(as_of_date),
            total_count = VALUES(total_count),
            payload_json = VALUES(payload_json),
            source = VALUES(source),
            fetched_at = VALUES(fetched_at),
            verified = 1
    """
    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    report_name,
                    cycle_code,
                    as_of_date,
                    len(payload_list),
                    stored_payload,
                    source,
                    now,
                ),
            )
        await conn.commit()


async def get_cycle_snapshot(report_name: str, cycle_code: str) -> Optional[Dict[str, Any]]:
    import base64
    import zlib

    db = get_async_db()
    if not db or not db.pool:
        return None
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT report_name, cycle_code, as_of_date, total_count,
                           CHAR_LENGTH(payload_json) AS payload_len,
                           source, fetched_at, updated_at, verified
                    FROM lhb_cycle_snapshot
                    WHERE report_name = %s AND cycle_code = %s FOR SHARE
                    """,
                    (report_name, cycle_code),
                )
                row = await cur.fetchone()
                if not row:
                    await conn.commit()
                    return None

                payload_len = int(row.get("payload_len") or 0)
                chunks: List[str] = []
                # 分片读取避免 Windows ProactorEventLoop 下 asyncmy 单包超过 64KB 触发 BufferError
                chunk_size = 32768
                pos = 1
                while pos <= payload_len:
                    await cur.execute(
                        "SELECT SUBSTRING(payload_json, %s, %s) AS chunk FROM lhb_cycle_snapshot WHERE report_name = %s AND cycle_code = %s",
                        (pos, chunk_size, report_name, cycle_code),
                    )
                    c_row = await cur.fetchone()
                    chunks.append(c_row["chunk"] if c_row and c_row.get("chunk") else "")
                    pos += chunk_size
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise

    out = _row_to_dict(row)
    raw_str = "".join(chunks)
    try:
        if raw_str.startswith("gz:"):
            raw_bytes = zlib.decompress(base64.b64decode(raw_str[3:]))
            out["items"] = json.loads(raw_bytes.decode("utf-8"))
        else:
            out["items"] = json.loads(raw_str or "[]")
    except (ValueError, zlib.error):
        out["items"] = []
    if not isinstance(out["items"], list) or len(out["items"]) != out["total_count"]:
        out["items"] = []
    return out


# ═══════════════════════════════════════════════════════════════
#  6. 基于 stock_kline_daily 计算/核对后向 N 日涨跌幅 (post_1d/2d/3d/5d/10d)
# ═══════════════════════════════════════════════════════════════

def observation_dates(list_dates, horizons=POST_HORIZONS):
    now = shanghai_now()
    latest = now.date() if now.hour >= 15 else now.date() - timedelta(days=1)
    first = min(list_dates)
    end = min(latest, date.fromisoformat(max(list_dates)) + timedelta(days=max(horizons) * 3 + 7))
    sessions = get_trading_days_between(first, end)
    by_day = {day: i for i, day in enumerate(sessions)}
    return {
        day: {h: sessions[by_day[day] + h] for h in horizons if by_day[day] + h < len(sessions)}
        for day in set(list_dates) if day in by_day
    }


async def compute_post_returns_from_kline(
    stock_dates: List[Tuple[str, str]], horizons: Tuple[int, ...] = POST_HORIZONS,
) -> Dict[Tuple[str, str], Dict[int, Optional[float]]]:
    """使用交易所日历定位第 N 个交易日，无当日有效行情时保持缺失。"""
    if not stock_dates:
        return {}
    targets = observation_dates([day for _, day in stock_dates], horizons)
    codes = sorted({code for code, _ in stock_dates})
    lookup_days = sorted({day for _, day in stock_dates} | {
        target for days in targets.values() for target in days.values()
    })
    db = get_async_db()

    async with db.pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                f"""SELECT code, trade_date, close_price FROM stock_kline_daily
                    WHERE code IN ({','.join(['%s'] * len(codes))})
                      AND trade_date BETWEEN %s AND %s AND close_price > 0""",
                (*codes, lookup_days[0], lookup_days[-1]),
            )
            closes = {(code, _py_val(day)): float(close) for code, day, close in await cur.fetchall()}

    results = {}
    for code, day in stock_dates:
        base = closes.get((code, day))
        slot = {}
        for horizon in horizons:
            close = closes.get((code, targets.get(day, {}).get(horizon)))
            slot[horizon] = round((close / base - 1.0) * 100, 4) if base and close else None
        results[(code, day)] = slot
    return results


async def resolve_lhb_post_returns(rows):
    """只使用可追溯的源字段或按市场交易日计算的收益。"""
    if not rows:
        return []
    pairs = [(row["code"], row["trade_date"]) for row in rows]
    computed = await compute_post_returns_from_kline(pairs)
    targets = observation_dates([day for _, day in pairs])
    resolved = []
    for row in rows:
        raw = row.get("source_post_returns")
        source_values = json.loads(raw) if isinstance(raw, (str, bytes)) else (raw or {})
        code, day = row["code"], row["trade_date"]
        values = {}
        for horizon in POST_HORIZONS:
            if horizon not in targets.get(day, {}):
                values[f"post_{horizon}d"] = None
                continue
            upstream = source_values.get(str(horizon))
            values[f"post_{horizon}d"] = upstream if upstream is not None else computed[(code, day)][horizon]
        resolved.append({**row, **values})
    return resolved


async def fill_missing_lhb_post_3d(start_date: str, end_date: str) -> int:
    """重算窗口内已有回填值，清理旧版按个股 K 线顺序错写的收益。"""
    rows = await query_lhb_detail_range(start_date, end_date)
    verified = await resolve_lhb_post_returns(rows)
    updates = []
    for old, new in zip(rows, verified):
        columns = [f"post_{h}d" for h in POST_HORIZONS]
        if any(old[key] != new[key] for key in columns):
            updates.append((*[new[key] for key in columns], new["id"], old.get("source_post_returns")))
    if not updates:
        return 0

    db = get_async_db()
    async with db.pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cur:
                affected = await cur.executemany(
                    """UPDATE lhb_detail SET post_1d=%s, post_2d=%s, post_3d=%s, post_5d=%s, post_10d=%s
                       WHERE id=%s AND source_post_returns <=> CAST(%s AS JSON)""",
                    updates,
                )
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise
    return affected
