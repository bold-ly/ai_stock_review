"""
龙虎榜活跃分析（Tab 3）服务层
严格遵守：
1. 复用 lhb_detail / lhb_jg_detail / lhb_yyb_list / stock_kline_daily / concept_map_cache。
2. 板块归因采用主概念唯一归因（concepts[0]，无概念归入"未归类"），总额守恒零重复计数。
3. 上榜后 1/2/3/5/10 日表现严格剔除未到观察期或停牌样本，分别返回有效样本数。
4. 禁止构造主观权重活跃度评分。
5. 营业部活跃度排行（analytics/yyb）独立拆出并受 VIP 3 路由鉴权保护。
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import datetime
from statistics import median
from typing import Any, Dict, List, Optional, Tuple

import asyncmy

from core.cache_utils import dashboard_cache, lhb_singleflight
from services.lhb_coverage import COMPLETE, combined_status, department_coverage
from services.lhb_detail_service import deduplicate_lhb_stock_days, ensure_lhb_detail_range
from services.lhb_jg_service import deduplicate_jg_rows, ensure_jg_data_range
from services.lhb_yyb_service import LhbYybService
from stock_ai_system.concept_map_cache import load_concept_map
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.lhb_repository import resolve_lhb_post_returns
from stock_ai_system.trading_utils import get_latest_closed_trading_day, get_recent_trading_days

logger = logging.getLogger(__name__)


def _max_consecutive_days(stock_dates_set: set, ordered_trading_days: List[str]) -> Tuple[int, int]:
    """返回 (区间最大连续上榜交易日数, 期末最新连续上榜交易日数)。"""
    max_run = 0
    cur_run = 0
    for d in ordered_trading_days:
        if d in stock_dates_set:
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
        else:
            cur_run = 0
    return max_run, cur_run


def _calc_horizon_stats(records: List[Dict[str, Any]], field: str) -> Dict[str, Any]:
    vals = [float(r[field]) for r in records if r.get(field) is not None]
    total = len(records)
    valid = len(vals)
    if valid == 0:
        return {
            "validSamples": 0,
            "totalSamples": total,
            "avgReturn": None,
            "medianReturn": None,
            "winRate": None,
        }
    wins = sum(1 for v in vals if v > 0)
    return {
        "validSamples": valid,
        "totalSamples": total,
        "avgReturn": round(sum(vals) / valid, 2),
        "medianReturn": round(median(vals), 2),
        "winRate": round(wins / valid * 100.0, 2),
    }


async def get_lhb_analytics_overview(
    *,
    days: int = 20,
    end_date: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Tab 3 活跃分析总览（VIP 1）：
    包含 1. 市场活跃度趋势（含匿名活跃营业部计数） 2. 高频上榜个股排行 3. 机构活跃度 5. 板块活跃度 6. 上榜后表现
    """
    if days not in (5, 10, 20, 30):
        raise ValueError("统计周期仅支持 5 / 10 / 20 / 30 个交易日")

    ref_end = end_date or get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30).isoformat()
    tdays = get_recent_trading_days(ref_end, days)
    if not tdays:
        return {"status": "no_data", "days": days, "dateRange": [ref_end, ref_end]}

    s_iso, e_iso = tdays[0], tdays[-1]
    cache_key = f"lhb_analytics_ov:{s_iso}:{e_iso}:{days}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    async def _compute() -> Dict[str, Any]:
        lhb_pack, jg_pack = await asyncio.gather(
            ensure_lhb_detail_range(s_iso, e_iso, force_refresh=force_refresh),
            ensure_jg_data_range(s_iso, e_iso, force_refresh=force_refresh),
        )
        deduped_lhb = deduplicate_lhb_stock_days(lhb_pack.get("rows") or [])
        deduped_jg = deduplicate_jg_rows(jg_pack.get("rows") or [])

        # 获取每日活跃营业部数量（仅匿名数量汇总，不泄露 VIP3 营业部身份/明细）
        yyb_daily_counts: Dict[str, int] = {}
        db = get_async_db()
        if db and db.pool:
            ph = ",".join(["%s"] * len(tdays))
            async with db.pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        f"SELECT trade_date, COUNT(DISTINCT yyb_code) FROM lhb_yyb_list WHERE trade_date IN ({ph}) GROUP BY trade_date",
                        tuple(tdays),
                    )
                    for td_val, cnt_val in await cur.fetchall():
                        td_str = td_val.strftime("%Y-%m-%d") if hasattr(td_val, "strftime") else str(td_val)
                        yyb_daily_counts[td_str] = int(cnt_val or 0)

        # ── 1. 市场活跃度趋势 ──────────────────────────────
        lhb_by_date: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in deduped_lhb:
            lhb_by_date[r["trade_date"]].append(r)

        market_trend = []
        for d in tdays:
            day_rows = lhb_by_date.get(d, [])
            buys = [float(r["buy_amount"]) for r in day_rows if r.get("buy_amount") is not None]
            sells = [float(r["sell_amount"]) for r in day_rows if r.get("sell_amount") is not None]
            nets = [float(r["net_buy_amount"]) for r in day_rows if r.get("net_buy_amount") is not None]
            turns = [float(r["lhb_turnover"]) for r in day_rows if r.get("lhb_turnover") is not None]
            market_trend.append({
                "tradeDate": d,
                "listedStockCount": len(day_rows) if day_rows or lhb_pack["dayStatus"].get(d) in COMPLETE else None,
                "buyAmount": round(sum(buys), 2) if buys else (0.0 if day_rows else None),
                "sellAmount": round(sum(sells), 2) if sells else (0.0 if day_rows else None),
                "netBuyAmount": round(sum(nets), 2) if nets else (0.0 if day_rows else None),
                "lhbTurnover": round(sum(turns), 2) if turns else (0.0 if day_rows else None),
                "activeYybCount": yyb_daily_counts.get(d),
            })

        # ── 2. 高频上榜个股排行 ─────────────────────────────
        by_stock: Dict[str, Dict[str, Any]] = {}
        for r in deduped_lhb:
            code = r["code"]
            if code not in by_stock:
                by_stock[code] = {
                    "code": code,
                    "name": r["name"],
                    "market": r.get("market"),
                    "dates": set(),
                    "buyAmount": 0.0,
                    "sellAmount": 0.0,
                    "netBuyAmount": 0.0,
                    "latestTradeDate": r["trade_date"],
                    "latestClose": r.get("close_price"),
                    "latestChangePct": r.get("change_pct"),
                }
            st = by_stock[code]
            st["dates"].add(r["trade_date"])
            if r.get("buy_amount") is not None:
                st["buyAmount"] += float(r["buy_amount"])
            if r.get("sell_amount") is not None:
                st["sellAmount"] += float(r["sell_amount"])
            if r.get("net_buy_amount") is not None:
                st["netBuyAmount"] += float(r["net_buy_amount"])
            if r["trade_date"] >= st["latestTradeDate"]:
                st["latestTradeDate"] = r["trade_date"]
                st["name"] = r["name"]
                st["latestClose"] = r.get("close_price")
                st["latestChangePct"] = r.get("change_pct")

        high_freq_stocks = []
        for st in by_stock.values():
            max_consec, cur_consec = _max_consecutive_days(st["dates"], tdays)
            high_freq_stocks.append({
                "code": st["code"],
                "name": st["name"],
                "market": st["market"],
                "listedDays": len(st["dates"]),
                "consecutiveDays": max_consec,
                "latestStreakDays": cur_consec,
                "cumBuyAmount": round(st["buyAmount"], 2),
                "cumSellAmount": round(st["sellAmount"], 2),
                "cumNetBuyAmount": round(st["netBuyAmount"], 2),
                "latestTradeDate": st["latestTradeDate"],
                "latestClose": st["latestClose"],
                "latestChangePct": st["latestChangePct"],
            })
        high_freq_stocks.sort(
            key=lambda x: (x["listedDays"], x["consecutiveDays"], abs(x["cumNetBuyAmount"])),
            reverse=True,
        )
        for idx, item in enumerate(high_freq_stocks, start=1):
            item["rank"] = idx

        # ── 3. 机构活跃度 ──────────────────────────────────
        jg_by_date: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in deduped_jg:
            jg_by_date[r["trade_date"]].append(r)

        inst_trend = []
        all_jg_codes = set()
        total_jg_buy = 0.0
        total_jg_sell = 0.0
        total_jg_net = 0.0
        for d in tdays:
            d_jg = jg_by_date.get(d, [])
            codes_d = {x["code"] for x in d_jg}
            all_jg_codes.update(codes_d)
            b_sum = sum(float(x["buy_amount"]) for x in d_jg if x.get("buy_amount") is not None)
            s_sum = sum(float(x["sell_amount"]) for x in d_jg if x.get("sell_amount") is not None)
            n_sum = sum(float(x["net_buy_amount"]) for x in d_jg if x.get("net_buy_amount") is not None)
            total_jg_buy += b_sum
            total_jg_sell += s_sum
            total_jg_net += n_sum
            ready = bool(d_jg) or jg_pack["dayStatus"].get(d) in COMPLETE
            inst_trend.append({
                "tradeDate": d,
                "stockCount": len(codes_d) if ready else None,
                "buyAmount": round(b_sum, 2) if ready else None,
                "sellAmount": round(s_sum, 2) if ready else None,
                "netBuyAmount": round(n_sum, 2) if ready else None,
            })

        # ── 5. 板块活跃度（主概念唯一归因，总额守恒零重复） ────
        concept_map = load_concept_map() or {}
        sector_agg: Dict[str, Dict[str, Any]] = {}
        sector_daily_net: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))

        for r in deduped_lhb:
            concepts = concept_map.get(r["code"], [])
            sector = concepts[0] if concepts else "未归类"
            if sector not in sector_agg:
                sector_agg[sector] = {
                    "sector": sector,
                    "stockSet": set(),
                    "stockDays": 0,
                    "buyAmount": 0.0,
                    "sellAmount": 0.0,
                    "netBuyAmount": 0.0,
                }
            sa = sector_agg[sector]
            sa["stockSet"].add(r["code"])
            sa["stockDays"] += 1
            if r.get("buy_amount") is not None:
                sa["buyAmount"] += float(r["buy_amount"])
            if r.get("sell_amount") is not None:
                sa["sellAmount"] += float(r["sell_amount"])
            if r.get("net_buy_amount") is not None:
                net_v = float(r["net_buy_amount"])
                sa["netBuyAmount"] += net_v
                sector_daily_net[sector][r["trade_date"]] += net_v

        sector_ranking = [
            {
                "sector": s,
                "distinctStockCount": len(d["stockSet"]),
                "stockDaysCount": d["stockDays"],
                "buyAmount": round(d["buyAmount"], 2),
                "sellAmount": round(d["sellAmount"], 2),
                "netBuyAmount": round(d["netBuyAmount"], 2),
            }
            for s, d in sector_agg.items()
        ]
        sector_ranking.sort(key=lambda x: (x["stockDaysCount"], abs(x["netBuyAmount"])), reverse=True)
        for idx, item in enumerate(sector_ranking, start=1):
            item["rank"] = idx

        top_sector_names = [x["sector"] for x in sector_ranking if x["sector"] != "未归类"][:5]
        sector_trend_series = [
            {
                "name": sec,
                "data": [round(sector_daily_net[sec].get(d, 0.0), 2) for d in tdays],
            }
            for sec in top_sector_names
        ]

        # ── 6. 上榜后表现（1/2/3/5/10个交易日） ────────────────
        enriched_post_records = await resolve_lhb_post_returns(deduped_lhb)

        net_buy_records = [r for r in enriched_post_records if (r.get("net_buy_amount") or 0) > 0]
        inst_buy_keys = {
            (row["trade_date"], row["code"]) for row in deduped_jg
            if (row.get("net_buy_amount") or 0) > 0
        }
        inst_buy_records = [r for r in enriched_post_records if (r["trade_date"], r["code"]) in inst_buy_keys]

        horizons = (1, 2, 3, 5, 10)
        post_performance = {
            "all": {f"{h}d": _calc_horizon_stats(enriched_post_records, f"post_{h}d") for h in horizons},
            "netBuy": {f"{h}d": _calc_horizon_stats(net_buy_records, f"post_{h}d") for h in horizons},
            "instBuy": {f"{h}d": _calc_horizon_stats(inst_buy_records, f"post_{h}d") for h in horizons},
        }

        status = combined_status(lhb_pack, jg_pack)
        yyb_status, yyb_missing = department_coverage(tdays, yyb_daily_counts)
        if status == "ready" and yyb_status != "ready":
            status = "degraded" if yyb_status in ("error", "degraded") else "partial"
        missing = {
            "main": [day for day in tdays if lhb_pack["dayStatus"].get(day) not in COMPLETE],
            "institution": [day for day in tdays if jg_pack["dayStatus"].get(day) not in COMPLETE],
            "department": yyb_missing,
        }
        payload = {
            "status": status,
            "error": lhb_pack.get("error") or jg_pack.get("error"),
            "missingDates": missing,
            "source": "东方财富",
            "days": days,
            "dateRange": [s_iso, e_iso],
            "tradingDays": tdays,
            "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "marketTrend": market_trend,
            "highFreqStocks": high_freq_stocks[:50],
            "highFreqTotal": len(high_freq_stocks),
            "institutionActivity": {
                "summary": {
                    "distinctStockCount": len(all_jg_codes) if deduped_jg or jg_pack["status"] == "no_data" else None,
                    "totalBuyAmount": round(total_jg_buy, 2) if deduped_jg or jg_pack["status"] == "no_data" else None,
                    "totalSellAmount": round(total_jg_sell, 2) if deduped_jg or jg_pack["status"] == "no_data" else None,
                    "totalNetBuyAmount": round(total_jg_net, 2) if deduped_jg or jg_pack["status"] == "no_data" else None,
                },
                "trend": inst_trend,
            },
            "sectorActivity": {
                "attributionRule": "主概念唯一归因（取个股主概念，无概念归入「未归类」），每只个股净买额仅计入一个板块，总额零重复计数",
                "ranking": sector_ranking[:40],
                "totalSectors": len(sector_ranking),
                "trendDates": tdays,
                "trendSeries": sector_trend_series,
            },
            "postPerformance": post_performance,
            "postPerformanceNote": "已严格剔除尚未到达对应观察期或停牌无收盘记录的样本，上涨比例与平均涨幅均以有效样本数为分母。",
        }
        return payload

    res = await lhb_singleflight.do(f"sf_{cache_key}:{int(force_refresh)}", _compute)
    if res.get("status") == "ready":
        dashboard_cache.set(cache_key, res, ttl_seconds=120)
    return res


