"""
宏观数据 P0 服务
指标：M1/M2 同比、PMI、进出口、10Y 国债、DXY、USD/CNY/CNH、PE/PB、
     股指、CRB、公募仓位、原油/铜
数据源：AKShare / 东财 → macro_indicator_series 表
"""
from __future__ import annotations

import asyncio
import logging
import math
import re
import time
from calendar import monthrange
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

DAILY_KEYS = (
    "bond_10y", "dxy", "usd_cny", "usd_cnh",
    "crb", "idx_sh", "idx_sz", "idx_kc",
    "oil", "copper",
    "fund_pos_stock", "fund_pos_mix",
)
MONTHLY_KEYS = (
    "m1_yoy", "m2_yoy", "pmi_man", "pmi_nman",
    "export_yoy", "import_yoy", "export_mom", "import_mom",
    "pe_sh", "pe_sz", "pb_sh", "pb_sz",
)
ALL_KEYS = DAILY_KEYS + MONTHLY_KEYS

HISTORY_START_DATE = date(2015, 1, 1)
HISTORY_START_STR = "20150101"
# 2015 至今：日频约 2800 交易日，月频约 144 个月
DAILY_SERIES_LIMIT = 3200
MONTHLY_SERIES_LIMIT = 150

DAILY_CHART_LIMIT = DAILY_SERIES_LIMIT
MONTHLY_CHART_LIMIT = MONTHLY_SERIES_LIMIT
DAILY_CHART_AUTO_DAYS = DAILY_SERIES_LIMIT
FX_CHART_AUTO_DAYS = DAILY_SERIES_LIMIT
SYNC_DAILY_SAVE_LIMIT = DAILY_SERIES_LIMIT
SYNC_MONTHLY_SAVE_LIMIT = MONTHLY_SERIES_LIMIT


def _find_col(df: pd.DataFrame, *keywords: str) -> Optional[str]:
    for col in df.columns:
        name = str(col)
        if all(k in name for k in keywords):
            return col
    return None


def _safe_float(val, default: float = 0.0) -> float:
    if val is None or val == "" or val == "-":
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (TypeError, ValueError):
        return default


