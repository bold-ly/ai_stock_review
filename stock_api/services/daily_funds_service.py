"""每日资金（涨停 / 炸板 / 跌停）业务服务。

支持：
1. 按日期查询（YYYY-MM-DD / YYYYMMDD），非交易日、盘前（09:25 前）与未来日期自动回落到最近交易日并附带提示信息。
2. 使用独立有界线程池（max_workers=2）隔离同步 AkShare 拉取并追踪实际在途任务完成状态，超时后不会重复堆积线程；配合 TTL 缓存、失败冷却与 singleflight 合并回源。
3. 上游异常或不可用时回退本地 MySQL 归档表（limit_up_stocks / zb_pool / dt_pool），缺失/NaN 字段保持 None；若上游与归档均不可用则抛出 DailyFundsUnavailableError（由路由返回 HTTP 503），不伪装为正常空集。
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
import math
import os
import sys
import time as clock
from datetime import date, datetime, time as dt_time, timedelta
from typing import Any, Dict, List, Optional, Tuple

from asyncmy.cursors import DictCursor
from fastapi import HTTPException

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.get_zt_data import get_dtgc_today, get_zbgc_today, get_ztgc_today
from stock_ai_system.trading_utils import get_latest_closed_trading_day, is_trading_day, shanghai_now

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if os.path.abspath(stock_ai_system_path) not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from models.daily_funds import (
    BrokenLimitUpRawData,
    DailyFundsListItem,
    DailyFundsStockCard,
    LimitDownRawData,
    LimitUpRawData,
    format_time,
)

logger = logging.getLogger(__name__)

_MAX_INFLIGHT_THREADS = 2
_UPSTREAM_EXECUTOR = ThreadPoolExecutor(max_workers=_MAX_INFLIGHT_THREADS, thread_name_prefix="daily-funds-ak")

_CACHE: Dict[tuple, Tuple[float, List[Dict[str, Any]], str]] = {}
_INFLIGHT: Dict[tuple, asyncio.Task] = {}
_UPSTREAM_FUTURES: Dict[tuple, Any] = {}
_UPSTREAM_COOLDOWN: Dict[tuple, float] = {}

_INTRADAY_TTL = 30.0
_HISTORICAL_TTL = 600.0
_FALLBACK_TTL = 30.0
_COOLDOWN_SECONDS = 45.0
_UPSTREAM_TIMEOUT = 8.0

SOURCE_UPSTREAM = "东财"
SOURCE_FALLBACK = "本地归档回退"


class DailyFundsUnavailableError(RuntimeError):
    """上游数据源与本地归档均不可用时抛出，交由路由层返回 503。"""

    def __init__(self, message: str = "涨跌停资金数据暂不可用，请稍后重试", date_info: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.date_info = date_info or {}


def _parse_date_input(date_str: str) -> date:
    raw = str(date_str or "").strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise HTTPException(status_code=400, detail="日期格式应为 YYYY-MM-DD")


def resolve_trade_date(date_str: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """解析查询日期，并在非交易日、盘前或未来日期自动回落至最近交易日。"""
    current = now or shanghai_now()
    today = current.date()
    requested = _parse_date_input(date_str) if (date_str and str(date_str).strip()) else today
    requested_iso = requested.isoformat()
    latest_closed = get_latest_closed_trading_day(current, cutoff_hour=9, cutoff_minute=25)

    if requested > today:
        resolved = latest_closed
        return {
            "requested_date": requested_iso,
            "trade_date": resolved.isoformat(),
            "trade_date_compact": resolved.strftime("%Y%m%d"),
            "is_fallback": True,
            "reason": "future",
            "message": f"所选日期 {requested_iso} 为未来日期，已自动显示最近交易日 {resolved.isoformat()} 数据",
        }

    if not is_trading_day(requested):
        prev_ref = datetime.combine(requested - timedelta(days=1), dt_time(16, 0))
        resolved = get_latest_closed_trading_day(prev_ref, cutoff_hour=9, cutoff_minute=25)
        return {
            "requested_date": requested_iso,
            "trade_date": resolved.isoformat(),
            "trade_date_compact": resolved.strftime("%Y%m%d"),
            "is_fallback": True,
            "reason": "non_trading_day",
            "message": f"所选日期 {requested_iso} 为非交易日，已自动显示最近交易日 {resolved.isoformat()} 数据",
        }

    if requested == today and current.time() < dt_time(9, 25):
        resolved = latest_closed
        return {
            "requested_date": requested_iso,
            "trade_date": resolved.isoformat(),
            "trade_date_compact": resolved.strftime("%Y%m%d"),
            "is_fallback": True,
            "reason": "pre_market",
            "message": f"当前为盘前时段（{requested_iso} 尚未开盘），已自动显示最近交易日 {resolved.isoformat()} 数据",
        }

    return {
        "requested_date": requested_iso,
        "trade_date": requested_iso,
        "trade_date_compact": requested.strftime("%Y%m%d"),
        "is_fallback": False,
        "reason": None,
        "message": "",
    }


def _fetch_upstream_sync(type_str: str, date_compact: str) -> List[Dict[str, Any]]:
    if type_str == "limit-up":
        return get_ztgc_today(date=date_compact, raise_on_error=True)
    if type_str == "crack":
        return get_zbgc_today(date=date_compact, raise_on_error=True)
    if type_str == "limit-down":
        return get_dtgc_today(date=date_compact, raise_on_error=True)
    return []


def _opt_float(val: Any) -> Optional[float]:
    if val is None or val == "" or val == "-":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _opt_int(val: Any) -> Optional[int]:
    num = _opt_float(val)
    return int(num) if num is not None else None


async def _load_local_fallback(type_str: str, trade_date_iso: str) -> Optional[List[Dict[str, Any]]]:
    """读取指定交易日的本地归档。仅在读取成功且无记录时返回空列表。"""
    try:
        db = get_async_db()
        if not getattr(db, "pool", None):
            return None
        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                if type_str == "limit-up":
                    await cursor.execute(
                        """
                        SELECT code, name, latest_price, change_pct, first_limit_time, last_limit_time,
                               open_times, board_count, limit_stat, turnover_rate, amount, seal_amount,
                               circulation_value, industry
                        FROM limit_up_stocks
                        WHERE trade_date=%s
                        ORDER BY board_count DESC, first_limit_time ASC, amount DESC, code ASC
                        """,
                        (trade_date_iso,),
                    )
                    rows = await cursor.fetchall()
                    return [
                        {
                            "序号": idx,
                            "代码": str(r.get("code") or ""),
                            "名称": str(r.get("name") or ""),
                            "涨跌幅": _opt_float(r.get("change_pct")),
                            "最新价": _opt_float(r.get("latest_price")),
                            "成交额": _opt_float(r.get("amount")),
                            "流通市值": _opt_float(r.get("circulation_value")),
                            "总市值": None,
                            "换手率": _opt_float(r.get("turnover_rate")),
                            "封板资金": _opt_float(r.get("seal_amount")),
                            "首次封板时间": str(r.get("first_limit_time") or ""),
                            "最后封板时间": str(r.get("last_limit_time") or ""),
                            "炸板次数": _opt_int(r.get("open_times")),
                            "涨停统计": str(r.get("limit_stat") or ""),
                            "连板数": _opt_int(r.get("board_count")),
                            "所属行业": str(r.get("industry") or "未分类"),
                        }
                        for idx, r in enumerate(rows, 1)
                    ]

                if type_str == "crack":
                    await cursor.execute(
                        """
                        SELECT code, name, latest_price, change_pct, amount, turnover_rate,
                               first_seal_time, bomb_count, industry
                        FROM zb_pool
                        WHERE trade_date=%s
                        ORDER BY amount DESC, code ASC
                        """,
                        (trade_date_iso,),
                    )
                    rows = await cursor.fetchall()
                    return [
                        {
                            "序号": idx,
                            "代码": str(r.get("code") or ""),
                            "名称": str(r.get("name") or ""),
                            "涨跌幅": _opt_float(r.get("change_pct")),
                            "最新价": _opt_float(r.get("latest_price")),
                            "成交额": _opt_float(r.get("amount")),
                            "流通市值": None,
                            "总市值": None,
                            "换手率": _opt_float(r.get("turnover_rate")),
                            "首次封板时间": str(r.get("first_seal_time") or ""),
                            "炸板次数": _opt_int(r.get("bomb_count")),
                            "振幅": None,
                            "所属行业": str(r.get("industry") or "未分类"),
                        }
                        for idx, r in enumerate(rows, 1)
                    ]

                if type_str == "limit-down":
                    await cursor.execute(
                        """
                        SELECT `rank`, code, name, latest_price, change_pct, amount, circulating_value,
                               total_value, turnover_rate, seal_amount, last_seal_time, bomb_count,
                               board_count, industry
                        FROM dt_pool
                        WHERE trade_date=%s
                        ORDER BY `rank` ASC, code ASC
                        """,
                        (trade_date_iso,),
                    )
                    rows = await cursor.fetchall()
                    return [
                        {
                            "序号": _opt_int(r.get("rank")) or idx,
                            "代码": str(r.get("code") or ""),
                            "名称": str(r.get("name") or ""),
                            "涨跌幅": _opt_float(r.get("change_pct")),
                            "最新价": _opt_float(r.get("latest_price")),
                            "成交额": _opt_float(r.get("amount")),
                            "流通市值": _opt_float(r.get("circulating_value")),
                            "总市值": _opt_float(r.get("total_value")),
                            "动态市盈率": None,
                            "换手率": _opt_float(r.get("turnover_rate")),
                            "封单资金": _opt_float(r.get("seal_amount")),
                            "最后封板时间": str(r.get("last_seal_time") or ""),
                            "板上成交额": None,
                            "连续跌停": _opt_int(r.get("board_count")),
                            "开板次数": _opt_int(r.get("bomb_count")),
                            "所属行业": str(r.get("industry") or "未分类"),
                        }
                        for idx, r in enumerate(rows, 1)
                    ]
    except Exception as exc:
        logger.warning("读取每日资金本地回退表失败 type=%s date=%s error_type=%s", type_str, trade_date_iso, type(exc).__name__)
    return None


def _cache_ttl_for(trade_date_iso: str, is_fallback_source: bool) -> float:
    if is_fallback_source:
        return _FALLBACK_TTL
    now = shanghai_now()
    if trade_date_iso == now.date().isoformat() and now.time() < dt_time(15, 5):
        return _INTRADAY_TTL
    return _HISTORICAL_TTL


def _cleanup_finished_futures() -> None:
    done_keys = [k for k, fut in _UPSTREAM_FUTURES.items() if fut.done()]
    for k in done_keys:
        _UPSTREAM_FUTURES.pop(k, None)


def _active_upstream_thread_count() -> int:
    _cleanup_finished_futures()
    return len(_UPSTREAM_FUTURES)


def _submit_upstream_future(key: tuple, type_str: str, compact: str):
    """提交底层线程任务并保留完成状态，避免超时后重复占用线程。"""
    existing = _UPSTREAM_FUTURES.get(key)
    if existing is not None and not existing.done():
        return existing, False
    if _active_upstream_thread_count() >= _MAX_INFLIGHT_THREADS:
        return None, False
    fut = _UPSTREAM_EXECUTOR.submit(_fetch_upstream_sync, type_str, compact)
    _UPSTREAM_FUTURES[key] = fut

    def _on_done(_f, _k=key):
        if _UPSTREAM_FUTURES.get(_k) is _f:
            _UPSTREAM_FUTURES.pop(_k, None)

    fut.add_done_callback(_on_done)
    return fut, True


def _store_cache(key: tuple, records: List[Dict[str, Any]], source: str, trade_date_iso: str) -> None:
    ttl = _cache_ttl_for(trade_date_iso, source == SOURCE_FALLBACK)
    _CACHE[key] = (clock.monotonic() + ttl, records, source)
    if len(_CACHE) > 96:
        oldest_key = min(_CACHE, key=lambda k: _CACHE[k][0])
        _CACHE.pop(oldest_key, None)


async def fetch_daily_funds_with_source_async(
    type_str: str,
    trade_date_iso: str,
    date_info: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """异步拉取涨停/炸板/跌停池数据及来源标签（有界线程池 + 完成态追踪 + 失败冷却 + singleflight + 本地回退）。"""
    if type_str not in ("limit-up", "crack", "limit-down"):
        return [], ""

    key = (type_str, trade_date_iso)
    cached = _CACHE.get(key)
    if cached and cached[0] > clock.monotonic():
        return cached[1], cached[2]

    task = _INFLIGHT.get(key)
    if task is None:
        async def _load() -> Tuple[List[Dict[str, Any]], str]:
            compact = trade_date_iso.replace("-", "")
            records: List[Dict[str, Any]] = []
            source = SOURCE_UPSTREAM
            upstream_failed = False
            now_mono = clock.monotonic()

            if now_mono < _UPSTREAM_COOLDOWN.get(key, 0.0):
                upstream_failed = True
            else:
                fut, started = _submit_upstream_future(key, type_str, compact)
                if fut is None:
                    # 底层线程仍在忙或已达上限，不再排队堆积，直接尝试本地回退
                    upstream_failed = True
                    logger.warning("每日资金上游线程池已满或忙碌，跳过排队 type=%s date=%s", type_str, trade_date_iso)
                else:
                    try:
                        records = await asyncio.wait_for(asyncio.wrap_future(fut), timeout=_UPSTREAM_TIMEOUT)
                        _UPSTREAM_COOLDOWN.pop(key, None)
                    except asyncio.TimeoutError:
                        upstream_failed = True
                        _UPSTREAM_COOLDOWN[key] = clock.monotonic() + _COOLDOWN_SECONDS
                        logger.warning(
                            "每日资金上游拉取超时(>%ss) type=%s date=%s started=%s，保留底层状态并尝试本地回退",
                            _UPSTREAM_TIMEOUT, type_str, trade_date_iso, started,
                        )
                    except Exception as exc:
                        upstream_failed = True
                        _UPSTREAM_COOLDOWN[key] = clock.monotonic() + _COOLDOWN_SECONDS
                        logger.warning("每日资金上游拉取失败 type=%s date=%s error_type=%s，进入冷却并尝试本地回退", type_str, trade_date_iso, type(exc).__name__)

            if not records:
                fallback_rows = await _load_local_fallback(type_str, trade_date_iso)
                if fallback_rows:
                    records = fallback_rows
                    source = SOURCE_FALLBACK
                elif upstream_failed or fallback_rows is None:
                    raise DailyFundsUnavailableError()

            _store_cache(key, records, source, trade_date_iso)
            return records, source

        task = asyncio.create_task(_load())
        _INFLIGHT[key] = task

        def _cleanup(_t, _k=key):
            if _INFLIGHT.get(_k) is _t:
                _INFLIGHT.pop(_k, None)

        task.add_done_callback(_cleanup)

    try:
        return await asyncio.shield(task)
    except DailyFundsUnavailableError as exc:
        if date_info is None:
            raise
        # 共享任务只携带数据源的失败状态，回落元数据来自当前请求。
        raise DailyFundsUnavailableError(message=exc.message, date_info=date_info) from exc


async def fetch_daily_funds_raw_data_async(type_str: str, trade_date_iso: str) -> List[Dict[str, Any]]:
    records, _ = await fetch_daily_funds_with_source_async(type_str, trade_date_iso)
    return records


def _build_sectors(type_str: str, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = {}
    for r in records:
        ind = r.get("所属行业") or r.get("行业") or "其他"
        counts[ind] = counts.get(ind, 0) + 1
    sorted_industries = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:15]
    return [
        {"id": f"{type_str}:{ind}", "name": ind, "count": cnt}
        for ind, cnt in sorted_industries
    ]


def _build_sector_stocks(type_str: str, industry_name: str, records: List[Dict[str, Any]]) -> List[DailyFundsStockCard]:
    cards: List[DailyFundsStockCard] = []
    for r in records:
        ind = r.get("所属行业") or r.get("行业") or "其他"
        if ind != industry_name:
            continue
        code = str(r.get("代码") or r.get("stock_code") or "")
        name = str(r.get("名称") or r.get("stock_name") or "")
        if type_str == "limit-up":
            time_val = format_time(r.get("最后封板时间") or r.get("首次封板时间"))
        elif type_str == "crack":
            time_val = format_time(r.get("首次封板时间"))
        else:
            time_val = format_time(r.get("最后封板时间"))
        raw_price = _opt_float(r.get("最新价"))
        price_val = f"{raw_price:.2f}" if raw_price is not None else "—"
        circ_cap = _opt_float(r.get("流通市值"))
        value_val = f"{circ_cap / 1e8:.2f}亿" if circ_cap is not None else "—"
        cards.append(DailyFundsStockCard(
            id=code,
            code=code,
            name=name,
            time=time_val,
            price=price_val,
            value=value_val,
        ))
    return cards


def _build_list(type_str: str, records: List[Dict[str, Any]]) -> List[DailyFundsListItem]:
    items: List[DailyFundsListItem] = []
    for idx, r in enumerate(records):
        try:
            if type_str == "limit-up":
                raw_dto = LimitUpRawData(**r)
                item_dto = DailyFundsListItem.from_limit_up(idx + 1, raw_dto)
            elif type_str == "crack":
                raw_dto = BrokenLimitUpRawData(**r)
                item_dto = DailyFundsListItem.from_broken_limit_up(idx + 1, raw_dto)
            elif type_str == "limit-down":
                raw_dto = LimitDownRawData(**r)
                item_dto = DailyFundsListItem.from_limit_down(idx + 1, raw_dto)
            else:
                continue
            items.append(item_dto)
        except Exception as e:
            logger.exception("解析 %s 行记录 DTO 失败: %s, 错误: %s", type_str, r, e)
            continue
    return items


async def get_daily_sectors_async(type_str: str, date_str: Optional[str] = None) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    date_info = resolve_trade_date(date_str)
    records, source = await fetch_daily_funds_with_source_async(type_str, date_info["trade_date"], date_info=date_info)
    date_info["source"] = source or None
    return date_info, _build_sectors(type_str, records)


async def get_daily_sector_stocks_async(sector_id: str, date_str: Optional[str] = None) -> tuple[Dict[str, Any], List[DailyFundsStockCard]]:
    type_str, industry_name = sector_id.split(":", 1)
    date_info = resolve_trade_date(date_str)
    records, source = await fetch_daily_funds_with_source_async(type_str, date_info["trade_date"], date_info=date_info)
    date_info["source"] = source or None
    return date_info, _build_sector_stocks(type_str, industry_name, records)


async def get_daily_list_async(type_str: str, date_str: Optional[str] = None) -> tuple[Dict[str, Any], List[DailyFundsListItem]]:
    date_info = resolve_trade_date(date_str)
    records, source = await fetch_daily_funds_with_source_async(type_str, date_info["trade_date"], date_info=date_info)
    date_info["source"] = source or None
    return date_info, _build_list(type_str, records)