async def get_lhb_analytics_yyb(
    *,
    days: int = 20,
    end_date: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Tab 3 模块 4：营业部活跃度分析（严格受 VIP 3 权限控制）。
    按稳定营业部代码 yyb_code 聚合区间内上榜频次、活跃交易日数、买卖个股数及累计买卖净额。
    """
    if days not in (5, 10, 20, 30):
        raise ValueError("统计周期仅支持 5 / 10 / 20 / 30 个交易日")

    ref_end = end_date or get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=30).isoformat()
    tdays = get_recent_trading_days(ref_end, days)
    if not tdays:
        return {"status": "no_data", "days": days, "dateRange": [ref_end, ref_end], "items": []}

    s_iso, e_iso = tdays[0], tdays[-1]
    cache_key = f"lhb_analytics_yyb:{s_iso}:{e_iso}:{days}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    svc = LhbYybService()
    for d in tdays:
        await svc.get_hot_money_list(d, force_refresh=force_refresh)

    db = get_async_db()
    rows = []
    if db and db.pool:
        ph = ",".join(["%s"] * len(tdays))
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(
                    f"""
                    SELECT trade_date, yyb_code, yyb_name, buy_stock_count, sell_stock_count,
                           buy_amount, sell_amount, net_amount
                    FROM lhb_yyb_list
                    WHERE trade_date IN ({ph})
                    """,
                    tuple(tdays),
                )
                rows = await cur.fetchall()

    agg: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        code = str(r.get("yyb_code") or "").strip()
        name = str(r.get("yyb_name") or "").strip()
        key = code or name
        if not key:
            continue
        if key not in agg:
            agg[key] = {
                "yybCode": code,
                "yybName": name or code,
                "activeDays": set(),
                "appearCount": 0,
                "buyStockCount": 0,
                "sellStockCount": 0,
                "buyAmount": 0.0,
                "sellAmount": 0.0,
                "netAmount": 0.0,
            }
        elif name:
            agg[key]["yybName"] = name
        it = agg[key]
        it["activeDays"].add(str(r["trade_date"]))
        it["appearCount"] += 1
        it["buyStockCount"] += int(r.get("buy_stock_count") or 0)
        it["sellStockCount"] += int(r.get("sell_stock_count") or 0)
        if r.get("buy_amount") is not None:
            it["buyAmount"] += float(r["buy_amount"])
        if r.get("sell_amount") is not None:
            it["sellAmount"] += float(r["sell_amount"])
        if r.get("net_amount") is not None:
            it["netAmount"] += float(r["net_amount"])

    items = [
        {
            "yybCode": d["yybCode"],
            "yybName": d["yybName"],
            "activeDaysCount": len(d["activeDays"]),
            "appearCount": d["appearCount"],
            "buyStockAppearances": d["buyStockCount"],
            "sellStockAppearances": d["sellStockCount"],
            "buyAmount": round(d["buyAmount"], 2),
            "sellAmount": round(d["sellAmount"], 2),
            "netAmount": round(d["netAmount"], 2),
        }
        for d in agg.values()
    ]
    items.sort(key=lambda x: (x["activeDaysCount"], x["buyAmount"] + x["sellAmount"]), reverse=True)
    for idx, item in enumerate(items, start=1):
        item["rank"] = idx

    status, missing = department_coverage(tdays, {str(row["trade_date"]) for row in rows})
    payload = {
        "status": status,
        "missingDates": missing,
        "source": "东方财富",
        "days": days,
        "dateRange": [s_iso, e_iso],
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(items),
        "items": items[:50],
    }
    if status == "ready" and items:
        dashboard_cache.set(cache_key, payload, ttl_seconds=120)
    return payload
