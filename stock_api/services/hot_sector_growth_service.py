"""
热点板块涨幅数据服务
提供涨停股票列表的分页查询，优先读缓存，未命中则调用 AKShare 获取并入库
"""
import sys
import os
import re
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


def _parse_board_stats(stats_str: str) -> str:
    """解析涨停统计，如 '3月3日' -> '3天3板'，'6/6' 原样保留"""
    if not stats_str or stats_str == '-':
        return '--'
    stats_str = str(stats_str).strip()
    m = re.match(r'(\d+)月(\d+)日', stats_str)
    if m:
        n, m_days = m.groups()
        return f"{m_days}天{n}板"
    if re.match(r'^\d+/\d+$', stats_str):
        return stats_str
    return stats_str


def _format_consecutive_boards(board_count) -> str:
    """连板数格式化"""
    if board_count is None:
        return '--'
    try:
        cnt = int(board_count)
    except (ValueError, TypeError):
        return '--'
    if cnt <= 0:
        return '--'
    return f"{cnt}连板"


def _format_seal_time(time_str) -> str:
    """格式化封板时间：'92503' -> '09:25:03'"""
    if not time_str or time_str == '-':
        return '--'
    time_str = str(time_str).strip()
    if len(time_str) == 5:
        time_str = '0' + time_str
    if len(time_str) == 6 and time_str.isdigit():
        return f"{time_str[:2]}:{time_str[2:4]}:{time_str[4:]}"
    return time_str


def _safe_float(val, default=0.0) -> float:
    """安全转换浮点数"""
    if val is None or val == '-' or val == '':
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _to_billion_yuan(val) -> float:
    """元 → 亿元，保留2位小数"""
    yuan = _safe_float(val, 0.0)
    if yuan <= 0:
        return 0.0
    return round(yuan / 1e8, 2)


