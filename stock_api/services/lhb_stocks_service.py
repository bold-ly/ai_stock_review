"""
龙虎榜个股（Tab 2）五大业务模块服务层：
1. 个股龙虎榜统计（RPT_BILLBOARD_TRADEALL，滚动最新周期）
2. 机构买卖情况（复用 lhb_jg_service）
3. 机构席位买卖追踪（RPT_ORGANIZATION_SEATNEW，滚动最新周期）
4. 每日活跃营业部（复用 lhb_yyb_list + 稳定 yyb_code 聚合，VIP3）
5. 营业部回报排行（RPT_RATEDEPT_RETURNT_RANKING，滚动最新周期，VIP3）
"""
from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

import asyncmy

from core.cache_utils import dashboard_cache, lhb_singleflight
from services.lhb_coverage import department_coverage
from services.lhb_jg_service import get_jg_trade_details_view
from services.lhb_yyb_service import LhbYybService
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.eastmoney_lhb_client import (
    fetch_jg_seat_tracking_cycle,
    fetch_stock_statistic_cycle,
    fetch_yyb_return_ranking_cycle,
    normalize_date_str,
    normalize_market,
    opt_float,
    opt_int,
)
from stock_ai_system.lhb_repository import get_cycle_snapshot, upsert_cycle_snapshot
from stock_ai_system.trading_utils import get_latest_closed_trading_day, get_recent_trading_days

logger = logging.getLogger(__name__)

CYCLE_MAP = {
    "1m": ("01", "近1个月"),
    "3m": ("02", "近3个月"),
    "6m": ("03", "近6个月"),
    "1y": ("04", "近1年"),
}

_CYCLE_TTL_SECONDS = 1800  # 30分钟本地快照有效期


def _filter_sort_paginate(
    items: List[Dict[str, Any]],
    *,
    keyword: Optional[str] = None,
    market: str = "all",
    sort_by: str,
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    code_key: str = "code",
    name_key: str = "name",
) -> Dict[str, Any]:
    kw = str(keyword or "").strip().lower()
    mkt = str(market or "all").upper()

    filtered = []
    for it in items:
        c = str(it.get(code_key) or "")
        n = str(it.get(name_key) or "")
        if mkt != "ALL":
            rm = str(it.get("market") or normalize_market(c)).upper()
            if mkt == "MAIN":
                if rm not in ("SH", "SZ"):
                    continue
            elif rm != mkt:
                continue
        if kw and kw not in c.lower() and kw not in n.lower():
            continue
        filtered.append(it)

    rev = sort_order != "asc"
    non_null = [r for r in filtered if r.get(sort_by) is not None]
    nulls = [r for r in filtered if r.get(sort_by) is None]
    if sort_by in ("latestDate", "name", "yybName", "code"):
        non_null.sort(key=lambda r: str(r.get(sort_by) or ""), reverse=rev)
    else:
        non_null.sort(key=lambda r: float(r.get(sort_by) or 0.0), reverse=rev)
    ordered = non_null + nulls

    total = len(ordered)
    start = (page - 1) * page_size
    page_items = [
        {**row, "rank": idx}
        for idx, row in enumerate(ordered[start : start + page_size], start=start + 1)
    ]
    return {"total": total, "items": page_items}


