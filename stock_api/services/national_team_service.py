"""
国家队持仓（宽基 ETF 申赎净流向）服务层
数据源：
1. 上交所 ETF 每日份额：ak.fund_etf_scale_sse(date=YYYYMMDD)（支持 2022 至今历史回溯）
2. 深交所 ETF 最新份额：深交所官方 ShowReport xlsx + io.BytesIO（每日增量累积）
3. ETF 单位净值：ak.fund_etf_fund_info_em
4. 上证综合指数：复用本地 sh_index_kline 表
"""
import asyncio
import io
import logging
import os
import sys
import re
from threading import Lock
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from akshare.fund.fund_etf_sina import hk_js_decode
import py_mini_racer
import httpx
import pandas as pd

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if os.path.abspath(stock_ai_system_path) not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from core.cache_utils import dashboard_cache
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

# 核心宽基 ETF 代表池（覆盖 8 大宽基 + 其它）
ETF_BASKET: Dict[str, Dict[str, str]] = {
    # 沪深300
    "510300": {"name": "华泰柏瑞沪深300ETF", "category": "沪深300", "exchange": "SSE"},
    "510310": {"name": "易方达沪深300ETF", "category": "沪深300", "exchange": "SSE"},
    "510330": {"name": "华夏沪深300ETF", "category": "沪深300", "exchange": "SSE"},
    "159919": {"name": "嘉实沪深300ETF", "category": "沪深300", "exchange": "SZSE"},
    # 创业板（深交所）
    "159915": {"name": "易方达创业板ETF", "category": "创业板", "exchange": "SZSE"},
    "159949": {"name": "华安创业板50ETF", "category": "创业板", "exchange": "SZSE"},
    # 科创50
    "588000": {"name": "华夏科创50ETF", "category": "科创50", "exchange": "SSE"},
    "588080": {"name": "易方达科创50ETF", "category": "科创50", "exchange": "SSE"},
    # 中证1000
    "512100": {"name": "南方中证1000ETF", "category": "中证1000", "exchange": "SSE"},
    "560010": {"name": "广发中证1000ETF", "category": "中证1000", "exchange": "SSE"},
    "159845": {"name": "华夏中证1000ETF", "category": "中证1000", "exchange": "SZSE"},
    # 中证500
    "510500": {"name": "南方中证500ETF", "category": "中证500", "exchange": "SSE"},
    "510510": {"name": "广发中证500ETF", "category": "中证500", "exchange": "SSE"},
    # 中证50（上证50）
    "510050": {"name": "华夏上证50ETF", "category": "中证50", "exchange": "SSE"},
    # 上证综合
    "510760": {"name": "国泰上证综指ETF", "category": "上证综合", "exchange": "SSE"},
    "510210": {"name": "富国上证综指ETF", "category": "上证综合", "exchange": "SSE"},
    # 中证2000
    "563300": {"name": "华泰柏瑞中证2000ETF", "category": "中证2000", "exchange": "SSE"},
    "159531": {"name": "南方中证2000ETF", "category": "中证2000", "exchange": "SZSE"},
    # 其它（中证A500等）
    "560610": {"name": "招商中证A500ETF", "category": "其它", "exchange": "SSE"},
}

ROUND1_START = "2022-01-01"
ROUND1_END = "2026-06-30"
ROUND2_START = "2026-07-01"
SPLIT_JUMP_THRESHOLD = 0.50


_sina_decode_lock = Lock()


def _decode_sina_daily(payload: str) -> list:
    with _sina_decode_lock:
        decoder = py_mini_racer.MiniRacer()
        decoder.eval(hk_js_decode)
        return decoder.call("d", payload)


async def fetch_sina_daily_rows(symbol: str) -> list:
    """Bound HTTP independently and serialize actual native decoder work."""
    url = f"https://finance.sina.com.cn/realstock/company/{symbol}/hisdata_klc2/klc_kl.js"
    async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    match = re.search(r'=\s*"([A-Za-z0-9+/=]+)"\s*;', resp.text)
    if match is None:
        raise ValueError("新浪日线响应无有效数据")
    return await asyncio.to_thread(_decode_sina_daily, match[1])