class HotSectorGrowthService:
    """热点板块涨幅数据服务"""

    # 与连板龙头模块保持一致：过滤非题材标签
    _NOISE_CONCEPTS = {
        "中证500", "中证1000", "中证A500", "中证100", "中证200", "中证800",
        "深成500", "深成100", "上证380", "上证180", "上证50", "上证1500",
        "富时罗素", "MSCI中国", "创业板综", "科创板综", "创业板50",
        "沪股通", "深股通", "港股通", "沪深300", "中盘成长", "大盘成长",
        "融资融券", "转债标的", "趋势股", "中盘股", "小盘股", "大盘股",
        "超大盘股", "百元股", "低价股", "高息股", "破净股", "中字头",
        "昨日涨停", "昨日涨停_含一字", "昨日炸板", "昨日高振幅", "昨日高换手",
        "昨日低换手", "昨日涨停连板", "昨日强势", "昨日弱势", "昨日跌停",
        "昨日实体涨停", "昨日一字涨停", "百日新高", "历史新高", "近期新高",
        "近期新低", "最近多板", "最近涨停", "最近跌停", "昨日非涨停",
        "东方财富热股", "专精特新", "QFII重仓", "基金重仓", "社保重仓",
        "机构重仓", "券商重仓", "昨日触板",
    }

    @classmethod
    def _filter_concepts(cls, concepts: List[str]) -> List[str]:
        if not concepts:
            return []
        return [c for c in concepts if c and c not in cls._NOISE_CONCEPTS]

    @staticmethod
    def _extract_reason(item: Dict, db_mode: bool = False) -> str:
        if db_mode:
            return str(item.get("reason", "") or "").strip()
        return str(
            item.get("涨停原因")
            or item.get("涨停原因类别")
            or item.get("涨停解析")
            or ""
        ).strip()

    @staticmethod
    def _build_explanation(
        reason: str,
        limit_stat: str,
        board_count,
        industry: str,
        concepts: List[str],
    ) -> str:
        """涨停解读：优先东财涨停原因，否则拼接连板/行业/概念信息"""
        if reason and reason not in ("-", "--"):
            return reason

        parts = []
        days_boards = _parse_board_stats(limit_stat)
        if days_boards and days_boards != "--":
            parts.append(days_boards)
        else:
            boards_fmt = _format_consecutive_boards(board_count)
            if boards_fmt != "--":
                parts.append(boards_fmt)

        if industry and industry not in ("", "-", "--"):
            parts.append(f"所属{industry}板块")
        if concepts:
            parts.append(f"涉及{'、'.join(concepts[:3])}概念")
        return "，".join(parts) if parts else "--"

    @property
    def db_manager(self):
        return get_async_db()

    async def get_hot_sector_growth(
        self,
        trade_date: str = None,
        page: int = 1,
        page_size: int = 15,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """
        获取热点板块涨幅数据（涨停股票列表）

        参数:
            trade_date: 交易日期 YYYY-MM-DD，默认今日
            page: 页码
            page_size: 每页条数
            force_refresh: 是否强制刷新（跳过缓存，直接调AKShare并入库），供调度器使用

        返回:
            {items: [...], total: int, tradeDate: str, source: str, cachedAt: str}
        """
        # 解析日期
        if trade_date:
            try:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            except ValueError:
                return {"items": [], "total": 0, "tradeDate": trade_date, "source": "error", "cachedAt": ""}
        else:
            target_date = date.today()

        # 拒绝未来日期
        if target_date > date.today():
            return {
                "items": [], "total": 0,
                "tradeDate": target_date.strftime("%Y-%m-%d"),
                "source": "future_date",
                "cachedAt": "",
                "message": "该日期尚未到来，无法获取数据"
            }

        from core.cache_utils import dashboard_cache
        cache_key = f"hot_sec_growth_{target_date}_{page}_{page_size}"
        if not force_refresh:
            cached_res = dashboard_cache.get(cache_key)
            if cached_res is not None:
                return cached_res
        else:
            dashboard_cache.delete(cache_key)

        # 1. 优先从数据库缓存读取（force_refresh 时跳过）
        if not force_refresh and self.db_manager:
            try:
                cached = await self.db_manager.get_limit_up_stocks(trade_date=target_date)
                if cached:
                    items = self._transform_from_db(cached)
                    total = len(items)
                    paged = self._paginate(items, page, page_size)
                    # 从数据库记录中取最新的 created_at 作为缓存时间
                    cached_at = ""
                    if cached:
                        first_created = cached[0].get("created_at")
                        if first_created:
                            cached_at = str(first_created) if isinstance(first_created, str) else first_created.strftime("%Y-%m-%d %H:%M:%S")
                    res = {
                        "items": paged,
                        "total": total,
                        "tradeDate": target_date.strftime("%Y-%m-%d"),
                        "source": "database",
                        "cachedAt": cached_at,
                    }
                    dashboard_cache.set(cache_key, res, ttl_seconds=20)
                    return res
            except Exception as e:
                logger.warning(f"数据库读取缓存失败: {e}")

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 2. 缓存未命中（或 force_refresh），调用 AKShare 获取
        try:
            raw_items = await self._fetch_from_akshare(target_date)
        except Exception as e:
            logger.error(f"AKShare 获取涨停数据失败: {e}")
            return {"items": [], "total": 0, "tradeDate": target_date.strftime("%Y-%m-%d"), "source": "error", "cachedAt": ""}

        if not raw_items:
            empty_res = {"items": [], "total": 0, "tradeDate": target_date.strftime("%Y-%m-%d"), "source": "akshare_empty", "cachedAt": now_str}
            dashboard_cache.set(cache_key, empty_res, ttl_seconds=10)
            return empty_res

        # 3. 转换数据
        items = self._transform_from_akshare(raw_items, target_date)

        # 4. 入库缓存
        if self.db_manager:
            try:
                db_records = self._to_db_records(raw_items, target_date)
                await self.db_manager.save_limit_up_stocks(db_records, trade_date=target_date, replace=True)
                logger.info(f"涨停数据已入库: {len(db_records)} 条 ({target_date})")
            except Exception as e:
                logger.warning(f"涨停数据入库失败: {e}")

        # 5. 分页返回
        total = len(items)
        paged = self._paginate(items, page, page_size)
        res = {
            "items": paged,
            "total": total,
            "tradeDate": target_date.strftime("%Y-%m-%d"),
            "source": "akshare",
            "cachedAt": now_str,
        }
        dashboard_cache.set(cache_key, res, ttl_seconds=20)
        return res

    async def _fetch_from_akshare(self, target_date: date) -> List[Dict[str, Any]]:
        """调用 AKShare 获取涨停股池数据（线程池安全隔离）"""
        import asyncio
        from stock_ai_system.get_zt_data import get_ztgc_today

        date_str = target_date.strftime("%Y%m%d")
        logger.info(f"AKShare 获取涨停数据: {date_str}")
        try:
            res = await asyncio.wait_for(
                asyncio.to_thread(get_ztgc_today, date=date_str),
                timeout=15.0
            )
            return res or []
        except Exception as e:
            logger.error(f"线程池拉取涨停股池超时或失败: {e}")
            return []

    def _transform_from_akshare(self, raw_items: List[Dict], target_date: date) -> List[Dict]:
        """将 AKShare 原始数据转换为前端格式，并增强概念板块"""
        concept_map = self._load_concept_map()

        result = []
        for item in raw_items:
            code = str(item.get("代码", "")).strip()
            name = str(item.get("名称", "")).strip()
            change_pct = _safe_float(item.get("涨跌幅"))
            latest_price = _safe_float(item.get("最新价"))

            limit_stat = str(item.get("涨停统计", "")).strip()
            board_count = item.get("连板数")
            industry = str(item.get("所属行业", "")).strip()
            concepts = self._filter_concepts(concept_map.get(code, []))
            reason = self._extract_reason(item)
            days_boards = _parse_board_stats(limit_stat)
            consecutive = _format_consecutive_boards(board_count)

            result.append({
                "stockCode": code,
                "stockName": name,
                "sector": "、".join(concepts[:5]) if concepts else (industry if industry and industry != "-" else "--"),
                "sectors": concepts[:8],
                "explanation": self._build_explanation(reason, limit_stat, board_count, industry, concepts),
                "limitPrice": round(latest_price, 2),
                "changePct": round(change_pct, 2),
                "daysBoards": days_boards,
                "consecutiveBoards": consecutive,
                "circulatingMarketCap": _to_billion_yuan(item.get("流通市值")),
                "firstSealTime": _format_seal_time(item.get("首次封板时间")),
                "turnoverRate": round(_safe_float(item.get("换手率")), 2),
            })

        return result

    def _transform_from_db(self, db_items: List[Dict]) -> List[Dict]:
        """将数据库记录转换为前端格式"""
        concept_map = self._load_concept_map()

        result = []
        for item in db_items:
            code = str(item.get("code", "")).strip()

            limit_stat = str(item.get("limit_stat", "")).strip()
            board_count = item.get("board_count")
            industry = str(item.get("industry", "")).strip()
            concepts = self._filter_concepts(concept_map.get(code, []))
            reason = self._extract_reason(item, db_mode=True)
            days_boards = _parse_board_stats(limit_stat)
            consecutive = _format_consecutive_boards(board_count)

            result.append({
                "stockCode": code,
                "stockName": str(item.get("name", "")).strip(),
                "sector": "、".join(concepts[:5]) if concepts else (industry if industry and industry != "-" else "--"),
                "sectors": concepts[:8],
                "explanation": self._build_explanation(reason, limit_stat, board_count, industry, concepts),
                "limitPrice": round(_safe_float(item.get("latest_price")), 2),
                "changePct": round(_safe_float(item.get("change_pct")), 2),
                "daysBoards": days_boards,
                "consecutiveBoards": consecutive,
                "circulatingMarketCap": _to_billion_yuan(item.get("circulation_value")),
                "firstSealTime": _format_seal_time(item.get("first_limit_time")),
                "turnoverRate": round(_safe_float(item.get("turnover_rate")), 2),
            })

        return result

    def _to_db_records(self, raw_items: List[Dict], target_date: date) -> List[Dict]:
        """将 AKShare 原始数据转为数据库记录格式"""
        now = datetime.now()
        records = []
        for item in raw_items:
            records.append({
                "trade_time": now,
                "data_source": "东方财富",
                "code": str(item.get("代码", "")).strip(),
                "name": str(item.get("名称", "")).strip(),
                "latest_price": _safe_float(item.get("最新价")),
                "change_pct": _safe_float(item.get("涨跌幅")),
                "first_limit_time": str(item.get("首次封板时间", "")).strip(),
                "last_limit_time": str(item.get("最后封板时间", "")).strip(),
                "open_times": int(_safe_float(item.get("炸板次数", 0))),
                "board_count": int(_safe_float(item.get("连板数", 1)) or 1),
                "limit_stat": str(item.get("涨停统计", "")).strip(),
                "turnover_rate": _safe_float(item.get("换手率")),
                "amount": _safe_float(item.get("成交额")),
                "seal_amount": _safe_float(item.get("封板资金")),
                "circulation_value": _safe_float(item.get("流通市值")),
                "industry": str(item.get("所属行业", "")).strip(),
                "reason": self._extract_reason(item),
            })
        return records

    def _load_concept_map(self) -> Dict[str, List[str]]:
        """加载概念板块映射缓存"""
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            return load_concept_map()
        except Exception as e:
            logger.warning(f"加载概念映射失败: {e}")
            return {}

    def _get_sector(self, code: str, concept_map: Dict[str, List[str]],
                    item: Dict, db_mode: bool = False) -> str:
        """获取股票所属板块：优先概念映射 → fallback 行业"""
        # 1. 概念映射
        concepts = concept_map.get(code, [])
        if concepts:
            return ",".join(concepts[:5])

        # 2. fallback 到行业
        if db_mode:
            industry = str(item.get("industry", "")).strip()
        else:
            industry = str(item.get("所属行业", "")).strip()

        if industry and industry != "-":
            return industry
        return "--"

    @staticmethod
    def _paginate(items: List[Dict], page: int, page_size: int) -> List[Dict]:
        """简单分页"""
        start = (page - 1) * page_size
        end = start + page_size
        return items[start:end]
