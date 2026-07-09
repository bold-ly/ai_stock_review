"""
精选板块轮动 — 服务层
优先读取 concept_board_daily / board_leader_stocks；
成交额优先库内字段，缺失时回退东财 f6；大单净额取分钟资金流 bigNet。
"""
import asyncio
import logging
import os
import sys
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if stock_ai_system_path not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db
from core.concept_display_filter import is_displayable_theme_concept

logger = logging.getLogger(__name__)

RANK_LABELS = ["一", "二", "三", "四", "五"]


def _parse_days(date_range: str) -> int:
    if not date_range or date_range in ("最新日期", "1日"):
        return 1
    s = str(date_range).replace("日", "").strip()
    try:
        return max(1, min(int(s), 60))
    except ValueError:
        return 10


def _format_signed_pct(val: float) -> str:
    v = float(val or 0)
    return f"{v:+.2f}%" if v > 0 else f"{v:.2f}%"


def _format_money_flow_yi(val: float) -> str:
    """net_money_flow 单位：元 → 亿"""
    yi = float(val or 0) / 1e8
    return f"{yi:+.2f}亿" if yi > 0 else f"{yi:.2f}亿"


def _format_turnover_yi(val: float) -> str:
    """turnover 单位：亿元"""
    v = float(val or 0)
    if v <= 0:
        return "--"
    return f"{v:.2f}亿"


def _format_board_index(val: float) -> str:
    v = int(round(float(val or 0)))
    return f"{v:,}"


def _format_change_pct(val: float) -> str:
    return _format_signed_pct(val)