def _parse_num(val: Any, default: float = 0.0) -> float:
    """安全解析带千分位逗号的数字字符串（如 '41,260,000,000'）"""
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return default if pd.isna(val) else float(val)
    s = str(val).replace(",", "").replace(" ", "").strip()
    if not s or s in ("--", "-", "nan", "NaN", "None"):
        return default
    try:
        return float(s)
    except (ValueError, TypeError):
        return default


def _build_flow_row(
    trade_date: str, code: str, shares: float, previous_shares: Optional[float],
    nav: Optional[float], split_factor: Optional[float] = None,
) -> Dict[str, Any]:
    """A verified factor converts the previous day's units to the current basis."""
    if nav is not None and nav <= 0:
        nav = None
    delta = None
    if previous_shares is None or previous_shares <= 0:
        status = "missing_previous_shares"
    elif split_factor is None and abs(shares - previous_shares) / previous_shares > SPLIT_JUMP_THRESHOLD:
        status = "needs_review"
    else:
        delta = round(shares - previous_shares * (split_factor if split_factor is not None else 1), 2)
        status = "verified" if nav is not None else "missing_nav"
    meta = ETF_BASKET[code]
    return {
        "trade_date": trade_date,
        "etf_code": code,
        "etf_name": meta["name"],
        "category": meta["category"],
        "exchange": meta["exchange"],
        "shares": shares,
        "nav": nav,
        "share_delta": delta,
        "net_inflow": round(delta * nav / 1e8, 4) if status == "verified" else None,
        "flow_status": status,
    }


