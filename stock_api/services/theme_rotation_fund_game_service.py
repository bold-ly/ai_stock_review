"""
板块资金博弈 — 分时拉取、缓存、图表组装
"""
import asyncio
import logging
import os
import sys
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if stock_ai_system_path not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.eastmoney_api import (
    fetch_board_intraday_fund_flow,
    fetch_board_intraday_kline,
)
from core.concept_display_filter import is_displayable_theme_concept

logger = logging.getLogger(__name__)

TOP_N = 10
METRIC_KLINE = {"强度", "涨幅", "成交额"}
METRIC_FUND = {"主力净额", "300W大单净额"}
VALID_METRICS = METRIC_KLINE | METRIC_FUND

Y_AXIS_LABELS = {
    "强度": "相对涨跌(%)",
    "涨幅": "涨幅(%)",
    "成交额": "相对变化(%)",
    "主力净额": "较首点增减",
    "300W大单净额": "较首点增减",
}

# 绝对值量级差异大，需转为相对首点变化后再对比展示
REBASE_PCT_METRICS = {"强度", "成交额"}
REBASE_DELTA_METRICS = {"主力净额", "300W大单净额"}


class ThemeRotationFundGameService:
    def __init__(self):
        self._refresh_lock = asyncio.Lock()

    @property
    def db(self):
        return get_async_db()

    async def _resolve_trade_date(self, trade_date: Optional[str] = None) -> Optional[date]:
        if trade_date:
            try:
                return datetime.strptime(trade_date, "%Y-%m-%d").date()
            except ValueError:
                return None
        dates = await self.db.get_concept_board_dates(limit=1)
        if dates:
            return datetime.strptime(dates[0], "%Y-%m-%d").date()
        return date.today()

    async def _get_top_boards(self, trade_date: date) -> List[Dict[str, Any]]:
        items = await self.db.get_concept_board_daily(trade_date=trade_date, window="今日", limit=500)
        if not items:
            return []
        sorted_items = sorted(items, key=lambda x: float(x.get("changePct", 0)), reverse=True)
        filtered = [
            item for item in sorted_items
            if is_displayable_theme_concept(str(item.get("sectorName", "")))
        ]
        top = filtered[:TOP_N]
        for i, item in enumerate(top):
            item["rank"] = i + 1
        return top

    async def _load_or_fetch_bars(
        self,
        trade_date: date,
        board_code: str,
        sector_name: str,
        data_type: str,
        force_refresh: bool = False,
    ) -> List[dict]:
        if not force_refresh:
            cached = await self.db.get_board_intraday_cache(trade_date, board_code, data_type)
            if cached:
                return cached

        dt_str = trade_date.strftime("%Y-%m-%d")
        bars: List[dict] = []
        try:
            if data_type == "kline":
                bars = await fetch_board_intraday_kline(board_code, dt_str)
            else:
                bars = await fetch_board_intraday_fund_flow(board_code, dt_str)
        except Exception as e:
            logger.warning(
                f"拉取板块分时失败 {sector_name}/{data_type} ({trade_date}): {e}"
            )

        if bars:
            await self.db.save_board_intraday_cache(
                trade_date, board_code, sector_name, data_type, bars
            )
            return bars

        cached = await self.db.get_board_intraday_cache(trade_date, board_code, data_type)
        return cached or []

    def _extract_value(self, bar: dict, metric: str) -> Optional[float]:
        if metric == "强度":
            return float(bar.get("close", 0) or 0)
        if metric == "涨幅":
            return float(bar.get("pct", 0) or 0)
        if metric == "成交额":
            return float(bar.get("amount", 0) or 0)
        if metric == "主力净额":
            return float(bar.get("mainNet", 0) or 0)
        if metric == "300W大单净额":
            return float(bar.get("bigNet", 0) or 0)
        return None

    @staticmethod
    def _transform_series_for_display(
        values: List[Optional[float]], metric: str
    ) -> List[Optional[float]]:
        """
        多板块同图对比时，将绝对值序列转为相对首点变化，
        避免板块指数/成交额量级差异导致 Y 轴过大、曲线被压扁。
        """
        if metric == "涨幅":
            return values

        first: Optional[float] = None
        for v in values:
            if v is None:
                continue
            if metric in REBASE_PCT_METRICS and v == 0:
                continue
            first = float(v)
            break
        if first is None:
            return values

        if metric in REBASE_PCT_METRICS:
            return [
                None if v is None else round((float(v) / first - 1) * 100, 3)
                for v in values
            ]

        if metric in REBASE_DELTA_METRICS:
            return [
                None if v is None else round(float(v) - first, 2)
                for v in values
            ]

        return values

    def _build_chart(
        self,
        boards: List[Dict[str, Any]],
        bars_map: Dict[str, List[dict]],
        metric: str,
    ) -> Dict[str, Any]:
        # 统一时间轴
        time_set = set()
        for bars in bars_map.values():
            for b in bars:
                t = b.get("time")
                if t:
                    time_set.add(t)
        times = sorted(time_set)

        series_data: Dict[str, List[Optional[float]]] = {}
        sort_scores: List[Tuple[str, float]] = []

        for board in boards:
            name = board.get("sectorName", "")
            code = board.get("sectorCode", "")
            bars = bars_map.get(code, [])
            by_time = {b.get("time"): b for b in bars if b.get("time")}
            values = []
            last_val = 0.0
            for t in times:
                bar = by_time.get(t)
                if bar is not None:
                    v = self._extract_value(bar, metric)
                    if v is not None:
                        last_val = v
                values.append(last_val if times else None)
            values = self._transform_series_for_display(values, metric)
            series_data[name] = values
            last_score = next((v for v in reversed(values) if v is not None), 0.0)
            sort_scores.append((name, last_score))

        sort_scores.sort(key=lambda x: x[1], reverse=True)
        sectors = [n for n, _ in sort_scores]

        return {
            "times": times,
            "seriesData": {k: series_data[k] for k in sectors if k in series_data},
            "sectors": sectors,
            "pointCount": len(times),
            "yAxisName": Y_AXIS_LABELS.get(metric, metric),
        }

    async def refresh_for_date(
        self, trade_date: date, force_refresh: bool = False
    ) -> Dict[str, int]:
        """拉取并缓存指定交易日 Top10 板块分时数据"""
        boards = await self._get_top_boards(trade_date)
        if not boards:
            logger.warning(f"[资金博弈] {trade_date} 无板块日快照，跳过")
            return {"boards": 0, "kline": 0, "fund_flow": 0}

        sem = asyncio.Semaphore(5)
        stats = {"boards": len(boards), "kline": 0, "fund_flow": 0}

        async def _one(board: dict):
            code = board.get("sectorCode", "")
            name = board.get("sectorName", "")
            if not code:
                return
            async with sem:
                k_bars = await self._load_or_fetch_bars(
                    trade_date, code, name, "kline", force_refresh=force_refresh
                )
                if k_bars:
                    stats["kline"] += 1
                f_bars = await self._load_or_fetch_bars(
                    trade_date, code, name, "fund_flow", force_refresh=force_refresh
                )
                if f_bars:
                    stats["fund_flow"] += 1

        await asyncio.gather(*[_one(b) for b in boards], return_exceptions=True)
        logger.info(
            f"[资金博弈] {trade_date} 缓存刷新: boards={stats['boards']}, "
            f"kline={stats['kline']}, fund_flow={stats['fund_flow']}"
        )
        return stats

    async def refresh_recent(self, days: int = 10, force_refresh: bool = False) -> None:
        """回填最近 N 个有 concept_board_daily 的交易日"""
        dates = await self.db.get_concept_board_dates(limit=days)
        if not dates:
            return
        for dt_str in reversed(dates):
            td = datetime.strptime(dt_str, "%Y-%m-%d").date()
            await self.refresh_for_date(td, force_refresh=force_refresh)

    async def get_fund_game(
        self,
        metric: str = "强度",
        trade_date: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        metric = metric if metric in VALID_METRICS else "强度"
        td = await self._resolve_trade_date(trade_date)
        if not td:
            return {
                "times": [],
                "seriesData": {},
                "sectors": [],
                "tradeDate": "",
                "metric": metric,
                "pointCount": 0,
                "yAxisName": Y_AXIS_LABELS.get(metric, metric),
                "isMock": False,
            }

        boards = await self._get_top_boards(td)
        if not boards:
            return {
                "times": [],
                "seriesData": {},
                "sectors": [],
                "tradeDate": td.strftime("%Y-%m-%d"),
                "metric": metric,
                "pointCount": 0,
                "yAxisName": Y_AXIS_LABELS.get(metric, metric),
                "isMock": False,
            }

        data_type = "kline" if metric in METRIC_KLINE else "fund_flow"
        bars_map: Dict[str, List[dict]] = {}

        async def _load_board_bars(board: Dict[str, Any]) -> Tuple[str, List[dict]]:
            code = str(board.get("sectorCode", "") or "")
            name = str(board.get("sectorName", "") or "")
            if not code:
                return "", []
            bars = await self._load_or_fetch_bars(
                td, code, name, data_type, force_refresh=force_refresh
            )
            return code, bars

        results = await asyncio.gather(
            *[_load_board_bars(board) for board in boards],
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"加载板块分时失败: {result}")
                continue
            code, bars = result
            if code:
                bars_map[code] = bars

        chart = self._build_chart(boards, bars_map, metric)
        chart["tradeDate"] = td.strftime("%Y-%m-%d")
        chart["metric"] = metric
        chart["isMock"] = False
        return chart

    async def run_scheduled_refresh(self, force: bool = False, backfill_days: int = 10) -> None:
        async with self._refresh_lock:
            today = date.today()
            if force or _is_trading_window():
                await self.refresh_for_date(today, force_refresh=force)
            await self.refresh_recent(days=backfill_days, force_refresh=False)


def _is_trading_window() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return 565 <= minutes <= 905


# 供 scheduler / main 调用
_fund_game_service: Optional[ThemeRotationFundGameService] = None


def get_fund_game_service() -> ThemeRotationFundGameService:
    global _fund_game_service
    if _fund_game_service is None:
        _fund_game_service = ThemeRotationFundGameService()
    return _fund_game_service