async def _load_or_fetch_cycle_report(
    report_name: str,
    cycle: str,
    fetcher,
    parser,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    if cycle not in CYCLE_MAP:
        raise ValueError("周期仅支持 1m / 3m / 6m / 1y")
    cycle_code, cycle_label = CYCLE_MAP[cycle]
    mem_key = f"lhb_cycle:{report_name}:{cycle_code}"
    retry_key = f"{mem_key}:retry"

    if not force_refresh:
        cached = dashboard_cache.get(mem_key)
        if cached is not None:
            return cached

    snap = await get_cycle_snapshot(report_name, cycle_code)
    if snap and snap.get("verified") and not force_refresh and not dashboard_cache.get(retry_key):
        fetched_at_str = snap.get("fetched_at")
        is_fresh = False
        if fetched_at_str:
            try:
                age = (datetime.now() - datetime.strptime(fetched_at_str, "%Y-%m-%d %H:%M:%S")).total_seconds()
                is_fresh = age < _CYCLE_TTL_SECONDS
            except Exception:
                is_fresh = False
        if is_fresh and snap.get("items"):
            res_pack = {
                "status": "ready",
                "cycle": cycle,
                "cycleLabel": cycle_label,
                "asOfDate": snap.get("as_of_date"),
                "fetchedAt": fetched_at_str,
                "source": "东方财富",
                "items": snap["items"],
            }
            dashboard_cache.set(mem_key, res_pack, ttl_seconds=120)
            return res_pack

    async def _fetch():
        raw_res = await fetcher(cycle_code)
        if raw_res["status"] == "ok" and raw_res.get("data"):
            parsed_items, max_dt = parser(raw_res["data"], cycle)
            identifiers = {item.get("code") or item.get("yybCode") for item in parsed_items}
            if None in identifiers or len(identifiers) != len(parsed_items) or len(parsed_items) != raw_res["count"]:
                raw_res = {**raw_res, "status": "partial", "error": "周期榜单记录存在缺失字段或重复项"}
        if raw_res["status"] == "ok" and raw_res.get("data"):
            as_of = max_dt or get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30).isoformat()
            try:
                await upsert_cycle_snapshot(report_name, cycle_code, as_of, parsed_items, source="eastmoney")
            except Exception:
                logger.exception("周期榜单快照保存失败")
                raw_res = {"status": "error", "error": "周期榜单保存失败"}
        if raw_res["status"] == "ok" and raw_res.get("data"):
            return {
                "status": "ready",
                "cycle": cycle,
                "cycleLabel": cycle_label,
                "asOfDate": as_of,
                "fetchedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "source": "东方财富",
                "error": raw_res.get("error"),
                "items": parsed_items,
            }
        # 失败时回退最近有效 DB 快照
        if snap and snap.get("items"):
            return {
                "status": "degraded",
                "cycle": cycle,
                "cycleLabel": cycle_label,
                "asOfDate": snap.get("as_of_date"),
                "fetchedAt": snap.get("fetched_at"),
                "source": "东方财富",
                "error": raw_res.get("error") or "上游暂无响应，已保留最近有效快照",
                "items": snap["items"],
            }
        return {
            "status": "no_data" if raw_res["status"] == "empty" else "error",
            "cycle": cycle,
            "cycleLabel": cycle_label,
            "asOfDate": None,
            "fetchedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "东方财富",
            "error": raw_res.get("error"),
            "items": [],
        }

    pack = await lhb_singleflight.do(f"sf_{mem_key}", _fetch)
    if pack["status"] == "ready":
        dashboard_cache.delete(retry_key)
        dashboard_cache.set(mem_key, pack, ttl_seconds=120)
    else:
        dashboard_cache.set(retry_key, True, ttl_seconds=_CYCLE_TTL_SECONDS)
        dashboard_cache.set(mem_key, pack, ttl_seconds=30)
    return pack


# ── 模块1：个股龙虎榜统计 (RPT_BILLBOARD_TRADEALL) ───────────────