class NationalTeamService:
    """国家队宽基 ETF 追踪服务"""

    def __init__(self):
        self._sync_running = False
        self._latest_lock = asyncio.Lock()
        self._nav_slots = asyncio.Semaphore(3)

    @property
    def db(self):
        return get_async_db()

    @property
    def sync_in_progress(self) -> bool:
        return self._sync_running

    # ── 外部采集封装（严格异步非阻塞）─────────────────────────

    async def _fetch_sse_scale_day(self, trade_date: str) -> Dict[str, float]:
        requested = date.fromisoformat(trade_date).isoformat()
        params = {
            "isPagination": "true", "pageHelp.pageSize": "10000",
            "pageHelp.pageNo": "1", "pageHelp.beginPage": "1",
            "pageHelp.cacheSize": "1", "pageHelp.endPage": "1",
            "sqlId": "COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L",
            "STAT_DATE": requested,
        }
        try:
            async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
                r = await client.get("https://query.sse.com.cn/commonQuery.do", params=params,
                                     headers={"Referer": "https://www.sse.com.cn/", "User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
            shares_by_code = {}
            for row in r.json().get("result") or []:
                code = str(row.get("SEC_CODE", "")).strip()
                if ETF_BASKET.get(code, {}).get("exchange") != "SSE" or str(row.get("STAT_DATE"))[:10] != requested:
                    continue
                shares = _parse_num(row.get("TOT_VOL")) * 10000
                if shares > 0:
                    shares_by_code[code] = shares
            return shares_by_code
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("[NationalTeam] SSE %s 份额读取失败 (%s)", requested, type(exc).__name__)
            return {}

    async def _fetch_szse_scale(self, start: str, end: str) -> Dict[str, Dict[str, float]]:
        """Use the dated daily size report. The fund-list workbook has no data date."""
        url = "https://www.szse.cn/api/report/ShowReport"
        params = {"SHOWTYPE": "xlsx", "CATALOGID": "scsj_fund_jjgm", "TABKEY": "tab1",
                  "txtStart": start, "txtEnd": end, "jjlb": "ETF"}
        headers = {"Referer": "https://www.szse.cn/market/fund/volume/etf/index.html", "User-Agent": "Mozilla/5.0"}
        try:
            async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
                response = await client.get(url, params=params, headers=headers)
                response.raise_for_status()
            frame = await asyncio.to_thread(pd.read_excel, io.BytesIO(response.content), engine="openpyxl", dtype=str)
            by_date = defaultdict(dict)
            for row in frame.to_dict("records"):
                code = str(row.get("基金代码", "")).strip()
                day = str(row.get("日期", ""))[:10]
                if ETF_BASKET.get(code, {}).get("exchange") != "SZSE" or not start <= day <= end:
                    continue
                shares = _parse_num(row.get("基金规模(份)"))
                if shares > 0:
                    by_date[day][code] = shares
            return dict(by_date)
        except Exception as exc:
            logger.warning("[NationalTeam] SZSE %s 至 %s 份额读取失败 (%s)", start, end, type(exc).__name__)
            return {}

    async def _fetch_etf_nav_history(self, code: str, start: str, end: str) -> Dict[str, float]:
        url = "https://api.fund.eastmoney.com/f10/lsjz"
        headers = {"User-Agent": "Mozilla/5.0", "Referer": f"https://fundf10.eastmoney.com/jjjz_{code}.html"}
        try:
            async with self._nav_slots, httpx.AsyncClient(timeout=8, trust_env=False) as client:
                async with asyncio.timeout(25):
                    params = {"fundCode": code, "startDate": start, "endDate": end, "pageSize": 100}
                    navs = {}
                    page = 1
                    while True:
                        response = await client.get(url, headers=headers, params={**params, "pageIndex": page})
                        response.raise_for_status()
                        payload = response.json()
                        rows = (payload.get("Data") or {}).get("LSJZList") or []
                        for row in rows:
                            nav = _parse_num(row.get("DWJZ"))
                            day = str(row.get("FSRQ", ""))[:10]
                            if nav > 0 and start <= day <= end:
                                navs[day] = nav
                        if not rows or page * 100 >= int(payload.get("TotalCount") or 0):
                            return navs
                        page += 1
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError) as exc:
            logger.warning("[NationalTeam] %s 净值读取失败 (%s)", code, type(exc).__name__)
            return {}

    async def _save_scale(self, scales: Dict[str, Dict[str, float]]) -> int:
        """Commit sessions in order so the next session can read its exact predecessor."""
        if not scales:
            return 0
        days = sorted(scales)
        codes = sorted({code for day in days for code in scales[day]})
        values = await asyncio.gather(*(self._fetch_etf_nav_history(code, days[0], days[-1]) for code in codes))
        navs = dict(zip(codes, values))
        saved = 0
        for day in days:
            previous = await self.db.get_etf_previous_session_shares(day)
            rows = [_build_flow_row(day, code, shares, previous.get(code), navs[code].get(day))
                    for code, shares in scales[day].items()]
            written = await self.db.save_etf_daily_flows(rows)
            if written != len(rows):
                raise RuntimeError(f"ETF {day} 份额提交失败")
            saved += written
        if saved:
            dashboard_cache.clear()
        return saved

    async def ensure_sh_index_history(
        self,
        start_date: str = ROUND1_START,
        target_date: Optional[str] = None,
    ) -> int:
        """若 sh_index_kline 缺失历史或落后于目标交易日，则通过新浪数据源增量补齐"""
        existing = await self.db.get_sh_index_close_map(start_date=start_date)
        max_existing_date = max(existing.keys()) if existing else ""
        expected_date = target_date or date.today().strftime("%Y-%m-%d")
        is_full_backfill = len(existing) < 800
        if not is_full_backfill and max_existing_date >= expected_date:
            return 0
        try:
            daily = await fetch_sina_daily_rows("sh000001")
            items = []
            for row in daily:
                d_str = str(row.get("date", ""))[:10]
                if not d_str or not start_date <= d_str <= expected_date or date.fromisoformat(d_str).weekday() >= 5:
                    continue
                close = _parse_num(row.get("close"))
                if close <= 0:
                    continue
                # 增量日更时仅写入缺失的新日期，避免覆盖 sh_index_service 写入的涨跌幅/成交额等字段
                if not is_full_backfill and d_str <= max_existing_date:
                    continue
                items.append({
                    "trade_date": d_str,
                    "open_price": _parse_num(row.get("open")),
                    "high_price": _parse_num(row.get("high")),
                    "low_price": _parse_num(row.get("low")),
                    "close_price": close,
                    "volume": int(_parse_num(row.get("volume"))),
                })
            if not items:
                return 0
            saved = await self.db.save_sh_index_kline_batch(items)
            logger.info(f"[NationalTeam] 已同步上证指数日 K 线: {saved} 条 (latest={items[-1]['trade_date']})")
            return saved
        except Exception as e:
            logger.warning(f"[NationalTeam] 同步上证指数日 K 线失败: {e}")
            return 0

    async def sync_latest_day(self) -> Dict[str, Any]:
        """Refresh both exchanges only on dates explicitly present in their reports."""
        async with self._latest_lock:
            today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
            target = None
            sse_shares = {}
            for offset in range(7):
                day = today - timedelta(days=offset)
                if day.weekday() < 5:
                    sse_shares = await self._fetch_sse_scale_day(day.isoformat())
                    if sse_shares:
                        target = day
                        break
            if target is None:
                return {"success": False, "message": "未获取到近期交易所 ETF 份额数据", "saved": 0}

            sh_saved = await self.ensure_sh_index_history(ROUND1_START, target_date=target.isoformat())
            start = (target - timedelta(days=7)).isoformat()
            sessions = await self.db.get_sh_index_close_map(start_date=start)
            # Retry recent NAV gaps and partial share snapshots for either exchange.
            scales = await self._fetch_szse_scale(start, target.isoformat())
            days = sorted(day for day in sessions if start <= day < target.isoformat()
                          and date.fromisoformat(day).weekday() < 5)
            for offset in range(0, len(days), 3):
                batch = days[offset:offset + 3]
                results = await asyncio.gather(*(self._fetch_sse_scale_day(day) for day in batch))
                for day, shares in zip(batch, results):
                    if shares:
                        scales.setdefault(day, {}).update(shares)
            scales.setdefault(target.isoformat(), {}).update(sse_shares)
            saved = await self._save_scale(scales)
            return {"success": True, "tradeDate": target.isoformat(), "saved": saved, "shIndexSaved": sh_saved}

    async def backfill_history(self, start_date: str = ROUND1_START) -> Dict[str, Any]:
        """Backfill missing SSE sessions in bounded batches using the index calendar."""
        if self._sync_running:
            return {"success": False, "message": "回溯任务已在运行中"}
        self._sync_running = True
        try:
            async with self._latest_lock:
                await self.ensure_sh_index_history(start_date)
                sessions = await self.db.get_sh_index_close_map(start_date=start_date)
                existing = await self.db.get_etf_existing_dates("SSE")
                days = sorted(day for day in sessions.keys() - existing if date.fromisoformat(day).weekday() < 5)
                saved = 0
                for offset in range(0, len(days), 15):
                    scales = {}
                    batch = days[offset:offset + 15]
                    for page in range(0, len(batch), 3):
                        group = batch[page:page + 3]
                        result = await asyncio.gather(*(self._fetch_sse_scale_day(day) for day in group))
                        scales.update({day: shares for day, shares in zip(group, result) if shares})
                    saved += await self._save_scale(scales)
            await self.sync_latest_day()
            return {"success": True, "days": len(days), "saved": saved}
        finally:
            self._sync_running = False

    def _period_range(self, period: str) -> Tuple[Optional[str], Optional[str]]:
        if period == "round1":
            return ROUND1_START, ROUND1_END
        if period == "round2":
            return ROUND2_START, None
        return ROUND1_START, None

    async def get_overview(self, period: str = "all") -> Dict[str, Any]:
        cache_key = f"nt_overview_{period}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        flows, sh_map = await asyncio.gather(
            self.db.get_etf_daily_flows(start_date=ROUND1_START),
            self.db.get_sh_index_close_map(start_date=ROUND1_START),
        )

        if not any(r["netInflow"] is not None for r in flows):
            empty_res = {
                "hasData": False,
                "syncInProgress": self._sync_running,
                "kpis": {
                    "round1PeakWanYi": 0.0,
                    "round1PeakDate": "--",
                    "round1EstimatedWanYi": 0.0,
                    "round1CostIndex": 0,
                    "round2InflowYi": 0.0,
                    "round2CostIndex": 0,
                    "latestShIndex": 0,
                    "latestDate": "--",
                },
                "phaseSummary": {
                    "round1": "暂无历史回溯数据，请管理员触发同步或等待盘后任务自动采集。",
                    "round2": "暂无本轮数据。",
                },
            }
            return empty_res

        daily_total: Dict[str, float] = defaultdict(float)
        r2_by_cat: Dict[str, float] = defaultdict(float)
        for row in flows:
            d = row["tradeDate"]
            val = row["netInflow"]
            if val is None:
                continue
            daily_total[d] += val
            if d >= ROUND2_START:
                r2_by_cat[row["category"]] += val

        sorted_dates = sorted(daily_total.keys())
        cum = 0.0
        r1_peak_yi = 0.0
        r1_peak_date = "--"
        r1_weighted_sum = 0.0
        r1_weight_total = 0.0

        r2_inflow_yi = 0.0
        r2_weighted_sum = 0.0
        r2_weight_total = 0.0

        for d in sorted_dates:
            day_val = daily_total[d]
            cum += day_val
            sh_close = sh_map.get(d, 0)
            if d <= ROUND1_END:
                if cum > r1_peak_yi:
                    r1_peak_yi = cum
                    r1_peak_date = d
                if day_val > 0 and sh_close > 0:
                    r1_weighted_sum += day_val * sh_close
                    r1_weight_total += day_val
            else:
                r2_inflow_yi += day_val
                if day_val > 0 and sh_close > 0:
                    r2_weighted_sum += day_val * sh_close
                    r2_weight_total += day_val

        r1_cost = round(r1_weighted_sum / r1_weight_total) if r1_weight_total > 0 else 0
        r2_cost = round(r2_weighted_sum / r2_weight_total) if r2_weight_total > 0 else 0
        latest_date = sorted_dates[-1]
        latest_sh = round(sh_map.get(latest_date, 0))
        szse_dates = [
            r["tradeDate"]
            for r in flows
            if r.get("exchange") == "SZSE" and r.get("tradeDate")
        ]
        szse_start_date = min(szse_dates) if szse_dates else None

        top_cats = sorted(r2_by_cat.items(), key=lambda x: x[1], reverse=True)
        top1_str = f"{top_cats[0][0]} {top_cats[0][1]:,.0f} 亿" if len(top_cats) >= 1 else "暂无"
        top2_str = f"{top_cats[1][0]} {top_cats[1][1]:,.0f} 亿" if len(top_cats) >= 2 else "暂无"

        res = {
            "hasData": True,
            "syncInProgress": self._sync_running,
            "szseStartDate": szse_start_date,
            "kpis": {
                "round1PeakWanYi": round(r1_peak_yi / 10000, 2),
                "round1PeakDate": r1_peak_date,
                "round1EstimatedWanYi": round((r1_peak_yi * 1.2) / 10000, 2),
                "round1CostIndex": r1_cost,
                "round2InflowYi": round(r2_inflow_yi, 0),
                "round2CostIndex": r2_cost,
                "latestShIndex": latest_sh,
                "latestDate": latest_date,
            },
            "phaseSummary": {
                "round1": (
                    f"可观测累计净流入于 {r1_peak_date} 达峰值 {r1_peak_yi / 10000:.2f} 万亿"
                    f"（按1.2系数估算实际投入约 {(r1_peak_yi * 1.2) / 10000:.2f} 万亿，"
                    f"加权成本约上证 {r1_cost or '--'} 点）。"
                ),
                "round2": (
                    f"{ROUND2_START} 以来可观测净流入 {r2_inflow_yi:,.0f} 亿"
                    f"（主力：{top1_str}、{top2_str}），加权成本约上证 {r2_cost or '--'} 点。"
                ),
            },
        }
        dashboard_cache.set(cache_key, res, ttl_seconds=60)
        return res

    async def get_trend(self, period: str = "all") -> Dict[str, Any]:
        cache_key = f"nt_trend_{period}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        start_d, end_d = self._period_range(period)
        flows, sh_map = await asyncio.gather(
            self.db.get_etf_daily_flows(start_date=start_d, end_date=end_d),
            self.db.get_sh_index_close_map(start_date=start_d),
        )
        if flows and len(sh_map) < 800 and start_d == ROUND1_START:
            await self.ensure_sh_index_history(ROUND1_START)
            sh_map = await self.db.get_sh_index_close_map(start_date=start_d)

        daily_total: Dict[str, float] = defaultdict(float)
        for row in flows:
            if row["netInflow"] is not None:
                daily_total[row["tradeDate"]] += row["netInflow"]

        dates = sorted(daily_total.keys())
        cum_wan_yi: List[float] = []
        sh_series: List[Optional[float]] = []
        running = 0.0
        for d in dates:
            running += daily_total[d]
            cum_wan_yi.append(round(running / 10000, 4))
            sh_series.append(round(sh_map[d], 2) if d in sh_map else None)

        res = {
            "dates": dates,
            "cumulativeInflow": cum_wan_yi,
            "shIndex": sh_series,
        }
        dashboard_cache.set(cache_key, res, ttl_seconds=60)
        return res

    async def get_structure(self, period: str = "round2") -> Dict[str, Any]:
        cache_key = f"nt_structure_{period}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        start_d, end_d = self._period_range(period)
        flows = await self.db.get_etf_daily_flows(start_date=start_d, end_date=end_d)

        cat_inflow: Dict[str, float] = defaultdict(float)
        etf_agg: Dict[str, Dict[str, Any]] = {}

        for row in flows:
            cat = row["category"]
            code = row["etfCode"]
            if row["netInflow"] is not None:
                cat_inflow[cat] += row["netInflow"]
            if code not in etf_agg:
                etf_agg[code] = {
                    "code": code,
                    "name": row["etfName"],
                    "category": cat,
                    "exchange": row["exchange"],
                    "shares": row["shares"],
                    "nav": row["nav"],
                    "latestDate": row["tradeDate"],
                    "dayInflow": row["netInflow"],
                    "periodInflow": None,
                }
            if row["netInflow"] is not None:
                etf_agg[code]["periodInflow"] = (etf_agg[code]["periodInflow"] or 0) + row["netInflow"]
            if row["tradeDate"] >= etf_agg[code]["latestDate"]:
                etf_agg[code]["latestDate"] = row["tradeDate"]
                etf_agg[code]["shares"] = row["shares"]
                etf_agg[code]["nav"] = row["nav"]
                etf_agg[code]["dayInflow"] = row["netInflow"]

        categories = [
            {
                "category": cat,
                "inflowYi": round(val, 2) if val is not None else None,
                "etfs": sorted(
                    [
                        {
                            **e,
                            "sharesYi": round(e["shares"] / 1e8, 2),
                            "dayInflow": round(e["dayInflow"], 2) if e["dayInflow"] is not None else None,
                            "periodInflow": round(e["periodInflow"], 2) if e["periodInflow"] is not None else None,
                        }
                        for e in etf_agg.values()
                        if e["category"] == cat
                    ],
                    key=lambda x: (x["periodInflow"] is not None, x["periodInflow"] or 0),
                    reverse=True,
                ),
            }
            for cat in sorted({e["category"] for e in etf_agg.values()}, key=lambda c: (c in cat_inflow, cat_inflow.get(c, 0)), reverse=True)
            for val in [cat_inflow.get(cat)]
        ]

        res = {"categories": categories}
        dashboard_cache.set(cache_key, res, ttl_seconds=60)
        return res


national_team_service = NationalTeamService()
