"""
龙虎榜数据服务层（重构版）
- 全链路异步 httpx + singleflight 单飞保护 + 本地 MySQL 读写分离
- 修复仅按股票代码跨日/同日原因错误去重问题
- 列表查询不逐股回源席位；个股历史与席位买卖金额按需懒加载并持久化
- 保持 get_lhb_data() 与既有接口字段向后兼容
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from core.cache_utils import dashboard_cache, lhb_singleflight
from services.lhb_coverage import combined_status, ensure_daily_disclosures
from stock_ai_system.eastmoney_lhb_client import (
    fetch_lhb_detail_range,
    fetch_lhb_stock_history,
    fetch_lhb_stock_seats,
    normalize_market,
    opt_float,
)
from stock_ai_system.get_lhb_data import get_lhb_data_from_db_async, to_date_str
from stock_ai_system.lhb_repository import (
    get_stock_seats_from_db,
    query_lhb_detail_range,
    query_lhb_stock_history_db,
    upsert_lhb_detail_from_eastmoney,
    upsert_stock_seats,
)
from stock_ai_system.trading_utils import (
    get_latest_closed_trading_day,
)

logger = logging.getLogger(__name__)
DATASET_KEY = "lhb_detail"


def _is_multi_day_reason(reason: Optional[str]) -> bool:
    r = str(reason or "")
    return any(k in r for k in ("连续", "三个交易日", "3个交易日", "严重异常", "累计"))


def _parse_seat_list(raw: Any) -> List[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    if not raw or raw in ("[]", "null", "None"):
        return []
    try:
        parsed = json.loads(str(raw))
        return [str(x) for x in parsed if x] if isinstance(parsed, list) else []
    except Exception:
        return []


def deduplicate_lhb_stock_days(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    按 (trade_date, code) 进行交易所披露口径去重：
    1. 绝不按 code 跨日合并，保留不同交易日的独立上榜记录。
    2. 同日同股触发多条上榜原因时：
       - 若存在单日榜记录，优先采用单日榜；无单日榜时采用多日累计榜。
       - 同组内按 (buy_amount, sell_amount, lhb_turnover) 金额指纹去重，防止同一笔成交重复统计。
       - 合并所有上榜原因为 reasons 列表，保留首条或成交额最大记录作为主展示行。
    """
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        td = str(row.get("trade_date") or "")
        code = str(row.get("code") or "").strip().zfill(6)
        if td and code:
            grouped[(td, code)].append(row)

    result: List[Dict[str, Any]] = []
    for (td, code), items in grouped.items():
        single = [x for x in items if not _is_multi_day_reason(x.get("reason"))]
        chosen_pool = single if single else items

        # 合并同日全部原因与解读
        reasons: List[str] = []
        analyses: List[str] = []
        for it in items:
            rs = str(it.get("reason") or "").strip()
            if rs and rs not in reasons:
                reasons.append(rs)
            an = str(it.get("analysis") or "").strip()
            if an and an not in analyses:
                analyses.append(an)

        # 指纹去重（优先保留有席位信息的行，其次成交额最大）
        by_fp: Dict[Tuple[Optional[float], Optional[float], Optional[float]], Dict[str, Any]] = {}
        for it in chosen_pool:
            b = round(float(it["buy_amount"]), 2) if it.get("buy_amount") is not None else None
            s = round(float(it["sell_amount"]), 2) if it.get("sell_amount") is not None else None
            t = round(float(it["lhb_turnover"]), 2) if it.get("lhb_turnover") is not None else None
            fp = (b, s, t)
            existing = by_fp.get(fp)
            if existing is None:
                by_fp[fp] = it
            else:
                has_seats_new = bool(_parse_seat_list(it.get("buy_seats")))
                has_seats_old = bool(_parse_seat_list(existing.get("buy_seats")))
                if has_seats_new and not has_seats_old:
                    by_fp[fp] = it

        candidates = list(by_fp.values())
        candidates.sort(
            key=lambda x: (
                bool(_parse_seat_list(x.get("buy_seats"))),
                float(x.get("lhb_turnover") or 0.0),
            ),
            reverse=True,
        )
        primary = dict(candidates[0])
        primary["reasons"] = reasons
        primary["reason"] = "；".join(reasons) if reasons else primary.get("reason")
        if analyses and not primary.get("analysis"):
            primary["analysis"] = analyses[0]
        primary["periodTag"] = "单日榜" if single else "多日榜"
        primary["rawDisclosureCount"] = len(items)
        if not primary.get("market"):
            primary["market"] = normalize_market(code)
        result.append(primary)

    return result


