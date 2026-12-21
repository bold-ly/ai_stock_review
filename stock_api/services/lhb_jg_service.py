"""
龙虎榜机构买卖统计共享服务 (RPT_ORGANIZATION_TRADE_DETAILS)
供以下模块复用，严禁各模块重复拉取相同数据源：
1. Tab 1 龙虎榜数据统计卡片（机构净买额）
2. Tab 2 模块 3（机构买卖情况）
3. Tab 3 活跃分析（机构活跃度）
4. lhb_bias_service（情绪分析龙虎榜机构净额偏向）
"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from core.cache_utils import dashboard_cache
from services.lhb_coverage import ensure_daily_disclosures
from stock_ai_system.eastmoney_lhb_client import fetch_jg_trade_details, normalize_market
from stock_ai_system.lhb_repository import (
    query_jg_detail_range,
    upsert_jg_detail_from_eastmoney,
)
from stock_ai_system.trading_utils import (
    get_latest_closed_trading_day,
    get_recent_trading_days,
)

logger = logging.getLogger(__name__)
DATASET_KEY = "lhb_jg_detail"


def _is_multi_day_reason(reason: Optional[str]) -> bool:
    r = str(reason or "")
    return any(k in r for k in ("连续", "三个交易日", "3个交易日", "严重异常", "累计"))


def deduplicate_jg_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    对同日同股多条上榜原因的机构买卖记录按披露口径去重：
    1. 按 (trade_date, code) 分组，绝不跨交易日合并。
    2. 同日同股若同时存在单日榜与多日累计榜，优先取单日榜；同组内按 (buy_amount, sell_amount) 指纹去重并合并原因。
    """
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        td = str(row.get("trade_date") or row.get("tradeDate") or "")
        code = str(row.get("code") or "").zfill(6)
        if td and code:
            grouped[(td, code)].append(row)

    out: List[Dict[str, Any]] = []
    for (td, code), items in grouped.items():
        single = [x for x in items if not _is_multi_day_reason(x.get("reason"))]
        chosen = single if single else items

        seen_fp: set = set()
        deduped_items: List[Dict[str, Any]] = []
        all_reasons: List[str] = []
        for it in items:
            rs = str(it.get("reason") or "").strip()
            if rs and rs not in all_reasons:
                all_reasons.append(rs)

        for it in chosen:
            b = round(float(it.get("buy_amount") or 0.0), 2)
            s = round(float(it.get("sell_amount") or 0.0), 2)
            fp = (b, s)
            if fp in seen_fp:
                continue
            seen_fp.add(fp)
            deduped_items.append(it)

        primary = dict(deduped_items[0])
        primary["reasons"] = all_reasons
        primary["reason"] = "；".join(all_reasons) if all_reasons else primary.get("reason")
        primary["isMultiDayOnly"] = len(single) == 0
        out.append(primary)
    return out


async def ensure_jg_data_range(
    start_date: str, end_date: str, *, force_refresh: bool = False,
) -> Dict[str, Any]:
    return await ensure_daily_disclosures(
        DATASET_KEY, start_date, end_date,
        read=query_jg_detail_range, fetch=fetch_jg_trade_details, save=upsert_jg_detail_from_eastmoney,
        force_refresh=force_refresh, allow_empty=True,
        required_fields=("BUY_TIMES", "SELL_TIMES", "BUY_AMT", "SELL_AMT", "NET_BUY_AMT"),
    )


async def get_jg_daily_inst_net(trade_date: str) -> Optional[float]:
    """已验证的机构净额。缺失和真实零值分别返回。"""
    pack = await ensure_jg_data_range(trade_date, trade_date)
    if pack["status"] == "no_data":
        return 0.0
    if pack["status"] != "ready":
        return None
    vals = [r.get("net_buy_amount") for r in deduplicate_jg_rows(pack["rows"])]
    return round(sum(vals), 2) if vals and all(v is not None for v in vals) else None


