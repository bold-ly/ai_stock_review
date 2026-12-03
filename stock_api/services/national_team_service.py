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
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import akshare as ak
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


def _compute_net_inflow_yi(shares: float, prev_shares: Optional[float], nav: float) -> float:
    """
    计算单只 ETF 当日申赎净流入（亿元）：
    (当日份额 - 前一日份额) * 当日单位净值 / 1e8
    若份额单日突变超过 50%（通常为基金拆分/折算），过滤为 0 保证数据真实性。
    """
    if prev_shares is None or prev_shares <= 0 or shares <= 0 or nav <= 0:
        return 0.0
    if abs(shares - prev_shares) / prev_shares > SPLIT_JUMP_THRESHOLD:
        logger.warning(
            f"[NationalTeam] 检测到异常份额跳变 ({prev_shares:.0f} -> {shares:.0f})，已过滤当日净流入为 0"
        )
        return 0.0
    return round((shares - prev_shares) * nav / 1e8, 4)


class NationalTeamService:
    """国家队宽基 ETF 追踪服务"""

    def __init__(self):
        self._sync_running = False

    @property
    def db(self):
        return get_async_db()

    @property
    def sync_in_progress(self) -> bool:
        return self._sync_running

    # ── 外部采集封装（严格异步非阻塞）─────────────────────────

    async def _fetch_sse_scale_day(self, trade_date_yyyymmdd: str) -> Dict[str, float]:
        """拉取指定日期上交所全部 ETF 份额，筛选目标篮子"""
        try:
            df = await asyncio.wait_for(
                asyncio.to_thread(ak.fund_etf_scale_sse, date=trade_date_yyyymmdd),
                timeout=15.0,
            )
            if df is None or df.empty:
                return {}
            res: Dict[str, float] = {}
            for _, row in df.iterrows():
                code = str(row.get("基金代码", "")).strip()
                if code in ETF_BASKET and ETF_BASKET[code]["exchange"] == "SSE":
                    shares = _parse_num(row.get("基金份额"))
                    if shares > 0:
                        res[code] = shares
            return res
        except Exception as e:
            logger.debug(f"[NationalTeam] SSE {trade_date_yyyymmdd} 无数据或拉取失败: {e}")
            return {}

    async def _fetch_szse_latest(self) -> Dict[str, Tuple[float, float]]:
        """拉取深交所最新交易日 ETF 份额与净值 {code: (shares, nav)}"""
        url = "https://fund.szse.cn/api/report/ShowReport"
        params = {"SHOWTYPE": "xlsx", "CATALOGID": "1000_lf", "TABKEY": "tab1"}
        headers = {
            "Referer": "https://fund.szse.cn/marketdata/fundslist/index.html",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                resp.raise_for_status()
            df = await asyncio.to_thread(
                pd.read_excel, io.BytesIO(resp.content), engine="openpyxl", dtype={"基金代码": str}
            )
            if df is None or df.empty:
                return {}
            res: Dict[str, Tuple[float, float]] = {}
            for _, row in df.iterrows():
                code = str(row.get("基金代码", "")).strip()
                if code in ETF_BASKET and ETF_BASKET[code]["exchange"] == "SZSE":
                    shares = _parse_num(row.get("当前规模(份)") or row.get("基金份额"))
                    nav = _parse_num(row.get("净值"))
                    if shares > 0:
                        res[code] = (shares, nav)
            return res
        except Exception as e:
            logger.warning(f"[NationalTeam] 深交所 ETF 份额拉取失败: {e}")
            return {}

    async def _fetch_etf_nav_history(self, code: str, start_yyyymmdd: str, end_yyyymmdd: str) -> Dict[str, float]:
        """拉取单只 ETF 区间每日单位净值 {YYYY-MM-DD: nav}"""
        try:
            df = await asyncio.wait_for(
                asyncio.to_thread(
                    ak.fund_etf_fund_info_em,
                    fund=code,
                    start_date=start_yyyymmdd,
                    end_date=end_yyyymmdd,
                ),
                timeout=15.0,
            )
            if df is None or df.empty:
                return {}
            res: Dict[str, float] = {}
            for _, row in df.iterrows():
                d_str = str(row.get("净值日期", "")).strip()[:10]
                try:
                    nav = float(row.get("单位净值") or 0)
                    if d_str and nav > 0:
                        res[d_str] = nav
                except (ValueError, TypeError):
                    pass
            return res
        except Exception as e:
            logger.warning(f"[NationalTeam] 拉取 {code} 净值失败: {e}")
            return {}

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
            df = await asyncio.wait_for(
                asyncio.to_thread(ak.stock_zh_index_daily, symbol="sh000001"),
                timeout=20.0,
            )
            if df is None or df.empty:
                return 0
            items = []
            for _, row in df.iterrows():
                d_str = str(row.get("date", ""))[:10]
                if not d_str or d_str < start_date:
                    continue
                # 增量日更时仅写入缺失的新日期，避免覆盖 sh_index_service 写入的涨跌幅/成交额等字段
                if not is_full_backfill and d_str <= max_existing_date:
                    continue
                items.append({
                    "trade_date": d_str,
                    "open_price": _parse_num(row.get("open")),
                    "high_price": _parse_num(row.get("high")),
                    "low_price": _parse_num(row.get("low")),
                    "close_price": _parse_num(row.get("close")),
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
        """同步最近交易日（SSE + SZSE）ETF 份额与净流入，并联动增量同步上证日 K 线"""
        today = date.today()
        # 向前探测最近 5 天内有上交所数据的交易日
        target_date_str = ""
        sse_shares: Dict[str, float] = {}
        for offset in range(6):
            d = today - timedelta(days=offset)
            if d.weekday() >= 5:
                continue
            d_compact = d.strftime("%Y%m%d")
            sse_shares = await self._fetch_sse_scale_day(d_compact)
            if sse_shares:
                target_date_str = d.strftime("%Y-%m-%d")
                break

        if not target_date_str:
            return {"success": False, "message": "未获取到近期交易所 ETF 份额数据", "saved": 0}

        sh_saved = await self.ensure_sh_index_history(ROUND1_START, target_date=target_date_str)

        target_d = datetime.strptime(target_date_str, "%Y-%m-%d").date()

        # 检查最近 7 天内是否有遗漏的上交所交易日（例如某天盘后服务未开机导致漏采），按时间正序补齐
        existing_sse_dates = await self.db.get_etf_existing_dates("SSE")
        missed_dates: List[date] = []
        for offset in range(1, 8):
            cand_d = target_d - timedelta(days=offset)
            if cand_d.weekday() >= 5:
                continue
            cand_str = cand_d.strftime("%Y-%m-%d")
            if cand_str not in existing_sse_dates:
                missed_dates.append(cand_d)
        missed_dates.sort()  # 从旧到新依次入库，确保前一日份额连续

        missed_saved = 0
        if missed_dates:
            missed_sse_list = await asyncio.gather(
                *[self._fetch_sse_scale_day(d.strftime("%Y%m%d")) for d in missed_dates],
                return_exceptions=True,
            )
            valid_missed = [
                (d.strftime("%Y-%m-%d"), res)
                for d, res in zip(missed_dates, missed_sse_list)
                if not isinstance(res, Exception) and res
            ]
            if valid_missed:
                nav_start = (missed_dates[0] - timedelta(days=10)).strftime("%Y%m%d")
                nav_end = today.strftime("%Y%m%d")
                missed_codes = sorted({c for _, m in valid_missed for c in m.keys()})
                missed_nav_list = await asyncio.gather(
                    *[self._fetch_etf_nav_history(c, nav_start, nav_end) for c in missed_codes],
                    return_exceptions=True,
                )
                missed_nav_map = {
                    c: (r if not isinstance(r, Exception) else {})
                    for c, r in zip(missed_codes, missed_nav_list)
                }
                for m_date_str, m_sse in valid_missed:
                    m_prev = await self.db.get_latest_etf_shares_before(m_date_str, max_gap_days=15)
                    m_rows = []
                    for c, sh in m_sse.items():
                        nav_d = missed_nav_map.get(c) or {}
                        nav_v = nav_d.get(m_date_str) or (list(nav_d.values())[-1] if nav_d else 1.0)
                        meta = ETF_BASKET[c]
                        m_rows.append({
                            "trade_date": m_date_str,
                            "etf_code": c,
                            "etf_name": meta["name"],
                            "category": meta["category"],
                            "exchange": "SSE",
                            "shares": sh,
                            "nav": nav_v,
                            "net_inflow": _compute_net_inflow_yi(sh, m_prev.get(c), nav_v),
                        })
                    missed_saved += await self.db.save_etf_daily_flows(m_rows)

        prev_shares_map = await self.db.get_latest_etf_shares_before(target_date_str, max_gap_days=15)

        # 若最近15天内没有前一日上交所基准份额（例如回溯尚停在早年），先补拉紧邻前一交易日确保最新日净流入立即可用
        has_sse_prev = any(c in prev_shares_map for c in sse_shares)
        if not has_sse_prev:
            for offset in range(1, 10):
                prev_d = target_d - timedelta(days=offset)
                if prev_d.weekday() >= 5:
                    continue
                prev_sse = await self._fetch_sse_scale_day(prev_d.strftime("%Y%m%d"))
                if prev_sse:
                    prev_shares_map.update(prev_sse)
                    break

        start_nav = (target_d - timedelta(days=10)).strftime("%Y%m%d")
        end_nav = today.strftime("%Y%m%d")

        sse_codes = list(sse_shares.keys())
        szse_task = self._fetch_szse_latest()
        nav_tasks = [self._fetch_etf_nav_history(c, start_nav, end_nav) for c in sse_codes]

        results = await asyncio.gather(szse_task, *nav_tasks, return_exceptions=True)
        szse_map = results[0] if not isinstance(results[0], Exception) else {}
        nav_maps = results[1:]

        rows_to_save: List[Dict[str, Any]] = []
        for idx, code in enumerate(sse_codes):
            nav_dict = nav_maps[idx] if not isinstance(nav_maps[idx], Exception) else {}
            nav = nav_dict.get(target_date_str) or (list(nav_dict.values())[-1] if nav_dict else 1.0)
            shares = sse_shares[code]
            net_inflow = _compute_net_inflow_yi(shares, prev_shares_map.get(code), nav)
            meta = ETF_BASKET[code]
            rows_to_save.append({
                "trade_date": target_date_str,
                "etf_code": code,
                "etf_name": meta["name"],
                "category": meta["category"],
                "exchange": "SSE",
                "shares": shares,
                "nav": nav,
                "net_inflow": net_inflow,
            })

        for code, (shares, nav) in szse_map.items():
            meta = ETF_BASKET[code]
            net_inflow = _compute_net_inflow_yi(shares, prev_shares_map.get(code), nav or 1.0)
            rows_to_save.append({
                "trade_date": target_date_str,
                "etf_code": code,
                "etf_name": meta["name"],
                "category": meta["category"],
                "exchange": "SZSE",
                "shares": shares,
                "nav": nav,
                "net_inflow": net_inflow,
            })

        saved = await self.db.save_etf_daily_flows(rows_to_save)
        dashboard_cache.clear()
        return {
            "success": True,
            "tradeDate": target_date_str,
            "saved": saved + missed_saved,
            "shIndexSaved": sh_saved,
        }

    async def backfill_history(self, start_date: str = ROUND1_START) -> Dict[str, Any]:
        """后台分批回溯 2022-01-01 至今的上交所 ETF 历史份额与净流入（支持断点续传）"""
        if self._sync_running:
            return {"success": False, "message": "回溯任务已在运行中"}

        self._sync_running = True
        try:
            await self.ensure_sh_index_history(start_date)
            start_d = datetime.strptime(start_date, "%Y-%m-%d").date()
            end_d = date.today()
            existing_dates = await self.db.get_etf_existing_dates("SSE")

            # 生成待拉取的工作日列表
            work_dates: List[date] = []
            cur = start_d
            while cur <= end_d:
                if cur.weekday() < 5 and cur.strftime("%Y-%m-%d") not in existing_dates:
                    work_dates.append(cur)
                cur += timedelta(days=1)

            if not work_dates:
                await self.sync_latest_day()
                return {"success": True, "message": "历史数据已是最新", "days": 0}

            logger.info(f"[NationalTeam] 开始回溯上交所 ETF 历史份额，待处理 {len(work_dates)} 个工作日...")

            # 1. 先并发拉取全部上交所 ETF 历史净值
            sse_codes = [c for c, m in ETF_BASKET.items() if m["exchange"] == "SSE"]
            nav_results = await asyncio.gather(
                *[
                    self._fetch_etf_nav_history(c, start_d.strftime("%Y%m%d"), end_d.strftime("%Y%m%d"))
                    for c in sse_codes
                ],
                return_exceptions=True,
            )
            nav_by_code: Dict[str, Dict[str, float]] = {}
            for code, res in zip(sse_codes, nav_results):
                nav_by_code[code] = res if not isinstance(res, Exception) else {}

            # 2. 限流分批拉取每日上交所份额（Semaphore(3) + 0.15s 间隔）
            sem = asyncio.Semaphore(3)

            async def _fetch_with_sem(d: date):
                async with sem:
                    data = await self._fetch_sse_scale_day(d.strftime("%Y%m%d"))
                    await asyncio.sleep(0.15)
                    return d.strftime("%Y-%m-%d"), data

            prev_shares = await self.db.get_latest_etf_shares_before(work_dates[0].strftime("%Y-%m-%d"))
            total_saved = 0

            # 每 30 天为一批有序落库，便于准确计算每日份额差分
            for i in range(0, len(work_dates), 30):
                batch_dates = work_dates[i:i + 30]
                batch_res = await asyncio.gather(*[_fetch_with_sem(d) for d in batch_dates])
                batch_res.sort(key=lambda x: x[0])

                batch_rows: List[Dict[str, Any]] = []
                for d_str, shares_map in batch_res:
                    if not shares_map:
                        continue
                    for code, shares in shares_map.items():
                        meta = ETF_BASKET[code]
                        nav = nav_by_code.get(code, {}).get(d_str, 1.0)
                        net_inflow = _compute_net_inflow_yi(shares, prev_shares.get(code), nav)
                        prev_shares[code] = shares
                        batch_rows.append({
                            "trade_date": d_str,
                            "etf_code": code,
                            "etf_name": meta["name"],
                            "category": meta["category"],
                            "exchange": "SSE",
                            "shares": shares,
                            "nav": nav,
                            "net_inflow": net_inflow,
                        })

                if batch_rows:
                    total_saved += await self.db.save_etf_daily_flows(batch_rows)

            await self.sync_latest_day()
            dashboard_cache.clear()
            logger.info(f"[NationalTeam] 历史回溯完成，共写入 {total_saved} 条记录")
            return {"success": True, "message": f"回溯完成，写入 {total_saved} 条记录", "saved": total_saved}
        finally:
            self._sync_running = False

    # ── 聚合查询接口（带 60s 内存缓存）────────────────────────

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

        if not flows:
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
            str(r.get("trade_date") or "")[:10]
            for r in flows
            if r.get("exchange") == "SZSE" and r.get("trade_date")
        ]
        szse_start_date = min(szse_dates) if szse_dates else "2026-12-01"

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
                    "periodInflow": 0.0,
                }
            etf_agg[code]["periodInflow"] += row["netInflow"]
            if row["tradeDate"] >= etf_agg[code]["latestDate"]:
                etf_agg[code]["latestDate"] = row["tradeDate"]
                etf_agg[code]["shares"] = row["shares"]
                etf_agg[code]["nav"] = row["nav"]
                etf_agg[code]["dayInflow"] = row["netInflow"]

        categories = [
            {
                "category": cat,
                "inflowYi": round(val, 2),
                "etfs": sorted(
                    [
                        {
                            **e,
                            "sharesYi": round(e["shares"] / 1e8, 2),
                            "dayInflow": round(e["dayInflow"], 2),
                            "periodInflow": round(e["periodInflow"], 2),
                        }
                        for e in etf_agg.values()
                        if e["category"] == cat
                    ],
                    key=lambda x: x["periodInflow"],
                    reverse=True,
                ),
            }
            for cat, val in sorted(cat_inflow.items(), key=lambda x: x[1], reverse=True)
        ]

        res = {"categories": categories}
        dashboard_cache.set(cache_key, res, ttl_seconds=60)
        return res


national_team_service = NationalTeamService()
