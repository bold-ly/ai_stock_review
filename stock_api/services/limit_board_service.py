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
from core.cache import async_cache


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
        
        from stock_ai_system.trading_utils import (
            is_trading_day,
            is_pre_market_or_holiday,
            get_latest_closed_trading_day,
            shanghai_now,
        )
        now_sh = shanghai_now()
        today_sh = now_sh.date()

        # 如果指定了日期
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                if not is_trading_day(date_obj):
                    ref_dt = datetime.combine(date_obj, datetime.min.time()).replace(hour=15)
                    fallback_date = get_latest_closed_trading_day(ref_dt, cutoff_hour=9, cutoff_minute=25)
                    historical_data = await self.db_manager.get_limit_board_statistics(trade_date=fallback_date)
                    if historical_data:
                        historical_data['from_database'] = True
                        historical_data['is_historical'] = True
                        historical_data['historical_date'] = fallback_date.strftime('%Y-%m-%d')
                        historical_data['trade_date'] = fallback_date.strftime('%Y-%m-%d')
                        logger.info(f"请求日期 {trade_date} 非交易日，回落返回最近交易日 {fallback_date} 涨停板统计")
                        return historical_data
                    return await self._get_latest_limit_board_data(
                        days_back=14,
                        before_date=fallback_date,
                        exclude_date=today_sh,
                    )
                if date_obj == today_sh:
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

        # 非交易日（周末/法定节假日）或盘前（09:25前）严禁穿透拉取东财或按今日日期入库，直接回退最近交易日
        if not is_trading_day(today_sh) or is_pre_market_or_holiday(now_sh):
            reason = "非交易日" if not is_trading_day(today_sh) else "尚未开盘"
            fallback_date = get_latest_closed_trading_day(now_sh, cutoff_hour=9, cutoff_minute=25)
            logger.info(f"当前 {today_sh} {reason}，跳过实时拉取，回退最近交易日 {fallback_date} 涨停板统计")
            historical_data = await self.db_manager.get_limit_board_statistics(trade_date=fallback_date)
            if historical_data:
                historical_data['from_database'] = True
                historical_data['is_historical'] = True
                historical_data['historical_date'] = fallback_date.strftime('%Y-%m-%d')
                historical_data['trade_date'] = fallback_date.strftime('%Y-%m-%d')
                return historical_data
            return await self._get_latest_limit_board_data(
                days_back=14,
                before_date=fallback_date,
                exclude_date=today_sh,
            )
        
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
                    dashboard_cache.set(cache_key, existing_data, ttl_seconds=20)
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
                is_hist = bool(result.get('is_historical'))
                result['from_database'] = bool(result.get('from_database', False))
                result['is_historical'] = is_hist
                result['data_source'] = result.get('data_source', '东方财富')

                # 仅非历史回退结果写入实时缓存与当日库，防止历史快照覆盖今日数据
                if not is_hist:
                    if not trade_date:
                        dashboard_cache.set(cache_key, result, ttl_seconds=20)

                    if is_trading_day(today_sh) and result.get('data_source') != '数据库':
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
    
    async def _get_latest_limit_board_data(
        self,
        days_back: int = 7,
        before_date: Optional[date] = None,
        exclude_date: Optional[date] = None,
    ) -> Optional[Dict[str, Any]]:
        """获取最近的涨停板历史数据作为回退（严格避开非交易日与被排除的当日日期）"""
        import logging
        from datetime import timedelta
        from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
        logger = logging.getLogger(__name__)
        
        today_sh = shanghai_now().date()
        start_date = before_date or today_sh
        
        for i in range(days_back):
            check_date = start_date - timedelta(days=i)
            # 跳过非交易日（周末及法定节假日）以及显式排除日期（如盘前/回退场景的当日）
            if exclude_date and check_date >= exclude_date:
                continue
            if not is_a_share_session(check_date):
                continue
                
            try:
                historical_data = await self.db_manager.get_limit_board_statistics(trade_date=check_date)
                if historical_data:
                    is_hist = check_date < today_sh
                    logger.info(f"找到 {check_date} 的涨停板{'历史' if is_hist else '当日'}数据作为回退")
                    historical_data['from_database'] = True
                    historical_data['is_historical'] = is_hist
                    if is_hist:
                        historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    else:
                        historical_data.pop('historical_date', None)
                    historical_data['trade_date'] = check_date.strftime('%Y-%m-%d')
                    historical_data['data_source'] = '数据库'
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 涨停板历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的涨停板历史数据")
        return {
            "success": False,
            "message": f"未能获取到最近 {days_back} 天内的涨停板历史数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": start_date.strftime('%Y-%m-%d'),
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

    @async_cache(ttl_seconds=60)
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
            
        # 组装返回数据，与前端 mock 保持兼容并加入完整原始数据
        data = []
        for i in range(len(dates)):
            item = stats_history[i]
            date_key = item['trade_date'].strftime('%Y-%m-%d')
            effect_item = effect_map.get(date_key, {})
            
            data.append({
                'date': date_key, # Use standard YYYY-MM-DD
                'earnEffect': earnEffect[i],
                'dumpFactor': dumpFactor[i],
                'supportLine': supportLine[i],
                'sealAmount': sealAmount[i],
                
                # Raw fields for new dashboard
                'limit_up_count': item.get('limit_up_count', 0),
                'limit_down_count': item.get('limit_down_count', 0),
                'bomb_count': item.get('bomb_count', 0),
                'seal_rate': round((item.get('limit_up_count', 0) / (item.get('limit_up_count', 0) + item.get('bomb_count', 0)) * 100), 1) if (item.get('limit_up_count', 0) + item.get('bomb_count', 0)) > 0 else 0,
                'bomb_rate': item.get('bomb_rate', 0),
                'max_continuous_board': item.get('max_board_count', 0),
                'yesterday_performance': effect_item.get('profit_rate', 0), # Profit rate as yesterday performance
                'continuous_board_count': sum([item.get('two_board',0), item.get('three_board',0), item.get('high_board',0)])
            })
            
        return data

    @staticmethod
    def _board_counts_from_stocks(stocks: list) -> Dict[int, int]:
        """按连板数统计涨停家数"""
        counts: Dict[int, int] = {}
        for s in stocks or []:
            bc = int(s.get('board_count', 1) or 1)
            counts[bc] = counts.get(bc, 0) + 1
        return counts

    @staticmethod
    def _step_promotion_rate(curr_count: int, prev_count: int) -> float:
        """N→N+1 晋级率，上限 100%"""
        if prev_count <= 0:
            return 0.0
        return round(min(100.0, curr_count / prev_count * 100), 2)

    async def _board_counts_for_date(self, trade_date, cache: Dict[Any, Dict[int, int]]) -> Dict[int, int]:
        if trade_date not in cache:
            stocks = await self._ensure_limit_up_stocks(trade_date)
            cache[trade_date] = self._board_counts_from_stocks(stocks)
        return cache[trade_date]

    @async_cache(ttl_seconds=60)
    async def get_promotion_rate_history(self, days: int = 20, end_date: str = None) -> list:
        """
        获取板数晋级率分析数据 (用于前端图2)
        需要多取一天来作为第一天的分母
        """
        stats_history = await self.db_manager.get_limit_board_statistics_history(limit=days + 1, end_date=end_date)
        
        if len(stats_history) <= 1:
            return []
        
        board_cache: Dict[Any, Dict[int, int]] = {}
        
        # 并发预加载所有需要日期的连板数据，防止串行查询导致超时
        all_dates = [day['trade_date'] for day in stats_history]
        async def _preload(trade_date):
            await self._board_counts_for_date(trade_date, board_cache)
            
        await asyncio.gather(*[_preload(d) for d in all_dates], return_exceptions=True)

        data = []
        for i in range(1, len(stats_history)):
            prev_day = stats_history[i - 1]
            curr_day = stats_history[i]
            
            prev_date = prev_day['trade_date']
            curr_date = curr_day['trade_date']
            date_str = curr_date.strftime('%m-%d') if hasattr(curr_date, 'strftime') else str(curr_date)[5:10]
            
            prev_counts = board_cache.get(prev_date, {})
            curr_counts = board_cache.get(curr_date, {})
            
            prev_1 = prev_counts.get(1, 0)
            prev_2 = prev_counts.get(2, 0)
            prev_3 = prev_counts.get(3, 0)
            prev_4 = prev_counts.get(4, 0)
            prev_5 = prev_counts.get(5, 0)
            prev_6 = prev_counts.get(6, 0)
            
            curr_1 = curr_counts.get(1, 0)
            curr_2 = curr_counts.get(2, 0)
            curr_3 = curr_counts.get(3, 0)
            curr_4 = curr_counts.get(4, 0)
            curr_5 = curr_counts.get(5, 0)
            curr_6 = curr_counts.get(6, 0)
            curr_7p = sum(c for bc, c in curr_counts.items() if bc >= 7)
            
            rate1to2 = self._step_promotion_rate(curr_2, prev_1)
            rate2to3 = self._step_promotion_rate(curr_3, prev_2)
            rate3to4 = self._step_promotion_rate(curr_4, prev_3)
            rate4to5 = self._step_promotion_rate(curr_5, prev_4)
            rate5to6 = self._step_promotion_rate(curr_6, prev_5)
            rate6to7 = self._step_promotion_rate(curr_7p, prev_6)
            
            total_prev = prev_1 + prev_2 + prev_3 + prev_4 + prev_5 + prev_6 + sum(
                c for bc, c in prev_counts.items() if bc >= 7
            )
            total_curr_promoted = curr_2 + curr_3 + curr_4 + curr_5 + curr_6 + curr_7p
            avgRate = self._step_promotion_rate(total_curr_promoted, total_prev)
            
            high_board = sum(c for bc, c in curr_counts.items() if bc >= 4)
            
            item_data = {
                'date': date_str,
                'rates': {
                    'rate1to2': rate1to2,
                    'rate2to3': rate2to3,
                    'rate3to4': rate3to4,
                    'rate4to5': rate4to5,
                    'rate5to6': rate5to6,
                    'rate6to7': rate6to7,
                    'avgRate': avgRate,
                },
                'details': {
                    '1板': curr_1,
                    '2板': curr_2,
                    '3板': curr_3,
                    '4板': curr_4,
                    '5板': curr_5,
                    '6板': curr_6,
                    '7板及以上': curr_7p,
                    '高度板(4+)': high_board,
                },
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

    # 东方财富概念板块中混入的非题材标签（指数/风格/技术信号/事件），展示"涨停原因/涨停信息"时过滤掉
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
    def _filter_concepts(cls, concepts: list) -> list:
        """过滤掉非题材的概念标签，保留真正的题材/概念板块名。"""
        if not concepts:
            return []
        return [c for c in concepts if c not in cls._NOISE_CONCEPTS]

    @staticmethod
    def _get_concept_list(code: str, concept_map: Dict[str, list]) -> list:
        """按股票代码取过滤后的概念板块名列表。"""
        if not code or not concept_map:
            return []
        raw = concept_map.get(str(code).strip(), []) or []
        return LimitBoardService._filter_concepts(raw)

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
        concepts = LimitBoardService._filter_concepts(
            concept_map.get(str(code).strip(), []) or [])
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
        """连板龙头表格数据：按区间每日返回三组股票卡片。

        卡片字段：
          - reason   涨停原因：首个题材概念（无概念时降级行业）
          - info     涨停信息：全部题材概念用 "+" 拼接（无概念时降级行业）
          - analysis 涨停分析：F10 公司简介，当前留空（后续由独立接口懒加载）
        """
        import logging
        logger = logging.getLogger(__name__)

        try:
            sd = datetime.strptime(start_date, "%Y-%m-%d").date()
            ed = datetime.strptime(end_date, "%Y-%m-%d").date()
        except Exception:
            return []

        from datetime import timedelta

        # 1. 概念映射（当日全量，按 code 查）
        concept_map = await self._load_concept_map_for_date()

        # 2. 逐日取涨停股 → 三组龙头
        daily_groups: list = []
        cur = sd
        while cur <= ed:
            if cur.weekday() >= 5:
                cur += timedelta(days=1)
                continue
            stocks = await self._ensure_limit_up_stocks(cur)
            groups = self._build_leader_groups(stocks)
            daily_groups.append((cur.strftime("%Y-%m-%d"), groups))
            cur += timedelta(days=1)

        # 3. F10 公司简介（涨停分析）改为后台异步补全，不在表格接口同步等待
        #    避免接口耗时 20+ 秒导致前端页面长时间空白
        f10_map: Dict[str, dict] = {}

        # 4. 第二遍：组装卡片
        def _to_cards(group, group_type):
            cards = []
            for s in group:
                code = str(s.get("code", "")).strip()
                concepts = self._get_concept_list(code, concept_map)
                industry = (s.get("industry", "") or "").strip()
                # 涨停原因：DB reason → 首个题材概念 → 行业 → "暂无原因"
                reason_val = (
                    str(s.get("reason", "") or "").strip()
                    or (concepts[0] if concepts else "")
                    or industry
                )
                # 涨停信息：全部题材概念 "+" 拼接 → 行业 → "--"
                if concepts:
                    info_val = "+".join(concepts)
                elif industry:
                    info_val = industry
                else:
                    info_val = "--"
                # 涨停分析：F10 公司简介
                f10 = f10_map.get(code, {})
                analysis_val = str(f10.get("mainBusiness", "") or "").strip()
                seal_amount = float(s.get("seal_amount", 0) or 0)
                turnover_rate = float(s.get("turnover_rate", 0) or 0)
                cards.append({
                    "name": s.get("name", ""),
                    "code": s.get("code", ""),
                    "firstLimitTime": s.get("first_limit_time", "") or "--",
                    "reason": reason_val or "暂无原因",
                    "info": info_val,
                    "analysis": analysis_val,
                    "desc": "",
                    "sealAmount": seal_amount,
                    "turnoverRate": turnover_rate,
                    "boards": int(s.get("board_count", 1) or 1),
                    "tag": "",
                    "type": group_type,
                })
            return cards

        result = []
        # 将日期倒序，确保最新的一天在最前面
        for date_str, groups in reversed(daily_groups):
            result.append({
                "date": date_str,
                "first": _to_cards(groups["first"], "first"),
                "second": _to_cards(groups["second"], "second"),
                "highest300": _to_cards(groups["highest300"], "highest300"),
            })
        return result

    # ── 涨停梯队 ──────────────────────────────────────────────

    @staticmethod
    def _format_amount(val: float) -> str:
        """将金额（元）格式化为中文习惯：≥1亿显示'亿'、≥1万显示'万'、否则'元'。"""
        try:
            val = float(val or 0)
        except Exception:
            val = 0.0
        if val >= 1e8:
            return f"{val / 1e8:.2f}亿"
        if val >= 1e4:
            return f"{val / 1e4:.2f}万"
        return f"{val:.2f}元"

    @staticmethod
    def _format_days(stock: dict) -> str:
        """格式化连板天数描述，如 '6天6板'。优先取 limit_stat，否则用 board_count 拼。"""
        limit_stat = str(stock.get("limit_stat", "") or "").strip()
        if limit_stat:
            return limit_stat
        bc = int(stock.get("board_count", 1) or 1)
        return f"{bc}天{bc}板"

    @staticmethod
    def _sort_stocks(stocks: list, sort: str) -> list:
        """按指定字段对股票列表排序。"""
        if not stocks:
            return stocks
        if sort == "seal":
            return sorted(stocks, key=lambda s: float(s.get("seal_amount", 0) or 0), reverse=True)
        if sort == "seal_ratio":
            def _ratio(s):
                seal = float(s.get("seal_amount", 0) or 0)
                circ = float(s.get("circulation_value", 0) or 0)
                return seal / circ if circ > 0 else 0
            return sorted(stocks, key=_ratio, reverse=True)
        if sort == "time":
            return sorted(stocks, key=lambda s: str(s.get("first_limit_time", "") or ""))
        if sort == "days":
            return sorted(stocks, key=lambda s: int(s.get("board_count", 1) or 1), reverse=True)
        return stocks

    async def get_echelon_matrix(self, end_date: str, days: int) -> Dict[str, Any]:
        """
        涨停梯队分布矩阵：按结束日期向前取 days 个交易日，
        每日统计 1板~10板各自数量，组装成矩阵。

        返回:
            {
                dates: ['06/05', '06/04', ...],   # 降序（最新在前）
                rows: [
                    { level: '1板', cells: [{ text: '1板(62)' } | null, ...] },
                    ...
                    { level: '10板', cells: [...] }
                ]
            }
        """
        try:
            if end_date:
                end_date = str(end_date).strip().split(' ')[0].split('T')[0]
            ed = datetime.strptime(end_date, "%Y-%m-%d").date()
        except Exception:
            return {"dates": [], "rows": []}

        from datetime import timedelta

        # 生成交易日列表（只取周一至周五），降序排列（最新在前）
        trade_dates = []
        cur = ed
        while len(trade_dates) < days:
            if cur.weekday() < 5:
                trade_dates.append(cur)
            cur -= timedelta(days=1)

        # 预加载概念映射（当日全量，历史日期也用当日映射近似）
        concept_map = await self._load_concept_map_for_date()

        board_levels = list(range(1, 11))
        level_labels = [f"{i}板" for i in board_levels]

        date_labels = []
        # rows_cells[level_idx] = [cell_for_date_0, cell_for_date_1, ...]
        rows_cells = [[] for _ in board_levels]

        for d in trade_dates:
            stocks = await self._ensure_limit_up_stocks(d)
            date_label = f"{d.month:02d}/{d.day:02d}"
            date_labels.append(date_label)

            # 按连板数分组
            board_groups = {}
            for s in stocks:
                bc = int(s.get("board_count", 1) or 1)
                board_groups.setdefault(bc, []).append(s)

            for idx, level in enumerate(board_levels):
                group = board_groups.get(level, [])
                if not group:
                    rows_cells[idx].append(None)
                    continue

                count_at_level = len(group)
                if count_at_level == 1:
                    # 只有一只，显示 "股票名(概念简称)"
                    s = group[0]
                    code = str(s.get("code", "")).strip()
                    reason = self._get_concept_reason(code, concept_map) or s.get("industry", "") or ""
                    reason_short = reason.split("+")[0] if reason else ""
                    text = f"{s.get('name', '')}({reason_short})" if reason_short else f"{s.get('name', '')}"
                else:
                    # 多只，显示 "X板(N只)"
                    text = f"{level}板({count_at_level}只)"

                stock_list = []
                for s in group:
                    c = str(s.get("code", "")).strip()
                    r = self._get_concept_reason(c, concept_map) or s.get("industry", "") or ""
                    
                    # 尝试从 concept_map 取出所有的概念列表，如果没有则回退到 industry
                    raw_concepts = concept_map.get(c, [])
                    if raw_concepts:
                        from core.concept_display_filter import resolve_theme_echelon_concepts
                        resolved = resolve_theme_echelon_concepts(raw_concepts)
                        concept_list = resolved if resolved else [s.get("industry", "未分类")]
                    else:
                        concept_list = [s.get("industry", "未分类")]

                    primary_concept = concept_list[0] if concept_list else "未分类"

                    raw_time = str(s.get("first_limit_time", "")).strip()
                    digits = "".join(c for c in raw_time if c.isdigit())
                    formatted_time = f"{digits[:2]}:{digits[2:4]}:{digits[4:]}" if len(digits) == 6 else raw_time

                    stock_list.append({
                        "code": c,
                        "name": str(s.get("name", "")).strip(),
                        "firstSealTime": formatted_time,
                        "latestPrice": float(s.get("latest_price", 0.0) or 0.0),
                        "changePct": float(s.get("change_pct", 0.0) or 0.0),
                        "circulatingValue": float(s.get("circulation_value", 0.0) or 0.0),
                        "ztStat": str(s.get("limit_stat", "")).strip(),
                        "boardCount": int(s.get("board_count", 1) or 1),
                        "reason": r, # 完整的 + 拼接的原因
                        "primaryConcept": primary_concept # 用于前端分组
                    })

                rows_cells[idx].append({"text": text, "stocks": stock_list})

        rows = []
        for idx, label in enumerate(level_labels):
            rows.append({"level": label, "cells": rows_cells[idx]})

        return {"dates": date_labels, "rows": rows}

    async def get_daily_echelon(self, end_date: str, sort: str = "seal") -> Dict[str, Any]:
        """
        每日涨停梯队明细：取 end_date + 前 4 个交易日（共 5 天，降序）。
        只展示 3板及以上（与前端 mock 一致，1板/2板数量太多不适合卡片展示）。

        返回:
            {
                columns: [{ date: '20260609(周二)', total: 52, rate: '13.0%' }, ...],
                rows: [
                    { level: '6板', cells: [{ total, rate, stocks: [...] }, ...] },
                    ...
                ]
            }
        """
        try:
            if end_date:
                end_date = str(end_date).strip().split(' ')[0].split('T')[0]
            ed = datetime.strptime(end_date, "%Y-%m-%d").date()
        except Exception:
            return {"columns": [], "rows": []}

        from datetime import timedelta

        weekday_map = {0: "周一", 1: "周二", 2: "周三", 3: "周四", 4: "周五", 5: "周六", 6: "周日"}

        # 取 5 个交易日（降序，最新在前）
        trade_dates = []
        cur = ed
        while len(trade_dates) < 5:
            if cur.weekday() < 5:
                trade_dates.append(cur)
            cur -= timedelta(days=1)

        # 预加载概念映射
        concept_map = await self._load_concept_map_for_date()

        # 获取每日涨停股明细并按板数分组
        daily_stocks = []   # daily_stocks[i] = {board_count: [stock, ...], ...}
        daily_counts = []   # daily_counts[i] = {board_count: count, ...}
        for d in trade_dates:
            stocks = await self._ensure_limit_up_stocks(d)
            groups = {}
            counts = {}
            for s in stocks:
                bc = int(s.get("board_count", 1) or 1)
                groups.setdefault(bc, []).append(s)
                counts[bc] = counts.get(bc, 0) + 1
            daily_stocks.append(groups)
            daily_counts.append(counts)

        # 构造 columns
        columns = []
        for i, d in enumerate(trade_dates):
            total = sum(daily_counts[i].values())
            # 整体晋级率 = 当日2板及以上总数 / 前一交易日(更早日期)1板及以上总数
            if i + 1 < len(trade_dates):
                prev_total = sum(daily_counts[i + 1].values())
                curr_promoted = sum(c for bc, c in daily_counts[i].items() if bc >= 2)
                rate_val = round(curr_promoted / prev_total * 100, 1) if prev_total > 0 else 0.0
            else:
                rate_val = 0.0
            date_str = f"{d.strftime('%Y%m%d')}({weekday_map[d.weekday()]})"
            columns.append({"date": date_str, "total": total, "rate": f"{rate_val}%"})

        # 确定要展示的板级别：3板~10板中，至少一天有数据的
        show_levels = []
        for level in range(10, 2, -1):  # 10, 9, ..., 3
            has_data = any(daily_counts[i].get(level, 0) > 0 for i in range(len(trade_dates)))
            if has_data:
                show_levels.append(level)

        # 构造 rows
        rows = []
        for level in show_levels:
            cells = []
            for i in range(len(trade_dates)):
                groups = daily_stocks[i]
                stocks_at_level = groups.get(level, [])
                count_at_level = len(stocks_at_level)

                # 晋级率 = 当日N板数 / 前一交易日(N-1)板数 * 100
                if i + 1 < len(trade_dates) and level > 1:
                    prev_count = daily_counts[i + 1].get(level - 1, 0)
                    cell_rate = round(count_at_level / prev_count * 100, 1) if prev_count > 0 else 0.0
                else:
                    cell_rate = 0.0

                # 排序并构造股票卡片
                sorted_stocks = self._sort_stocks(stocks_at_level, sort)
                cards = []
                for s in sorted_stocks:
                    code = str(s.get("code", "")).strip()
                    reason_val = self._get_concept_reason(code, concept_map) or s.get("industry", "") or ""
                    cards.append({
                        "name": s.get("name", ""),
                        "code": s.get("code", ""),
                        "time": s.get("first_limit_time", "") or "--",
                        "days": self._format_days(s),
                        "seal": self._format_amount(s.get("seal_amount", 0)),
                        "flow": self._format_amount(s.get("circulation_value", 0)),
                        "reason": reason_val.split("+")[0] if reason_val else "",
                        "desc": s.get("industry", "") or "--",
                        "type": 0,
                    })

                cells.append({
                    "total": count_at_level,
                    "rate": f"{cell_rate}%",
                    "stocks": cards,
                })

            rows.append({"level": f"{level}板", "cells": cells})

        return {"columns": columns, "rows": rows}