def _parse_date_cell(val) -> Optional[date]:
    if val is None:
        return None
    # Timestamp 同时是 datetime / date 子类，必须先转成纯 date，避免比较报错
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if hasattr(val, "to_pydatetime"):
        try:
            return val.to_pydatetime().date()
        except Exception:
            pass
    s = str(val).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    m = re.search(r"(\d{4}).*?(\d{1,2})", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        last = monthrange(y, mo)[1]
        return date(y, mo, last)
    return None


def _rows_from_df(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    extra_cols: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if df is None or df.empty or not date_col or not value_col:
        return rows
    for _, r in df.iterrows():
        td = _parse_date_cell(r.get(date_col))
        val = _safe_float(r.get(value_col), default=-999999)
        if td is None or val == -999999:
            continue
        extra = {}
        if extra_cols:
            for c in extra_cols:
                if c in df.columns:
                    extra[c] = r.get(c)
        rows.append({"trade_date": td, "value": val, "extra": extra or None})
    return rows


class MacroService:
    def __init__(self):
        self._sync_lock = asyncio.Lock()
        self._dashboard_cache = None
        self._dashboard_cache_time = 0
        self.CACHE_TTL = 3600  # 1小时缓存

    @property
    def db(self):
        return get_async_db()

    def _filter_history_rows(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not rows:
            return rows
        filtered = [
            r for r in rows
            if (r.get("trade_date") or date.min) >= HISTORY_START_DATE
        ]
        filtered.sort(key=lambda x: x.get("trade_date") or date.min)
        return filtered

    def _trim_payload_rows(self, key: str, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """同步入库前裁剪：保留 2015 年起的数据，并限制最大行数"""
        if not rows:
            return rows
        filtered = self._filter_history_rows(rows)
        limit = SYNC_MONTHLY_SAVE_LIMIT if key in MONTHLY_KEYS else SYNC_DAILY_SAVE_LIMIT
        if len(filtered) <= limit:
            return filtered
        trimmed = filtered[-limit:]
        logger.info(f"[宏观] {key} 入库裁剪: {len(filtered)} -> {len(trimmed)} 条")
        return trimmed

    async def schedule_sync(self, force: bool = True) -> bool:
        """后台触发同步（不阻塞 HTTP 请求）"""
        if self._sync_lock.locked():
            logger.info("[宏观] 后台同步跳过：已有任务进行中")
            return False

        async def _runner():
            try:
                async with self._sync_lock:
                    await self._sync_all_inner(force=force)
            except Exception as e:
                logger.error(f"[宏观] 后台同步失败: {e}", exc_info=True)

        asyncio.create_task(_runner())
        return True

    @property
    def sync_in_progress(self) -> bool:
        return self._sync_lock.locked()

    async def _sync_all_inner(self, force: bool) -> Dict[str, Any]:
        if not force:
            key_cnt = await self.db.count_macro_indicator_keys()
            if key_cnt >= len(ALL_KEYS):
                logger.info("[宏观] 指标已存在，跳过全量同步（force=False）")
                return {"fetch": {}, "saved": {}, "skipped": True}

        logger.info("[宏观] 开始同步 P0 指标...")
        saved: Dict[str, int] = {}
        fetch_stats: Dict[str, int] = {}

        # 月频轻量指标先入库（PMI/M1/M2），避免被 DXY/PB 全量同步拖住
        monthly_payload, monthly_stats = await asyncio.to_thread(self._sync_monthly_sync)
        fetch_stats.update(monthly_stats)
        for key, rows in monthly_payload.items():
            if not rows:
                saved[key] = 0
                continue
            trimmed = self._trim_payload_rows(key, rows)
            # PE/PB 全量替换，清掉历史日频残留尖刺
            replace = key in ("pe_sh", "pe_sz", "pb_sh", "pb_sz")
            saved[key] = await self.db.upsert_macro_indicator_series(
                key, trimmed, replace=replace
            )
        logger.info(f"[宏观] 月频指标已入库: { {k: saved.get(k, 0) for k in monthly_payload} }")

        daily_payload, daily_stats = await asyncio.to_thread(self._sync_daily_sync)
        fetch_stats.update(daily_stats)

        # 国债 / USD/CNY 强制全量刷新，避免库内残留旧序列
        for key, fn in (
            ("usd_cny", self._fetch_usd_cny),
            ("bond_10y", self._fetch_bond_10y),
        ):
            try:
                rows = await asyncio.to_thread(fn)
                if rows and len(rows) >= 30:
                    daily_payload[key] = rows
                    fetch_stats[key] = len(rows)
                    logger.info(f"[宏观] 强制刷新 {key}: {len(rows)} 条")
            except Exception as e:
                logger.warning(f"[宏观] 强制刷新 {key} 失败: {e}")

        for key, rows in daily_payload.items():
            if not rows:
                saved[key] = 0
                continue
            trimmed = self._trim_payload_rows(key, rows)
            saved[key] = await self.db.upsert_macro_indicator_series(key, trimmed)

        logger.info(f"[宏观] P0 同步完成: fetch={fetch_stats}, saved={saved}")
        self._dashboard_cache = None
        self._dashboard_cache_time = 0
        return {"fetch": fetch_stats, "saved": saved}

    async def sync_all(self, force: bool = False) -> Dict[str, Any]:
        if self._sync_lock.locked():
            logger.info("[宏观] 同步跳过：已有任务进行中")
            return {"fetch": {}, "saved": {}, "skipped": True, "reason": "running"}

        async with self._sync_lock:
            return await self._sync_all_inner(force=force)

    # ── AKShare 拉取（同步，供 to_thread 调用）────────────────

    def _fetch_money_supply(self) -> Dict[str, List[Dict[str, Any]]]:
        import akshare as ak

        df = ak.macro_china_money_supply()
        date_col = _find_col(df, "月份") or df.columns[0]
        m1_col = _find_col(df, "M1", "同比") or _find_col(df, "M1")
        m2_col = _find_col(df, "M2", "同比") or _find_col(df, "M2")
        return {
            "m1_yoy": _rows_from_df(df, date_col, m1_col) if m1_col else [],
            "m2_yoy": _rows_from_df(df, date_col, m2_col) if m2_col else [],
        }

    def _fetch_pmi(self) -> Dict[str, List[Dict[str, Any]]]:
        """中国官方 PMI（东财 RPT_ECONOMY_PMI，httpx 优先）"""
        import httpx

        url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
        params = {
            "columns": "REPORT_DATE,TIME,MAKE_INDEX,MAKE_SAME,NMAKE_INDEX,NMAKE_SAME",
            "pageNumber": "1",
            "pageSize": "2000",
            "sortColumns": "REPORT_DATE",
            "sortTypes": "-1",
            "source": "WEB",
            "client": "WEB",
            "reportName": "RPT_ECONOMY_PMI",
        }
        rows_man: List[Dict[str, Any]] = []
        rows_nman: List[Dict[str, Any]] = []

        def _parse_items(items: List[Dict[str, Any]]) -> None:
            nonlocal rows_man, rows_nman
            for item in items:
                td = _parse_date_cell(item.get("REPORT_DATE") or item.get("TIME"))
                man = _safe_float(item.get("MAKE_INDEX"), default=-999999)
                nman = _safe_float(item.get("NMAKE_INDEX"), default=-999999)
                if td is None:
                    continue
                if man != -999999:
                    rows_man.append({"trade_date": td, "value": man})
                if nman != -999999:
                    rows_nman.append({"trade_date": td, "value": nman})

        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
            items = (payload.get("result") or {}).get("data") or []
            _parse_items(items)
            if rows_man or rows_nman:
                logger.info(
                    f"PMI 来自东财 RPT_ECONOMY_PMI: 制造业 {len(rows_man)} 条, "
                    f"非制造业 {len(rows_nman)} 条"
                )
        except Exception as e:
            logger.warning(f"PMI 东财 httpx 失败: {e}")

        if rows_man or rows_nman:
            rows_man.sort(key=lambda x: x["trade_date"])
            rows_nman.sort(key=lambda x: x["trade_date"])
            return {"pmi_man": rows_man, "pmi_nman": rows_nman}

        import akshare as ak

        try:
            df = ak.macro_china_pmi()
            date_col = _find_col(df, "月份") or df.columns[0]
            man_col = _find_col(df, "制造业", "指数") or df.columns[1]
            nman_col = _find_col(df, "非制造业", "指数") or df.columns[3]
            rows_man = _rows_from_df(df, date_col, man_col)
            rows_nman = _rows_from_df(df, date_col, nman_col)
            rows_man.sort(key=lambda x: x["trade_date"])
            rows_nman.sort(key=lambda x: x["trade_date"])
            logger.info(
                f"PMI 来自 akshare macro_china_pmi: 制造业 {len(rows_man)} 条, "
                f"非制造业 {len(rows_nman)} 条"
            )
            return {"pmi_man": rows_man, "pmi_nman": rows_nman}
        except Exception as e:
            logger.error(f"PMI akshare 兜底失败: {e}")
            return {"pmi_man": [], "pmi_nman": []}

    def _fetch_trade_yoy(self) -> Dict[str, List[Dict[str, Any]]]:
        """海关进出口同比/环比（东财 RPT_ECONOMY_CUSTOMS，httpx 优先）"""
        import httpx

        url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
        params = {
            "columns": (
                "REPORT_DATE,TIME,EXIT_BASE,IMPORT_BASE,EXIT_BASE_SAME,"
                "IMPORT_BASE_SAME,EXIT_BASE_SEQUENTIAL,IMPORT_BASE_SEQUENTIAL"
            ),
            "pageNumber": "1",
            "pageSize": "2000",
            "sortColumns": "REPORT_DATE",
            "sortTypes": "-1",
            "source": "WEB",
            "client": "WEB",
            "reportName": "RPT_ECONOMY_CUSTOMS",
        }
        rows_export_yoy: List[Dict[str, Any]] = []
        rows_import_yoy: List[Dict[str, Any]] = []
        rows_export_mom: List[Dict[str, Any]] = []
        rows_import_mom: List[Dict[str, Any]] = []

        def _parse_items(items: List[Dict[str, Any]]) -> None:
            for item in items:
                td = _parse_date_cell(item.get("REPORT_DATE") or item.get("TIME"))
                if td is None:
                    continue
                export_yoy = _safe_float(item.get("EXIT_BASE_SAME"), default=-999999)
                import_yoy = _safe_float(item.get("IMPORT_BASE_SAME"), default=-999999)
                export_mom = _safe_float(item.get("EXIT_BASE_SEQUENTIAL"), default=-999999)
                import_mom = _safe_float(item.get("IMPORT_BASE_SEQUENTIAL"), default=-999999)
                if export_yoy != -999999:
                    rows_export_yoy.append({"trade_date": td, "value": export_yoy})
                if import_yoy != -999999:
                    rows_import_yoy.append({"trade_date": td, "value": import_yoy})
                if export_mom != -999999:
                    rows_export_mom.append({"trade_date": td, "value": export_mom})
                if import_mom != -999999:
                    rows_import_mom.append({"trade_date": td, "value": import_mom})

        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
            items = (payload.get("result") or {}).get("data") or []
            _parse_items(items)
            if rows_export_yoy or rows_import_yoy:
                logger.info(
                    f"进出口 来自东财 RPT_ECONOMY_CUSTOMS: "
                    f"出口同比 {len(rows_export_yoy)}, 进口同比 {len(rows_import_yoy)}, "
                    f"出口环比 {len(rows_export_mom)}, 进口环比 {len(rows_import_mom)}"
                )
        except Exception as e:
            logger.warning(f"进出口 东财 httpx 失败: {e}")

        if rows_export_yoy or rows_import_yoy:
            for rows in (
                rows_export_yoy, rows_import_yoy, rows_export_mom, rows_import_mom
            ):
                rows.sort(key=lambda x: x["trade_date"])
            return {
                "export_yoy": rows_export_yoy,
                "import_yoy": rows_import_yoy,
                "export_mom": rows_export_mom,
                "import_mom": rows_import_mom,
            }

        import akshare as ak

        try:
            df = ak.macro_china_hgjck()
            date_col = _find_col(df, "月份") or df.columns[0]
            rows_export_yoy = _rows_from_df(
                df, date_col, _find_col(df, "出口", "同比") or df.columns[2]
            )
            rows_import_yoy = _rows_from_df(
                df, date_col, _find_col(df, "进口", "同比") or df.columns[5]
            )
            rows_export_mom = _rows_from_df(
                df, date_col, _find_col(df, "出口", "环比") or df.columns[3]
            )
            rows_import_mom = _rows_from_df(
                df, date_col, _find_col(df, "进口", "环比") or df.columns[6]
            )
            for rows in (
                rows_export_yoy, rows_import_yoy, rows_export_mom, rows_import_mom
            ):
                rows.sort(key=lambda x: x["trade_date"])
            logger.info(
                f"进出口 来自 akshare macro_china_hgjck: "
                f"出口同比 {len(rows_export_yoy)}, 进口同比 {len(rows_import_yoy)}, "
                f"出口环比 {len(rows_export_mom)}, 进口环比 {len(rows_import_mom)}"
            )
            return {
                "export_yoy": rows_export_yoy,
                "import_yoy": rows_import_yoy,
                "export_mom": rows_export_mom,
                "import_mom": rows_import_mom,
            }
        except Exception as e:
            logger.error(f"进出口 akshare 兜底失败: {e}")
            return {
                "export_yoy": [], "import_yoy": [],
                "export_mom": [], "import_mom": [],
            }

    def _fetch_bond_10y(self) -> List[Dict[str, Any]]:
        rows = self._fetch_bond_10y_eastmoney()
        if len(rows) >= 30:
            return rows

        import akshare as ak

        try:
            start = HISTORY_START_STR
            df = ak.bond_zh_us_rate(start_date=start)
            date_col = _find_col(df, "日期") or df.columns[0]
            val_col = None
            for col in df.columns:
                cname = str(col)
                if "10" in cname and any(k in cname for k in ("国债", "中国", "CN", "债")):
                    val_col = col
                    break
            if not val_col:
                val_col = _find_col(df, "中国", "10") or _find_col(df, "10", "年")
            rows = _rows_from_df(df, date_col, val_col) if val_col else []
            if rows:
                rows = self._filter_history_rows(rows)
                logger.info(f"10Y国债 bond_zh_us_rate: {len(rows)} 条")
                return rows
        except Exception as e:
            logger.warning(f"bond_zh_us_rate 失败: {e}")

        for sym in ("10年", "10年期"):
            try:
                fn = getattr(ak, "bond_china_close_return", None)
                if not fn:
                    break
                df = fn(symbol=sym)
                date_col = _find_col(df, "日期") or df.columns[0]
                val_col = _find_col(df, "收盘") or _find_col(df, "收益率") or df.columns[-1]
                rows = _rows_from_df(df, date_col, val_col)
                rows = self._filter_history_rows(rows)
                if len(rows) >= 30:
                    logger.info(f"10Y国债 bond_china_close_return({sym}): {len(rows)} 条")
                    return rows
            except Exception as e:
                logger.debug(f"bond_china_close_return({sym}) 失败: {e}")
        return self._filter_history_rows(rows)

    def _fetch_bond_10y_eastmoney(self) -> List[Dict[str, Any]]:
        """东财数据中心 — 中国10年期国债收益率"""
        import httpx

        url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
        all_items: List[Dict[str, Any]] = []
        page_size = 2000
        max_pages = 5
        try:
            with httpx.Client(timeout=25.0) as client:
                for page_number in range(1, max_pages + 1):
                    params = {
                        "sortColumns": "REPORT_DATE",
                        "sortTypes": "-1",
                        "pageSize": str(page_size),
                        "pageNumber": str(page_number),
                        "reportName": "RPTA_WEB_TREASURYYIELD",
                        "columns": "ALL",
                        "source": "WEB",
                        "client": "WEB",
                    }
                    resp = client.get(url, params=params)
                    resp.raise_for_status()
                    payload = resp.json()
                    items = (payload.get("result") or {}).get("data") or []
                    if not items:
                        break
                    all_items.extend(items)
                    total_pages = int((payload.get("result") or {}).get("pages") or 1)
                    if page_number >= total_pages:
                        break
            items = all_items
            if not items:
                return []
            sample = items[0]
            val_key = None
            for k in sample.keys():
                kn = str(k).upper()
                if "10" in kn and any(x in kn for x in ("CN", "CHINA", "ZG", "GUO")):
                    val_key = k
                    break
            if not val_key:
                for k in sample.keys():
                    if "10" in str(k):
                        val_key = k
                        break
            if not val_key:
                logger.warning(f"10Y国债: 未识别字段, keys={list(sample.keys())[:8]}")
                return []
            rows: List[Dict[str, Any]] = []
            for item in items:
                td = _parse_date_cell(item.get("REPORT_DATE") or item.get("TRADE_DATE"))
                val = _safe_float(item.get(val_key), default=-999999)
                if td is None or val == -999999:
                    continue
                rows.append({"trade_date": td, "value": val})
            rows.sort(key=lambda x: x["trade_date"])
            rows = self._filter_history_rows(rows)
            if rows:
                logger.info(f"10Y国债 东财数据中心: {len(rows)} 条 ({val_key})")
            return rows
        except Exception as e:
            logger.warning(f"10Y国债 东财数据中心失败: {e}")
            return []

    def _fetch_dxy(self) -> List[Dict[str, Any]]:
        import akshare as ak

        df = ak.index_global_hist_em(symbol="美元指数")
        date_col = _find_col(df, "日期") or df.columns[0]
        close_col = _find_col(df, "收盘") or _find_col(df, "最新") or df.columns[-1]
        open_col = _find_col(df, "开盘")
        high_col = _find_col(df, "最高")
        low_col = _find_col(df, "最低")
        extra_cols = [c for c in (open_col, high_col, low_col) if c]
        return self._filter_history_rows(
            _rows_from_df(df, date_col, close_col, extra_cols=extra_cols or None)
        )

    def _resolve_forex_pair_code(self, include: str, exclude: str = "") -> str:
        """从东财外汇列表解析品种代码"""
        import httpx

        params = {
            "pn": "1", "pz": "200", "po": "1", "np": "1",
            "fltt": "2", "invt": "2", "fid": "f3",
            "fs": "m:133+t:3",
            "fields": "f12,f14",
            "ut": "fa5fd1943c7b386f172d6893dbba079d",
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(
                    "https://push2.eastmoney.com/api/qt/clist/get",
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()
            for item in (data.get("data") or {}).get("diff") or []:
                name = str(item.get("f14", ""))
                code = str(item.get("f12", "")).strip()
                if not code:
                    continue
                if include in name and (not exclude or exclude not in name):
                    return code
        except Exception as e:
            logger.debug(f"解析外汇代码失败 ({include}): {e}")
        return ""

    def _fetch_forex_eastmoney_kline(self, pair_code: str) -> List[Dict[str, Any]]:
        """东财外汇日 K（133.{code}）"""
        import httpx

        if not pair_code:
            return []

        end = datetime.now().strftime("%Y%m%d")
        beg = HISTORY_START_STR
        url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"

        for prefix in ("133", "120", "100", "119"):
            params = {
                "secid": f"{prefix}.{pair_code}",
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                "klt": "101",
                "fqt": "1",
                "beg": beg,
                "end": end,
                "ut": "fa5fd1943c7b386f172d6893dbba079d",
            }
            try:
                with httpx.Client(timeout=20.0) as client:
                    resp = client.get(url, params=params)
                    resp.raise_for_status()
                    data = resp.json()
                klines = (data.get("data") or {}).get("klines") or []
                rows: List[Dict[str, Any]] = []
                for line in klines:
                    parts = str(line).split(",")
                    if len(parts) < 3:
                        continue
                    td = _parse_date_cell(parts[0])
                    val = _safe_float(parts[2], default=-999999)
                    if td is None or val <= 0 or val == -999999:
                        continue
                    rows.append({"trade_date": td, "value": val})
                if rows:
                    logger.info(
                        f"外汇K线 {pair_code} secid={prefix}.{pair_code}: {len(rows)} 条"
                    )
                    return self._filter_history_rows(rows)
            except Exception as e:
                logger.debug(f"东财外汇K线 {prefix}.{pair_code} 失败: {e}")
        return []

    def _fetch_forex_hist(self, symbol: str) -> List[Dict[str, Any]]:
        """拉取外汇历史 K 线（USDCNY / USDCNH）"""
        include_map = {
            "USDCNY": ("美元", "离岸"),
            "USDCNH": ("离岸", ""),
        }
        include, exclude = include_map.get(symbol, (symbol, ""))
        code = self._resolve_forex_pair_code(include, exclude)
        if not code:
            code = symbol
        em_rows = self._fetch_forex_eastmoney_kline(code)
        if em_rows:
            return em_rows

        import akshare as ak

        symbol_variants = {
            "USDCNY": ("USDCNY", "USD/CNY", "USDCNY.FX", "美元/人民币", "美元人民币"),
            "USDCNH": ("USDCNH", "USD/CNH", "USDCNH.FX", "美元/离岸人民币"),
        }
        variants = symbol_variants.get(symbol, (symbol,))

        for sym in variants:
            for fn_name in ("forex_hist_em", "forex_pair_hist_em", "currency_hist_fx_spot"):
                try:
                    fn = getattr(ak, fn_name, None)
                    if not fn:
                        continue
                    df = fn(symbol=sym)
                    date_col = _find_col(df, "日期") or df.columns[0]
                    val_col = (
                        _find_col(df, "收盘")
                        or _find_col(df, "最新")
                        or _find_col(df, "价格")
                        or _find_col(df, "中间价")
                    )
                    if not val_col and len(df.columns) > 1:
                        val_col = df.columns[1]
                    rows = _rows_from_df(df, date_col, val_col)
                    if rows:
                        logger.info(f"外汇历史 {symbol} 来自 {fn_name}({sym}): {len(rows)} 条")
                        return rows
                except Exception as e:
                    logger.debug(f"外汇 {symbol} {fn_name}({sym}) 失败: {e}")
        return []

    def _fetch_usd_cny_boc_hist_httpx(self) -> List[Dict[str, Any]]:
        """外汇管理局中间价历史（httpx，复刻 AKShare currency_boc_safe 逻辑）"""
        import httpx
        from bs4 import BeautifulSoup

        index_url = "https://www.safe.gov.cn/safe/2020/1218/17833.html"
        try:
            with httpx.Client(timeout=30.0, verify=False, follow_redirects=True) as client:
                resp = client.get(index_url)
                resp.raise_for_status()
                resp.encoding = "utf8"
                soup = BeautifulSoup(resp.text, features="lxml")
                link = soup.find(name="a", string=re.compile("人民币汇率"))
                if not link or not link.get("href"):
                    return []
                excel_url = f"https://www.safe.gov.cn{link['href']}"
                excel_resp = client.get(excel_url)
                excel_resp.raise_for_status()
                hist_df = pd.read_excel(BytesIO(excel_resp.content))
                date_col = _find_col(hist_df, "日期") or hist_df.columns[0]
                usd_col = None
                for col in hist_df.columns:
                    cname = str(col)
                    if "美元" in cname or cname.upper() == "USD":
                        usd_col = col
                        break
                if not usd_col:
                    return []

                hist_df.sort_values(by=[date_col], inplace=True)
                last_date = pd.Timestamp(hist_df[date_col].tolist()[-1])
                start_date = (last_date + pd.Timedelta(days=1)).date().isoformat()
                end_date = datetime.now().date().isoformat()
                query_resp = client.post(
                    "https://www.safe.gov.cn/AppStructured/hlw/RMBQuery.do",
                    data={
                        "startDate": start_date,
                        "endDate": end_date,
                        "queryYN": "true",
                    },
                )
                query_resp.raise_for_status()
                recent_df = pd.read_html(StringIO(query_resp.text))[-1]
                big_df = pd.concat([hist_df, recent_df], ignore_index=True)
                big_df.sort_values(by=[date_col], inplace=True)
                big_df.drop_duplicates(subset=[date_col], keep="last", inplace=True)

                rows: List[Dict[str, Any]] = []
                for _, r in big_df.iterrows():
                    td = _parse_date_cell(r.get(date_col))
                    val = _safe_float(r.get(usd_col), default=-999999)
                    if td is None or val == -999999:
                        continue
                    if val > 50:
                        val = round(val / 100.0, 6)
                    rows.append({"trade_date": td, "value": val})
                if rows:
                    logger.info(f"USD/CNY 来自 safe.gov.cn 中间价历史: {len(rows)} 条")
                return self._filter_history_rows(rows)
        except Exception as e:
            logger.warning(f"USD/CNY safe.gov.cn 历史中间价失败: {e}")
            return []

    def _fetch_usd_cny(self) -> List[Dict[str, Any]]:
        """拉取 USD/CNY 历史序列，优先外汇管理局中间价（httpx，规避 SSL 问题）"""
        candidates: List[List[Dict[str, Any]]] = []

        boc_hist = self._fetch_usd_cny_boc_hist_httpx()
        if boc_hist:
            candidates.append(boc_hist)

        import akshare as ak

        try:
            df = ak.currency_boc_safe()
            date_col = _find_col(df, "日期") or df.columns[0]
            val_col = None
            for col in df.columns:
                cname = str(col)
                if "美元" in cname or cname.upper() == "USD":
                    val_col = col
                    break
            if val_col:
                out: List[Dict[str, Any]] = []
                for _, r in df.iterrows():
                    td = _parse_date_cell(r.get(date_col))
                    val = _safe_float(r.get(val_col), default=-999999)
                    if td is None or val == -999999:
                        continue
                    if val > 50:
                        val = round(val / 100.0, 6)
                    out.append({"trade_date": td, "value": val})
                out = self._filter_history_rows(out)
                if out:
                    logger.info(f"USD/CNY 来自 currency_boc_safe: {len(out)} 条")
                    candidates.append(out)
        except Exception as e:
            logger.warning(f"USD/CNY currency_boc_safe 失败: {e}")

        resolved = self._resolve_forex_pair_code("美元", "离岸")
        em_codes = []
        if resolved:
            em_codes.append(resolved)
        em_codes.extend(["USDCNY", "USDCNYFX", "100.USDCNY"])
        seen = set()
        for code in em_codes:
            if not code or code in seen:
                continue
            seen.add(code)
            em_rows = self._fetch_forex_eastmoney_kline(code)
            if em_rows:
                candidates.append(em_rows)

        hist_rows = self._fetch_forex_hist("USDCNY")
        if hist_rows:
            candidates.append(self._filter_history_rows(hist_rows))

        boc_rows = self._fetch_usd_cny_boc_httpx()
        if boc_rows:
            candidates.append(boc_rows)

        best = max(candidates, key=len, default=[])
        if len(best) >= 30:
            return best

        try:
            df = ak.forex_spot_em()
            name_col = _find_col(df, "名称") or _find_col(df, "货币") or df.columns[0]
            price_col = (
                _find_col(df, "最新价")
                or _find_col(df, "买价")
                or _find_col(df, "卖出")
                or _find_col(df, "价格")
            )
            if name_col and price_col:
                for _, r in df.iterrows():
                    name = str(r.get(name_col, ""))
                    if "美元" in name and "离岸" not in name and "人民币" in name:
                        val = _safe_float(r.get(price_col))
                        if val > 0:
                            today = datetime.now().date()
                            logger.info(f"USD/CNY 现货兜底(仅1点): {val}")
                            return [{"trade_date": today, "value": val}]
        except Exception as e:
            logger.debug(f"USD/CNY forex_spot_em 失败: {e}")
        return best

    def _fetch_usd_cny_boc_httpx(self) -> List[Dict[str, Any]]:
        """外汇管理局当日中间价快照（httpx，仅作兜底）"""
        import httpx

        url = "https://www.safe.gov.cn/AppStructured/hlw/jsonRmb.do"
        try:
            with httpx.Client(timeout=25.0, verify=False, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                payload = resp.json()
            rows: List[Dict[str, Any]] = []
            today = datetime.now().date()
            for item in payload if isinstance(payload, list) else []:
                if isinstance(item, dict):
                    td = _parse_date_cell(item.get("date") or item.get("publishDate"))
                    val = _safe_float(item.get("USD") or item.get("usd"), default=-999999)
                elif isinstance(item, (list, tuple)) and len(item) >= 3:
                    name = str(item[1])
                    if "美元" not in name or "离岸" in name:
                        continue
                    td = today
                    val = _safe_float(item[2], default=-999999)
                else:
                    continue
                if td is None or val == -999999:
                    continue
                if val > 50:
                    val = round(val / 100.0, 6)
                rows.append({"trade_date": td, "value": val})
            rows.sort(key=lambda x: x["trade_date"])
            if rows:
                logger.info(f"USD/CNY 来自 safe.gov.cn 当日快照: {len(rows)} 条")
            return rows
        except Exception as e:
            logger.debug(f"USD/CNY safe.gov.cn 快照失败: {e}")
            return []

    def _fetch_usd_cnh(self) -> List[Dict[str, Any]]:
        rows = self._fetch_forex_hist("USDCNH")
        if rows:
            return rows

        import akshare as ak

        try:
            df = ak.forex_spot_em()
            name_col = _find_col(df, "名称") or df.columns[0]
            price_col = _find_col(df, "最新价") or _find_col(df, "买价")
            if name_col and price_col:
                for _, r in df.iterrows():
                    name = str(r.get(name_col, ""))
                    if "离岸" in name or "CNH" in name.upper():
                        val = _safe_float(r.get(price_col))
                        if val > 0:
                            return [{"trade_date": datetime.now().date(), "value": val}]
        except Exception as e:
            logger.debug(f"USDCNH forex_spot_em 失败: {e}")
        return []

    def _fetch_market_pe_pb(self) -> Dict[str, List[Dict[str, Any]]]:
        import akshare as ak

        result: Dict[str, List[Dict[str, Any]]] = {}
        mapping = (
            ("pe_sh", "stock_market_pe_lg", "上证"),
            ("pe_sz", "stock_market_pe_lg", "深证"),
            ("pb_sh", "stock_market_pb_lg", "上证"),
            ("pb_sz", "stock_market_pb_lg", "深证"),
        )
        for key, func_name, symbol in mapping:
            try:
                fn = getattr(ak, func_name)
                df = fn(symbol=symbol)
                date_col = _find_col(df, "日期") or df.columns[0]
                val_col = (
                    _find_col(df, "市盈率")
                    or _find_col(df, "市净率")
                    or _find_col(df, "平均")
                    or df.columns[-1]
                )
                result[key] = self._filter_history_rows(_rows_from_df(df, date_col, val_col))
            except Exception as e:
                logger.warning(f"拉取 {key} 失败: {e}")
                result[key] = []
        return result

    def _fetch_cn_indices(self) -> Dict[str, List[Dict[str, Any]]]:
        """上证 / 深成 / 科创综指日线"""
        import akshare as ak

        mapping = (
            ("idx_sh", "sh000001"),
            ("idx_sz", "sz399001"),
            ("idx_kc", "sh000688"),
        )
        result: Dict[str, List[Dict[str, Any]]] = {}
        for key, symbol in mapping:
            try:
                df = ak.stock_zh_index_daily(symbol=symbol)
                date_col = _find_col(df, "date") or _find_col(df, "日期") or df.columns[0]
                close_col = _find_col(df, "close") or _find_col(df, "收盘") or df.columns[4]
                result[key] = self._filter_history_rows(_rows_from_df(df, date_col, close_col))
            except Exception as e:
                logger.warning(f"拉取 {key}({symbol}) 失败: {e}")
                result[key] = []
        return result

    def _fetch_crb(self) -> List[Dict[str, Any]]:
        import akshare as ak
        import time as _time

        last_err = None
        for attempt in range(3):
            try:
                if attempt:
                    _time.sleep(attempt * 1.5)
                df = ak.index_global_hist_em(symbol="路透CRB商品指数")
                date_col = _find_col(df, "日期") or df.columns[0]
                close_col = (
                    _find_col(df, "收盘")
                    or _find_col(df, "最新")
                    or (df.columns[4] if len(df.columns) > 4 else df.columns[-1])
                )
                rows = self._filter_history_rows(_rows_from_df(df, date_col, close_col))
                if rows:
                    return rows
            except Exception as e:
                last_err = e
                logger.debug(f"拉取 CRB 第 {attempt + 1} 次失败: {e}")
        logger.warning(f"拉取 CRB 失败: {last_err}")
        return []

    def _fetch_oil(self) -> List[Dict[str, Any]]:
        """WTI 原油连续（新浪外盘 CL）"""
        import akshare as ak

        try:
            df = ak.futures_foreign_hist(symbol="CL")
            if df is None or df.empty:
                return []
            # 统一列名，避免 Timestamp 与 date 比较问题
            df = df.copy()
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
            date_col = "date" if "date" in df.columns else (_find_col(df, "日期") or df.columns[0])
            close_col = "close" if "close" in df.columns else (
                _find_col(df, "收盘") or _find_col(df, "最新") or df.columns[-1]
            )
            return self._filter_history_rows(_rows_from_df(df, date_col, close_col))
        except Exception as e:
            logger.warning(f"拉取原油 CL 失败: {e}")
            return []

    def _fetch_copper(self) -> List[Dict[str, Any]]:
        """沪铜主力 CU0"""
        import akshare as ak

        try:
            df = ak.futures_main_sina(
                symbol="CU0",
                start_date=HISTORY_START_STR,
                end_date=datetime.now().strftime("%Y%m%d"),
            )
            date_col = _find_col(df, "日期") or _find_col(df, "date") or df.columns[0]
            close_col = _find_col(df, "收盘") or _find_col(df, "close") or df.columns[4]
            return self._filter_history_rows(_rows_from_df(df, date_col, close_col))
        except Exception as e:
            logger.warning(f"拉取沪铜 CU0 失败: {e}")
            return []

    def _fetch_fund_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        """公募仓位：股票型 + 灵活配置型（乐咕乐股）"""
        import akshare as ak

        mapping = (
            ("fund_pos_stock", "fund_stock_position_lg"),
            ("fund_pos_mix", "fund_linghuo_position_lg"),
        )
        result: Dict[str, List[Dict[str, Any]]] = {}
        for key, func_name in mapping:
            try:
                df = getattr(ak, func_name)()
                date_col = _find_col(df, "date") or _find_col(df, "日期") or df.columns[0]
                val_col = (
                    _find_col(df, "position")
                    or _find_col(df, "仓位")
                    or (df.columns[2] if len(df.columns) > 2 else df.columns[-1])
                )
                result[key] = self._filter_history_rows(_rows_from_df(df, date_col, val_col))
            except Exception as e:
                logger.warning(f"拉取 {key} 失败: {e}")
                result[key] = []
        return result

    def _sync_monthly_sync(self) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, int]]:
        stats: Dict[str, int] = {}
        payloads: Dict[str, List[Dict[str, Any]]] = {
            "m1_yoy": [],
            "m2_yoy": [],
            "pmi_man": [],
            "pmi_nman": [],
            "export_yoy": [],
            "import_yoy": [],
            "export_mom": [],
            "import_mom": [],
        }
        try:
            ms = self._fetch_money_supply()
            payloads["m1_yoy"] = ms.get("m1_yoy", [])
            payloads["m2_yoy"] = ms.get("m2_yoy", [])
            stats["m1_yoy"] = len(payloads["m1_yoy"])
            stats["m2_yoy"] = len(payloads["m2_yoy"])
        except Exception as e:
            logger.error(f"拉取 M1/M2 失败: {e}")

        try:
            pmi = self._fetch_pmi()
            payloads["pmi_man"] = pmi.get("pmi_man", [])
            payloads["pmi_nman"] = pmi.get("pmi_nman", [])
            stats["pmi_man"] = len(payloads["pmi_man"])
            stats["pmi_nman"] = len(payloads["pmi_nman"])
        except Exception as e:
            logger.error(f"拉取 PMI 失败: {e}")

        try:
            trade = self._fetch_trade_yoy()
            payloads["export_yoy"] = trade.get("export_yoy", [])
            payloads["import_yoy"] = trade.get("import_yoy", [])
            payloads["export_mom"] = trade.get("export_mom", [])
            payloads["import_mom"] = trade.get("import_mom", [])
            stats["export_yoy"] = len(payloads["export_yoy"])
            stats["import_yoy"] = len(payloads["import_yoy"])
            stats["export_mom"] = len(payloads["export_mom"])
            stats["import_mom"] = len(payloads["import_mom"])
        except Exception as e:
            logger.error(f"拉取进出口同比 失败: {e}")

        try:
            pe_pb = self._fetch_market_pe_pb()
            payloads.update(pe_pb)
            for k in ("pe_sh", "pe_sz", "pb_sh", "pb_sz"):
                stats[k] = len(pe_pb.get(k, []))
        except Exception as e:
            logger.error(f"拉取 PE/PB 失败: {e}")

        return payloads, stats

    def _sync_daily_sync(self) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, int]]:
        stats: Dict[str, int] = {}
        payloads: Dict[str, List[Dict[str, Any]]] = {}

        fetchers = (
            ("bond_10y", self._fetch_bond_10y),
            ("dxy", self._fetch_dxy),
            ("usd_cny", self._fetch_usd_cny),
            ("usd_cnh", self._fetch_usd_cnh),
            ("crb", self._fetch_crb),
            ("oil", self._fetch_oil),
            ("copper", self._fetch_copper),
        )
        for key, fn in fetchers:
            try:
                payloads[key] = fn()
                stats[key] = len(payloads[key])
            except Exception as e:
                logger.error(f"拉取 {key} 失败: {e}")
                payloads[key] = []
                stats[key] = 0

        try:
            indices = self._fetch_cn_indices()
            payloads.update(indices)
            for k in ("idx_sh", "idx_sz", "idx_kc"):
                stats[k] = len(indices.get(k, []))
        except Exception as e:
            logger.error(f"拉取股指失败: {e}")

        try:
            funds = self._fetch_fund_positions()
            payloads.update(funds)
            for k in ("fund_pos_stock", "fund_pos_mix"):
                stats[k] = len(funds.get(k, []))
        except Exception as e:
            logger.error(f"拉取公募仓位失败: {e}")

        return payloads, stats

    def _sync_all_sync(self) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, int]]:
        """兼容旧调用：月频 + 日频合并"""
        monthly, ms = self._sync_monthly_sync()
        daily, ds = self._sync_daily_sync()
        payloads = {**monthly, **daily}
        stats = {**ms, **ds}
        return payloads, stats

    # ── 读库 & 组装 API ───────────────────────────────────────

    def _latest_pair(self, series: List[Dict[str, Any]]) -> Tuple[Optional[Dict], Optional[Dict]]:
        if not series:
            return None, None
        if len(series) == 1:
            return series[-1], None
        return series[-1], series[-2]

    def _calc_change(self, latest: float, prev: Optional[float]) -> Optional[float]:
        if prev is None:
            return None
        return round(latest - prev, 4)

    def _calc_change_pct(self, latest: float, prev: Optional[float]) -> Optional[float]:
        if prev is None or prev == 0:
            return None
        return round((latest - prev) / abs(prev) * 100, 4)

    def _axis_label(self, full_date: str, multi_year: bool) -> str:
        if not full_date:
            return ""
        if multi_year and len(full_date) >= 10:
            return full_date[2:10].replace("-", "-")  # YY-MM-DD
        if len(full_date) >= 10:
            return full_date[5:10]
        return full_date

    def _trim_series(
        self, series: List[Dict[str, Any]], limit: int
    ) -> List[Dict[str, Any]]:
        if not series or len(series) <= limit:
            return series or []
        return series[-limit:]

    def _format_chart(
        self,
        series: List[Dict[str, Any]],
        monthly: bool = False,
        auto_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        limit = auto_days or (MONTHLY_CHART_LIMIT if monthly else DAILY_CHART_AUTO_DAYS)
        trimmed = self._trim_series(series, limit)
        full_dates: List[str] = []
        dates: List[str] = []
        values: List[Any] = []
        all_full = [str(pt.get("tradeDate", "")) for pt in trimmed]
        multi_year = len({d[:4] for d in all_full if len(d) >= 4}) > 1
        for pt in trimmed:
            td = str(pt.get("tradeDate", ""))
            full_dates.append(td)
            if monthly and len(td) >= 7:
                dates.append(td[:7])
            else:
                dates.append(self._axis_label(td, multi_year))
            values.append(pt.get("value"))
        return {"dates": dates, "fullDates": full_dates, "values": values}

    def _forward_fill_on_dates(
        self, vmap: Dict[str, float], date_keys: List[str]
    ) -> List[Optional[float]]:
        out: List[Optional[float]] = []
        last: Optional[float] = None
        for d in date_keys:
            v = vmap.get(d)
            if v is not None:
                last = v
            out.append(last)
        return out

    def _normalize_series_list(
        self, series: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for pt in series or []:
            td = str(pt.get("tradeDate", ""))[:10]
            if len(td) < 10:
                continue
            out.append({
                "tradeDate": td,
                "value": pt.get("value"),
                "extra": pt.get("extra"),
            })
        return out

    def _sanitize_fx_value(self, val: Any) -> Optional[float]:
        """清洗汇率脏点（百分报价未换算、异常跳水等）"""
        try:
            num = float(val)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(num) or num <= 0:
            return None
        if num > 50 and num < 2000:
            num = round(num / 100.0, 6)
        if num < 5.5 or num > 8.5:
            return None
        return round(num, 4)

    def _build_fx_chart(
        self, series_map: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """USD/CNY 以官方中间价日期为主轴，CNH 按同日对齐，不做跨品种前向填充"""
        cny_list = self._normalize_series_list(
            self._trim_series(series_map.get("usd_cny", []), FX_CHART_AUTO_DAYS)
        )
        cnh_list = self._normalize_series_list(
            self._trim_series(series_map.get("usd_cnh", []), FX_CHART_AUTO_DAYS)
        )

        def _clean_points(points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            out = []
            for p in points:
                v = self._sanitize_fx_value(p.get("value"))
                if v is None:
                    continue
                out.append({**p, "value": v})
            return out

        cny_list = _clean_points(cny_list)
        cnh_list = _clean_points(cnh_list)

        if len(cny_list) >= 30:
            all_full_dates = [p["tradeDate"] for p in cny_list]
            cny_values = [p["value"] for p in cny_list]
            cnh_map = {p["tradeDate"]: p["value"] for p in cnh_list}
            cnh_values = [cnh_map.get(d) for d in all_full_dates]
        elif cnh_list:
            all_full_dates = sorted({
                p["tradeDate"] for p in cny_list + cnh_list
            })
            cny_map = {p["tradeDate"]: p["value"] for p in cny_list}
            cnh_map = {p["tradeDate"]: p["value"] for p in cnh_list}
            cny_values = [cny_map.get(d) for d in all_full_dates]
            cnh_values = [cnh_map.get(d) for d in all_full_dates]
        else:
            return {"dates": [], "fullDates": [], "series": []}

        if not all_full_dates:
            return {"dates": [], "fullDates": [], "series": []}

        multi_year = len({d[:4] for d in all_full_dates if len(d) >= 4}) > 1
        axis_dates = [self._axis_label(d, multi_year) for d in all_full_dates]
        chart_series = []
        if any(v is not None for v in cny_values):
            chart_series.append({
                "name": "USD/CNY",
                "values": cny_values,
                "color": "#409eff",
            })
        if any(v is not None for v in cnh_values):
            chart_series.append({
                "name": "USD/CNH",
                "values": cnh_values,
                "color": "#e6a23c",
            })
        return {
            "dates": axis_dates,
            "fullDates": all_full_dates,
            "series": chart_series,
        }

    async def _load_series_map(self) -> Dict[str, List[Dict[str, Any]]]:
        """并行读库，展示接口只做读库不做外部拉取"""

        async def _load(key: str, limit: int):
            rows = await self.db.get_macro_indicator_series(
                key, limit, since=HISTORY_START_DATE
            )
            return key, rows

        tasks = [_load(k, DAILY_CHART_LIMIT) for k in DAILY_KEYS]
        tasks += [_load(k, MONTHLY_CHART_LIMIT) for k in MONTHLY_KEYS]
        pairs = await asyncio.gather(*tasks)
        return dict(pairs)

    async def get_p0_dashboard(self) -> Dict[str, Any]:
        now = time.time()
        if self._dashboard_cache and (now - self._dashboard_cache_time < self.CACHE_TTL):
            return self._dashboard_cache

        # 纯读库路径：外部同步/补拉仅在 POST /sync 或定时任务中执行
        series_map = await self._load_series_map()

        charts: Dict[str, Any] = {}
        for key in DAILY_KEYS:
            charts[key] = self._format_chart(series_map.get(key, []), monthly=False)
        for key in MONTHLY_KEYS:
            charts[key] = self._format_chart(series_map.get(key, []), monthly=True)

        # 核心宏观
        core_items = []
        for key, label, unit in (
            ("m1_yoy", "M1增速", "%"),
            ("m2_yoy", "M2增速", "%"),
            ("bond_10y", "10年期国债利率", "%"),
        ):
            latest, prev = self._latest_pair(series_map.get(key, []))
            if not latest:
                core_items.append({
                    "key": key, "label": label, "value": "--", "changeText": "--",
                    "trend": 0, "unit": unit, "period": "",
                })
                continue
            val = latest["value"]
            prev_val = prev["value"] if prev else None
            chg = self._calc_change(val, prev_val)
            period = latest.get("tradeDate", "")[:7] if key.startswith("m") else latest.get("tradeDate", "")
            if chg is not None and key == "bond_10y":
                change_text = f"{'+' if chg > 0 else ''}{chg * 100:.0f}bp"
            elif chg is not None:
                change_text = f"{'+' if chg > 0 else ''}{chg:.2f}%"
            else:
                change_text = "--"
            core_items.append({
                "key": key,
                "label": label,
                "value": f"{val:.2f}{unit}",
                "changeText": change_text,
                "trend": chg or 0,
                "unit": unit,
                "period": period,
            })

        # DXY
        dxy_latest, dxy_prev = self._latest_pair(series_map.get("dxy", []))
        dxy_block: Dict[str, Any] = {"value": "--", "changePct": 0, "open": "--", "prevClose": "--", "amplitude": "--"}
        if dxy_latest:
            prev_val = dxy_prev["value"] if dxy_prev else None
            extra = dxy_latest.get("extra") or {}
            open_keys = [k for k in extra if "开" in str(k)]
            open_val = _safe_float(extra.get(open_keys[0])) if open_keys else dxy_latest["value"]
            chg_pct = self._calc_change_pct(dxy_latest["value"], prev_val) or 0
            amp = 0.0
            if open_val and dxy_latest["value"]:
                amp = abs(dxy_latest["value"] - open_val) / open_val * 100
            dxy_block = {
                "value": f"{dxy_latest['value']:.2f}",
                "changePct": round(chg_pct, 2),
                "open": f"{open_val:.2f}",
                "prevClose": f"{prev_val:.2f}" if prev_val is not None else "--",
                "amplitude": f"{amp:.2f}%",
            }

        # 汇率
        fx_items = []
        for key, pair, tag in (
            ("usd_cny", "USD/CNY", "CN"),
            ("usd_cnh", "USD/CNH", "HK"),
        ):
            latest, prev = self._latest_pair(series_map.get(key, []))
            if not latest:
                fx_items.append({"key": key, "pair": pair, "tag": tag, "value": "--", "changePct": 0})
                continue
            prev_val = prev["value"] if prev else None
            chg_pct = self._calc_change_pct(latest["value"], prev_val) or 0
            fx_items.append({
                "key": key,
                "pair": pair,
                "tag": tag,
                "value": f"{latest['value']:.4f}",
                "changePct": round(chg_pct, 2),
            })

        # PE / PB
        def _val_block(key: str, name: str) -> Dict[str, Any]:
            latest, prev = self._latest_pair(series_map.get(key, []))
            if not latest:
                return {"name": name, "value": "--", "change": "--", "trend": 0}
            chg = self._calc_change(latest["value"], prev["value"] if prev else None)
            return {
                "name": name,
                "value": f"{latest['value']:.2f}",
                "change": f"{'+' if chg and chg > 0 else ''}{chg:.2f}" if chg is not None else "--",
                "trend": chg or 0,
            }

        update_time = await self.db.get_macro_last_sync_time()
        fx_chart = self._build_fx_chart(series_map)
        has_data = any(series_map.values())
        result = {
            "updateTime": update_time,
            "needsSync": not has_data,
            "core": {"items": core_items},
            "dxy": dxy_block,
            "fx": fx_items,
            "fxChart": fx_chart,
            "pe": {"sh": _val_block("pe_sh", "上交所PE"), "sz": _val_block("pe_sz", "深交所PE")},
            "pb": {"sh": _val_block("pb_sh", "上交所PB"), "sz": _val_block("pb_sz", "深交所PB")},
            "charts": charts,
        }
        
        self._dashboard_cache = result
        self._dashboard_cache_time = time.time()
        return result

    async def get_series(self, key: str, limit: int = 365) -> Dict[str, Any]:
        if key not in ALL_KEYS:
            return {"key": key, "dates": [], "values": []}
        lim = MONTHLY_CHART_LIMIT if key in MONTHLY_KEYS else min(limit, DAILY_CHART_LIMIT)
        series = await self.db.get_macro_indicator_series(
            key, lim, since=HISTORY_START_DATE
        )
        monthly = key in MONTHLY_KEYS
        chart = self._format_chart(series, monthly=monthly)
        return {"key": key, **chart}


macro_service = MacroService()