def _parse_stock_statistic(raw_rows: List[Dict[str, Any]], cycle: str):
    ipct_col = {"1m": "IPCT1M", "3m": "IPCT3M", "6m": "IPCT6M", "1y": "IPCT1Y"}[cycle]
    items: List[Dict[str, Any]] = []
    dates = []
    for r in raw_rows:
        code = str(r.get("SECURITY_CODE") or "").strip().zfill(6)
        name = str(r.get("SECURITY_NAME_ABBR") or "").strip()
        if not code or not name:
            continue
        latest_dt = normalize_date_str(r.get("LATEST_TDATE"))
        if latest_dt:
            dates.append(latest_dt)
        items.append({
            "code": code,
            "name": name,
            "market": normalize_market(code),
            "latestDate": latest_dt,
            "closePrice": opt_float(r.get("CLOSE_PRICE")),
            "changePct": opt_float(r.get("CHANGE_RATE")),
            "billboardTimes": opt_int(r.get("BILLBOARD_TIMES")),
            "buyAmount": opt_float(r.get("BILLBOARD_BUY_AMT")),
            "sellAmount": opt_float(r.get("BILLBOARD_SELL_AMT")),
            "netBuyAmount": opt_float(r.get("BILLBOARD_NET_BUY")),
            "totalDealAmount": opt_float(r.get("BILLBOARD_DEAL_AMT")),
            "instNetBuyAmount": opt_float(r.get("ORG_NET_BUY")),
            "periodChangePct": opt_float(r.get(ipct_col)),
        })
    return items, max(dates) if dates else None