async def _refresh_stock_seats(code: str, day: str) -> Dict[str, Any]:
    key = f"lhb_seats:{day}:{code}"

    async def refresh():
        result = await fetch_lhb_stock_seats(code, day)
        if result["status"] != "ok" or not result["buy"] or not result["sell"]:
            dashboard_cache.set(key, "degraded", ttl_seconds=60)
            return result

        buy_rows, sell_rows = result["buy"], result["sell"]
        if not all(row.get("OPERATEDEPT_NAME") and {"BUY", "SELL"} <= row.keys()
                   for row in buy_rows + sell_rows):
            dashboard_cache.set(key, "degraded", ttl_seconds=60)
            return {**result, "status": "partial"}

        buy = list(dict.fromkeys(str(row["OPERATEDEPT_NAME"]).strip() for row in buy_rows[:5]))
        sell = list(dict.fromkeys(str(row["OPERATEDEPT_NAME"]).strip() for row in sell_rows[:5]))
        amounts = [v for row in buy_rows[:5] if (v := opt_float(row.get("BUY"))) is not None]
        max_buy = max(amounts, default=None)
        try:
            await upsert_stock_seats(day, code, buy_rows, sell_rows, summary=(buy, sell, max_buy))
        except Exception:
            logger.exception("席位刷新保存失败 %s %s", code, day)
            dashboard_cache.set(key, "degraded", ttl_seconds=60)
            return {**result, "status": "error"}
        dashboard_cache.delete_prefix("lhb_tab1_list:")
        dashboard_cache.delete(key)
        return {**result, "summary": (buy, sell, max_buy)}

    return await lhb_singleflight.do(key, refresh)


async def fetch_seats_for_record(record: Dict[str, Any], date_str: str) -> Dict[str, Any]:
    """兼容旧调用，刷新失败时保留原记录的席位摘要。"""
    code = str(record.get("代码") or record.get("code") or "").strip().zfill(6)
    if len(code) != 6 or not code.isdecimal() or code == "000000":
        return record
    res = await _refresh_stock_seats(code, to_date_str(date_str))
    if "summary" in res:
        buy, sell, max_buy = res["summary"]
        record.update(buy_seats=json.dumps(buy, ensure_ascii=False),
                      sell_seats=json.dumps(sell, ensure_ascii=False), max_buy_amount=max_buy)
    return record


async def enrich_lhb_seats_for_date(
    trade_date: str,
    *,
    concurrency: int = 3,
    limit: Optional[int] = None,
) -> int:
    """后台受限并发补齐指定交易日缺失的席位摘要与明细表。"""
    td = to_date_str(trade_date)
    rows = await query_lhb_detail_range(td, td)
    if not rows:
        return 0
    deduped = deduplicate_lhb_stock_days(rows)
    missing_codes = [
        r["code"]
        for r in deduped
        if not _parse_seat_list(r.get("buy_seats")) or not _parse_seat_list(r.get("sell_seats"))
    ]
    if limit is not None:
        missing_codes = missing_codes[:limit]
    if not missing_codes:
        return 0

    sem = asyncio.Semaphore(concurrency)
    updated = 0

    async def _worker(code: str) -> None:
        nonlocal updated
        async with sem:
            res = await _refresh_stock_seats(code, td)
            if "summary" in res:
                updated += 1

    await asyncio.gather(*[_worker(c) for c in missing_codes], return_exceptions=True)
    return updated


