"""
上证指数 (SH Index) 服务层
提供 K 线历史数据、涨停热点板块、实时行情
"""
import sys
import os
import math
import logging
import re

import asyncio
import asyncmy
import functools
import time
import weakref
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import akshare as ak
import pandas as pd

# 数据库访问路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from core.cache import async_cache
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

# 个股 K 线专用有界线程池与在途并发闸门（独立于上证指数/名称映射，防止相互饥饿）
_KLINE_MAX_WORKERS = 2
_KLINE_REQUEST_BUDGET_SECONDS = 12.0
_KLINE_MIN_SOURCE_BUDGET_SECONDS = 0.2
_KLINE_EXECUTOR = ThreadPoolExecutor(
    max_workers=_KLINE_MAX_WORKERS,
    thread_name_prefix="kline_ak",
)
_kline_slot_sems: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
    weakref.WeakKeyDictionary()
)


def _get_kline_slot_sem() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _kline_slot_sems.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(_KLINE_MAX_WORKERS)
        _kline_slot_sems[loop] = sem
    return sem


def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为浮点数，处理 NaN/None/空值"""
    if val is None:
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


def _safe_int(val, default: int = 0) -> int:
    """安全转换为整数"""
    if val is None:
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


class ShIndexService:
    """上证指数服务"""

    INDEX_ALIASES = frozenset({
        "上证指数", "上证", "大盘", "sh000001", "SH000001",
    })

    def __init__(self):
        self._stock_name_to_code: Optional[Dict[str, str]] = None
        self._stock_code_to_name: Optional[Dict[str, str]] = None

    @property
    def db_manager(self):
        try:
            return get_async_db()
        except Exception:
            logger.warning("DatabaseManager 不可用")
            return None

    # ── 1. K 线历史数据 ──────────────────────────────────────

    async def get_kline_date_bounds(self, keyword: Optional[str] = None) -> Dict[str, Optional[str]]:
        """获取 K 线数据的日期边界"""
        meta = await self._resolve_keyword(keyword)
        is_index = meta is None or meta.get("use_index_api", True)
        symbol = meta["code"] if meta else "sh000001"
        
        db = self.db_manager
        if not db:
            return {"min": None, "max": None}
            
        try:
            async with db.pool.acquire() as conn:
                import asyncmy
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if is_index:
                        await cursor.execute("SELECT MIN(trade_date) as min_dt, MAX(trade_date) as max_dt FROM sh_index_kline")
                    else:
                        await cursor.execute("SELECT MIN(trade_date) as min_dt, MAX(trade_date) as max_dt FROM stock_kline_daily WHERE code = %s", (symbol,))
                    
                    row = await cursor.fetchone()
                    if row:
                        min_dt = row.get('min_dt')
                        max_dt = row.get('max_dt')
                        return {
                            "min": min_dt.strftime("%Y-%m-%d") if min_dt else None,
                            "max": max_dt.strftime("%Y-%m-%d") if max_dt else None
                        }
        except Exception as e:
            logger.error(f"获取K线边界失败: {e}")
        
        return {"min": None, "max": None}


    async def get_kline_history(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """
        获取上证指数日 K 线历史数据
        使用 ak.index_zh_a_hist(symbol="000001")

        参数:
            start_date: 开始日期 (YYYYMMDD 或 YYYY-MM-DD)
            end_date: 结束日期 (YYYYMMDD 或 YYYY-MM-DD)

        返回:
            K 线数据列表，每项包含 OHLCV 等字段
        """
        start = start_date.replace("-", "")
        end = end_date.replace("-", "")

        # 先查数据库
        db_data = await self._get_kline_from_db(start, end)
        end_norm = f"{end[:4]}-{end[4:6]}-{end[6:8]}" if len(end) == 8 else end[:10]
        if db_data and len(db_data) > 0:
            latest_db_date = db_data[-1]["date"]
            if end_norm > latest_db_date:
                next_dt = (datetime.strptime(latest_db_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
                try:
                    extra_df = await self._call_ak(
                        ak.stock_zh_index_daily_tx,
                        symbol="sh000001",
                        start_date=next_dt,
                        end_date=end,
                        timeout=8.0,
                    )
                    if extra_df is not None and not extra_df.empty:
                        await self._save_kline_to_db(extra_df)
                        extra_rows = self._format_kline_data(extra_df)
                        seen = {r["date"] for r in db_data}
                        for r in extra_rows:
                            if r["date"] not in seen and r["date"] <= end_norm:
                                db_data.append(r)
                                seen.add(r["date"])
                except Exception as e:
                    logger.warning(f"增量拉取上证指数最新 K 线失败({next_dt}~{end})，回退已有数据: {e}")
            logger.info(f"从数据库获取到 {len(db_data)} 条 K 线数据")
            return db_data

        # 数据库无数据，调用 AkShare (腾讯数据源，不易被封)
        logger.info(f"调用 ak.stock_zh_index_daily_tx: {start} ~ {end}")
        try:
            df = await self._call_ak(
                ak.stock_zh_index_daily_tx,
                symbol="sh000001",
                start_date=start,
                end_date=end,
                timeout=12.0,
            )
        except asyncio.TimeoutError:
            logger.warning(f"AkShare stock_zh_index_daily_tx 超时: {start} ~ {end}")
            return []
        except Exception as e:
            logger.error(f"AkShare stock_zh_index_daily_tx 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回 {start}~{end} 的 K 线数据")
            return []

        logger.info(f"获取到 {len(df)} 条上证指数 K 线数据")

        # 入库
        await self._save_kline_to_db(df)

        # 转换为前端格式
        return self._format_kline_data(df)

    async def _load_stock_maps(self) -> None:
        """异步加载 A 股名称↔代码映射（内存缓存，线程池隔离+硬超时）"""
        if self._stock_name_to_code is not None:
            return
        name_to_code: Dict[str, str] = {}
        code_to_name: Dict[str, str] = {}
        try:
            df = await self._call_ak(ak.stock_info_a_code_name, timeout=12.0)
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    code = str(row.get("code", "") or "").strip()
                    name = str(row.get("name", "") or "").strip()
                    if code and name:
                        name_to_code[name] = code
                        code_to_name[code] = name
                logger.info(f"股票名称映射加载完成，共 {len(name_to_code)} 支")
        except asyncio.TimeoutError:
            logger.warning("加载股票名称映射超时")
        except Exception as e:
            logger.error(f"加载股票名称映射失败: {e}")
        self._stock_name_to_code = name_to_code
        self._stock_code_to_name = code_to_name

    async def _resolve_keyword(self, keyword: Optional[str]) -> Optional[Dict[str, Any]]:
        """
        解析搜索关键词 → 指数或个股
        返回: { type, code, name, use_index_api } 或 None（未匹配）
        """
        kw = (keyword or "").strip()
        if not kw:
            return {
                "type": "index",
                "code": "sh000001",
                "name": "上证指数",
                "use_index_api": True,
            }

        if kw in self.INDEX_ALIASES or kw.lower() == "sh000001":
            return {
                "type": "index",
                "code": "sh000001",
                "name": "上证指数",
                "use_index_api": True,
            }

        if re.fullmatch(r"\d{6}", kw):
            await self._load_stock_maps()
            name = (self._stock_code_to_name or {}).get(kw, kw)
            return {
                "type": "stock",
                "code": kw,
                "name": name,
                "use_index_api": False,
            }

        await self._load_stock_maps()
        name_map = self._stock_name_to_code or {}

        if kw in name_map:
            code = name_map[kw]
            return {
                "type": "stock",
                "code": code,
                "name": kw,
                "use_index_api": False,
            }

        # 模糊匹配名称
        matches = [(name, code) for name, code in name_map.items() if kw in name]
        if len(matches) == 1:
            name, code = matches[0]
            return {
                "type": "stock",
                "code": code,
                "name": name,
                "use_index_api": False,
            }
        if len(matches) > 1:
            # 优先完全包含且最短的名称
            matches.sort(key=lambda x: (len(x[0]), x[0]))
            name, code = matches[0]
            return {
                "type": "stock",
                "code": code,
                "name": name,
                "use_index_api": False,
            }

        return None

    @staticmethod
    def _code_to_tx_symbol(code: str) -> str:
        """6 位 A 股代码 → 腾讯行情代码（如 sz000001）"""
        raw = (code or "").strip().lower()
        if raw.startswith(("sh", "sz", "bj")):
            return raw
        if raw.startswith("6"):
            return f"sh{raw}"
        if raw.startswith(("0", "3")):
            return f"sz{raw}"
        if raw.startswith(("4", "8", "92")):
            return f"bj{raw}"
        return f"sz{raw}"

    async def _call_ak(
        self,
        func,
        *args,
        timeout: float = 10.0,
        executor: Optional[ThreadPoolExecutor] = None,
        slot_sem: Optional[asyncio.Semaphore] = None,
        **kwargs,
    ):
        """在线程池中调用同步 AkShare 接口，并设置硬超时熔断。

        传入 slot_sem 时，并发名额严格绑定底层 Future/线程的实际完成回调，
        即使协程因超时先返回，名额也不会提前释放，从而限制实际在途线程数。
        """
        timeout = float(timeout)
        if timeout <= 0:
            raise asyncio.TimeoutError("AkShare 调用预算已耗尽")
        if executor is None and slot_sem is None:
            return await asyncio.wait_for(
                asyncio.to_thread(func, *args, **kwargs),
                timeout=timeout,
            )

        deadline = time.monotonic() + timeout
        loop = asyncio.get_running_loop()
        if slot_sem is not None:
            await asyncio.wait_for(slot_sem.acquire(), timeout=timeout)

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            if slot_sem is not None:
                slot_sem.release()
            raise asyncio.TimeoutError("AkShare 调用预算已耗尽")

        call = functools.partial(func, *args, **kwargs)
        try:
            fut = loop.run_in_executor(executor, call)
        except Exception:
            if slot_sem is not None:
                slot_sem.release()
            raise

        if slot_sem is not None:
            def _release_slot(done_fut):
                try:
                    if not done_fut.cancelled():
                        exc = done_fut.exception()
                        if exc is not None:
                            logger.debug(f"底层 AkShare 任务结束时抛出异常: {exc}")
                finally:
                    if not loop.is_closed():
                        slot_sem.release()

            fut.add_done_callback(_release_slot)

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise asyncio.TimeoutError("AkShare 调用预算已耗尽")
        return await asyncio.wait_for(asyncio.shield(fut), timeout=remaining)

    async def get_stock_kline_history(
        self, symbol: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """获取个股日 K 线（前复权）：数据库优先，外部接口回退并入库"""
        start_norm = start_date.replace("/", "-")[:10]
        end_norm = end_date.replace("/", "-")[:10]

        if self.db_manager is not None:
            db_data = await self.db_manager.get_stock_kline_daily(
                symbol, start_norm, end_norm
            )
            if db_data:
                latest_db_date = db_data[-1]["date"]
                if end_norm > latest_db_date:
                    next_dt = (datetime.strptime(latest_db_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                    try:
                        extra_rows = await self._fetch_stock_kline_external(symbol, next_dt, end_norm)
                        if extra_rows:
                            await self.db_manager.save_stock_kline_daily_batch(symbol, extra_rows)
                            seen = {r["date"] for r in db_data}
                            for r in extra_rows:
                                if r["date"] not in seen and r["date"] <= end_norm:
                                    db_data.append(r)
                                    seen.add(r["date"])
                    except Exception as e:
                        logger.warning(f"增量拉取个股 {symbol} 最新 K 线失败({next_dt}~{end_norm})，回退已有数据: {e}")
                self._normalize_stock_kline_volumes(db_data)
                logger.info(f"从数据库获取个股 {symbol} K线 {len(db_data)} 条")
                return db_data

        rows = await self._fetch_stock_kline_external(symbol, start_norm, end_norm)
        if rows and self.db_manager is not None:
            await self.db_manager.save_stock_kline_daily_batch(symbol, rows)
        return rows

    async def _fetch_stock_kline_external(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        *,
        budget_seconds: float = _KLINE_REQUEST_BUDGET_SECONDS,
    ) -> List[Dict[str, Any]]:
        """从外部数据源拉取个股日 K 线（腾讯 → 东财 → 新浪），共享单一请求预算。

        超时后立即终止，不再切源追加底层线程；仅在底层调用已快速结束并返回异常时，
        才在剩余预算内切换下一数据源。
        """
        start = start_date.replace("-", "")
        end = end_date.replace("-", "")
        tx_symbol = self._code_to_tx_symbol(symbol)
        deadline = time.monotonic() + max(0.0, float(budget_seconds))
        slot_sem = _get_kline_slot_sem()

        sources = (
            (
                "Tencent",
                "stock_zh_a_hist_tx",
                ak.stock_zh_a_hist_tx,
                {"symbol": tx_symbol, "start_date": start, "end_date": end, "adjust": "qfq"},
                lambda df: self._format_tx_stock_kline_data(df, symbol),
            ),
            (
                "EM",
                "stock_zh_a_hist",
                ak.stock_zh_a_hist,
                {"symbol": symbol, "period": "daily", "start_date": start, "end_date": end, "adjust": "qfq"},
                self._format_stock_kline_data,
            ),
            (
                "Sina",
                "stock_zh_a_daily",
                ak.stock_zh_a_daily,
                {"symbol": tx_symbol, "start_date": start, "end_date": end, "adjust": "qfq"},
                self._format_sina_daily_data,
            ),
        )

        last_err: Optional[Exception] = None
        for label, api_name, func, call_kwargs, formatter in sources:
            remaining = deadline - time.monotonic()
            if remaining < _KLINE_MIN_SOURCE_BUDGET_SECONDS:
                logger.warning(
                    f"个股 {symbol} K线请求预算已耗尽，停止切换数据源({label}, 剩余 {remaining:.2f}s)"
                )
                return []
            try:
                logger.info(f"调用 ak.{api_name}: symbol={call_kwargs['symbol']}, {start} ~ {end}")
                df = await self._call_ak(
                    func,
                    timeout=remaining,
                    executor=_KLINE_EXECUTOR,
                    slot_sem=slot_sem,
                    **call_kwargs,
                )
                if df is not None and not df.empty:
                    logger.info(f"{label} 获取到 {len(df)} 条个股 {symbol} K 线")
                    return formatter(df)
            except asyncio.TimeoutError:
                # 底层同步线程可能仍在运行，严禁继续切源放大在途线程与端口占用
                logger.warning(f"{label} {api_name} 超时 ({symbol})，终止本次切源以避免线程堆积")
                return []
            except Exception as e:
                last_err = e
                logger.warning(f"{label} {api_name} 失败: {e}")
                if "10048" in str(e):
                    backoff = min(0.5, max(0.0, deadline - time.monotonic()))
                    if backoff > 0:
                        await asyncio.sleep(backoff)

        if last_err is not None:
            logger.error(f"所有个股 K 线数据源均失败 ({symbol}): {last_err}")
        return []

    def _format_sina_daily_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将 stock_zh_a_daily DataFrame 转为前端 K 线格式"""
        result = []
        prev_close = None
        for _, row in df.iterrows():
            trade_date = row.get("date")
            if hasattr(trade_date, "strftime"):
                trade_date = trade_date.strftime("%Y-%m-%d")
            else:
                trade_date = str(trade_date or "").replace("/", "-")

            open_price = _safe_float(row.get("open"))
            close_price = _safe_float(row.get("close"))
            high_price = _safe_float(row.get("high"))
            low_price = _safe_float(row.get("low"))
            volume = _safe_int(round(_safe_float(row.get("volume")) / 100))

            if prev_close and prev_close > 0:
                change_val = round(close_price - prev_close, 2)
                change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                amplitude = round((high_price - low_price) / prev_close * 100, 4)
            else:
                change_val = 0.0
                change_pct = 0.0
                amplitude = 0.0
            prev_close = close_price

            result.append({
                "date": trade_date,
                "open": round(open_price, 2),
                "close": round(close_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "volume": volume,
                "amount": round(_safe_float(row.get("amount")), 2),
                "amplitude": amplitude,
                "changePct": change_pct,
                "changeVal": change_val,
                "turnover": round(_safe_float(row.get("turnover")), 4),
            })
        return result

    def _format_stock_kline_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将 stock_zh_a_hist DataFrame 转为前端 K 线格式"""
        result = []
        for _, row in df.iterrows():
            trade_date = row.get("日期")
            if hasattr(trade_date, "strftime"):
                trade_date = trade_date.strftime("%Y-%m-%d")
            else:
                trade_date = str(trade_date or "").replace("/", "-")

            result.append({
                "date": trade_date,
                "open": round(_safe_float(row.get("开盘")), 2),
                "close": round(_safe_float(row.get("收盘")), 2),
                "high": round(_safe_float(row.get("最高")), 2),
                "low": round(_safe_float(row.get("最低")), 2),
                "volume": _safe_int(row.get("成交量")),
                "amount": round(_safe_float(row.get("成交额")), 2),
                "amplitude": round(_safe_float(row.get("振幅")), 4),
                "changePct": round(_safe_float(row.get("涨跌幅")), 4),
                "changeVal": round(_safe_float(row.get("涨跌额")), 2),
                "turnover": round(_safe_float(row.get("换手率")), 4),
            })
        return result

    @staticmethod
    def _normalize_stock_kline_volumes(rows: List[Dict[str, Any]]) -> None:
        """将混合了「股/手」的历史成交量统一归一化为「手」"""
        for r in rows:
            vol = _safe_float(r.get("volume"))
            amt = _safe_float(r.get("amount"))
            close = _safe_float(r.get("close"))
            if vol > 0 and amt > 0 and close > 0:
                approx_shares = amt / close
                # 若 volume 与估算股数同量级（>= 0.2 倍），说明该条记录以「股」入库，需换算为「手」
                if vol >= approx_shares * 0.2:
                    r["volume"] = int(round(vol / 100))

    @staticmethod
    def _db_volume_from_shares(code: str, shares: float) -> int:
        """腾讯 volume 统一为股，入库统一换算为手。"""
        return _safe_int(round(_safe_float(shares) / 100))

    def _format_tx_stock_kline_data(self, df: pd.DataFrame, code: str) -> List[Dict[str, Any]]:
        """将 stock_zh_a_hist_tx 转为个股 K 线。

        当前接口列：date, open, close, high, low, volume(股), turnover, amount(元)。
        不能复用指数格式化：指数接口的 amount 才是成交量(手)。
        """
        result = []
        prev_close = None
        for _, row in df.iterrows():
            trade_date = row.get("date")
            if hasattr(trade_date, "strftime"):
                trade_date = trade_date.strftime("%Y-%m-%d")
            trade_date = str(trade_date or "")[:10]

            open_price = _safe_float(row.get("open"))
            close_price = _safe_float(row.get("close"))
            high_price = _safe_float(row.get("high"))
            low_price = _safe_float(row.get("low"))
            volume = self._db_volume_from_shares(code, row.get("volume"))

            if prev_close and prev_close > 0:
                change_val = round(close_price - prev_close, 2)
                change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                amplitude = round((high_price - low_price) / prev_close * 100, 4)
            else:
                change_val = 0.0
                change_pct = 0.0
                amplitude = 0.0
            prev_close = close_price

            result.append({
                "date": trade_date,
                "open": round(open_price, 2),
                "close": round(close_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "volume": volume,
                "amount": round(_safe_float(row.get("amount")), 2),
                "amplitude": amplitude,
                "changePct": change_pct,
                "changeVal": change_val,
                "turnover": round(_safe_float(row.get("turnover")) * 100, 4),
            })
        return result

    def _format_kline_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将指数 AkShare DataFrame 转换为前端 K 线格式

        stock_zh_index_daily_tx 返回字段:
            date, open, close, high, low, amount(手)
        注意: 无成交额/振幅/涨跌幅/涨跌额/换手率，需本地计算
        """
        result = []
        prev_close = None

        for _, row in df.iterrows():
            trade_date = row.get("date")
            if hasattr(trade_date, "strftime"):
                trade_date = trade_date.strftime("%Y-%m-%d")
            trade_date = str(trade_date or "")

            open_price = _safe_float(row.get("open"))
            close_price = _safe_float(row.get("close"))
            high_price = _safe_float(row.get("high"))
            low_price = _safe_float(row.get("low"))
            volume = _safe_int(row.get("amount"))  # amount 字段是成交量(手)

            # 本地计算涨跌额/涨跌幅/振幅
            if prev_close and prev_close > 0:
                change_val = round(close_price - prev_close, 2)
                change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                amplitude = round((high_price - low_price) / prev_close * 100, 4)
            else:
                change_val = 0.0
                change_pct = 0.0
                amplitude = 0.0

            prev_close = close_price

            result.append({
                "date": trade_date,
                "open": round(open_price, 2),
                "close": round(close_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "volume": volume,
                "amount": 0.0,          # 腾讯接口无成交额
                "amplitude": amplitude,
                "changePct": change_pct,
                "changeVal": change_val,
                "turnover": 0.0,        # 腾讯接口无换手率
            })

        return result

    # ── 数据库操作：K 线 ─────────────────────────────────────

    async def _save_kline_to_db(self, df: pd.DataFrame):
        """将 K 线数据保存到 sh_index_kline 表

        stock_zh_index_daily_tx 返回字段: date, open, close, high, low, amount(手)
        涨跌幅/涨跌额/振幅 在 _format_kline_data 中本地计算
        """
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过 K 线入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    sql = """
                        INSERT INTO sh_index_kline
                        (trade_date, open_price, high_price, low_price, close_price,
                         volume, amount, amplitude, change_pct, change_val, turnover)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        open_price=VALUES(open_price), high_price=VALUES(high_price),
                        low_price=VALUES(low_price), close_price=VALUES(close_price),
                        volume=VALUES(volume), amount=VALUES(amount),
                        amplitude=VALUES(amplitude), change_pct=VALUES(change_pct),
                        change_val=VALUES(change_val), turnover=VALUES(turnover)
                    """

                    prev_close = None
                    count = 0
                    for _, row in df.iterrows():
                        trade_date = row.get("date")
                        if hasattr(trade_date, "strftime"):
                            trade_date = trade_date.strftime("%Y-%m-%d")
                        trade_date = str(trade_date or "")

                        open_price = _safe_float(row.get("open"))
                        close_price = _safe_float(row.get("close"))
                        high_price = _safe_float(row.get("high"))
                        low_price = _safe_float(row.get("low"))
                        volume = _safe_int(row.get("amount")) * 100  # 腾讯日K返回手，统一换算为股对齐历史数据

                        # 本地计算
                        if prev_close and prev_close > 0:
                            change_val = round(close_price - prev_close, 2)
                            change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                            amplitude = round((high_price - low_price) / prev_close * 100, 4)
                        else:
                            change_val = 0.0
                            change_pct = 0.0
                            amplitude = 0.0
                        prev_close = close_price

                        await cursor.execute(sql, (
                            trade_date,
                            open_price,
                            high_price,
                            low_price,
                            close_price,
                            volume,
                            0.0,           # 腾讯接口无成交额
                            amplitude,
                            change_pct,
                            change_val,
                            0.0,           # 腾讯接口无换手率
                        ))
                        count += 1

                    await conn.commit()
                    logger.info(f"K 线数据入库完成，共 {count} 条")
        except Exception as e:
            logger.error(f"K 线数据入库失败: {e}")

    async def _get_kline_from_db(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """从数据库读取 K 线数据"""
        if self.db_manager is None:
            return []

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    query = """
                        SELECT trade_date, open_price, high_price, low_price, close_price,
                               volume, amount, amplitude, change_pct, change_val, turnover
                        FROM sh_index_kline
                        WHERE trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                    """
                    await cursor.execute(query, (start_date, end_date))
                    rows = await cursor.fetchall()

                    result = []
                    for row in rows:
                        vol = _safe_int(row.get("volume"))
                        if 0 < vol < 2_000_000_000:
                            vol *= 100
                        result.append({
                            "date": str(row["trade_date"]),
                            "open": round(_safe_float(row.get("open_price")), 2),
                            "close": round(_safe_float(row.get("close_price")), 2),
                            "high": round(_safe_float(row.get("high_price")), 2),
                            "low": round(_safe_float(row.get("low_price")), 2),
                            "volume": vol,
                            "amount": round(_safe_float(row.get("amount")), 2),
                            "amplitude": round(_safe_float(row.get("amplitude")), 4),
                            "changePct": round(_safe_float(row.get("change_pct")), 4),
                            "changeVal": round(_safe_float(row.get("change_val")), 2),
                            "turnover": round(_safe_float(row.get("turnover")), 4),
                        })
                    return result
        except Exception as e:
            logger.error(f"从数据库读取 K 线数据失败: {e}")
            return []

    # ── 2. 涨停热点板块 ──────────────────────────────────────

    @async_cache(ttl_seconds=30)
    async def get_zt_pool(self, date: str) -> List[Dict[str, Any]]:
        """
        获取涨停热点板块数据
        先查 DB → 无则调 ak.stock_zt_pool_em → 入库(原始格式) → 返回
        """
        ak_date = date.replace("-", "")

        # 先查数据库
        db_data = await self._get_zt_pool_from_db(date)
        if db_data:
            logger.info(f"从数据库获取到 {len(db_data)} 条涨停热点数据 ({date})")
            return db_data

        # 调用 AkShare
        logger.info(f"调用 ak.stock_zt_pool_em: date={ak_date}")
        try:
            df = await self._call_ak(ak.stock_zt_pool_em, date=ak_date, timeout=10.0)
        except asyncio.TimeoutError:
            logger.warning(f"AkShare stock_zt_pool_em 超时: date={ak_date}")
            return []
        except Exception as e:
            logger.error(f"AkShare stock_zt_pool_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"{date} 无涨停热点数据")
            return []

        logger.info(f"获取到 {len(df)} 条涨停热点数据")

        # 入库（原始格式）
        await self._save_zt_pool_to_db(df, date)

        # 返回前端格式
        return self._format_zt_pool_data(df)

    def _format_zt_pool_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将涨停热点 DataFrame 转为前端格式"""
        result = []
        for _, row in df.iterrows():
            result.append({
                "rank": _safe_int(row.get("序号")),
                "code": str(row.get("代码", "") or "").strip(),
                "name": str(row.get("名称", "") or "").strip(),
                "changePct": round(_safe_float(row.get("涨跌幅")), 2),
                "latestPrice": round(_safe_float(row.get("最新价")), 2),
                "amount": round(_safe_float(row.get("成交额")), 2),
                "circulatingValue": round(_safe_float(row.get("流通市值")), 2),
                "totalValue": round(_safe_float(row.get("总市值")), 2),
                "turnoverRate": round(_safe_float(row.get("换手率")), 4),
                "sealAmount": round(_safe_float(row.get("封板资金")), 2),
                "firstSealTime": str(row.get("首次封板时间", "") or "").strip(),
                "lastSealTime": str(row.get("最后封板时间", "") or "").strip(),
                "bombCount": _safe_int(row.get("炸板次数")),
                "ztStat": str(row.get("涨停统计", "") or "").strip(),
                "boardCount": _safe_int(row.get("连板数")),
                "industry": str(row.get("所属行业", "") or "").strip(),
            })
        return result

    async def _save_zt_pool_to_db(self, df: pd.DataFrame, date: str) -> bool:
        """原子替换写入 zt_pool 当日快照（仅交易日写入，先删当日旧快照再插入，防炸板残留与取消后半提交）。"""
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过涨停热点入库")
            return False

        from stock_ai_system.trading_utils import is_trading_day
        try:
            target_dt = datetime.strptime(str(date), "%Y-%m-%d").date()
        except ValueError:
            logger.warning(f"涨停热点跳过非法日期: {date}")
            return False
        if not is_trading_day(target_dt):
            logger.info(f"涨停热点跳过非交易日写入: {date}")
            return False

        deduped: Dict[str, tuple] = {}
        for _, row in df.iterrows():
            code = str(row.get("代码", "") or "").strip()
            if not code:
                continue
            deduped[code] = (
                date,
                _safe_int(row.get("序号")),
                code,
                str(row.get("名称", "") or "").strip(),
                _safe_float(row.get("涨跌幅")),
                _safe_float(row.get("最新价")),
                _safe_float(row.get("成交额")),
                _safe_float(row.get("流通市值")),
                _safe_float(row.get("总市值")),
                _safe_float(row.get("换手率")),
                _safe_float(row.get("封板资金")),
                str(row.get("首次封板时间", "") or "").strip(),
                str(row.get("最后封板时间", "") or "").strip(),
                _safe_int(row.get("炸板次数")),
                str(row.get("涨停统计", "") or "").strip(),
                _safe_int(row.get("连板数")),
                str(row.get("所属行业", "") or "").strip(),
            )
        rows = list(deduped.values())
        if not rows:
            logger.warning(f"涨停热点跳过空快照写入: {date}")
            return False

        sql = """
            INSERT INTO zt_pool
            (trade_date, `rank`, code, name, change_pct, latest_price, amount,
             circulating_value, total_value, turnover_rate, seal_amount,
             first_seal_time, last_seal_time, bomb_count, zt_stat, board_count, industry)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        try:
            async with self.db_manager.pool.acquire() as conn:
                was_autocommit = conn.get_autocommit()
                await conn.autocommit(False)
                tx_open = True
                conn_broken = False
                try:
                    async with conn.cursor() as cursor:
                        await cursor.execute("DELETE FROM zt_pool WHERE trade_date = %s", (date,))
                        await cursor.executemany(sql, rows)
                    await conn.commit()
                    tx_open = False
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
            logger.info(f"涨停热点原子替换入库完成 ({date})，共 {len(rows)} 条")
            return True
        except Exception as e:
            logger.error(f"涨停热点数据入库失败 ({date}): {e}")
            return False

    async def _get_zt_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从数据库读取涨停热点数据"""
        if self.db_manager is None:
            return []

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    query = """
                        SELECT `rank`, code, name, change_pct, latest_price, amount,
                               circulating_value, total_value, turnover_rate, seal_amount,
                               first_seal_time, last_seal_time, bomb_count, zt_stat,
                               board_count, industry
                        FROM zt_pool
                        WHERE trade_date = %s
                        ORDER BY `rank` ASC
                    """
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()

                    result = []
                    for row in rows:
                        result.append({
                            "rank": _safe_int(row.get("rank")),
                            "code": str(row.get("code", "") or ""),
                            "name": str(row.get("name", "") or ""),
                            "changePct": round(_safe_float(row.get("change_pct")), 2),
                            "latestPrice": round(_safe_float(row.get("latest_price")), 2),
                            "amount": round(_safe_float(row.get("amount")), 2),
                            "circulatingValue": round(_safe_float(row.get("circulating_value")), 2),
                            "totalValue": round(_safe_float(row.get("total_value")), 2),
                            "turnoverRate": round(_safe_float(row.get("turnover_rate")), 4),
                            "sealAmount": round(_safe_float(row.get("seal_amount")), 2),
                            "firstSealTime": str(row.get("first_seal_time", "") or ""),
                            "lastSealTime": str(row.get("last_seal_time", "") or ""),
                            "bombCount": _safe_int(row.get("bomb_count")),
                            "ztStat": str(row.get("zt_stat", "") or ""),
                            "boardCount": _safe_int(row.get("board_count")),
                            "industry": str(row.get("industry", "") or ""),
                        })
                    return result
        except Exception as e:
            logger.error(f"从数据库读取涨停热点数据失败: {e}")
            return []

    # ── 2.5 跌停热点板块 ──────────────────────────────────────
    async def get_dt_pool(self, date: str) -> List[Dict[str, Any]]:
        """
        获取跌停热点板块数据
        先查 DB → 无则调 ak.stock_zt_pool_dtgc_em → 入库(原始格式) → 返回
        """
        ak_date = date.replace("-", "")

        # 先查数据库
        db_data = await self._get_dt_pool_from_db(date)
        if db_data:
            logger.info(f"从数据库获取到 {len(db_data)} 条跌停热点数据 ({date})")
            return db_data

        # 调用 AkShare
        try:
            logger.info(f"调用 ak.stock_zt_pool_dtgc_em: date={ak_date}")
            df = await self._call_ak(ak.stock_zt_pool_dtgc_em, date=ak_date, timeout=10.0)
        except asyncio.TimeoutError:
            logger.warning(f"调用 ak.stock_zt_pool_dtgc_em 超时: date={ak_date}")
            return []
        except Exception as e:
            logger.error(f"调用 ak.stock_zt_pool_dtgc_em 失败: {e}")
            return []

        if df is None or df.empty:
            logger.info(f"今日({date}) 无跌停数据")
            return []

        # 异步存入数据库
        await self._save_dt_pool_to_db(df, date)

        # 这里不需要特意转为前端格式，因为主业务仅统计 count，或者你可以编写一个类似的 _format_dt_pool_data
        return df.to_dict(orient="records")

    async def _save_dt_pool_to_db(self, df: pd.DataFrame, date: str):
        """保存跌停热点原始数据到 dt_pool 表"""
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过跌停热点入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO dt_pool
                        (trade_date, `rank`, code, name, change_pct, latest_price, amount,
                         circulating_value, total_value, turnover_rate, seal_amount,
                         first_seal_time, last_seal_time, bomb_count, zt_stat, board_count, industry)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        change_pct=VALUES(change_pct), latest_price=VALUES(latest_price),
                        amount=VALUES(amount), circulating_value=VALUES(circulating_value),
                        total_value=VALUES(total_value), turnover_rate=VALUES(turnover_rate),
                        seal_amount=VALUES(seal_amount), first_seal_time=VALUES(first_seal_time),
                        last_seal_time=VALUES(last_seal_time), bomb_count=VALUES(bomb_count),
                        zt_stat=VALUES(zt_stat), board_count=VALUES(board_count),
                        industry=VALUES(industry)
                    """
                    for _, row in df.iterrows():
                        await cursor.execute(sql, (
                            date,
                            _safe_int(row.get("序号")),
                            str(row.get("代码", "") or "").strip(),
                            str(row.get("名称", "") or "").strip(),
                            _safe_float(row.get("涨跌幅")),
                            _safe_float(row.get("最新价")),
                            _safe_float(row.get("成交额")),
                            _safe_float(row.get("流通市值")),
                            _safe_float(row.get("总市值")),
                            _safe_float(row.get("换手率")),
                            _safe_float(row.get("封板资金")),
                            str(row.get("首次封板时间", "") or "").strip() if "首次封板时间" in row else "",
                            str(row.get("最后封板时间", "") or "").strip(),
                            _safe_int(row.get("开板次数")) if "开板次数" in row else 0,
                            str(row.get("跌停统计", "") or "").strip() if "跌停统计" in row else "",
                            _safe_int(row.get("连续跌停")) if "连续跌停" in row else 0,
                            str(row.get("所属行业", "") or "").strip()
                        ))
                    await conn.commit()
            logger.info(f"保存了 {len(df)} 条跌停热点到 dt_pool ({date})")
        except Exception as e:
            logger.error(f"跌停热点数据入库失败: {e}")

    async def _get_dt_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从数据库读取跌停热点数据"""
        if self.db_manager is None:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    query = "SELECT code, name FROM dt_pool WHERE trade_date = %s"
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()
                    return rows
        except Exception as e:
            logger.error(f"从数据库读取跌停热点数据失败: {e}")
            return []

    # ── 2.6 炸板池 ──────────────────────────────────────────
    async def get_zb_pool(self, date: str) -> List[Dict[str, Any]]:
        """
        获取炸板池数据
        先查 DB → 无则调 ak.stock_zt_pool_zbgc_em → 入库 → 返回
        """
        ak_date = date.replace("-", "")

        # 先查数据库
        db_data = await self._get_zb_pool_from_db(date)
        if db_data:
            logger.info(f"从数据库获取到 {len(db_data)} 条炸板数据 ({date})")
            return db_data

        # 调用 AkShare
        try:
            logger.info(f"调用 ak.stock_zt_pool_zbgc_em: date={ak_date}")
            df = await self._call_ak(ak.stock_zt_pool_zbgc_em, date=ak_date, timeout=10.0)
        except asyncio.TimeoutError:
            logger.warning(f"调用 ak.stock_zt_pool_zbgc_em 超时: date={ak_date}")
            return []
        except Exception as e:
            logger.error(f"调用 ak.stock_zt_pool_zbgc_em 失败: {e}")
            return []

        if df is None or df.empty:
            logger.info(f"今日({date}) 无炸板数据")
            return []

        # 异步存入数据库
        await self._save_zb_pool_to_db(df, date)
        return df.to_dict(orient="records")

    async def _save_zb_pool_to_db(self, df, date: str):
        """保存炸板池原始数据到 zb_pool 表"""
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过炸板池入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    # 确保表存在
                    await cursor.execute("""
                        CREATE TABLE IF NOT EXISTS zb_pool (
                            id BIGINT AUTO_INCREMENT PRIMARY KEY,
                            trade_date DATE NOT NULL,
                            code VARCHAR(10) NOT NULL,
                            name VARCHAR(20) DEFAULT '',
                            change_pct DECIMAL(10,2) DEFAULT 0,
                            latest_price DECIMAL(10,2) DEFAULT 0,
                            amount DECIMAL(20,2) DEFAULT 0,
                            turnover_rate DECIMAL(10,2) DEFAULT 0,
                            first_seal_time VARCHAR(20) DEFAULT '',
                            last_seal_time VARCHAR(20) DEFAULT '',
                            bomb_count INT DEFAULT 0,
                            industry VARCHAR(50) DEFAULT '',
                            UNIQUE KEY uk_date_code (trade_date, code)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """)
                    sql = """
                        INSERT INTO zb_pool
                        (trade_date, code, name, change_pct, latest_price, amount,
                         turnover_rate, first_seal_time, last_seal_time, bomb_count, industry)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        change_pct=VALUES(change_pct), latest_price=VALUES(latest_price),
                        amount=VALUES(amount), turnover_rate=VALUES(turnover_rate),
                        first_seal_time=VALUES(first_seal_time), last_seal_time=VALUES(last_seal_time),
                        bomb_count=VALUES(bomb_count), industry=VALUES(industry)
                    """
                    for _, row in df.iterrows():
                        await cursor.execute(sql, (
                            date,
                            str(row.get("代码", "") or "").strip(),
                            str(row.get("名称", "") or "").strip(),
                            _safe_float(row.get("涨跌幅")),
                            _safe_float(row.get("最新价")),
                            _safe_float(row.get("成交额")),
                            _safe_float(row.get("换手率")),
                            str(row.get("首次封板时间", "") or "").strip() if "首次封板时间" in row else "",
                            str(row.get("最后封板时间", "") or "").strip() if "最后封板时间" in row else "",
                            _safe_int(row.get("开板次数")) if "开板次数" in row else 0,
                            str(row.get("所属行业", "") or "").strip(),
                        ))
                    await conn.commit()
            logger.info(f"保存了 {len(df)} 条炸板数据到 zb_pool ({date})")
        except Exception as e:
            logger.error(f"炸板池数据入库失败: {e}")

    async def _get_zb_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从数据库读取炸板池数据"""
        if self.db_manager is None:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    query = "SELECT code, name FROM zb_pool WHERE trade_date = %s"
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()
                    return rows
        except Exception as e:
            logger.error(f"从数据库读取炸板池数据失败: {e}")
            return []

    # ── 3. 实时行情 ─────────────────────────────────────────

    @async_cache(ttl_seconds=20)
    async def get_realtime_spot(self) -> Optional[Dict[str, Any]]:
        """
        获取上证指数实时行情
        使用 ak.stock_zh_index_spot_sina()，只取 "上证指数" (sh000001)
        先查 DB（当日缓存）→ 无则调接口 → 入库 → 返回
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # 先查数据库当日缓存
        db_data = await self._get_realtime_from_db(today)
        if db_data:
            logger.info(f"从数据库获取到 {today} 的实时行情")
            return db_data

        # 调用 AkShare
        logger.info("调用 ak.stock_zh_index_spot_sina()")
        try:
            df = await self._call_ak(ak.stock_zh_index_spot_sina, timeout=10.0)
        except asyncio.TimeoutError:
            logger.warning("AkShare stock_zh_index_spot_sina 超时")
            return None
        except Exception as e:
            logger.error(f"AkShare stock_zh_index_spot_sina 调用失败: {e}")
            return None

        if df is None or df.empty:
            logger.warning("stock_zh_index_spot_sina 返回空数据")
            return None

        # 筛选 sh000001
        target = df[df["代码"] == "sh000001"]
        if target.empty:
            logger.warning("未找到 sh000001 的实时行情")
            return None

        row = target.iloc[0]
        spot_data = {
            "code": "sh000001",
            "name": str(row.get("名称", "上证指数") or "上证指数"),
            "latestPrice": round(_safe_float(row.get("最新价")), 2),
            "changeVal": round(_safe_float(row.get("涨跌额")), 2),
            "changePct": round(_safe_float(row.get("涨跌幅")), 4),
            "prevClose": round(_safe_float(row.get("昨收")), 2),
            "open": round(_safe_float(row.get("今开")), 2),
            "high": round(_safe_float(row.get("最高")), 2),
            "low": round(_safe_float(row.get("最低")), 2),
            "volume": _safe_int(row.get("成交量")),
            "amount": round(_safe_float(row.get("成交额")), 2),
        }

        # 入库
        await self._save_realtime_to_db(today, spot_data)

        return spot_data

    async def _save_realtime_to_db(self, date: str, data: Dict[str, Any]):
        """保存实时行情到 sh_index_realtime 表"""
        if self.db_manager is None:
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    sql = """
                        INSERT INTO sh_index_realtime
                        (trade_date, code, name, latest_price, change_val, change_pct,
                         prev_close, open_price, high_price, low_price, volume, amount)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        latest_price=VALUES(latest_price), change_val=VALUES(change_val),
                        change_pct=VALUES(change_pct), prev_close=VALUES(prev_close),
                        open_price=VALUES(open_price), high_price=VALUES(high_price),
                        low_price=VALUES(low_price), volume=VALUES(volume), amount=VALUES(amount)
                    """

                    await cursor.execute(sql, (
                        date,
                        data["code"],
                        data["name"],
                        data["latestPrice"],
                        data["changeVal"],
                        data["changePct"],
                        data["prevClose"],
                        data["open"],
                        data["high"],
                        data["low"],
                        data["volume"],
                        data["amount"],
                    ))

                    await conn.commit()
                    logger.info(f"实时行情入库完成: {date}")
        except Exception as e:
            logger.error(f"实时行情入库失败: {e}")

    async def _get_realtime_from_db(self, date: str) -> Optional[Dict[str, Any]]:
        """从数据库读取实时行情"""
        if self.db_manager is None:
            return None

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    query = """
                        SELECT code, name, latest_price, change_val, change_pct,
                               prev_close, open_price, high_price, low_price, volume, amount
                        FROM sh_index_realtime
                        WHERE trade_date = %s
                        LIMIT 1
                    """
                    await cursor.execute(query, (date,))
                    row = await cursor.fetchone()

                    if not row:
                        return None

                    return {
                        "code": str(row.get("code", "")) or "",
                        "name": str(row.get("name", "")) or "",
                        "latestPrice": round(_safe_float(row.get("latest_price")), 2),
                        "changeVal": round(_safe_float(row.get("change_val")), 2),
                        "changePct": round(_safe_float(row.get("change_pct")), 4),
                        "prevClose": round(_safe_float(row.get("prev_close")), 2),
                        "open": round(_safe_float(row.get("open_price")), 2),
                        "high": round(_safe_float(row.get("high_price")), 2),
                        "low": round(_safe_float(row.get("low_price")), 2),
                        "volume": _safe_int(row.get("volume")),
                        "amount": round(_safe_float(row.get("amount")), 2),
                    }
        except Exception as e:
            logger.error(f"从数据库读取实时行情失败: {e}")
            return None

    async def get_topbar_indices(self) -> List[Dict[str, Any]]:
        """获取顶部导航栏核心指数（A/H/美股混合数据源）。"""
        from core.cache_utils import dashboard_cache
        try:
            from xtquant import xtdata
        except ImportError:
            xtdata = None
        import asyncio
        import akshare as ak
        
        # 版本号避免发布后继续命中只包含 A/H 股指数的旧缓存。
        cache_key = "topbar_indices_v3_60s"
        cached = dashboard_cache.get(cache_key)
        if cached:
            return cached

        qmt_codes = {
            '000001.SH': '上证指数',
            '399001.SZ': '深证成指',
            '399006.SZ': '创业板指',
            '000016.SH': '上证50',
            '000300.SH': '沪深300',
            '000688.SH': '科创50',
            '899050.BJ': '北证50'
        }
        
        async def fetch_qmt():
            codes = list(qmt_codes.keys())
            from services.qmt_service import QMTService
            qmt_service_instance = QMTService()
            
            try:
                # 统一调用 qmt_service_instance 获取 full_tick（自动处理本地/远程架构）
                ticks = await qmt_service_instance.get_full_tick(codes)
                if not ticks:
                    logger.warning("获取核心指数 full_tick 返回为空")
                    
                res = []
                for code, name in qmt_codes.items():
                    tick = ticks.get(code, {})
                    last = _safe_float(tick.get("lastPrice", 0))
                    pre = _safe_float(tick.get("lastClose", 0))
                    change_val = last - pre if pre > 0 else 0
                    change_pct = (change_val / pre * 100) if pre > 0 else 0
                    res.append({
                        "name": name,
                        "price": round(last, 2),
                        "change": round(change_val, 2),
                        "changePct": round(change_pct, 2)
                    })
                return res
            except Exception as e:
                logger.error(f"通过QMT服务获取核心指数失败: {e}")
                return [{"name": name, "price": 0, "change": 0, "changePct": 0} for name in qmt_codes.values()]

        async def fetch_sina_hk():
            targets = ("恒生指数", "恒生科技指数")
            try:
                df = await asyncio.wait_for(
                    asyncio.to_thread(ak.stock_hk_index_spot_sina),
                    timeout=10,
                )
                result = []
                for name in targets:
                    target = df[df["名称"] == name]
                    if target.empty:
                        result.append({"name": name, "price": 0, "change": 0, "changePct": 0})
                        continue
                    row = target.iloc[0]
                    result.append({
                        "name": name,
                        "price": round(_safe_float(row.get("最新价", 0)), 2),
                        "change": round(_safe_float(row.get("涨跌额", 0)), 2),
                        "changePct": round(_safe_float(row.get("涨跌幅", 0)), 2)
                    })
                return result
            except Exception as e:
                logger.error(f"Sina获取港股指数失败: {e}")
            return [{"name": name, "price": 0, "change": 0, "changePct": 0} for name in targets]

        async def fetch_global_indices():
            """从新浪实时行情接口提取欧美、日韩主要指数。"""
            targets = (
                ("gb_dji", "道琼斯", "gb"),
                ("gb_ixic", "纳斯达克", "gb"),
                ("gb_inx", "标普500", "gb"),
                ("b_FTSE", "英国富时100", "brief"),
                ("b_NKY", "日经225", "brief"),
                ("b_KOSPI", "韩国KOSPI", "brief"),
            )
            empty_result = [
                {"name": name, "price": 0, "change": 0, "changePct": 0}
                for _, name, _ in targets
            ]
            try:
                import httpx
                async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                    response = await client.get(
                        "https://hq.sinajs.cn/list=" + ",".join(code for code, _, _ in targets),
                        headers={"Referer": "https://finance.sina.com.cn/"},
                    )
                    response.raise_for_status()

                payload = response.content.decode("gb18030", errors="ignore")
                rows_by_code = {
                    code: values.split(",")
                    for code, values in re.findall(
                        r'var hq_str_([^=]+)="([^"]*)";',
                        payload,
                    )
                }
                result = []
                for code, name, row_type in targets:
                    row = rows_by_code.get(code, [])
                    if len(row) < 4:
                        result.append({"name": name, "price": 0, "change": 0, "changePct": 0})
                        continue
                    if row_type == "gb":
                        price, change, change_pct = row[1], row[4], row[2]
                    else:
                        price, change, change_pct = row[1], row[2], row[3]
                    result.append({
                        "name": name,
                        "price": round(_safe_float(price), 2),
                        "change": round(_safe_float(change), 2),
                        "changePct": round(_safe_float(change_pct), 2),
                    })
                return result
            except Exception as e:
                logger.error(f"新浪获取全球指数失败: {e}")
                return empty_result

        async def fetch_micro_cap():
            if not self.db_manager:
                return {"name": "微盘股", "price": 0, "change": 0, "changePct": 0}
            try:
                # 复用同花顺热点板块落库的数据，直接读最新一条微盘股
                async with self.db_manager.pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        query = """
                            SELECT change_pct, board_index FROM concept_board_daily 
                            WHERE sector_name = '微盘股' 
                            ORDER BY trade_date DESC LIMIT 1
                        """
                        await cursor.execute(query)
                        row = await cursor.fetchone()
                        if row:
                            price = _safe_float(row.get("board_index", 0))
                            change_pct = _safe_float(row.get("change_pct", 0))
                            
                            denominator = 1 + (change_pct / 100)
                            pre_close = price / denominator if denominator != 0 else price
                            change = price - pre_close
                            
                            return {
                                "name": "微盘股",
                                "price": round(price, 2),
                                "change": round(change, 2),
                                "changePct": round(change_pct, 2)
                            }
            except Exception as e:
                logger.error(f"数据库获取微盘股失败: {e}")
            return {"name": "微盘股", "price": 0, "change": 0, "changePct": 0}

        # 异步并发执行核心获取任务（暂时移出 fetch_micro_cap，减少数据库I/O并隐藏不准确的微盘股指标）
        qmt_res, hk_res, global_res = await asyncio.gather(
            fetch_qmt(),
            fetch_sina_hk(),
            fetch_global_indices(),
        )

        final_indices = []
        final_indices.extend(qmt_res)
        global_by_name = {item["name"]: item for item in [*hk_res, *global_res]}
        for name in (
            "道琼斯", "纳斯达克", "标普500", "英国富时100",
            "恒生指数", "恒生科技指数", "日经225", "韩国KOSPI",
        ):
            final_indices.append(global_by_name.get(
                name,
                {"name": name, "price": 0, "change": 0, "changePct": 0},
            ))
        # 若后续重新接入实时行情源启用微盘股，执行: final_indices.append(micro_res)

        # 写入 60 秒强缓存
        dashboard_cache.set(cache_key, final_indices, ttl_seconds=60)
        return final_indices

    # ── 4. 组合数据 ─────────────────────────────────────────

    async def get_full_data(
        self,
        start_date: str,
        end_date: str,
        zt_date: Optional[str] = None,
        keyword: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取 K 线页面完整数据（默认上证指数，支持 keyword 搜索个股）"""
        resolved = await self._resolve_keyword(keyword)
        if resolved is None:
            return {"kline": [], "spot": None, "ztPool": [],
                    "summary": {"latestClose": 0, "changeVal": 0, "changePct": 0, "totalDays": 0},
                    "symbol": None, "symbolName": (keyword or "").strip(), "symbolType": None}

        # K 线 + 实时行情并行拉取
        if resolved["use_index_api"]:
            kline_data, spot_data = await asyncio.gather(
                self.get_kline_history(start_date, end_date),
                self.get_realtime_spot(),
            )
        else:
            kline_data = await self.get_stock_kline_history(resolved["code"], start_date, end_date)
            spot_data = None

        # 涨停热点（默认 end_date）
        zt_pool = await self.get_zt_pool(zt_date or end_date)

        # 内联构建摘要
        total_days = len(kline_data)
        if spot_data:
            latest_close, change_val, change_pct = spot_data.get("latestPrice", 0), spot_data.get("changeVal", 0), spot_data.get("changePct", 0)
        elif kline_data:
            latest = kline_data[-1]
            latest_close, change_val, change_pct = latest.get("close", 0), latest.get("changeVal", 0), latest.get("changePct", 0)
        else:
            latest_close = change_val = change_pct = 0

        return {
            "kline": kline_data, "spot": spot_data, "ztPool": zt_pool,
            "summary": {"latestClose": latest_close, "changeVal": change_val, "changePct": change_pct, "totalDays": total_days},
            "symbol": resolved["code"], "symbolName": resolved["name"], "symbolType": resolved["type"],
        }

    async def get_avg_price_kline(self, months: int = 3) -> list:
        """获取A股平均股价(gn0100007 / 800005)日K线，融合历史数据与新浪接口 gn0100007 权威数据"""
        from datetime import datetime, timedelta
        import akshare as ak
        logger.info(f"获取 A股平均股价日K线: {months} 个月 (优先 gn0100007 融合补齐)")
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=months * 31)).strftime("%Y-%m-%d")
        db = self.db_manager

        data_map: Dict[str, Dict[str, Any]] = {}

        # 1. 先从数据库读取历史 3 个月基底数据
        if db:
            try:
                db_rows = await db.get_stock_kline_daily("800005", start, end)
                for r in db_rows:
                    d_str = r.get("date", "")
                    if not d_str:
                        continue
                    v = int(r.get("volume", 0) or 0)
                    # 单位统一为“股”：若数据库历史数据量级为手（< 200亿），自动乘 100 换算为股
                    if 0 < v < 20_000_000_000:
                        v = v * 100
                    data_map[d_str] = {
                        "date": d_str,
                        "open": str(r.get("open", 0)),
                        "close": str(r.get("close", 0)),
                        "high": str(r.get("high", 0)),
                        "low": str(r.get("low", 0)),
                        "vol": v,
                        "volume": v,
                        "amt": int(r.get("amount", 0) or 0),
                    }
            except Exception as e:
                logger.warning(f"从数据库读取 800005 历史数据失败: {e}")

        # 2. 优先调用新浪接口 gn0100007，覆盖并更新最新权威数据
        try:
            df = await self._call_ak(ak.stock_zh_index_daily, symbol="gn0100007", timeout=10.0)
            if df is not None and not df.empty:
                df["date_str"] = df["date"].astype(str).str.split(" ").str[0]
                rows_for_db = []
                prev_close = None
                for _, r in df.iterrows():
                    d_str = str(r["date_str"])
                    o = round(float(r.get("open", 0) or 0), 2)
                    c = round(float(r.get("close", 0) or 0), 2)
                    h = round(float(r.get("high", 0) or 0), 2)
                    l = round(float(r.get("low", 0) or 0), 2)
                    v = int(float(r.get("volume", 0) or 0))
                    if 0 < v < 20_000_000_000:
                        v = v * 100

                    chg_val = round(c - prev_close, 4) if prev_close else 0
                    chg_pct = round((c - prev_close) / prev_close * 100, 4) if prev_close and prev_close > 0 else 0
                    prev_close = c

                    data_map[d_str] = {
                        "date": d_str,
                        "open": str(o),
                        "close": str(c),
                        "high": str(h),
                        "low": str(l),
                        "vol": v,
                        "volume": v,
                        "amt": 0,
                    }
                    rows_for_db.append({
                        "date": d_str,
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "volume": v,
                        "amount": 0.0,
                        "changePct": chg_pct,
                        "changeVal": chg_val,
                    })

                # 异步覆盖落库 800005，确保数据库数据被准确覆盖并逐渐丰富历史
                if db and rows_for_db:
                    asyncio.create_task(db.save_stock_kline_daily_batch("800005", rows_for_db))
        except Exception as e:
            logger.warning(f"调用 ak.stock_zh_index_daily(symbol='gn0100007') 失败: {e}")

        # 3. 按日期排序并过滤返回
        if data_map:
            sorted_dates = sorted(data_map.keys())
            results = [data_map[d] for d in sorted_dates if (not start or d >= start) and (not end or d <= end)]
            return results

        return []

    @staticmethod
    def _normalize_index_kline_volumes(rows: List[Dict[str, Any]]) -> None:
        """统一归一化指数 K 线成交量（手）并修复两类历史混写异常：
        1. 腾讯 stock_zh_index_daily_tx 曾将成交量(手)写入 amount 列、volume=0。
        2. 东财历史降级批次曾将百手/万股写入 volume 列（导致隐含均价 amt/(vol*100) > 500 元/股）。
        """
        for r in rows:
            vol = _safe_float(r.get("volume"))
            amt = _safe_float(r.get("amount"))
            if vol <= 0 and amt > 0:
                r["volume"] = int(round(amt))
                r["amount"] = 0.0
                continue
            if vol > 0 and amt > 0:
                implied_price = amt / (vol * 100.0)
                if implied_price > 500.0:
                    r["volume"] = int(round(vol * 100.0))

    async def get_index_kline(self, code: str, months: int = 3) -> list:
        """获取指定指数日K线（通用），用于指数周期页面"""
        if code in ("800005", "gn0100007"):
            return await self.get_avg_price_kline(months=months)

        from datetime import datetime, timedelta
        logger.info(f"获取指数日K线: code={code}, months={months}")
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=months * 31)).strftime("%Y-%m-%d")
        db = self.db_manager
        if not db:
            return []
        rows = await db.get_stock_kline_daily(code, start, end)
        self._normalize_index_kline_volumes(rows)
        return [{
            "date": r.get("date", ""),
            "open": str(r.get("open", 0)),
            "close": str(r.get("close", 0)),
            "high": str(r.get("high", 0)),
            "low": str(r.get("low", 0)),
            "vol": int(r.get("volume") or 0),
            "volume": int(r.get("volume") or 0),
            "amt": float(r.get("amount", 0) or 0),
        } for r in rows]


sh_index_service = ShIndexService()
