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
    """解析涨停统计，如 '3月3日' -> '3天3板'"""
    if not stats_str or stats_str == '-':
        return '--'
    stats_str = str(stats_str).strip()
    m = re.match(r'(\d+)月(\d+)日', stats_str)
    if m:
        n, m_days = m.groups()
        return f"{m_days}天{n}板"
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
                    return {
                        "items": paged,
                        "total": total,
                        "tradeDate": target_date.strftime("%Y-%m-%d"),
                        "source": "database",
                        "cachedAt": cached_at,
                    }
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
            return {"items": [], "total": 0, "tradeDate": target_date.strftime("%Y-%m-%d"), "source": "akshare_empty", "cachedAt": now_str}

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
        return {
            "items": paged,
            "total": total,
            "tradeDate": target_date.strftime("%Y-%m-%d"),
            "source": "akshare",
            "cachedAt": now_str,
        }

    async def _fetch_from_akshare(self, target_date: date) -> List[Dict[str, Any]]:
        """调用 AKShare 获取涨停股池数据"""
        from stock_ai_system.get_zt_data import get_ztgc_today

        date_str = target_date.strftime("%Y%m%d")
        logger.info(f"AKShare 获取涨停数据: {date_str}")
        return get_ztgc_today(date=date_str) or []

    def _transform_from_akshare(self, raw_items: List[Dict], target_date: date) -> List[Dict]:
        """将 AKShare 原始数据转换为前端格式，并增强概念板块"""
        concept_map = self._load_concept_map()

        result = []
        for item in raw_items:
            code = str(item.get("代码", "")).strip()
            name = str(item.get("名称", "")).strip()
            change_pct = _safe_float(item.get("涨跌幅"))
            latest_price = _safe_float(item.get("最新价"))

            # sector: 优先概念映射 → fallback 行业
            sector = self._get_sector(code, concept_map, item)

            result.append({
                "stockCode": code,
                "stockName": name,
                "sector": sector,
                "explanation": "--",
                "limitPrice": round(latest_price, 2),
                "changePct": round(change_pct, 2),
                "daysBoards": _parse_board_stats(item.get("涨停统计", "")),
                "consecutiveBoards": _format_consecutive_boards(item.get("连板数")),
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

            # sector: 优先概念映射 → fallback 行业
            sector = self._get_sector(code, concept_map, item, db_mode=True)

            result.append({
                "stockCode": code,
                "stockName": str(item.get("name", "")).strip(),
                "sector": sector,
                "explanation": "--",
                "limitPrice": round(_safe_float(item.get("latest_price")), 2),
                "changePct": round(_safe_float(item.get("change_pct")), 2),
                "daysBoards": _parse_board_stats(item.get("limit_stat", "")),
                "consecutiveBoards": _format_consecutive_boards(item.get("board_count")),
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
                "reason": "",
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