class ThemeRotationService:
    TOP_N = 10
    LEADER_N = 5

    @property
    def db(self):
        return get_async_db()

    async def _get_available_dates(self, limit: int = 60) -> List[str]:
        dates = await self.db.get_concept_board_dates(limit=limit)
        return list(reversed(dates)) if dates else []

    async def _resolve_trade_dates(self, days: int, end_date: Optional[str] = None) -> List[str]:
        available = await self._get_available_dates(limit=max(days + 5, 60))
        if available:
            if end_date:
                filtered = [d for d in available if d <= end_date]
                if filtered:
                    return filtered[-days:]
            return available[-days:]

        # 无库数据时按工作日回退
        base = datetime.strptime(end_date, "%Y-%m-%d").date() if end_date else date.today()
        result: List[str] = []
        cur = base
        guard = 0
        while len(result) < days and guard < 90:
            if cur.weekday() < 5:
                result.append(cur.strftime("%Y-%m-%d"))
            cur -= timedelta(days=1)
            guard += 1
        result.reverse()
        return result

    async def _get_top_sectors(self, trade_date: date, limit: int = 10) -> List[Dict[str, Any]]:
        items = await self.db.get_concept_board_daily(trade_date=trade_date, window="今日", limit=500)
        if not items:
            return []
        sorted_items = sorted(items, key=lambda x: float(x.get("changePct", 0)), reverse=True)
        filtered = [
            item for item in sorted_items
            if is_displayable_theme_concept(str(item.get("sectorName", "")))
        ]
        top = filtered[:limit]
        for i, item in enumerate(top):
            item["rank"] = i + 1
        return top

    async def _resolve_sector_code(self, sector_name: str, trade_date: date) -> str:
        items = await self.db.get_concept_board_daily(trade_date=trade_date, limit=500)
        for item in items:
            if item.get("sectorName") == sector_name:
                return str(item.get("sectorCode", ""))
        return ""

    async def _fetch_snapshot_turnover_map(self) -> Dict[str, float]:
        try:
            from stock_ai_system.eastmoney_api import fetch_concept_board_snapshot
            snap = await fetch_concept_board_snapshot(page_size=500)
            return {
                str(s.get("sectorCode", "")): float(s.get("turnover", 0) or 0)
                for s in snap.get("items", [])
                if s.get("sectorCode")
            }
        except Exception as e:
            logger.warning(f"拉取板块成交额快照失败: {e}")
            return {}

    async def _fetch_name_turnover_agg_map(self) -> Dict[str, float]:
        """成分股 f6 聚合 → 板块名 → 亿元（与 scheduler 入库逻辑一致）"""
        try:
            from collections import defaultdict

            from stock_ai_system.concept_map_cache import load_concept_map
            from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached

            snapshots = await fetch_all_stocks_snapshot_cached()
            concept_map = load_concept_map() or {}
            if not snapshots or not concept_map:
                return {}

            rev: Dict[str, List[str]] = defaultdict(list)
            for code, concepts in concept_map.items():
                for cn in concepts:
                    rev[cn].append(code)

            result: Dict[str, float] = {}
            for name, codes in rev.items():
                agg = round(
                    sum(float(snapshots.get(c, {}).get("amount", 0) or 0) for c in codes) / 1e8,
                    2,
                )
                if agg > 0:
                    result[name] = agg
            return result
        except Exception as e:
            logger.warning(f"聚合板块成交额失败: {e}")
            return {}

    async def _turnover_from_kline(
        self, trade_date: date, board_code: str, *, allow_fetch: bool = True
    ) -> float:
        """从分钟 K 线 amount 汇总当日成交额（元 → 亿）"""
        if not board_code:
            return 0.0
        bars = await self.db.get_board_intraday_cache(trade_date, board_code, "kline")
        if not bars and allow_fetch:
            try:
                from stock_ai_system.eastmoney_api import fetch_board_intraday_kline

                bars = await fetch_board_intraday_kline(
                    board_code, trade_date.strftime("%Y-%m-%d")
                )
            except Exception as e:
                logger.debug(f"拉取板块 K 线成交额失败 ({board_code}): {e}")
                bars = []
        if not bars:
            return 0.0
        total_yuan = sum(float(b.get("amount", 0) or 0) for b in bars)
        return round(total_yuan / 1e8, 2)

    async def _resolve_turnover_yi(
        self,
        item: Dict[str, Any],
        snap_map: Dict[str, float],
        name_agg_map: Dict[str, float],
        trade_date: date,
    ) -> float:
        turnover = float(item.get("turnover", 0) or 0)
        if turnover > 0:
            return turnover

        code = str(item.get("sectorCode", ""))
        name = str(item.get("sectorName", ""))

        # 当日：优先成分股实时聚合（东财板块列表 f6 对概念板块常为 0）
        if trade_date == date.today():
            agg = float(name_agg_map.get(name, 0) or 0)
            if agg > 0:
                return agg

        # 历史日或库内为 0：用该日分钟 K 线汇总
        kline_yi = await self._turnover_from_kline(trade_date, code)
        if kline_yi > 0:
            return kline_yi

        snap = float(snap_map.get(code, 0) or 0)
        if snap > 0:
            return snap

        if trade_date != date.today():
            agg = float(name_agg_map.get(name, 0) or 0)
            if agg > 0:
                return agg
        return 0.0

    async def _get_big_net_yuan(
        self,
        board_code: str,
        sector_name: str,
        trade_date: date,
        *,
        allow_fetch: bool = True,
    ) -> float:
        if not board_code:
            return 0.0
        cached = await self.db.get_board_intraday_cache(trade_date, board_code, "fund_flow")
        if cached:
            return float(cached[-1].get("bigNet", 0) or 0)
        if not allow_fetch:
            return 0.0
        try:
            from stock_ai_system.eastmoney_api import fetch_board_intraday_fund_flow
            bars = await fetch_board_intraday_fund_flow(
                board_code, trade_date.strftime("%Y-%m-%d")
            )
            if bars:
                return float(bars[-1].get("bigNet", 0) or 0)
        except Exception as e:
            logger.warning(f"拉取板块大单净额失败 ({sector_name}): {e}")
        return 0.0

    async def _enrich_ranking_items(
        self, items: List[Dict[str, Any]], trade_date: date, *, light: bool = True
    ) -> None:
        """light=True 时优先读库，避免页面请求触发全市场快照聚合。"""
        snap_map: Dict[str, float] = {}
        name_agg_map: Dict[str, float] = {}

        if not light:
            snap_map = await self._fetch_snapshot_turnover_map()
            name_agg_map = await self._fetch_name_turnover_agg_map()
        elif trade_date == date.today():
            need_snap = any(float(i.get("turnover", 0) or 0) <= 0 for i in items)
            if need_snap:
                snap_map = await self._fetch_snapshot_turnover_map()

        async def _one(item: Dict[str, Any]) -> None:
            try:
                if light:
                    turnover = float(item.get("turnover", 0) or 0)
                    if turnover <= 0:
                        code = str(item.get("sectorCode", ""))
                        kline_yi = await self._turnover_from_kline(
                            trade_date, code, allow_fetch=False
                        )
                        if kline_yi > 0:
                            item["turnover"] = kline_yi
                        elif snap_map:
                            snap = float(snap_map.get(code, 0) or 0)
                            if snap > 0:
                                item["turnover"] = snap
                    item["bigNetYuan"] = await self._get_big_net_yuan(
                        str(item.get("sectorCode", "")),
                        str(item.get("sectorName", "")),
                        trade_date,
                        allow_fetch=False,
                    )
                else:
                    item["turnover"] = await self._resolve_turnover_yi(
                        item, snap_map, name_agg_map, trade_date
                    )
                    item["bigNetYuan"] = await self._get_big_net_yuan(
                        str(item.get("sectorCode", "")),
                        str(item.get("sectorName", "")),
                        trade_date,
                    )
            except Exception as e:
                logger.warning(f"补全板块指标失败 ({item.get('sectorName')}): {e}")

        await asyncio.gather(*[_one(item) for item in items], return_exceptions=True)

    async def get_ranking(self, date_range: str, end_date: Optional[str] = None) -> Dict[str, Any]:
        days = _parse_days(date_range)
        dates = await self._resolve_trade_dates(days, end_date)
        is_single = days == 1

        if not dates:
            return {"isSingleDay": is_single, "list": [], "dates": [], "rows": [], "tradeDate": ""}

        if is_single:
            td = datetime.strptime(dates[-1], "%Y-%m-%d").date()
            top = await self._get_top_sectors(td, self.TOP_N)
            await self._enrich_ranking_items(top, td)
            lst = []
            for item in top:
                lst.append({
                    "rank": item.get("rank", 0),
                    "date": dates[-1],
                    "name": item.get("sectorName", ""),
                    "code": _format_board_index(item.get("boardIndex", 0)),
                    "sectorCode": item.get("sectorCode", ""),
                    "mainNetInflow": _format_money_flow_yi(item.get("netMoneyFlow", 0)),
                    "turnover": _format_turnover_yi(item.get("turnover", 0)),
                    "largeOrderNetInflow": _format_money_flow_yi(item.get("bigNetYuan", 0)),
                    "increase": _format_change_pct(item.get("changePct", 0)),
                })
            return {
                "isSingleDay": True,
                "list": lst,
                "tradeDate": dates[-1],
                "dateRangeLabel": f"{dates[-1]} - {dates[-1]}",
            }

        rows = []
        for rank_idx in range(1, self.TOP_N + 1):
            row: Dict[str, Any] = {"rank": rank_idx}
            for dt_str in dates:
                td = datetime.strptime(dt_str, "%Y-%m-%d").date()
                top = await self._get_top_sectors(td, self.TOP_N)
                if len(top) >= rank_idx:
                    sec = top[rank_idx - 1]
                    row[dt_str] = {
                        "name": sec.get("sectorName", ""),
                        "code": _format_board_index(sec.get("boardIndex", 0)),
                        "sectorCode": sec.get("sectorCode", ""),
                    }
            rows.append(row)

        return {
            "isSingleDay": False,
            "dates": dates,
            "rows": rows,
            "tradeDate": dates[-1] if dates else "",
            "dateRangeLabel": f"{dates[0]} - {dates[-1]}" if dates else "",
        }

    async def _get_leaders_for_sector(
        self, sector_name: str, trade_date: date, board_code: str = ""
    ) -> List[Dict[str, Any]]:
        if not board_code:
            board_code = await self._resolve_sector_code(sector_name, trade_date)

        leaders: List[Dict[str, Any]] = []
        if board_code:
            stocks = await self.db.get_board_leader_stocks(trade_date=trade_date, board_code=board_code)
            leaders = (stocks or {}).get("leaderStocks", [])[: self.LEADER_N]

        if len(leaders) < self.LEADER_N:
            try:
                from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks
                if board_code:
                    data = await fetch_board_constituent_stocks(board_code)
                    items = sorted(
                        data.get("items", []),
                        key=lambda x: float(x.get("changePct", 0)),
                        reverse=True,
                    )
                    seen = {l.get("code") for l in leaders}
                    for s in items:
                        if s.get("code") in seen:
                            continue
                        leaders.append(s)
                        seen.add(s.get("code"))
                        if len(leaders) >= self.LEADER_N:
                            break
            except Exception as e:
                logger.warning(f"拉取板块成分股领涨失败 ({sector_name}): {e}")

        if not leaders:
            top = await self._get_top_sectors(trade_date, 500)
            for item in top:
                if item.get("sectorName") == sector_name and item.get("leaderStock"):
                    leaders.append({
                        "code": item.get("leaderCode", ""),
                        "name": item.get("leaderStock", ""),
                        "changePct": item.get("leaderChange", 0),
                    })
                    break

        return leaders[: self.LEADER_N]

    async def get_leading_stocks(
        self, sector_name: str, date_range: str, end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        days = _parse_days(date_range)
        dates = await self._resolve_trade_dates(days, end_date)
        is_single = days == 1

        if not dates or not sector_name:
            return {"isSingleDay": is_single, "list": [], "dates": [], "rows": []}

        if is_single:
            td = datetime.strptime(dates[-1], "%Y-%m-%d").date()
            leaders = await self._get_leaders_for_sector(sector_name, td)
            lst = []
            for i, s in enumerate(leaders):
                label = RANK_LABELS[i] if i < len(RANK_LABELS) else str(i + 1)
                lst.append({
                    "rank": f"龙{label}",
                    "date": dates[-1],
                    "name": s.get("name", ""),
                    "increase": _format_change_pct(s.get("changePct", 0)),
                })
            return {"isSingleDay": True, "list": lst}

        rows = []
        for i in range(self.LEADER_N):
            label = RANK_LABELS[i]
            row: Dict[str, Any] = {"rank": f"龙{label}"}
            for dt_str in dates:
                td = datetime.strptime(dt_str, "%Y-%m-%d").date()
                leaders = await self._get_leaders_for_sector(sector_name, td)
                if i < len(leaders):
                    s = leaders[i]
                    row[dt_str] = {
                        "name": s.get("name", ""),
                        "increase": _format_change_pct(s.get("changePct", 0)),
                    }
            rows.append(row)

        return {"isSingleDay": False, "dates": dates, "rows": rows}

    async def get_strength_volume(
        self, sector_name: str, date_range: str, end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        days = _parse_days(date_range)
        dates = await self._resolve_trade_dates(days, end_date)

        strength_data: List[float] = []
        volume_data: List[float] = []
        short_dates: List[str] = []
        snap_map = await self._fetch_snapshot_turnover_map()
        name_agg_map = await self._fetch_name_turnover_agg_map()

        for dt_str in dates:
            td = datetime.strptime(dt_str, "%Y-%m-%d").date()
            items = await self.db.get_concept_board_daily(trade_date=td, limit=500)
            matched = next((x for x in items if x.get("sectorName") == sector_name), None)
            if matched:
                turnover = await self._resolve_turnover_yi(
                    matched, snap_map, name_agg_map, td
                )
                strength_data.append(float(matched.get("boardIndex", 0)))
                volume_data.append(turnover)
                short_dates.append(dt_str[5:])

        return {
            "dates": short_dates,
            "strengthData": strength_data,
            "volumeData": volume_data,
            "sectorName": sector_name,
        }

    async def get_appearance(self, date_range: str, end_date: Optional[str] = None) -> Dict[str, Any]:
        days = _parse_days(date_range)
        dates = await self._resolve_trade_dates(days, end_date)
        is_single = days == 1

        if not dates:
            return {"isSingleDay": is_single, "list": [], "dates": [], "series": []}

        # 统计各板块上榜次数及每日排名
        appearance_count: Dict[str, int] = {}
        daily_ranks: Dict[str, Dict[str, int]] = {}

        for dt_str in dates:
            td = datetime.strptime(dt_str, "%Y-%m-%d").date()
            top = await self._get_top_sectors(td, self.TOP_N)
            short = dt_str[5:]
            for item in top:
                name = item.get("sectorName", "")
                rank = int(item.get("rank", 0))
                appearance_count[name] = appearance_count.get(name, 0) + 1
                daily_ranks.setdefault(name, {})[short] = rank

        if is_single:
            td = datetime.strptime(dates[-1], "%Y-%m-%d").date()
            top = await self._get_top_sectors(td, self.TOP_N)
            short = dates[-1][5:]
            lst = [
                {
                    "name": item.get("sectorName", ""),
                    "count": 1,
                    "rank": item.get("rank", 0),
                    "date": short,
                }
                for item in top
            ]
            return {"isSingleDay": True, "list": lst}

        short_dates = [d[5:] for d in dates]
        top_sectors = sorted(appearance_count.items(), key=lambda x: x[1], reverse=True)[:5]
        series = []
        for name, count in top_sectors:
            rank_series = []
            for short in short_dates:
                rank_series.append(daily_ranks.get(name, {}).get(short, 0))
            series.append({"name": name, "count": count, "data": rank_series})

        return {"isSingleDay": False, "dates": short_dates, "series": series}

    async def get_sector_stocks(self, sector_name: str, limit: int = 30) -> List[Dict[str, Any]]:
        dates = await self._get_available_dates(limit=5)
        trade_date = datetime.strptime(dates[-1], "%Y-%m-%d").date() if dates else date.today()
        board_code = await self._resolve_sector_code(sector_name, trade_date)

        if not board_code:
            return []

        try:
            from stock_ai_system.eastmoney_api import (
                fetch_all_stocks_snapshot_cached,
                fetch_board_constituent_stocks,
            )
            data = await fetch_board_constituent_stocks(board_code)
            items = list(data.get("items", []))
            if not items:
                return []

            snapshots = await fetch_all_stocks_snapshot_cached()
            for s in items:
                snap = snapshots.get(str(s.get("code", "")).strip(), {})
                if not snap:
                    continue
                if float(s.get("latestPrice", 0) or 0) == 0 and snap.get("price"):
                    s["latestPrice"] = snap["price"]
                if float(s.get("changePct", 0) or 0) == 0 and snap.get("changePct") is not None:
                    s["changePct"] = snap["changePct"]
                if float(s.get("amount", 0) or 0) == 0 and snap.get("amount"):
                    s["amount"] = snap["amount"]
                if float(s.get("turnoverRate", 0) or 0) == 0 and snap.get("turnoverRate"):
                    s["turnoverRate"] = snap["turnoverRate"]
                if float(s.get("circulatingMarketCap", 0) or 0) == 0 and snap.get("circulatingValue"):
                    s["circulatingMarketCap"] = snap["circulatingValue"]
                s["mainNetFlow"] = snap.get("mainNetFlow", 0)

            items = sorted(
                items,
                key=lambda x: float(x.get("changePct", 0)),
                reverse=True,
            )[:limit]
        except Exception as e:
            logger.error(f"获取板块成分股失败 ({sector_name}): {e}")
            return []

        result = []
        for s in items:
            cap = float(s.get("circulatingMarketCap", 0) or 0)
            cap_yi = cap / 1e8 if cap > 1e6 else cap
            amount = float(s.get("amount", 0) or 0)
            chg = float(s.get("changePct", 0) or 0)
            main_yuan = float(s.get("mainNetFlow", 0) or 0)
            main_yi = main_yuan / 1e8
            desc_parts = [p for p in [s.get("industry", ""), s.get("region", "")] if p]
            result.append({
                "code": s.get("code", ""),
                "name": s.get("name", ""),
                "price": f"{float(s.get('latestPrice', 0) or 0):.2f}",
                "increase": _format_signed_pct(chg),
                "turnover": f"{amount / 1e8:.2f}亿" if amount > 0 else "--",
                "realTurnoverRate": f"{float(s.get('turnoverRate', 0) or 0):.2f}%",
                "realCirculation": f"{cap_yi:.2f}亿" if cap_yi else "--",
                "mainBuy": f"{main_yi:+.2f}亿" if main_yi > 0 else (f"{main_yi:.2f}亿" if main_yi < 0 else "--"),
                "desc": " · ".join(desc_parts) if desc_parts else sector_name,
            })
        return result

    async def get_meta(self) -> Dict[str, Any]:
        dates = await self._get_available_dates(limit=60)
        intraday_dates = await self.db.get_board_intraday_cached_dates(limit=60)
        return {
            "latestTradeDate": dates[-1] if dates else "",
            "availableDates": dates,
            "intradayCachedDates": list(reversed(intraday_dates)) if intraday_dates else [],
        }

    async def get_fund_game(
        self,
        metric: str = "强度",
        trade_date: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        from services.theme_rotation_fund_game_service import get_fund_game_service
        return await get_fund_game_service().get_fund_game(
            metric=metric, trade_date=trade_date, force_refresh=force_refresh
        )
