"""
市场情绪数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any

# 直接导入原有的函数
from stock_ai_system.get_sentiment_data import (
    get_market_sentiment,
    get_limit_up_data_today,
    get_limit_down_data_today,
    get_yesterday_limit_up_performance,
    get_max_continuous_board,
    calculate_sentiment_score,
    get_limit_up_down_timeseries
)

from stock_ai_system.db_manager_async import get_async_db

try:
    from xtquant import xtdata
except Exception:
    xtdata = None

import httpx
from core.config import settings
import asyncio
from core.cache_utils import dashboard_cache
class SentimentService:
    """市场情绪数据服务类"""

    @property
    def db_manager(self):
        return get_async_db()

    def __init__(self):
        self._yesterday_zt_pool_cache = {}

        remote_url = settings.QMT_SERVER_URL.strip() if settings.QMT_SERVER_URL else ""
        if remote_url and not remote_url.startswith(("http://", "https://")):
            remote_url = "http://" + remote_url
        self._remote_url = remote_url.rstrip("/") if remote_url else ""
        self._http_client = None
        if self._remote_url:
            self._http_client = httpx.Client(timeout=300.0, trust_env=False, proxies={"all://": None})
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"SentimentService: 使用远程 QMT，服务器地址: {self._remote_url}")

    def _get_latest_trading_day_str(self, before_days: int = 1) -> str:
        try:
            from stock_ai_system.trading_utils import get_latest_trading_day
            return get_latest_trading_day(before_days=before_days).strftime("%Y%m%d")
        except Exception:
            return (datetime.now() - timedelta(days=before_days)).strftime("%Y%m%d")

    def _get_yesterday_limit_up_performance_qmt(self) -> Optional[Dict[str, Any]]:
        if self._remote_url:
            return self._get_yesterday_limit_up_performance_remote()

        if xtdata is None:
            return None

        yesterday_str = self._get_latest_trading_day_str(before_days=1)
        cached_codes = self._yesterday_zt_pool_cache.get(yesterday_str)
        if cached_codes is None:
            try:
                import akshare as ak
                df = ak.stock_zt_pool_previous_em(date=yesterday_str)
                codes = []
                if df is not None and not df.empty and '代码' in df.columns:
                    codes = df['代码'].astype(str).tolist()
                self._yesterday_zt_pool_cache[yesterday_str] = codes
            except Exception:
                self._yesterday_zt_pool_cache[yesterday_str] = []
        codes = self._yesterday_zt_pool_cache.get(yesterday_str) or []
        if not codes:
            return None

        symbols = []
        for code in codes:
            if not code:
                continue
            if code.startswith('8') or code.startswith('4'):
                symbols.append(f"{code}.BJ")
            elif code.startswith('6') or code.startswith('11'):
                symbols.append(f"{code}.SH")
            else:
                symbols.append(f"{code}.SZ")

        ticks = xtdata.get_full_tick(symbols)
        if not ticks:
            return None

        total = 0.0
        n = 0
        up_count = 0
        down_count = 0

        for _, tick in ticks.items():
            try:
                last_price = float(tick.get('lastPrice', 0) or 0)
                last_close = float(tick.get('lastClose', 0) or 0)
            except Exception:
                continue
            if last_close <= 0 or last_price <= 0:
                continue
            pct = (last_price - last_close) / last_close * 100
            total += pct
            n += 1
            if pct > 0:
                up_count += 1
            elif pct < 0:
                down_count += 1

        if n <= 0:
            return None

        return {
            "yesterday_avg_change": round(total / n, 2),
            "yesterday_up_count": up_count,
            "yesterday_down_count": down_count
        }

    def _get_yesterday_limit_up_performance_remote(self) -> Optional[Dict[str, Any]]:
        """通过 HTTP 调用远程 QMT API 获取昨日涨停表现"""
        try:
            import time
            url = f"{self._remote_url}/api/v1/qmt_market/metrics"
            resp = None
            last_err = None
            for attempt in range(5):
                try:
                    resp = self._http_client.get(url)
                    resp.raise_for_status()
                    break
                except httpx.RequestError as e:
                    last_err = e
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"远程 QMT 获取昨日涨停表现失败 ({url})，重试 {attempt+1}/5: {e}")
                    time.sleep(5)
            
            if resp is None and last_err is not None:
                raise last_err
                
            api_result = resp.json()

            if not api_result.get("success"):
                return None

            sentiment = api_result.get("data", {}).get("sentiment", {})
            premium = sentiment.get("yesterday_premium", 0)
            zt_count = sentiment.get("yesterday_zt_count", 0)

            # 从溢价方向推断涨跌家数
            if premium > 0:
                up_count = int(zt_count * 0.7)
                down_count = zt_count - up_count
            elif premium < 0:
                down_count = int(zt_count * 0.7)
                up_count = zt_count - down_count
            else:
                up_count = zt_count // 2
                down_count = zt_count - up_count

            return {
                "yesterday_avg_change": round(premium, 2),
                "yesterday_up_count": up_count,
                "yesterday_down_count": down_count
            }

        except (httpx.RequestError, Exception) as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"远程 QMT 获取昨日涨停表现失败: {e}")
            return None

    async def get_market_sentiment(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取市场情绪数据 - 优先获取实时数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 市场情绪数据
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                historical_data = await self.db_manager.get_market_sentiment(trade_date=date_obj)
                if historical_data:
                    logger.info(f"从数据库获取到 {trade_date} 的情绪数据")
                    return historical_data
                else:
                    logger.warning(f"数据库中未找到 {trade_date} 的情绪数据")
                    return None
            except Exception as e:
                logger.error(f"获取指定日期情绪数据失败: {e}")
                return None
        
        cache_key = "sentiment_market_realtime"
        
        # 1. 检查内存缓存
        if not force_refresh:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取市场情绪数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录
            try:
                existing_data = await self.db_manager.get_market_sentiment()
                if existing_data:
                    logger.info("从数据库获取到今日情绪数据(纯读库)")
                    
                    try:
                        timeseries_data = await self.db_manager.get_limit_timeseries()
                        existing_data['timeseries_data'] = timeseries_data or []
                    except Exception as e:
                        logger.warning(f"获取分时数据失败: {e}")
                        existing_data['timeseries_data'] = []
                        
                    existing_data['from_database'] = True
                    existing_data['is_historical'] = False
                    # 放入短缓存
                    dashboard_cache.set(cache_key, existing_data)
                    return existing_data
            except Exception as e:
                logger.warning(f"从数据库获取今日情绪数据失败: {e}")
        
        # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
        try:
            logger.info("拉取实时情绪数据(强制刷新或数据库无数据)")
            result = await asyncio.to_thread(get_market_sentiment, retry_count)
            if result:
                try:
                    perf = await asyncio.to_thread(self._get_yesterday_limit_up_performance_qmt)
                    if perf:
                        result.update(perf)
                        result['data_source'] = f"{result.get('data_source', '东方财富')}+QMT"
                except Exception as e:
                    logger.warning(f"QMT获取昨日涨停表现失败: {e}")

                # 标记为实时数据
                result['from_database'] = False
                result['is_historical'] = False
                result['data_source'] = result.get('data_source', '东方财富')
                
                # 更新缓存
                dashboard_cache.set(cache_key, result)
                
                # 保存到数据库
                try:
                    await self.db_manager.save_market_sentiment(result)
                    logger.info("实时情绪数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存情绪数据到数据库失败: {e}")
                return result
        except Exception as e:
            logger.error(f"获取实时情绪数据失败: {e}")
        
        # 如果今日数据也没有，回退到最近的历史数据
        logger.warning("今日数据不存在，尝试获取最近的历史数据")
        return await self._get_latest_sentiment_data(days_back=7)
    
    async def _get_latest_sentiment_data(self, days_back: int = 7) -> Optional[Dict[str, Any]]:
        """获取最近的情绪历史数据作为回退"""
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
                historical_data = await self.db_manager.get_market_sentiment(trade_date=check_date)
                if historical_data:
                    logger.info(f"找到 {check_date} 的情绪历史数据作为回退")
                    
                    try:
                        timeseries_data = await self.db_manager.get_limit_timeseries(trade_date=check_date)
                        historical_data['timeseries_data'] = timeseries_data or []
                    except Exception as e:
                        logger.warning(f"获取分时数据失败: {e}")
                        historical_data['timeseries_data'] = []
                        
                    # 标记为历史数据
                    historical_data['from_database'] = True
                    historical_data['is_historical'] = True
                    historical_data['historical_date'] = check_date.strftime('%Y-%m-%d')
                    historical_data['data_source'] = '数据库'
                    return historical_data
            except Exception as e:
                logger.warning(f"获取 {check_date} 情绪历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到最近 {days_back} 天内的情绪历史数据")
        return {
            "success": False,
            "message": f"未能获取最近 {days_back} 天内的情绪历史数据，请检查网络连接或稍后重试",
            "data": [],
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    

    
    async def get_sentiment_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取情绪数据摘要
        
        返回:
            dict: 情绪数据摘要
        """
        sentiment_data = await self.get_market_sentiment(retry_count, force_refresh)
        if not sentiment_data:
            return None
        
        # 计算情绪等级
        sentiment_score = sentiment_data.get('sentiment_score', 0)
        if sentiment_score >= 80:
            sentiment_level = "极度乐观"
        elif sentiment_score >= 60:
            sentiment_level = "乐观"
        elif sentiment_score >= 40:
            sentiment_level = "中性"
        elif sentiment_score >= 20:
            sentiment_level = "悲观"
        else:
            sentiment_level = "极度悲观"
        
        # 构造摘要数据
        summary = {
            'sentiment_score': sentiment_score,
            'sentiment_level': sentiment_level,
            'limit_up_count': sentiment_data.get('limit_up_count', 0),
            'limit_down_count': sentiment_data.get('limit_down_count', 0),
            'net_limit_count': sentiment_data.get('limit_up_count', 0) - sentiment_data.get('limit_down_count', 0),
            'yesterday_avg_change': sentiment_data.get('yesterday_avg_change', 0),
            'max_continuous_board': sentiment_data.get('max_continuous_board', 0),
            'date': sentiment_data.get('date', '')
        }
        
        return summary
    
    def get_limit_up_data_today(self, retry_count: int = 3):
        """获取今日涨停板数据（同步，AKShare直达 — 保留兼容）"""
        return get_limit_up_data_today(retry_count)

    def get_limit_down_data_today(self, retry_count: int = 3):
        """获取今日跌停板数据（同步，AKShare直达 — 保留兼容）"""
        return get_limit_down_data_today(retry_count)

    def get_yesterday_limit_up_performance(self, retry_count: int = 3):
        """获取昨日涨停今日表现"""
        return get_yesterday_limit_up_performance(retry_count)

    def get_max_continuous_board(self, retry_count: int = 3):
        """获取最高连板数"""
        return get_max_continuous_board(retry_count)

    def get_limit_up_down_timeseries(self, retry_count: int = 3):
        """获取涨跌停分时数据（同步，AKShare直达 — 保留兼容）"""
        return get_limit_up_down_timeseries(retry_count)

    # ── DB-first 异步方法（新增）──────────────────────────────────

    async def get_limit_up_stocks_from_db(self, trade_date: str = None) -> dict:
        """
        从 limit_up_stocks 表获取涨停股票列表（DB优先）
        返回: {count: int, stocks: list, source: str}
        """
        import logging
        logger = logging.getLogger(__name__)
        try:
            if trade_date:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            else:
                date_obj = datetime.now().date()
            rows = await self.db_manager.get_limit_up_stocks(trade_date=date_obj)
            if rows:
                logger.info(f"从DB获取涨停股票 {len(rows)} 只 ({date_obj})")
                return {"count": len(rows), "stocks": rows, "source": "db"}
        except Exception as e:
            logger.warning(f"从DB获取涨停股票失败: {e}")
        return {"count": 0, "stocks": [], "source": "none"}

    async def get_limit_timeseries_from_db(self, trade_date: str = None) -> list:
        """
        从 limit_timeseries 表获取涨跌停分时数据（DB优先）
        """
        import logging
        logger = logging.getLogger(__name__)
        try:
            if trade_date:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
            else:
                date_obj = datetime.now().date()
            rows = await self.db_manager.get_limit_timeseries(trade_date=date_obj)
            if rows:
                logger.info(f"从DB获取分时数据 {len(rows)} 条 ({date_obj})")
                return rows
        except Exception as e:
            logger.warning(f"从DB获取分时数据失败: {e}")
        return []
    
    def calculate_sentiment_score(self, limit_up_count: int, continuous_board_rate: float, 
                                yesterday_change: float, bomb_rate: float) -> float:
        """计算情绪分"""
        return calculate_sentiment_score(limit_up_count, continuous_board_rate, yesterday_change, bomb_rate)
    
    async def get_sentiment_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取情绪数据"""
        data = await self.db_manager.get_market_sentiment(trade_date)
        if data:
            try:
                timeseries = await self.db_manager.get_limit_timeseries(trade_date)
                data['timeseries_data'] = timeseries or []
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"获取分时数据失败: {e}")
                data['timeseries_data'] = []
        return data

    async def get_sentiment_cycle(self, start_date: str, end_date: str) -> list:
        """
        获取情绪周期图数据（区间多日）。
        数据全部来自数据库已有三张表，不调用外部接口。
        marketUpRate（市场涨幅%）当前无指数日线数据源，先返回 0。
        """
        import logging
        logger = logging.getLogger(__name__)

        try:
            sd = datetime.strptime(start_date, '%Y-%m-%d').date()
            ed = datetime.strptime(end_date, '%Y-%m-%d').date()
        except Exception:
            return []

        rows = await self.db_manager.get_sentiment_cycle(sd, ed)
        if not rows:
            logger.info(f"情绪周期区间 {start_date}~{end_date} 数据库无数据")
            return []

        # 第一遍：基础字段映射
        items = []
        for r in rows:
            td = r.get('trade_date')
            date_str = td.strftime('%m-%d') if hasattr(td, 'strftime') else str(td)
            two = int(r.get('two_board') or 0)
            three = int(r.get('three_board') or 0)
            high = int(r.get('high_board') or 0)
            total_amount = float(r.get('total_amount') or 0)  # 单位：亿元
            items.append({
                'date': date_str,
                'upCount': int(r.get('limit_up_count') or 0),
                'downCount': int(r.get('limit_down_count') or 0),
                'heightCount': int(r.get('max_continuous_board') or 0),
                'brokenCount': int(r.get('bomb_count') or 0),
                'streakCount': two + three + high,
                'streakSuccessRate': float(r.get('continuous_board_rate') or 0),
                'brokenRate': float(r.get('bomb_rate') or 0),
                'marketUpCount': int(r.get('mkt_up') or 0),
                'marketDownCount': int(r.get('mkt_down') or 0),
                'volume': round(total_amount / 1000, 2),  # 亿 -> 千亿
                'marketUpRate': round(float(r.get('change_pct') or 0), 2),  # 上证指数日涨跌幅%
                'sma5MarketUp': 0.0,
                'xma5MarketDown': 0.0,
            })

        # 第二遍：计算 SMA(5) / XMA(5) —— 5日简单移动平均
        for i, it in enumerate(items):
            window = items[max(0, i - 4): i + 1]
            if window:
                it['sma5MarketUp'] = round(sum(w['marketUpCount'] for w in window) / len(window), 1)
                it['xma5MarketDown'] = round(sum(w['marketDownCount'] for w in window) / len(window), 1)

        return items

    # ---- 分时采样器 ----

    def start_limit_timeseries_sampler(self):
        """启动涨跌停分时数据采样器（异步任务，交易时段每30秒采样一次）"""
        import asyncio
        import logging
        logger = logging.getLogger(__name__)

        if hasattr(self, '_sampler_task') and self._sampler_task and not self._sampler_task.done():
            logger.info("分时采样器已在运行中")
            return

        self._sampler_stop = False

        async def _sample_loop():
            """采样循环 — 纯异步，使用异步连接池"""
            logger.info("涨跌停分时采样器已启动")
            first = True
            while not self._sampler_stop:
                try:
                    now = datetime.now()
                    if now.weekday() < 5:
                        tm = now.hour * 60 + now.minute
                        if 565 <= tm <= 905:
                            if first:
                                await self._do_sample_async()
                                first = False
                            await self._do_sample_async()
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.warning(f"分时采样异常: {e}")
                
                try:
                    await asyncio.sleep(30)
                except asyncio.CancelledError:
                    break

        self._sampler_task = asyncio.create_task(_sample_loop())
        logger.info("涨跌停分时采样器任务已启动 (间隔30秒)")

    def stop_limit_timeseries_sampler(self):
        """停止分时采样器"""
        import logging
        logger = logging.getLogger(__name__)
        if hasattr(self, '_sampler_stop'):
            self._sampler_stop = True
            if hasattr(self, '_sampler_task') and self._sampler_task:
                self._sampler_task.cancel()
            logger.info("涨跌停分时采样器已停止")

    async def _do_sample_async(self) -> None:
        """采集当前时刻的涨停/跌停数量并存入DB（异步，使用全局 async DB 连接池）"""
        import logging
        logger = logging.getLogger(__name__)
        try:
            import akshare as ak
            import asyncio
            import random as _random
            from stock_ai_system.db_manager_async import get_async_db

            await asyncio.sleep(_random.uniform(0.3, 1.0))
            def fetch_up():
                return ak.stock_zt_pool_em(date=datetime.now().strftime("%Y%m%d"))
            df_up = await asyncio.to_thread(fetch_up)
            up_count = len(df_up) if df_up is not None and not df_up.empty else 0

            await asyncio.sleep(_random.uniform(0.3, 0.8))
            def fetch_down():
                return ak.stock_zt_pool_dtgc_em(date=datetime.now().strftime("%Y%m%d"))
            df_down = await asyncio.to_thread(fetch_down)
            down_count = len(df_down) if df_down is not None and not df_down.empty else 0

            # 获取算术平均价和全市场上涨家数
            average_price = 0.0
            total_up_count = 0
            down_5_count = 0
            try:
                # 尝试通过 QMT xtdata 获取所有股票算术平均价
                success_qmt = False
                try:
                    def fetch_xtdata():
                        from xtquant import xtdata
                        if xtdata is not None:
                            all_stocks = xtdata.get_stock_list_in_sector('沪深A股')
                            if all_stocks:
                                return xtdata.get_full_tick(all_stocks)
                        return None
                    
                    full_ticks = await asyncio.to_thread(fetch_xtdata)
                    if full_ticks:
                        prices = []
                        up_cnt = 0
                        down5 = 0
                        for t in full_ticks.values():
                            lp = t.get('lastPrice', 0)
                            lc = t.get('lastClose', 0)
                            if lp > 0:
                                prices.append(lp)
                            if lp > 0 and lc > 0:
                                pct = (lp - lc) / lc * 100
                                if pct > 0:
                                    up_cnt += 1
                                if pct <= -5.0:
                                    down5 += 1
                        
                        if prices:
                            average_price = round(sum(prices) / len(prices), 2)
                            total_up_count = up_cnt
                            down_5_count = down5
                            success_qmt = True
                except Exception:
                    pass
                
                # 如果 QMT 没有开启，使用东方财富 API 兜底
                if not success_qmt:
                    try:
                        import requests
                        def fetch_em():
                            headers = {
                                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                                "Referer": "https://quote.eastmoney.com/"
                            }
                            url = "https://push2.eastmoney.com/api/qt/ulist.np/get?secids=1.000001&fields=f2,f104,f105"
                            resp = requests.get(url, headers=headers, timeout=5)
                            return resp.json()
                        data = await asyncio.to_thread(fetch_em)
                        diff = data.get("data", {}).get("diff", [])
                        if diff:
                            item = diff[0]
                            f2_val = item.get("f2", 0)
                            if f2_val > 100000:
                                f2_val = f2_val / 100.0
                            
                            if f2_val > 0:
                                average_price = round(f2_val, 2)
                                
                            f104 = item.get("f104", 0)
                            if f104 > 0:
                                total_up_count = int(f104)
                    except Exception as e:
                        logger.warning(f"东方财富 API 获取大盘数据失败: {e}")
                    
            except Exception as e:
                logger.warning(f"分时采样获取大盘指标失败: {e}")

            now = datetime.now()
            time_label = now.strftime("%H:%M")
            point = {
                "time": time_label,
                "limit_up_count": up_count,
                "limit_down_count": down_count,
                "average_price": average_price,
                "up_count": total_up_count,
                "down_5_count": down_5_count,
            }
            async_db = get_async_db()
            await async_db.save_limit_timeseries([point], now.date())
            logger.debug(f"分时采样: {time_label} 涨停{up_count} 跌停{down_count} 均价{average_price} 上涨{total_up_count} 大跌{down_5_count}")
        except Exception as e:
            logger.warning(f"分时采样数据获取失败: {e}")