async def get_module2_stock_statistic(
    *,
    cycle: str = "1m",
    keyword: Optional[str] = None,
    market: str = "all",
    sort_by: str = "billboardTimes",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    pack = await _load_or_fetch_cycle_report(
        "RPT_BILLBOARD_TRADEALL",
        cycle,
        fetch_stock_statistic_cycle,
        _parse_stock_statistic,
        force_refresh=force_refresh,
    )
    allowed_sorts = {
        "billboardTimes", "latestDate", "buyAmount", "sellAmount",
        "netBuyAmount", "totalDealAmount", "instNetBuyAmount", "periodChangePct",
    }
    sf = sort_by if sort_by in allowed_sorts else "billboardTimes"
    paged = _filter_sort_paginate(
        pack["items"],
        keyword=keyword,
        market=market,
        sort_by=sf,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return {
        "status": pack["status"],
        "error": pack.get("error"),
        "source": pack["source"],
        "cycle": cycle,
        "cycleLabel": pack["cycleLabel"],
        "asOfDate": pack.get("asOfDate"),
        "fetchedAt": pack.get("fetchedAt"),
        "isLatestRollingCycle": True,
        "supportsHistoricalAsOf": False,
        "notice": "该榜单为数据源最新滚动周期统计，不支持任意历史截止日期查询",
        **paged,
        "page": page,
        "pageSize": page_size,
    }


# ── 模块2：机构买卖情况 (复用 lhb_jg_service) ─────────────────────

async def get_module3_org_trades(
    *,
    date: Optional[str] = None,
    days: int = 1,
    keyword: Optional[str] = None,
    market: str = "all",
    direction: str = "all",
    sort_by: str = "net_buy_amount",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    return await get_jg_trade_details_view(
        date=date,
        days=days,
        keyword=keyword,
        market=market,
        direction=direction,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        force_refresh=force_refresh,
    )


# ── 模块3：机构席位买卖追踪 (RPT_ORGANIZATION_SEATNEW) ────────────

def _parse_jg_seat_tracking(raw_rows: List[Dict[str, Any]], cycle: str):
    chg_col = {"1m": "M1_CLOSE_ADJCHRATE", "3m": "M3_CLOSE_ADJCHRATE", "6m": "M6_CLOSE_ADJCHRATE", "1y": "Y1_CLOSE_ADJCHRATE"}[cycle]
    items: List[Dict[str, Any]] = []
    for r in raw_rows:
        code = str(r.get("SECURITY_CODE") or "").strip().zfill(6)
        name = str(r.get("SECURITY_NAME_ABBR") or "").strip()
        if not code or not name:
            continue
        items.append({
            "code": code,
            "name": name,
            "market": normalize_market(code),
            "boardName": r.get("BOARD_NAME") or None,
            "closePrice": opt_float(r.get("CLOSE_PRICE")),
            "changePct": opt_float(r.get("CHANGE_RATE")),
            "periodChangePct": opt_float(r.get(chg_col)),
            "lhbDealAmount": opt_float(r.get("AMOUNT")),
            "onlistTimes": opt_int(r.get("ONLIST_TIMES")),
            "buyAmount": opt_float(r.get("BUY_AMT")),
            "buyTimes": opt_int(r.get("BUY_TIMES")),
            "sellAmount": opt_float(r.get("SELL_AMT")),
            "sellTimes": opt_int(r.get("SELL_TIMES")),
            "netBuyAmount": opt_float(r.get("NET_BUY_AMT")),
        })
    return items, None


async def get_module4_org_seat_tracking(
    *,
    cycle: str = "1m",
    keyword: Optional[str] = None,
    market: str = "all",
    sort_by: str = "onlistTimes",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    pack = await _load_or_fetch_cycle_report(
        "RPT_ORGANIZATION_SEATNEW",
        cycle,
        fetch_jg_seat_tracking_cycle,
        _parse_jg_seat_tracking,
        force_refresh=force_refresh,
    )
    allowed_sorts = {
        "onlistTimes", "lhbDealAmount", "buyAmount", "buyTimes",
        "sellAmount", "sellTimes", "netBuyAmount", "periodChangePct",
    }
    sf = sort_by if sort_by in allowed_sorts else "onlistTimes"
    paged = _filter_sort_paginate(
        pack["items"],
        keyword=keyword,
        market=market,
        sort_by=sf,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return {
        "status": pack["status"],
        "error": pack.get("error"),
        "source": pack["source"],
        "cycle": cycle,
        "cycleLabel": pack["cycleLabel"],
        "asOfDate": pack.get("asOfDate"),
        "fetchedAt": pack.get("fetchedAt"),
        "isLatestRollingCycle": True,
        "supportsHistoricalAsOf": False,
        "notice": "机构专用席位不等于可识别的具体机构，不推断具体机构名称或实际持仓；该榜单仅支持最新滚动周期。",
        **paged,
        "page": page,
        "pageSize": page_size,
    }


# ── 模块4：每日活跃营业部（复用 lhb_yyb_list，稳定 yyb_code 聚合，VIP3） ──

def _parse_related_stocks(raw_str: str, name_to_code: Optional[Dict[str, str]] = None) -> List[Dict[str, str]]:
    if not raw_str:
        return []
    out: List[Dict[str, str]] = []
    seen = set()
    try:
        parsed = json.loads(raw_str)
        if isinstance(parsed, list):
            for s in parsed:
                if isinstance(s, dict) and (s.get("code") or s.get("name")):
                    c = str(s.get("code") or "").split(".")[0].zfill(6) if s.get("code") else ""
                    n = str(s.get("name") or c)
                    key = c or n
                    if key not in seen:
                        seen.add(key)
                        out.append({"code": c, "name": n})
            return out
    except Exception:
        pass
    for token in re.split(r"[\s,]+", str(raw_str)):
        tok = token.strip()
        if not tok:
            continue
        m = re.match(r"^(\d{6})(?:\.[A-Za-z]{2})?$", tok)
        if m:
            c = m.group(1)
            if c not in seen:
                seen.add(c)
                out.append({"code": c, "name": c})
        else:
            mapped_code = (name_to_code or {}).get(tok, "")
            key = mapped_code or tok
            if key not in seen:
                seen.add(key)
                out.append({"code": mapped_code, "name": tok})
    return out


async def get_module5_active_yyb(
    *,
    date: Optional[str] = None,
    days: int = 1,
    keyword: Optional[str] = None,
    sort_by: str = "netAmount",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    end_date = date or get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30).isoformat()
    tdays = get_recent_trading_days(end_date, days)
    if not tdays:
        return {"status": "no_data", "dateRange": [end_date, end_date], "total": 0, "items": []}

    cache_key = f"lhb_yyb_m5:{tdays[0]}:{tdays[-1]}:{days}:{keyword or ''}:{sort_by}:{sort_order}:{page}:{page_size}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    svc = LhbYybService()
    for d in tdays:
        await svc.get_hot_money_list(d, force_refresh=force_refresh)

    db = get_async_db()
    rows = []
    stock_names_map: Dict[str, str] = {}
    name_to_code_map: Dict[str, str] = {}
    if db and db.pool:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                ph = ",".join(["%s"] * len(tdays))
                await cur.execute(
                    f"""
                    SELECT trade_date, yyb_code, yyb_name, buy_stock_count, sell_stock_count,
                           buy_amount, sell_amount, net_amount, buy_stocks
                    FROM lhb_yyb_list
                    WHERE trade_date IN ({ph})
                    """,
                    tuple(tdays),
                )
                rows = await cur.fetchall()
                await cur.execute(
                    f"SELECT DISTINCT code, name FROM lhb_detail WHERE trade_date IN ({ph})",
                    tuple(tdays),
                )
                for nr in await cur.fetchall():
                    c = str(nr["code"]).zfill(6)
                    n = str(nr["name"]).strip()
                    stock_names_map[c] = n
                    if n:
                        name_to_code_map[n] = c

    # 优先以稳定营业部代码 yyb_code 聚合
    agg: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        yyb_code = str(r.get("yyb_code") or "").strip()
        yyb_name = str(r.get("yyb_name") or "").strip()
        key = yyb_code or yyb_name
        if not key:
            continue
        if key not in agg:
            agg[key] = {
                "yybCode": yyb_code,
                "yybName": yyb_name or yyb_code,
                "activeDays": set(),
                "buyAppearances": 0,
                "sellAppearances": 0,
                "buyAmount": 0.0,
                "sellAmount": 0.0,
                "netAmount": 0.0,
                "stockSet": set(),
                "stocks": {},
            }
        elif yyb_name:
            agg[key]["yybName"] = yyb_name

        agg[key]["activeDays"].add(str(r["trade_date"]))
        agg[key]["buyAppearances"] += int(r.get("buy_stock_count") or 0)
        agg[key]["sellAppearances"] += int(r.get("sell_stock_count") or 0)
        if r.get("buy_amount") is not None:
            agg[key]["buyAmount"] += float(r["buy_amount"])
        if r.get("sell_amount") is not None:
            agg[key]["sellAmount"] += float(r["sell_amount"])
        if r.get("net_amount") is not None:
            agg[key]["netAmount"] += float(r["net_amount"])

        for st in _parse_related_stocks(str(r.get("buy_stocks") or ""), name_to_code_map):
            c = st["code"]
            n = stock_names_map.get(c, st["name"]) if c else st["name"]
            s_key = c or n
            agg[key]["stockSet"].add(s_key)
            agg[key]["stocks"][s_key] = {"code": c, "name": n}

    items_all = []
    for data in agg.values():
        rel_stocks = list(data["stocks"].values())[:8]
        items_all.append({
            "yybCode": data["yybCode"],
            "yybName": data["yybName"],
            "activeDaysCount": len(data["activeDays"]),
            "buyAppearances": data["buyAppearances"],
            "sellAppearances": data["sellAppearances"],
            "distinctStockCount": len(data["stockSet"]),
            "buyAmount": round(data["buyAmount"], 2),
            "sellAmount": round(data["sellAmount"], 2),
            "netAmount": round(data["netAmount"], 2),
            "relatedStocks": rel_stocks,
        })

    allowed_sorts = {
        "netAmount", "buyAmount", "sellAmount",
        "buyAppearances", "sellAppearances", "distinctStockCount", "activeDaysCount",
    }
    sf = sort_by if sort_by in allowed_sorts else "netAmount"
    paged = _filter_sort_paginate(
        items_all,
        keyword=keyword,
        market="all",
        sort_by=sf,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        code_key="yybCode",
        name_key="yybName",
    )

    status, missing = department_coverage(tdays, {str(row["trade_date"]) for row in rows})
    payload = {
        "status": status,
        "missingDates": missing,
        "source": "东方财富",
        "dateRange": [tdays[0], tdays[-1]],
        "days": days,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "countNote": "买入/卖出个股数为区间内分交易日上榜次数之和；去重个股数为按股票代码去重数量",
        **paged,
        "page": page,
        "pageSize": page_size,
    }
    if status == "ready" and items_all:
        dashboard_cache.set(cache_key, payload, ttl_seconds=60)
    return payload


# ── 模块5：营业部回报排行 (RPT_RATEDEPT_RETURNT_RANKING，VIP3) ───

def _parse_yyb_return_ranking(raw_rows: List[Dict[str, Any]], _cycle: str):
    items: List[Dict[str, Any]] = []
    for r in raw_rows:
        code = str(r.get("OPERATEDEPT_CODE") or "").strip()
        name = str(r.get("OPERATEDEPT_NAME") or "").strip()
        if not name:
            continue
        items.append({
            "yybCode": code,
            "yybName": name,
            "buyCount1d": opt_int(r.get("TOTAL_BUYER_SALESTIMES_1DAY")),
            "avgReturn1d": opt_float(r.get("AVERAGE_INCREASE_1DAY")),
            "riseProb1d": opt_float(r.get("RISE_PROBABILITY_1DAY")),
            "buyCount2d": opt_int(r.get("TOTAL_BUYER_SALESTIMES_2DAY")),
            "avgReturn2d": opt_float(r.get("AVERAGE_INCREASE_2DAY")),
            "riseProb2d": opt_float(r.get("RISE_PROBABILITY_2DAY")),
            "buyCount3d": opt_int(r.get("TOTAL_BUYER_SALESTIMES_3DAY")),
            "avgReturn3d": opt_float(r.get("AVERAGE_INCREASE_3DAY")),
            "riseProb3d": opt_float(r.get("RISE_PROBABILITY_3DAY")),
            "buyCount5d": opt_int(r.get("TOTAL_BUYER_SALESTIMES_5DAY")),
            "avgReturn5d": opt_float(r.get("AVERAGE_INCREASE_5DAY")),
            "riseProb5d": opt_float(r.get("RISE_PROBABILITY_5DAY")),
            "buyCount10d": opt_int(r.get("TOTAL_BUYER_SALESTIMES_10DAY")),
            "avgReturn10d": opt_float(r.get("AVERAGE_INCREASE_10DAY")),
            "riseProb10d": opt_float(r.get("RISE_PROBABILITY_10DAY")),
        })
    return items, None


async def get_module6_yyb_return_ranking(
    *,
    cycle: str = "1m",
    horizon: int = 1,
    keyword: Optional[str] = None,
    sort_by: str = "buyCount1d",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    if horizon not in (1, 2, 3, 5, 10):
        raise ValueError("观察窗口仅支持 1 / 2 / 3 / 5 / 10 日")
    pack = await _load_or_fetch_cycle_report(
        "RPT_RATEDEPT_RETURNT_RANKING",
        cycle,
        fetch_yyb_return_ranking_cycle,
        _parse_yyb_return_ranking,
        force_refresh=force_refresh,
    )
    allowed_sorts = {
        f"{m}{h}d"
        for h in (1, 2, 3, 5, 10)
        for m in ("buyCount", "avgReturn", "riseProb")
    }
    sf = sort_by if sort_by in allowed_sorts else f"buyCount{horizon}d"
    paged = _filter_sort_paginate(
        pack["items"],
        keyword=keyword,
        market="all",
        sort_by=sf,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        code_key="yybCode",
        name_key="yybName",
    )
    return {
        "status": pack["status"],
        "error": pack.get("error"),
        "source": pack["source"],
        "cycle": cycle,
        "cycleLabel": pack["cycleLabel"],
        "horizon": horizon,
        "asOfDate": pack.get("asOfDate"),
        "fetchedAt": pack.get("fetchedAt"),
        "isLatestRollingCycle": True,
        "supportsHistoricalAsOf": False,
        "notice": "上涨概率与平均涨幅基于上榜后收盘涨跌幅统计，不代表营业部实际交易胜率或真实持仓收益；仅支持最新滚动周期。",
        **paged,
        "page": page,
        "pageSize": page_size,
    }