async def force_refresh_lhb_data(
    start_date: str, end_date: str = "", *, enrich_seats: bool = False,
) -> List[Dict[str, Any]]:
    """兼容旧调用。仅在已验证主榜完整时返回成功结果。"""
    start = to_date_str(start_date)
    end = to_date_str(end_date or start_date)
    pack = await ensure_lhb_detail_range(start, end, force_refresh=True)
    if pack["status"] != "ready":
        return []
    if enrich_seats:
        for day in pack["tradingDays"]:
            await enrich_lhb_seats_for_date(day, concurrency=3)
    return await get_lhb_data_from_db_async(start, end)


async def ensure_lhb_detail_range(
    start_date: str, end_date: str, *, force_refresh: bool = False,
) -> Dict[str, Any]:
    return await ensure_daily_disclosures(
        DATASET_KEY, to_date_str(start_date), to_date_str(end_date),
        read=query_lhb_detail_range, fetch=fetch_lhb_detail_range,
        save=upsert_lhb_detail_from_eastmoney, force_refresh=force_refresh,
        required_fields=("BILLBOARD_NET_AMT", "BILLBOARD_BUY_AMT", "BILLBOARD_SELL_AMT"),
    )


async def get_lhb_data(
    start_date: Optional[str] = None,
    end_date: str = "",
    force_refresh: bool = False,
) -> Optional[List[Dict[str, Any]]]:
    """
    向后兼容接口（供 core_leader_service 与旧列表调用）：
    返回按 (trade_date, code) 正确去重后的中文键记录列表（不再跨交易日误删）。
    """
    if start_date is None:
        start_date = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=0).strftime("%Y%m%d")
    if end_date == "":
        end_date = start_date

    s_iso = to_date_str(start_date)
    e_iso = to_date_str(end_date)

    cache_key = f"lhb_compat_{s_iso}_{e_iso}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    pack = await ensure_lhb_detail_range(s_iso, e_iso, force_refresh=force_refresh)
    raw_rows = pack.get("rows") or []
    deduped = deduplicate_lhb_stock_days(raw_rows)

    compat_list: List[Dict[str, Any]] = []
    for idx, r in enumerate(deduped, start=1):
        td_dt = datetime.strptime(r["trade_date"], "%Y-%m-%d")
        compat_list.append({
            "序号": r.get("index") or idx,
            "代码": r["code"],
            "名称": r["name"],
            "上榜日": int(td_dt.timestamp() * 1000),
            "trade_date": r["trade_date"],
            "解读": r.get("analysis") or "",
            "收盘价": r.get("close_price"),
            "涨跌幅": r.get("change_pct"),
            "龙虎榜净买额": r.get("net_buy_amount"),
            "龙虎榜买入额": r.get("buy_amount"),
            "龙虎榜卖出额": r.get("sell_amount"),
            "龙虎榜成交额": r.get("lhb_turnover"),
            "市场总成交额": r.get("market_turnover"),
            "净买额占总成交比": r.get("net_buy_ratio"),
            "成交额占总成交比": r.get("turnover_ratio"),
            "换手率": r.get("turnover_rate"),
            "流通市值": r.get("circulating_market_cap"),
            "上榜原因": r.get("reason") or "",
            "上榜后1日": r.get("post_1d"),
            "上榜后2日": r.get("post_2d"),
            "上榜后3日": r.get("post_3d"),
            "上榜后5日": r.get("post_5d"),
            "上榜后10日": r.get("post_10d"),
            "buy_seats": r.get("buy_seats") or "[]",
            "sell_seats": r.get("sell_seats") or "[]",
            "max_buy_amount": r.get("max_buy_amount") or 0.0,
            "market": r.get("market"),
            "inst_net_buy_amount": r.get("inst_net_buy_amount"),
            "reasons": r.get("reasons", []),
            "periodTag": r.get("periodTag"),
        })

    if pack["status"] == "ready" and compat_list:
        dashboard_cache.set(cache_key, compat_list, ttl_seconds=60)
    return compat_list