async def get_jg_trade_details_view(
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
    """Tab 2 模块 3：机构买卖情况查询（支持单日及近 3/5/10/30 个交易日）。"""
    end_date = date or get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30).isoformat()
    trading_days = get_recent_trading_days(end_date, days)
    if not trading_days:
        return {
            "status": "no_data",
            "dateRange": [end_date, end_date],
            "total": 0,
            "items": [],
            "summary": {"totalBuy": None, "totalSell": None, "netBuy": None, "stockCount": 0},
        }
    start_date, real_end = trading_days[0], trading_days[-1]

    cache_key = f"lhb_jg_view:{start_date}:{real_end}:{days}:{keyword or ''}:{market}:{direction}:{sort_by}:{sort_order}:{page}:{page_size}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    pack = await ensure_jg_data_range(start_date, real_end, force_refresh=force_refresh)
    raw_rows = pack.get("rows") or []
    deduped = deduplicate_jg_rows(raw_rows)

    # 过滤（与主榜、个股统计、机构席位统一：main 映射沪深主板 SH/SZ）
    kw = str(keyword or "").strip().lower()
    mkt = str(market or "all").upper()
    filtered = []
    for r in deduped:
        code = str(r.get("code") or "")
        row_mkt = str(r.get("market") or normalize_market(code)).upper()
        if mkt != "ALL":
            if mkt == "MAIN":
                if row_mkt not in ("SH", "SZ"):
                    continue
            elif row_mkt != mkt:
                continue
        net_v = r.get("net_buy_amount")
        if direction == "buy" and (net_v is None or net_v <= 0):
            continue
        if direction == "sell" and (net_v is None or net_v >= 0):
            continue
        if kw and kw not in str(r.get("code") or "").lower() and kw not in str(r.get("name") or "").lower():
            continue
        filtered.append(r)

    # 统计汇总（仅对有值的记录累加，区分缺失与真实 0）
    buy_vals = [float(r["buy_amount"]) for r in filtered if r.get("buy_amount") is not None]
    sell_vals = [float(r["sell_amount"]) for r in filtered if r.get("sell_amount") is not None]
    net_vals = [float(r["net_buy_amount"]) for r in filtered if r.get("net_buy_amount") is not None]

    # 排序
    sort_field_map = {
        "trade_date": "trade_date",
        "net_buy_amount": "net_buy_amount",
        "buy_amount": "buy_amount",
        "sell_amount": "sell_amount",
        "change_pct": "change_pct",
        "buy_org_count": "buy_org_count",
        "sell_org_count": "sell_org_count",
    }
    sf = sort_field_map.get(sort_by, "net_buy_amount")
    rev = sort_order != "asc"

    def _sort_key(item: Dict[str, Any]):
        val = item.get(sf)
        if sf == "trade_date":
            return (val is not None, str(val or ""))
        return (val is not None, float(val) if val is not None else 0.0)

    non_null = [r for r in filtered if r.get(sf) is not None]
    nulls = [r for r in filtered if r.get(sf) is None]
    non_null.sort(key=_sort_key, reverse=rev)
    ordered = non_null + nulls

    total = len(ordered)
    start_idx = (page - 1) * page_size
    page_rows = ordered[start_idx : start_idx + page_size]

    items = []
    for idx, r in enumerate(page_rows, start=start_idx + 1):
        items.append({
            "rank": idx,
            "code": r["code"],
            "name": r["name"],
            "market": r.get("market"),
            "tradeDate": r["trade_date"],
            "closePrice": r.get("close_price"),
            "changePct": r.get("change_pct"),
            "buyOrgCount": r.get("buy_org_count"),
            "sellOrgCount": r.get("sell_org_count"),
            "buyAmount": r.get("buy_amount"),
            "sellAmount": r.get("sell_amount"),
            "netBuyAmount": r.get("net_buy_amount"),
            "marketTurnover": r.get("market_turnover"),
            "netRatio": r.get("net_ratio"),
            "reason": r.get("reason"),
            "reasons": r.get("reasons", []),
        })

    payload = {
        "status": pack["status"],
        "error": pack.get("error"),
        "source": "东方财富",
        "dateRange": [start_date, real_end],
        "days": days,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "totalBuy": round(sum(buy_vals), 2) if buy_vals else None,
            "totalSell": round(sum(sell_vals), 2) if sell_vals else None,
            "netBuy": round(sum(net_vals), 2) if net_vals else None,
            "stockCount": len({r["code"] for r in filtered}),
            "recordCount": total,
        },
        "total": total,
        "page": page,
        "pageSize": page_size,
        "items": items,
    }
    if pack["status"] == "ready":
        dashboard_cache.set(cache_key, payload, ttl_seconds=60)
    return payload
