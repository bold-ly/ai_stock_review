"""
涨停板数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from datetime import datetime, date
from typing import Optional, Dict, Any
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.get_limit_board_data import (
    get_limit_board_statistics,
    add_anti_crawler_delay
)
import asyncio
from core.cache_utils import dashboard_cache


class LimitBoardService:
    """涨停板数据服务类"""
    
    def __init__(self):
        self._fetch_task = None

    @property
    def db_manager(self):
        return get_async_db()

    async def get_limit_board_statistics(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取涨停板统计数据 - 优先获取实时数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 涨停板统计数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果指定了日期
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                if date_obj == datetime.now().date():
                    trade_date = None  # 视同未指定日期，走下方带缓存的实时拉取逻辑
                else:
                    historical_data = await self.db_manager.get_limit_board_statistics(trade_date=date_obj)
                    if historical_data:
                        logger.info(f"从数据库获取到 {trade_date} 的涨停板数据")
                        return historical_data
                    else:
                        logger.warning(f"数据库中未找到 {trade_date} 的涨停板数据")
                        return None
            except Exception as e:
                logger.error(f"获取指定日期涨停板数据失败: {e}")
                return None
        
        cache_key = "limit_board_stats_realtime"
        
        # 1. 如果不是强制刷新，优先检查内存缓存
        if not force_refresh and not trade_date:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取实时涨停板数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录
            try:
                existing_data = await self.db_manager.get_limit_board_statistics()
                if existing_data:
                    logger.info("从数据库获取到今日涨停板数据(纯读库)")
                    existing_data['from_database'] = True
                    existing_data['is_historical'] = False
                    dashboard_cache.set(cache_key, existing_data, ttl_seconds=30)
                    return existing_data
            except Exception as e:
                logger.warning(f"从数据库获取今日涨停板数据失败: {e}")
                
        # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
        try:
            logger.info("拉取实时涨停板数据(强制刷新或数据库无数据)")
            # 防并发雪崩（单例任务锁）
            if self._fetch_task is None or self._fetch_task.done():
                self._fetch_task = asyncio.create_task(
                    asyncio.to_thread(get_limit_board_statistics, retry_count)
                )
            else:
                logger.info("已存在正在执行的涨停板拉取任务，等待共享结果...")
                
            result = await self._fetch_task
            if result:
                # 标记为实时数据
                result['from_database'] = False
                result['is_historical'] = False
                result['data_source'] = result.get('data_source', '东方财富')
                
                # 更新缓存
                if not trade_date:
                    dashboard_cache.set(cache_key, result, ttl_seconds=30)
                
                # 保存到数据库
                try:
                    await self.db_manager.save_limit_board_statistics(result)
                    logger.info("实时涨停板数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存涨停板数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时涨停板数据失败: {e}")
        
        # 如果今日数据也没有，回退到最近的历史数据
        logger.warning("今日数据不存在，尝试获取最近的历史数据")
        return await self._get_latest_limit_board_data(days_back=7)
    
    async def _get_latest_limit_board_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的涨停板历史数据作为回退"""
        import logging
        from datetime import timedelta
        logger = logging.getLogger(__name__)
        
        current_date = datetime.now().date()
        
        for i in range(days_back):
            check_date = current_date - timedelta(days=i)
            # 跳过周末
            if check_date.weekday() >= 5:  # 5=周六, 6=周日
                continue
                
            try:
                historical_data = await self.db_manager.get_limit_board_statistics(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的涨停板历史数据作为回退")
                    # 标记为历史数据
                    historical_data['from_database'] = True
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    historical_data['data_source'] = '数据库'
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 涨停板历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的涨停板历史数据")
        return {
            "success": False,
            "message": f"未能获取到 最近 {days_back} 天内的分时数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    

    
    async def get_limit_board_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取涨停板数据摘要
        
        返回:
            dict: 涨停板数据摘要
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        # 构造摘要数据
        summary = {
            'bomb_rate': statistics_data.get('bomb_rate', 0),
            'seal_amount': statistics_data.get('seal_amount', 0),
            'max_board_info': {
                'stock_name': statistics_data.get('max_board_stock', ''),
                'board_count': statistics_data.get('max_board_count', 0),
                'change_pct': statistics_data.get('max_board_change', 0)
            },
            'board_ladder': {
                'one_board': statistics_data.get('one_board', 0),
                'two_board': statistics_data.get('two_board', 0),
                'three_board': statistics_data.get('three_board', 0),
                'high_board': statistics_data.get('high_board', 0),
                'one_board_rate': statistics_data.get('one_board_rate', 0),
                'two_board_rate': statistics_data.get('two_board_rate', 0),
                'three_board_rate': statistics_data.get('three_board_rate', 0),
                'high_board_rate': statistics_data.get('high_board_rate', 0)
            },
            'total_stats': {
                'limit_up_count': statistics_data.get('limit_up_count', 0),
                'bomb_count': statistics_data.get('bomb_count', 0),
                'total_count': statistics_data.get('limit_up_count', 0) + statistics_data.get('bomb_count', 0)
            },
            'date': statistics_data.get('date', '')
        }
        
        return summary
    
    async def get_board_ladder_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取连板梯队分析
        
        返回:
            dict: 连板梯队分析数据
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        # 连板梯队分析
        ladder_analysis = {
            'one_board': {
                'count': statistics_data.get('one_board', 0),
                'rate': statistics_data.get('one_board_rate', 0),
                'description': '首板股票，风险相对较低'
            },
            'two_board': {
                'count': statistics_data.get('two_board', 0),
                'rate': statistics_data.get('two_board_rate', 0),
                'description': '二连板股票，开始显示强势'
            },
            'three_board': {
                'count': statistics_data.get('three_board', 0),
                'rate': statistics_data.get('three_board_rate', 0),
                'description': '三连板股票，市场关注度高'
            },
            'high_board': {
                'count': statistics_data.get('high_board', 0),
                'rate': statistics_data.get('high_board_rate', 0),
                'description': '高度板股票，风险和收益并存'
            },
            'total_count': statistics_data.get('limit_up_count', 0),
            'date': statistics_data.get('date', '')
        }
        
        return ladder_analysis
    
    async def get_bomb_rate_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取炸板率分析
        
        返回:
            dict: 炸板率分析数据
        """
        statistics_data = await self.get_limit_board_statistics(retry_count, force_refresh)
        if not statistics_data:
            return None
        
        bomb_rate = statistics_data.get('bomb_rate', 0)
        
        # 炸板率分析
        if bomb_rate <= 10:
            market_sentiment = "极强"
            risk_level = "低"
        elif bomb_rate <= 20:
            market_sentiment = "强势"
            risk_level = "较低"
        elif bomb_rate <= 30:
            market_sentiment = "中性"
            risk_level = "中等"
        elif bomb_rate <= 40:
            market_sentiment = "偏弱"
            risk_level = "较高"
        else:
            market_sentiment = "弱势"
            risk_level = "高"
        
        bomb_analysis = {
            'bomb_rate': bomb_rate,
            'limit_up_count': statistics_data.get('limit_up_count', 0),
            'bomb_count': statistics_data.get('bomb_count', 0),
            'market_sentiment': market_sentiment,
            'risk_level': risk_level,
            'analysis': f"炸板率{bomb_rate:.1f}%，市场情绪{market_sentiment}，操作风险{risk_level}",
            'date': statistics_data.get('date', '')
        }
        
        return bomb_analysis
    
    async def get_statistics_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取涨停板统计数据"""
        return await self.db_manager.get_limit_board_statistics(trade_date)

    async def get_short_term_sentiment_history(self, days: int = 20, end_date: str = None) -> list:
        """
        获取短线交易情绪历史数据 (用于前端图1)
        """
        # 获取最近 days 天的统计数据和效应数据
        stats_history = await self.db_manager.get_limit_board_statistics_history(limit=days, end_date=end_date)
        effect_history = await self.db_manager.get_limit_board_effect_history(limit=days, end_date=end_date)
        
        # 将 effect 数据转化为通过 date 为 key 的字典，方便查询
        effect_map = {item['date'][:10]: item for item in effect_history}
        
        dates = []
        earnEffect = []
        dumpFactor = []
        sealAmount = []
        supportLine = []
        
        # 简单计算 5日移动平均的辅助线
        earn_effect_history_for_ma = []
        
        for item in stats_history:
            date_str = item['trade_date'].strftime('%m月%d日')
            date_key = item['trade_date'].strftime('%Y-%m-%d')
            dates.append(date_str)
            
            # 封板金额
            seal_amount = float(item.get('seal_amount', 0))
            if seal_amount > 1000:
                seal_amount = seal_amount / 100
            sealAmount.append(round(seal_amount, 2))
            
            # 砸盘系数 (将 bomb_rate 折算为 0-10 范围以适配原图比例)
            bomb_rate = float(item.get('bomb_rate', 0))
            dumpFactor.append(round(bomb_rate / 10, 2))
            
            # 挣钱效应: 从 effect 中取 profit_rate 或 success_rate，此处我们取综合评分
            effect_item = effect_map.get(date_key, {})
            score = float(effect_item.get('comprehensive_score', 0))
            # 适配 0-10 范围的 mock，原满分100可以除以10
            earn_val = round(score / 10, 2) if score > 0 else 5.0  # 默认中间值
            earnEffect.append(earn_val)
            earn_effect_history_for_ma.append(earn_val)
            
            # 辅助线 (5日滑动平均)
            if len(earn_effect_history_for_ma) >= 5:
                ma5 = sum(earn_effect_history_for_ma[-5:]) / 5
            else:
                ma5 = sum(earn_effect_history_for_ma) / len(earn_effect_history_for_ma) if earn_effect_history_for_ma else 0
            supportLine.append(round(ma5, 2))
            
        # 组装返回数据，与前端 mock 保持兼容
        data = []
        for i in range(len(dates)):
            data.append({
                'date': dates[i],
                'earnEffect': earnEffect[i],
                'dumpFactor': dumpFactor[i],
                'supportLine': supportLine[i],
                'sealAmount': sealAmount[i]
            })
            
        return data

    async def get_promotion_rate_history(self, days: int = 20, end_date: str = None) -> list:
        """
        获取板数晋级率分析数据 (用于前端图2)
        需要多取一天来作为第一天的分母
        """
        stats_history = await self.db_manager.get_limit_board_statistics_history(limit=days + 1, end_date=end_date)
        
        if len(stats_history) <= 1:
            return []
            
        data = []
        # 从第二天开始遍历 (i=1 to end)
        for i in range(1, len(stats_history)):
            prev_day = stats_history[i-1]
            curr_day = stats_history[i]
            
            date_str = curr_day['trade_date'].strftime('%m-%d')
            
            prev_1 = int(prev_day.get('one_board', 0))
            prev_2 = int(prev_day.get('two_board', 0))
            prev_3 = int(prev_day.get('three_board', 0))
            prev_high = int(prev_day.get('high_board', 0))
            
            curr_1 = int(curr_day.get('one_board', 0))
            curr_2 = int(curr_day.get('two_board', 0))
            curr_3 = int(curr_day.get('three_board', 0))
            curr_high = int(curr_day.get('high_board', 0))
            
            rate1to2 = min(110.0, (curr_2 / prev_1 * 100)) if prev_1 > 0 else 0
            rate2to3 = min(110.0, (curr_3 / prev_2 * 100)) if prev_2 > 0 else 0
            rate3to4 = min(110.0, (curr_high / prev_3 * 100)) if prev_3 > 0 else 0
            rate4to5 = 0
            rate5to6 = 0
            rate6to7 = 0
            
            total_prev = prev_1 + prev_2 + prev_3 + prev_high
            total_curr_promoted = curr_2 + curr_3 + curr_high # 二板及以上都算晋级上来的
            avgRate = min(110.0, (total_curr_promoted / total_prev * 100)) if total_prev > 0 else 0
            
            item_data = {
                'date': date_str,
                'rates': {
                    'rate1to2': round(rate1to2, 2),
                    'rate2to3': round(rate2to3, 2),
                    'rate3to4': round(rate3to4, 2),
                    'rate4to5': round(rate4to5, 2),
                    'rate5to6': round(rate5to6, 2),
                    'rate6to7': round(rate6to7, 2),
                    'avgRate': round(avgRate, 2)
                },
                'details': {
                    '1板': curr_1,
                    '2板': curr_2,
                    '3板': curr_3,
                    '4板': curr_high,
                    '5板': 0,
                    '6板': 0,
                    '7板及以上': 0
                }
            }
            data.append(item_data)

        return data

    # ── 连板龙头股票 ──────────────────────────────────────────

    async def _ensure_limit_up_stocks(self, trade_date) -> list:
        """
        取某交易日的涨停股明细：优先读 DB(limit_up_stocks)，
        若为空则调 ak.stock_zt_pool_em 拉取并入库缓存，再返回。
        返回按 board_count DESC, first_limit_time ASC 排序的 list。
        """
        import logging
        logger = logging.getLogger(__name__)

        stocks = await self.db_manager.get_limit_up_stocks(trade_date=trade_date)
        if stocks:
            return stocks

        # DB 无数据，走 AkShare 拉取
        try:
            import akshare as ak
            import pandas as pd
        except Exception as e:
            logger.warning(f"AkShare 不可用，无法补拉 {trade_date} 涨停池: {e}")
            return []

        try:
            query_date = trade_date.strftime("%Y%m%d")
            df = await asyncio.to_thread(ak.stock_zt_pool_em, date=query_date)
            if df is None or df.empty:
                return []

            normalized = []
            now = datetime.now()
            for row in df.to_dict("records"):
                code = str(row.get("代码", "") or "").strip()
                name = str(row.get("名称", "") or "").strip()
                if not code or not name:
                    continue
                reason = str(row.get("涨停原因") or row.get("涨停原因类别") or row.get("涨停解析") or "").strip()
                normalized.append({
                    "trade_date": trade_date,
                    "trade_time": now,
                    "data_source": "东方财富涨停池",
                    "code": code,
                    "name": name,
                    "latest_price": float(row.get("最新价", 0) or 0),
                    "change_pct": float(row.get("涨跌幅", 0) or 0),
                    "first_limit_time": str(row.get("首次涨停时间") or row.get("首次封板时间") or "").strip(),
                    "last_limit_time": str(row.get("最后涨停时间") or row.get("最后封板时间") or "").strip(),
                    "open_times": int(row.get("炸板次数", 0) or 0),
                    "board_count": int(row.get("连板数", 1) or 1),
                    "limit_stat": str(row.get("涨停统计", "") or "").strip(),
                    "turnover_rate": float(row.get("换手率", 0) or 0),
                    "amount": float(row.get("成交额", 0) or 0),
                    "seal_amount": float(row.get("封单金额") or row.get("封板资金") or 0),
                    "circulation_value": float(row.get("流通市值", 0) or 0),
                    "industry": str(row.get("所属行业") or row.get("行业") or "").strip(),
                    "reason": reason,
                    "raw": row,
                })

            if normalized:
                await self.db_manager.save_limit_up_stocks(normalized, trade_date=trade_date, replace=True)
                logger.info(f"连板龙头: 补拉 {trade_date} 涨停池 {len(normalized)} 只并入库")
                # 重新读库，拿到统一字段格式
                stocks = await self.db_manager.get_limit_up_stocks(trade_date=trade_date)
                return stocks or []
            return []
        except Exception as e:
            logger.warning(f"连板龙头: 补拉 {trade_date} 涨停池失败: {e}")
            return []

    @staticmethod
    def _is_300_or_688(code: str) -> bool:
        return code.startswith("300") or code.startswith("301") or code.startswith("688")

    async def _load_concept_map_for_date(self) -> Dict[str, list]:
        """
        从 stock_concept_map 表查当日全量 个股代码→概念板块名列表 映射。

        表结构：stock_concept_map(code, concept_name, update_date)
        写入时机：main.py 启动时 popularity_service.build_industry_map /
                  build_concept_map 后台构建并调 db_manager.save_stock_concept_map 入库。
        查询：db_manager.get_stock_concept_map(code=None) 一次性返回当日全量 dict。

        失败或表为空时返回空 dict，调用方自行降级为"暂无原因"。
        """
        try:
            return await self.db_manager.get_stock_concept_map() or {}
        except Exception:
            return {}

    @staticmethod
    def _get_concept_reason(code: str, concept_map: Dict[str, list]) -> str:
        """
        从给定的概念映射中按股票代码取所属概念板块名，拼接为"涨停原因"文本
        （最多取 3 个，用 "+" 连接，对齐东方财富涨停池的"机器人+减速器"风格）。

        参数:
            code: 6位股票代码
            concept_map: {code: [concept_name, ...]}，由 _load_concept_map_for_date 预先查出

        映射为空（表未就绪或股票无所属概念）时返回空字符串，
        调用方自行降级为"暂无原因"。
        """
        if not code or not concept_map:
            return ""
        concepts = concept_map.get(str(code).strip(), []) or []
        if not concepts:
            return ""
        return "+".join(concepts[:3])

    def _build_leader_groups(self, stocks: list) -> Dict[str, list]:
        """
        从某日涨停股列表(按 board_count DESC 排序)中，提取三组龙头：
        - first: 全市场最高连板数对应的股票列表
        - second: 次高连板数对应的股票列表
        - highest300: 300/688 股票里最高连板数对应的股票列表
        """
        if not stocks:
            return {"first": [], "second": [], "highest300": []}

        # 去重连板数，降序
        distinct_boards = sorted({int(s.get("board_count", 1) or 1) for s in stocks}, reverse=True)

        first_count = distinct_boards[0]
        second_count = distinct_boards[1] if len(distinct_boards) > 1 else 0

        first = [s for s in stocks if int(s.get("board_count", 1) or 1) == first_count]
        second = [s for s in stocks if int(s.get("board_count", 1) or 1) == second_count] if second_count else []

        # 300/688 最高板
        ths_stocks = [s for s in stocks if self._is_300_or_688(str(s.get("code", "")))]
        highest300 = []
        if ths_stocks:
            ths_max = max(int(s.get("board_count", 1) or 1) for s in ths_stocks)
            highest300 = [s for s in ths_stocks if int(s.get("board_count", 1) or 1) == ths_max]

        return {"first": first, "second": second, "highest300": highest300}

    async def get_consecutive_leader_chart(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """连板龙头图表数据：按区间每日返回三组连板数/标签/tooltip。"""
        import logging
        logger = logging.getLogger(__name__)

        try:
            sd = datetime.strptime(start_date, "%Y-%m-%d").date()
            ed = datetime.strptime(end_date, "%Y-%m-%d").date()
        except Exception:
            return {"dates": [], "series": {"first": [], "second": [], "highest300": []},
                    "labels": {"first": [], "second": [], "highest300": []}, "tooltips": {}}

        # 遍历区间，只取工作日
        from datetime import timedelta
        dates = []
        cur = sd
        while cur <= ed:
            if cur.weekday() < 5:  # 周一~周五
                dates.append(cur)
            cur += timedelta(days=1)

        chart_dates = []
        series_first, series_second, series_highest300 = [], [], []
        labels_first, labels_second, labels_highest300 = [], [], []
        tooltips = {}

        for d in dates:
            stocks = await self._ensure_limit_up_stocks(d)
            groups = self._build_leader_groups(stocks)
            # 每日预查一次概念映射（当日全量），传给 tooltip 闭包按 code 查
            concept_map = await self._load_concept_map_for_date()

            date_label = f"{d.month}月{d.day:02d}日"
            chart_dates.append(date_label)

            def _series_value(group):
                if not group:
                    return 0
                return int(group[0].get("board_count", 1) or 1)

            def _label(group):
                if not group:
                    return ""
                bc = int(group[0].get("board_count", 1) or 1)
                if len(group) == 1:
                    return f"{group[0].get('name', '')}({bc})"
                return f"{bc}连板({len(group)}只)"

            def _tooltip_items(group):
                items = []
                for s in group:
                    code = str(s.get("code", "")).strip()
                    reason = (
                        s.get("reason", "")
                        or self._get_concept_reason(code, concept_map)
                        or s.get("industry", "")
                        or ""
                    )
                    items.append({
                        "name": s.get("name", ""),
                        "boards": int(s.get("board_count", 1) or 1),
                        "reason": reason,
                    })
                return items

            series_first.append(_series_value(groups["first"]))
            series_second.append(_series_value(groups["second"]))
            series_highest300.append(_series_value(groups["highest300"]))

            labels_first.append(_label(groups["first"]))
            labels_second.append(_label(groups["second"]))
            labels_highest300.append(_label(groups["highest300"]))

            tooltips[date_label] = {
                "first": _tooltip_items(groups["first"]),
                "second": _tooltip_items(groups["second"]),
                "highest300": _tooltip_items(groups["highest300"]),
            }

        return {
            "dates": chart_dates,
            "series": {"first": series_first, "second": series_second, "highest300": series_highest300},
            "labels": {"first": labels_first, "second": labels_second, "highest300": labels_highest300},
            "tooltips": tooltips,
        }

    async def get_consecutive_leader_table(self, start_date: str, end_date: str) -> list:
        """连板龙头表格数据：按区间每日返回三组股票卡片。"""
        import logging
        logger = logging.getLogger(__name__)

        try:
            sd = datetime.strptime(start_date, "%Y-%m-%d").date()
            ed = datetime.strptime(end_date, "%Y-%m-%d").date()
        except Exception:
            return []

        from datetime import timedelta
        result = []
        cur = sd
        while cur <= ed:
            if cur.weekday() >= 5:
                cur += timedelta(days=1)
                continue

            stocks = await self._ensure_limit_up_stocks(cur)
            groups = self._build_leader_groups(stocks)
            # 每日预查一次概念映射（当日全量），传给 _to_cards 按 code 查
            concept_map = await self._load_concept_map_for_date()

            def _to_cards(group, group_type):
                cards = []
                for s in group:
                    code = str(s.get("code", "")).strip()
                    # 涨停原因优先级：DB 的 reason（几乎总为空） → 个股所属概念板块名 → 空
                    reason_val = (
                        s.get("reason", "")
                        or self._get_concept_reason(code, concept_map)
                    )
                    seal_amount = float(s.get("seal_amount", 0) or 0)
                    turnover_rate = float(s.get("turnover_rate", 0) or 0)
                    cards.append({
                        "name": s.get("name", ""),
                        "code": s.get("code", ""),
                        "firstLimitTime": s.get("first_limit_time", "") or "--",
                        "reason": reason_val,
                        "info": s.get("industry", "") or "--",
                        "desc": "",
                        "sealAmount": seal_amount,
                        "turnoverRate": turnover_rate,
                        "boards": int(s.get("board_count", 1) or 1),
                        "tag": "",
                        "type": group_type,
                    })
                return cards

            result.append({
                "date": cur.strftime("%Y-%m-%d"),
                "first": _to_cards(groups["first"], "first"),
                "second": _to_cards(groups["second"], "second"),
                "highest300": _to_cards(groups["highest300"], "highest300"),
            })
            cur += timedelta(days=1)

        return result