def _apply_tab1_filters(
    rows: List[Dict[str, Any]],
    *,
    keyword: Optional[str] = None,
    market: str = "all",
    direction: str = "all",
    reason: Optional[str] = None,
) -> List[Dict[str, Any]]:
    kw = str(keyword or "").strip().lower()
    rs_kw = str(reason or "").strip().lower()
    mkt = str(market or "all").upper()

    out = []
    for r in rows:
        code = str(r.get("code") or "")
        name = str(r.get("name") or "")
        row_mkt = str(r.get("market") or normalize_market(code)).upper()
        if mkt != "ALL":
            if mkt == "MAIN":
                if row_mkt not in ("SH", "SZ"):
                    continue
            elif row_mkt != mkt:
                continue

        net_val = r.get("net_buy_amount")
        if direction == "net_buy" and (net_val is None or net_val <= 0):
            continue
        if direction == "net_sell" and (net_val is None or net_val >= 0):
            continue

        if kw and kw not in code.lower() and kw not in name.lower():
            continue
        if rs_kw and rs_kw not in str(r.get("reason") or "").lower():
            continue
        out.append(r)
    return out


async def get_lhb_tab1_stats(
    *,
    start_date: str,
    end_date: Optional[str] = None,
    keyword: Optional[str] = None,
    market: str = "all",
    direction: str = "all",
    reason: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Tab 1 统计卡片（按 (trade_date, code) 去重口径计算）：
    - 上榜股票数量（去重后个股-交易日条数 + 独立个股数）
    - 龙虎榜买入总额
    - 龙虎榜卖出总额
    - 龙虎榜净买额
    - 机构净买额（复用 lhb_jg_service）
    同时保留 totalRecords/totalNetBuy/avgNetBuy/maxNetBuy/minNetBuy 向后兼容。
    """
    s_iso = to_date_str(start_date)
    e_iso = to_date_str(end_date or start_date)

    cache_key = f"lhb_tab1_stats:{s_iso}:{e_iso}:{keyword or ''}:{market}:{direction}:{reason or ''}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    from services.lhb_jg_service import deduplicate_jg_rows, ensure_jg_data_range

    lhb_pack, jg_pack = await asyncio.gather(
        ensure_lhb_detail_range(s_iso, e_iso, force_refresh=force_refresh),
        ensure_jg_data_range(s_iso, e_iso, force_refresh=force_refresh),
    )

    deduped = deduplicate_lhb_stock_days(lhb_pack.get("rows") or [])
    filtered = _apply_tab1_filters(deduped, keyword=keyword, market=market, direction=direction, reason=reason)
    filtered_keys = {(r["trade_date"], r["code"]) for r in filtered}

    # 机构净买额：按同筛选条件过滤并去重
    jg_deduped = deduplicate_jg_rows(jg_pack.get("rows") or [])
    jg_filtered = [
        x for x in jg_deduped
        if (x["trade_date"], x["code"]) in filtered_keys
    ] if (keyword or market != "all" or direction != "all" or reason) else jg_deduped
    inst_vals = [float(x["net_buy_amount"]) for x in jg_filtered if x.get("net_buy_amount") is not None]

    buy_vals = [float(r["buy_amount"]) for r in filtered if r.get("buy_amount") is not None]
    sell_vals = [float(r["sell_amount"]) for r in filtered if r.get("sell_amount") is not None]
    net_vals = [float(r["net_buy_amount"]) for r in filtered if r.get("net_buy_amount") is not None]

    total_buy = round(sum(buy_vals), 2) if buy_vals else None
    total_sell = round(sum(sell_vals), 2) if sell_vals else None
    total_net = round(sum(net_vals), 2) if net_vals else None
    inst_net = round(sum(inst_vals), 2) if inst_vals else (0.0 if jg_pack["status"] == "no_data" else None)

    distinct_stocks = len({r["code"] for r in filtered})
    total_records = len(filtered)
    avg_net = (total_net / len(net_vals)) if (total_net is not None and net_vals) else 0.0
    max_net = max(net_vals) if net_vals else 0.0
    min_net = min(net_vals) if net_vals else 0.0

    # 汇总可选上榜原因供筛选下拉
    reason_counts: Dict[str, int] = defaultdict(int)
    for r in deduped:
        for rs in r.get("reasons") or []:
            reason_counts[rs] += 1
    available_reasons = [k for k, _ in sorted(reason_counts.items(), key=lambda x: x[1], reverse=True)]

    payload = {
        "status": combined_status(lhb_pack, jg_pack),
        "institutionStatus": jg_pack["status"],
        "error": lhb_pack.get("error") or jg_pack.get("error"),
        "source": "东方财富",
        "dateRange": [s_iso, e_iso],
        "isRange": s_iso != e_iso,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        # 需求新指标（元）
        "listedCount": total_records,
        "distinctStockCount": distinct_stocks,
        "totalBuyAmount": total_buy,
        "totalSellAmount": total_sell,
        "totalNetBuyAmount": total_net,
        "instNetBuyAmount": inst_net,
        "availableReasons": available_reasons,
        "formulaNote": "按(交易日, 股票代码)披露口径去重，单日榜优先，同日多原因相同成交指纹仅计一次",
        # 旧字段兼容
        "totalRecords": total_records,
        "totalNetBuy": f"{(total_net or 0.0) / 1e8:.2f}亿元",
        "avgNetBuy": f"{avg_net / 1e8:.2f}亿元",
        "maxNetBuy": f"{max_net / 1e8:.2f}亿元",
        "minNetBuy": f"{min_net / 1e8:.2f}亿元",
    }
    if payload["status"] == "ready":
        dashboard_cache.set(cache_key, payload, ttl_seconds=60)
    return payload


async def get_lhb_tab1_list(
    *,
    start_date: str,
    end_date: Optional[str] = None,
    keyword: Optional[str] = None,
    market: str = "all",
    direction: str = "all",
    reason: Optional[str] = None,
    sort_by: str = "net_buy_amount",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Tab 1 龙虎榜明细列表（支持多日去重、过滤、数值排序与分页，向后兼容旧版 LHBListItem 字段）。"""
    s_iso = to_date_str(start_date)
    e_iso = to_date_str(end_date or start_date)

    cache_key = (
        f"lhb_tab1_list:{s_iso}:{e_iso}:{keyword or ''}:{market}:{direction}:"
        f"{reason or ''}:{sort_by}:{sort_order}:{page}:{page_size}"
    )
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    pack = await ensure_lhb_detail_range(s_iso, e_iso, force_refresh=force_refresh)
    deduped = deduplicate_lhb_stock_days(pack.get("rows") or [])
    filtered = _apply_tab1_filters(deduped, keyword=keyword, market=market, direction=direction, reason=reason)

    sort_map = {
        "trade_date": "trade_date",
        "close_price": "close_price",
        "change_pct": "change_pct",
        "turnover_rate": "turnover_rate",
        "buy_amount": "buy_amount",
        "sell_amount": "sell_amount",
        "net_buy_amount": "net_buy_amount",
        "lhb_turnover": "lhb_turnover",
        "market_turnover": "market_turnover",
        "net_buy_ratio": "net_buy_ratio",
        "circulating_market_cap": "circulating_market_cap",
        "max_buy_amount": "max_buy_amount",
    }
    sf = sort_map.get(sort_by, "net_buy_amount")
    rev = sort_order != "asc"

    non_null = [r for r in filtered if r.get(sf) is not None]
    nulls = [r for r in filtered if r.get(sf) is None]
    if sf == "trade_date":
        non_null.sort(key=lambda r: (str(r.get("trade_date") or ""), float(r.get("net_buy_amount") or 0.0)), reverse=rev)
    else:
        non_null.sort(key=lambda r: float(r[sf]), reverse=rev)
    ordered = non_null + nulls

    total = len(ordered)
    start_idx = (page - 1) * page_size
    page_rows = ordered[start_idx : start_idx + page_size]

    items = []
    for idx, r in enumerate(page_rows, start=start_idx + 1):
        net_val = r.get("net_buy_amount")
        chg_val = r.get("change_pct")
        close_val = r.get("close_price")
        tr_val = r.get("turnover_rate")
        cap_val = r.get("circulating_market_cap")
        buy_seats_list = _parse_seat_list(r.get("buy_seats"))
        sell_seats_list = _parse_seat_list(r.get("sell_seats"))

        items.append({
            # 向后兼容既有 LHBListItem 字段
            "id": idx,
            "stockCode": r["code"],
            "stockName": r["name"],
            "price": f"{close_val:.2f}" if close_val is not None else "-",
            "changePercent": (f"+{chg_val:.2f}%" if chg_val >= 0 else f"{chg_val:.2f}%") if chg_val is not None else "-",
            "buyAmount": f"{net_val / 1e8:.2f} 亿" if net_val is not None else "0.00 亿",
            "turnoverRate": f"{tr_val:.2f}%" if tr_val is not None else "-",
            "circulatingValue": f"{cap_val / 1e8:.1f}亿" if cap_val is not None else "-",
            "buy_seats": json.dumps(buy_seats_list, ensure_ascii=False),
            "sell_seats": json.dumps(sell_seats_list, ensure_ascii=False),
            "max_buy_amount": r.get("max_buy_amount"),
            # 新版标准数值与元数据字段（人民币元 / %）
            "code": r["code"],
            "name": r["name"],
            "tradeDate": r["trade_date"],
            "market": r.get("market"),
            "tradeMarket": r.get("trade_market"),
            "closePrice": close_val,
            "changePct": chg_val,
            "turnoverRateVal": tr_val,
            "lhbBuyAmount": r.get("buy_amount"),
            "lhbSellAmount": r.get("sell_amount"),
            "lhbNetBuyAmount": net_val,
            "lhbTurnover": r.get("lhb_turnover"),
            "marketTurnover": r.get("market_turnover"),
            "netBuyRatio": r.get("net_buy_ratio"),
            "circulatingMarketCap": cap_val,
            "reason": r.get("reason"),
            "reasons": r.get("reasons", []),
            "analysis": r.get("analysis"),
            "periodTag": r.get("periodTag"),
            "rawDisclosureCount": r.get("rawDisclosureCount", 1),
            "buySeatsList": buy_seats_list,
            "sellSeatsList": sell_seats_list,
            "maxBuyAmount": r.get("max_buy_amount"),
            "instNetBuyAmount": r.get("inst_net_buy_amount"),
            "seatsReady": bool(buy_seats_list or sell_seats_list),
        })

    payload = {
        "status": pack["status"],
        "error": pack.get("error"),
        "source": "东方财富",
        "dateRange": [s_iso, e_iso],
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": total,
        "page": page,
        "pageSize": page_size,
        "items": items,
    }
    if pack["status"] == "ready":
        dashboard_cache.set(cache_key, payload, ttl_seconds=60)
    return payload


async def get_stock_lhb_history_and_seats(
    stock_code: str,
    trade_date: Optional[str] = None,
    *,
    limit: int = 30,
) -> Dict[str, Any]:
    """
    个股龙虎榜历史明细（懒加载）：
    1. 返回历史上榜日期与上榜摘要列表（先查 DB，DB 无记录时单飞拉取东财个股历史并入库）。
    2. 对指定 trade_date（默认取最近一次上榜日）返回买卖前五席位完整金额明细（先查 lhb_stock_seats，缺失时单飞拉取并入库）。
    """
    code = str(stock_code or "").strip().zfill(6)
    if not code.isdigit() or len(code) != 6:
        raise ValueError("无效的 6 位股票代码")

    history_rows = await query_lhb_stock_history_db(code, limit=limit)
    hist_status = "ready"
    hist_err: Optional[str] = None

    if not history_rows:
        sf_hist_key = f"lhb_stock_hist:{code}"

        async def _fetch_hist():
            res = await fetch_lhb_stock_history(code, page_size=100)
            if res["status"] == "ok" and res.get("data"):
                await upsert_lhb_detail_from_eastmoney(res["data"], source="eastmoney")
            return res

        hist_res = await lhb_singleflight.do(sf_hist_key, _fetch_hist)
        if hist_res["status"] == "error":
            hist_status = "error"
            hist_err = hist_res.get("error")
        history_rows = await query_lhb_stock_history_db(code, limit=limit)

    deduped_history = deduplicate_lhb_stock_days(history_rows)
    history_dates = [
        {
            "tradeDate": r["trade_date"],
            "closePrice": r.get("close_price"),
            "changePct": r.get("change_pct"),
            "lhbBuyAmount": r.get("buy_amount"),
            "lhbSellAmount": r.get("sell_amount"),
            "lhbNetBuyAmount": r.get("net_buy_amount"),
            "lhbTurnover": r.get("lhb_turnover"),
            "reason": r.get("reason"),
            "reasons": r.get("reasons", []),
            "periodTag": r.get("periodTag"),
        }
        for r in deduped_history
    ]

    target_date = to_date_str(trade_date) if trade_date else (history_dates[0]["tradeDate"] if history_dates else None)
    buy_seats: List[Dict[str, Any]] = []
    sell_seats: List[Dict[str, Any]] = []
    seat_status = "no_data"
    seat_err: Optional[str] = None

    if target_date:
        seat_rows = await get_stock_seats_from_db(target_date, code)
        degraded = dashboard_cache.get(f"lhb_seats:{target_date}:{code}") == "degraded"
        if {r["side"] for r in seat_rows} != {"BUY", "SELL"} and not degraded:
            res = await _refresh_stock_seats(code, target_date)
            if "summary" in res:
                seat_rows = await get_stock_seats_from_db(target_date, code)
            else:
                degraded = res["status"] != "empty" or bool(seat_rows)

        if degraded:
            seat_status = "degraded" if seat_rows else "error"
            seat_err = "席位数据不完整，暂未更新"
        elif seat_rows:
            seat_status = "ready"
        if seat_rows:
            # 若同日有多条 TRADE_ID（多原因相同成交），仅展示主 TRADE_ID 或按 (yyb_code, yyb_name, buy, sell) 去重的前5
            seen_buy = set()
            seen_sell = set()
            for sr in seat_rows:
                item = {
                    "rank": sr["seat_rank"],
                    "yybCode": sr.get("yyb_code") or "",
                    "yybName": sr.get("yyb_name") or "",
                    "buyAmount": sr.get("buy_amount"),
                    "sellAmount": sr.get("sell_amount"),
                    "netAmount": sr.get("net_amount"),
                    "buyRatio": sr.get("buy_ratio"),
                    "sellRatio": sr.get("sell_ratio"),
                    "explanation": sr.get("explanation"),
                }
                fp = (item["yybCode"], item["yybName"], item["buyAmount"], item["sellAmount"])
                if sr["side"] == "BUY":
                    if fp not in seen_buy and len(buy_seats) < 5:
                        seen_buy.add(fp)
                        item["rank"] = len(buy_seats) + 1
                        buy_seats.append(item)
                else:
                    if fp not in seen_sell and len(sell_seats) < 5:
                        seen_sell.add(fp)
                        item["rank"] = len(sell_seats) + 1
                        sell_seats.append(item)

    stock_name = deduped_history[0]["name"] if deduped_history else ""
    return {
        "code": code,
        "name": stock_name,
        "status": seat_status if target_date else hist_status,
        "error": seat_err or hist_err,
        "source": "东方财富",
        "selectedDate": target_date,
        "history": history_dates,
        "buySeats": buy_seats,
        "sellSeats": sell_seats,
    }
