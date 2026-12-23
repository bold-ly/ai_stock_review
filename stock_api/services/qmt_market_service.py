# coding:utf-8
"""
QMT 全市场数据服务
支持本地模式 (xtquant) 和远程模式 (HTTP 调用已封装的 QMT API)
"""
import asyncio
from datetime import datetime, date, timedelta
import logging
from typing import Dict, Any, List, Optional
import httpx
from core.config import settings

try:
    from xtquant import xtdata
except ImportError:
    xtdata = None

import pandas as pd
import numpy as np
from stock_ai_system.db_manager_async import get_async_db
import akshare as ak
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)

class QMTMarketService:
    def __init__(self):
        self._instrument_detail_cache = {}
        self._zt_pool_cache = {}

        remote_url = settings.QMT_SERVER_URL.strip() if settings.QMT_SERVER_URL else ""
        if remote_url and not remote_url.startswith(("http://", "https://")):
            remote_url = "http://" + remote_url
        self._remote_url = remote_url.rstrip("/") if remote_url else ""
        self._http_client = None

        if self._remote_url:
            self._http_client = httpx.Client(timeout=60.0)
            logger.info(f"QMTMarketService: 使用远程模式，QMT 服务器地址: {self._remote_url}")
        else:
            if xtdata is None or getattr(settings, "DATA_SOURCE_MODE", "") == "standalone":
                logger.info("QMTMarketService: 使用免客户端独立模式 (公网金融数据源平替)")
            else:
                logger.info("QMTMarketService: 使用本地 xtquant 模式")
                try:
                    xtdata.subscribe_whole_quote(['SH', 'SZ'])
                    logger.info("QMTMarketService: 已订阅沪深全推行情")
                except Exception as e:
                    logger.error(f"QMTMarketService: 订阅行情失败: {e}")

    @property
    def db_manager(self):
        return get_async_db()

    def _get_yesterday_trading_day(self):
        """获取最近一个交易日"""
        today = datetime.now()
        offset = 1
        if today.weekday() == 0:
            offset = 3
        elif today.weekday() == 6:
            offset = 2

        yesterday = today - timedelta(days=offset)
        return yesterday.strftime("%Y%m%d")

    async def get_full_market_metrics(self, force_refresh: bool = False) -> Dict[str, Any]:
        """获取全市场核心指标（方案A：优先内存短缓存和本地数据库，毫秒级返回）"""
        cache_key = "qmt_full_market_metrics"
        if not force_refresh:
            cached = dashboard_cache.get(cache_key)
            if cached:
                return cached
            try:
                today = datetime.now().date()
                db_data = await self.db_manager.get_qmt_market_metrics(trade_date=today)
                if db_data:
                    res = {
                        "success": True,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "data": db_data,
                        "from_cache": True
                    }
                    dashboard_cache.set(cache_key, res, ttl_seconds=30)
                    return res
            except Exception as e:
                logger.warning(f"从本地数据库读取 QMT 市场指标失败: {e}")

        if self._remote_url:
            res = await self._get_full_market_metrics_remote()
        else:
            res = await self._get_full_market_metrics_local()

        if res.get("success"):
            dashboard_cache.set(cache_key, res, ttl_seconds=90)
        elif not force_refresh:
            try:
                db_data = await self.db_manager.get_qmt_market_metrics()
                if db_data:
                    logger.info("QMT获取失败，成功使用最近数据库历史指标兜底")
                    return {
                        "success": True,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "data": db_data,
                        "is_historical": True
                    }
            except Exception:
                pass
        return res

    async def _get_full_market_metrics_remote(self) -> Dict[str, Any]:
        """通过 HTTP 调用远程 QMT API 获取全市场指标"""
        try:
            import asyncio
            url = f"{self._remote_url}/api/v1/qmt_market/metrics"
            
            def _do_request():
                return self._http_client.get(url)
                
            resp = await asyncio.to_thread(_do_request)
            resp.raise_for_status()
            api_result = resp.json()

            if not api_result.get("success"):
                return {"success": False, "message": api_result.get("message", "远程 QMT API 返回失败")}

            data = api_result.get("data", {})
            result = {
                "success": True,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "data": data
            }

            # 远程模式下仍然保存到本地数据库以便缓存
            try:
                await self.db_manager.save_qmt_market_metrics(data)
            except Exception as e:
                logger.warning(f"保存远程 QMT 市场指标到本地数据库失败: {e}")

            return result

        except httpx.RequestError as e:
            logger.error(f"远程 QMT 请求失败 ({url}): {e}")
            return {"success": False, "message": f"远程 QMT 请求失败: {str(e)}"}

    async def _get_full_market_metrics_local(self) -> Dict[str, Any]:
        try:
            today_date = datetime.now().date()
            is_standalone = getattr(settings, "DATA_SOURCE_MODE", "") == "standalone" or not getattr(settings, "USE_QMT", False)

            def get_instrument_detail_cached(symbol: str):
                if is_standalone or xtdata is None:
                    return {}
                cached = self._instrument_detail_cache.get(symbol)
                if cached and cached[0] == today_date:
                    return cached[1]
                try:
                    detail = xtdata.get_instrument_detail(symbol)
                except Exception:
                    detail = {}
                self._instrument_detail_cache[symbol] = (today_date, detail or {})
                return detail or {}

            # 1. 获取全市场实时快照 (自带兜底和获取全量代码)
            from stock_ai_system.market_data_adapter import MarketDataAdapter
            full_ticks = await MarketDataAdapter.get_full_tick()
            if not full_ticks:
                return {"success": False, "message": "无法获取实时行情快照"}

            # 3. 获取昨日涨停股票列表 (用于计算晋级率和昨日溢价)
            try:
                from stock_ai_system.trading_utils import get_latest_trading_day
                yesterday_str = get_latest_trading_day(before_days=1).strftime("%Y%m%d")
            except Exception:
                yesterday_str = self._get_yesterday_trading_day()

            try:
                cached_zt = self._zt_pool_cache.get(yesterday_str)
                if cached_zt is not None:
                    yesterday_zt_codes = cached_zt
                else:
                    df_zt_yesterday = None
                    try:
                        df_zt_yesterday = await asyncio.wait_for(
                            asyncio.to_thread(ak.stock_zt_pool_previous_em, date=yesterday_str),
                            timeout=8.0
                        )
                    except Exception as net_err:
                        logger.warning(f"获取昨日涨停数据超时或失败 (将跳过昨日指标): {net_err}")
                    yesterday_zt_codes = []
                    if df_zt_yesterday is not None and not df_zt_yesterday.empty:
                        for _, row in df_zt_yesterday.iterrows():
                            code = row['代码']
                            suffix = ".SH" if code.startswith('6') or code.startswith('11') else ".SZ"
                            if code.startswith('8') or code.startswith('4'):
                                suffix = ".BJ"
                            yesterday_zt_codes.append(f"{code}{suffix}")
                    self._zt_pool_cache[yesterday_str] = yesterday_zt_codes
            except Exception as e:
                logger.error(f"获取昨日涨停数据失败: {e}")
                yesterday_zt_codes = []
            yesterday_zt_set = set(yesterday_zt_codes)

            # 4. 初始化统计变量
            total_amount = 0.0
            limit_up_count = 0
            limit_down_count = 0
            bomb_count = 0  # 炸板数量
            limit_up_strength_sum = 0.0
            limit_up_strength_n = 0
            
            # 晋级统计
            yesterday_zt_today_performance = []
            promotion_count = 0 # 晋级家数 (昨日涨停今日继续涨停)

            # 涨跌分布区间
            dist_bins = {k: 0 for k in ['limit_up', 'up_7_to_limit', 'up_5_to_7', 'up_3_to_5', 'up_0_to_3', 'flat', 'down_0_to_3', 'down_3_to_5', 'down_5_to_7', 'down_7_to_limit', 'limit_down']}

            # 5. 遍历计算
            for symbol, tick in full_ticks.items():
                last_price = tick.get('lastPrice', 0)
                pre_close = tick.get('lastClose', 0)
                high_price = tick.get('high', 0)
                amount = tick.get('amount', 0)
                
                if pre_close <= 0 or last_price <= 0:
                    continue
                
                try:
                    total_amount += float(amount or 0)
                except Exception:
                    pass
                change_pct = (last_price - pre_close) / pre_close * 100

                is_limit_up = False
                is_limit_down = False
                is_bomb = False
                high_change_pct = (high_price - pre_close) / pre_close * 100 if pre_close > 0 else 0

                if abs(change_pct) >= 4.0 or high_change_pct >= 4.0:
                    up_stop = 0
                    down_stop = 0
                    if not is_standalone and xtdata is not None:
                        detail = get_instrument_detail_cached(symbol)
                        up_stop = detail.get('UpStopPrice', 0)
                        down_stop = detail.get('DownStopPrice', 0)
                    if not up_stop:
                        # 独立计算涨跌停价（免 QMT 客户端依赖）
                        code = symbol.split(".")[0]
                        name = tick.get("em_name", "")
                        is_st = "ST" in name or "*ST" in name
                        if symbol.endswith(".BJ") or code.startswith(("4", "8", "920")):
                            ratio = 0.30
                        elif symbol.startswith("30") or code.startswith(("300", "301", "688")):
                            ratio = 0.20
                        elif is_st:
                            ratio = 0.05
                        else:
                            ratio = 0.10
                        up_stop = round(pre_close * (1 + ratio) + 0.0001, 2)
                        down_stop = round(pre_close * (1 - ratio) + 0.0001, 2)

                    if up_stop:
                        is_limit_up = (last_price >= up_stop)
                        is_bomb = (not is_limit_up and high_price >= up_stop)
                    if down_stop:
                        is_limit_down = (last_price <= down_stop)
                
                if is_limit_up:
                    limit_up_count += 1
                    dist_bins['limit_up'] += 1
                    try:
                        bid_price = tick.get('bidPrice', None)
                        bid_vol = tick.get('bidVol', None)
                        if bid_price and bid_vol and amount and float(amount) > 0:
                            order_amount = float(bid_price[0]) * float(bid_vol[0])
                            strength = order_amount / float(amount)
                            limit_up_strength_sum += strength
                            limit_up_strength_n += 1
                    except Exception:
                        pass
                elif is_limit_down:
                    limit_down_count += 1
                    dist_bins['limit_down'] += 1
                
                if is_bomb:
                    bomb_count += 1

                # 统计昨日涨停股的表现
                if symbol in yesterday_zt_set:
                    yesterday_zt_today_performance.append(change_pct)
                    if is_limit_up:
                        promotion_count += 1

                # 其他分布区间统计
                if not is_limit_up and not is_limit_down:
                    if change_pct >= 7: dist_bins['up_7_to_limit'] += 1
                    elif change_pct >= 5: dist_bins['up_5_to_7'] += 1
                    elif change_pct >= 3: dist_bins['up_3_to_5'] += 1
                    elif change_pct > 0: dist_bins['up_0_to_3'] += 1
                    elif change_pct == 0: dist_bins['flat'] += 1
                    elif change_pct <= -7: dist_bins['down_7_to_limit'] += 1
                    elif change_pct <= -5: dist_bins['down_5_to_7'] += 1
                    elif change_pct <= -3: dist_bins['down_3_to_5'] += 1
                    else: dist_bins['down_0_to_3'] += 1

            # 6. 计算核心指标
            # (1) 连板晋级率
            promotion_rate = (promotion_count / len(yesterday_zt_codes) * 100) if yesterday_zt_codes else 0
            
            # (2) 昨日涨停溢价 (昨日涨停股今日平均涨幅)
            yesterday_premium = np.mean(yesterday_zt_today_performance) if yesterday_zt_today_performance else 0
            
            # (3) 炸板率 = 炸板 / (涨停 + 炸板)
            bomb_rate = (bomb_count / (limit_up_count + bomb_count) * 100) if (limit_up_count + bomb_count) > 0 else 0
            avg_limit_up_strength = (limit_up_strength_sum / limit_up_strength_n) if limit_up_strength_n > 0 else 0

            # (4) 情绪得分计算 (按照用户要求权重)
            # 映射逻辑参考原有代码：涨停数100只为满分，昨日溢价5%为满分
            limit_up_score = min(limit_up_count / 100 * 100, 100)
            yesterday_premium_score = min(max(yesterday_premium / 5 * 100, 0), 100)
            
            # 综合指标：涨停数量(30%)+连板晋级率(25%)+昨日涨停溢价(25%)-炸板率(20%)
            sentiment_score = (
                limit_up_score * 0.30 +
                promotion_rate * 0.25 +
                yesterday_premium_score * 0.25 -
                bomb_rate * 0.20
            )
            sentiment_score = max(0, min(100, sentiment_score))

            result = {
                "success": True,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "data": {
                    "volume": {
                        "total_amount": round(total_amount / 1e8, 2),
                        "unit": "亿元"
                    },
                    "distribution": {
                        "up_count": sum([v for k, v in dist_bins.items() if 'up' in k or k == 'limit_up']),
                        "down_count": sum([v for k, v in dist_bins.items() if 'down' in k or k == 'limit_down']),
                        "flat_count": dist_bins['flat'],
                        "bins": dist_bins
                    },
                    "sentiment": {
                        "sentiment_score": round(sentiment_score, 1),
                        "limit_up_count": limit_up_count,
                        "limit_down_count": limit_down_count,
                        "bomb_count": bomb_count,
                        "bomb_rate": round(bomb_rate, 2),
                        "avg_limit_up_strength": round(avg_limit_up_strength, 4),
                        "promotion_rate": round(promotion_rate, 2),
                        "yesterday_premium": round(yesterday_premium, 2),
                        "yesterday_zt_count": len(yesterday_zt_codes)
                    }
                }
            }
            
            # 7. 保存到数据库
            try:
                await self.db_manager.save_qmt_market_metrics(result['data'])
            except Exception as e:
                logger.warning(f"保存市场指标到数据库失败: {e}")
            
            return result

        except Exception as e:
            logger.error(f"QMTMarketService: 获取市场指标失败: {e}", exc_info=True)
            return {"success": False, "message": f"计算出错: {str(e)}"}

    def _format_db_volume_for_frontend(self, db_vol: Dict[str, Any]) -> Dict[str, Any]:
        """将数据库 market_volume_data 记录转换为前端 VolumeCard 所需格式"""
        return {
            "volumeData": {
                "shVolume": float(db_vol.get('sh_volume', 0)),
                "szVolume": float(db_vol.get('sz_volume', 0)),
                "totalVolume": float(db_vol.get('total_volume', 0)),
                "yesterdayVolume": float(db_vol.get('yesterday_volume', 0)),
                "volumeChange": float(db_vol.get('volume_change', 0)),
                "volumeChangePct": float(db_vol.get('volume_change_pct', 0)),
                "tradeDate": str(db_vol.get('trade_date', db_vol.get('date', '')))
            },
            "fundsData": {
                "shConnectNet": float(db_vol.get('sh_connect_net', 0)),
                "szConnectNet": float(db_vol.get('sz_connect_net', 0)),
                "northNet": float(db_vol.get('north_net', 0)),
                "mainNet": float(db_vol.get('main_net', 0))
            },
            "northTrend": [
                {
                    "date": str(item.get('trade_date', '')),
                    "northNet": float(item.get('north_net', 0)),
                    "shNet": float(item.get('sh_net', 0)),
                    "szNet": float(item.get('sz_net', 0))
                }
                for item in db_vol.get('north_trend', [])
            ],
            "trendData": [
                {
                    "date": str(item.get('date', '')),
                    "shVolume": float(item.get('sh_volume', 0)),
                    "szVolume": float(item.get('sz_volume', 0)),
                    "totalVolume": float(item.get('total_volume', 0))
                }
                for item in db_vol.get('trend_data', [])
            ],
            "date": str(db_vol.get('date', '')),
            "dataSource": str(db_vol.get('data_source', '数据库')),
            "fromDatabase": True,
            "isHistorical": bool(db_vol.get('is_historical', False))
        }

    async def get_market_volume_data(self, force_refresh: bool = False) -> Dict[str, Any]:
        """获取市场成交额及资金流向数据（方案A：优先内存短缓存和本地数据库，毫秒级返回）"""
        cache_key = "qmt_market_volume_data"
        
        # 盘前未开盘/休市检查（09:25 前或周末）：严禁拉取快照假数据或写入今日数据库
        from stock_ai_system.trading_utils import is_pre_market_or_holiday
        if is_pre_market_or_holiday():
            cached = dashboard_cache.get(cache_key)
            if cached and not force_refresh:
                return {"success": True, "data": cached}
            try:
                db_vol = await self.db_manager.get_market_volume_data()
                if db_vol:
                    formatted = self._format_db_volume_for_frontend(db_vol)
                    formatted["isHistorical"] = True
                    dashboard_cache.set(cache_key, formatted, ttl_seconds=60)
                    return {"success": True, "data": formatted}
            except Exception as e:
                logger.warning(f"盘前从本地数据库读取历史成交额失败: {e}")

        if not force_refresh:
            cached = dashboard_cache.get(cache_key)
            if cached:
                return {"success": True, "data": cached}
            try:
                today = datetime.now().date()
                db_vol = await self.db_manager.get_market_volume_data(trade_date=today)
                if db_vol:
                    formatted = self._format_db_volume_for_frontend(db_vol)
                    dashboard_cache.set(cache_key, formatted, ttl_seconds=30)
                    return {"success": True, "data": formatted}
            except Exception as e:
                logger.warning(f"从本地数据库读取 QMT 市场成交额失败: {e}")

        if self._remote_url:
            res = await self._get_market_volume_data_remote()
        else:
            res = await self._get_market_volume_data_local(force_refresh=force_refresh)

        if res.get("success"):
            res_data = res.get("data", {})
            res_vol = res_data.get("volumeData", {}).get("totalVolume", 0)
            if res_vol > 0:
                # 区分实时数据与降级数据：降级历史数据仅缓存 15 秒以便快速重试自愈；实时数据缓存 20 秒对齐腾讯/新浪刷新节奏
                ttl = 15 if res_data.get("isHistorical") else 20
                dashboard_cache.set(cache_key, res_data, ttl_seconds=ttl)
        elif not force_refresh:
            try:
                db_vol = await self.db_manager.get_market_volume_data()
                if db_vol:
                    logger.info("QMT获取失败，成功使用最近数据库历史成交额兜底")
                    formatted = self._format_db_volume_for_frontend(db_vol)
                    formatted["isHistorical"] = True
                    return {"success": True, "data": formatted}
            except Exception:
                pass
        return res

    async def _get_market_volume_data_remote(self) -> Dict[str, Any]:
        """通过 HTTP 调用远程 QMT API 获取成交额数据"""
        try:
            import asyncio
            url = f"{self._remote_url}/api/v1/qmt_market/volume"
            
            def _do_request():
                return self._http_client.get(url)
                
            resp = await asyncio.to_thread(_do_request)
            resp.raise_for_status()
            api_result = resp.json()

            if not api_result.get("success"):
                return {"success": False, "message": api_result.get("message", "远程 QMT API 返回失败")}

            data = api_result.get("data", {})

            try:
                db_data = {
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "data_source": data.get("dataSource", "QMT远程"),
                    "sh_volume": data.get("volumeData", {}).get("shVolume", 0),
                    "sz_volume": data.get("volumeData", {}).get("szVolume", 0),
                    "total_volume": data.get("volumeData", {}).get("totalVolume", 0),
                    "yesterday_volume": data.get("volumeData", {}).get("yesterdayVolume", 0),
                    "volume_change": data.get("volumeData", {}).get("volumeChange", 0),
                    "volume_change_pct": data.get("volumeData", {}).get("volumeChangePct", 0),
                    "north_net": data.get("fundsData", {}).get("northNet", 0),
                    "main_net": data.get("fundsData", {}).get("mainNet", 0)
                }
                await self.db_manager.save_market_volume_data(db_data)
            except Exception as e:
                logger.warning(f"保存远程 QMT 成交额数据到本地数据库失败: {e}")

            return {"success": True, "data": data}

        except httpx.RequestError as e:
            logger.error(f"远程 QMT 请求失败 ({url}): {e}")
            return {"success": False, "message": f"远程 QMT 请求失败: {str(e)}"}

    async def _get_market_volume_data_local(self, force_refresh: bool = False) -> Dict[str, Any]:
        try:
            import math
            import asyncmy

            def to_float(value: Any, default: float = 0.0) -> float:
                try:
                    v = float(value)
                except Exception:
                    return default
                if math.isnan(v) or math.isinf(v):
                    return default
                return v

            def normalize_amount_to_yi(amount_value: Any) -> float:
                v = to_float(amount_value, 0.0)
                if v <= 0:
                    return 0.0
                if v < 1e6:
                    return v
                return v / 1e8

            def time_to_date_str(t: Any) -> str:
                if t is None:
                    return ""
                if isinstance(t, (datetime, date)):
                    return t.strftime("%Y-%m-%d")
                if isinstance(t, (np.integer, int)):
                    s = str(int(t))
                    if len(s) >= 8:
                        return f"{s[0:4]}-{s[4:6]}-{s[6:8]}"
                    return s
                if isinstance(t, pd.Timestamp):
                    return t.strftime("%Y-%m-%d")
                s = str(t)
                if len(s) >= 10 and s[4] == "-" and s[7] == "-":
                    return s[:10]
                if len(s) >= 8 and s[:8].isdigit():
                    return f"{s[0:4]}-{s[4:6]}-{s[6:8]}"
                return s

            # 1. 获取沪深两市实时成交额（三级兜底：L1 腾讯 qt.gtimg.cn → L2 新浪 hq.sinajs.cn → L3 本地 DB，零触发东财 56 页快照）
            from services.market_turnover_fetcher import fetch_live_two_market_turnover
            live_turnover = await fetch_live_two_market_turnover(force_refresh=force_refresh)
            if live_turnover is not None:
                sh_volume = float(live_turnover["shYi"]) * 1e8
                sz_volume = float(live_turnover["szYi"]) * 1e8
                total_volume = float(live_turnover["totalYi"])
                turnover_source = f"{live_turnover['source']}+AK"
            else:
                logger.warning("L1 腾讯与 L2 新浪两市成交额均失败，回退 L3 本地 DB 最近有效记录")
                db_fallback = await self.db_manager.get_market_volume_data()
                if db_fallback and float(db_fallback.get("total_volume", 0) or 0) > 0:
                    formatted_fb = self._format_db_volume_for_frontend(db_fallback)
                    formatted_fb["isHistorical"] = True
                    return {"success": True, "data": formatted_fb}
                async with self.db_manager.pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        await cursor.execute(
                            "SELECT * FROM market_volume_data WHERE total_volume > 0 ORDER BY trade_date DESC, trade_time DESC LIMIT 1"
                        )
                        row = await cursor.fetchone()
                        if row:
                            formatted_row = self._format_db_volume_for_frontend(row)
                            formatted_row["isHistorical"] = True
                            return {"success": True, "data": formatted_row}
                return {"success": False, "message": "腾讯、新浪与本地 DB 均无可用两市成交额数据"}
            
            # 6. 获取北向资金 (回退至 akshare，使用工作线程并加硬超时保护)
            north_net = 0
            try:
                from stock_ai_system.get_market_volume import get_northbound_funds
                north_data = await asyncio.wait_for(asyncio.to_thread(get_northbound_funds), timeout=5.0)
                north_net = north_data.get('north_net', 0)
            except Exception as e:
                logger.debug(f"获取北向资金失败或超时: {e}")
            north_net = to_float(north_net, 0.0)
            
            # 7. 获取主力资金 (回退至 akshare，使用工作线程并加硬超时保护)
            main_net = 0
            try:
                from stock_ai_system.get_market_volume import get_main_funds
                main_data = await asyncio.wait_for(asyncio.to_thread(get_main_funds), timeout=5.0)
                main_net = main_data.get('main_net', 0)
                # 修复单位问题：如果 main_net 绝对值巨大，说明是元，转为亿
                main_net = to_float(main_net, 0.0)
                if abs(main_net) > 1000000:
                    main_net = main_net / 1e8
            except Exception as e:
                logger.debug(f"获取主力资金失败或超时: {e}")
            main_net = to_float(main_net, 0.0)

            # 主力资金防零值降级：若接口超时失败返回 0，尝试从今天已有记录中继承最新的有效主力资金
            if main_net == 0.0:
                try:
                    today_dt = datetime.now().date()
                    async with self.db_manager.pool.acquire() as conn:
                        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                            await cursor.execute(
                                "SELECT main_net FROM market_volume_data WHERE trade_date = %s AND main_net != 0 ORDER BY trade_time DESC LIMIT 1",
                                (today_dt,)
                            )
                            row = await cursor.fetchone()
                            if row and row.get('main_net') is not None:
                                main_net = float(row['main_net'])
                except Exception:
                    pass
            
            # 8. 通过 QMT 获取最近 30 个交易日的成交额（沪市/深市/合计，独立模式跳过）
            is_standalone = getattr(settings, "DATA_SOURCE_MODE", "") == "standalone" or not getattr(settings, "USE_QMT", False)
            trend_data_raw = []
            if not is_standalone and xtdata is not None:
                try:
                    sh_index = "000001.SH"
                    sz_index = "399001.SZ"
                    xtdata.download_history_data(sh_index, period="1d")
                    xtdata.download_history_data(sz_index, period="1d")

                    md = xtdata.get_market_data_ex(
                        field_list=["amount"],
                        stock_list=[sh_index, sz_index],
                        period="1d",
                        count=30,
                        dividend_type="none",
                        fill_data=False
                    )

                    def extract_amount_map(df: Optional[pd.DataFrame]) -> Dict[str, float]:
                        if df is None or df.empty:
                            return {}
                        if "amount" not in df.columns:
                            return {}
                        times = df["time"] if "time" in df.columns else df.index
                        amount_series = df["amount"]
                        result_map: Dict[str, float] = {}
                        for t, a in zip(times, amount_series):
                            d = time_to_date_str(t)
                            if not d:
                                continue
                            result_map[d] = normalize_amount_to_yi(a)
                        return result_map

                    sh_map = extract_amount_map(md.get(sh_index))
                    sz_map = extract_amount_map(md.get(sz_index))

                    all_dates = sorted(set(sh_map.keys()) | set(sz_map.keys()))
                    for d in all_dates[-30:]:
                        sh_yi = sh_map.get(d, 0.0)
                        sz_yi = sz_map.get(d, 0.0)
                        trend_data_raw.append({
                            "date": d,
                            "sh_volume": round(sh_yi, 2),
                            "sz_volume": round(sz_yi, 2),
                            "total_volume": round(sh_yi + sz_yi, 2)
                        })
                except Exception:
                    pass

            # 独立模式或 QMT 无历史趋势时，从数据库获取成交额趋势兜底
            if not trend_data_raw:
                try:
                    db_trends = await self.db_manager._get_volume_trend_from_market(days=30)
                    for item in db_trends:
                        t_d = str(item.get("date", ""))
                        if t_d:
                            trend_data_raw.append({
                                "date": t_d,
                                "sh_volume": round(float(item.get("sh_volume", 0)), 2),
                                "sz_volume": round(float(item.get("sz_volume", 0)), 2),
                                "total_volume": round(float(item.get("total_volume", 0)), 2)
                            })
                except Exception as e:
                    logger.warning(f"从数据库获取历史成交额趋势兜底失败: {e}")

            if trend_data_raw:
                ref_total = max((to_float(x.get("total_volume", 0.0), 0.0) for x in trend_data_raw if to_float(x.get("total_volume", 0.0), 0.0) > 0), default=0.0)
                if ref_total > 0 and total_volume > ref_total * 3 and total_volume > 20000:
                    for divisor in (10, 100, 1000):
                        candidate = total_volume / divisor
                        if candidate <= ref_total * 1.5:
                            total_volume = candidate
                            sh_volume = sh_volume / divisor
                            sz_volume = sz_volume / divisor
                            break
            
            # 优化昨日成交额获取逻辑：优先从趋势数据中提取
            yesterday_volume = 0.0
            if trend_data_raw:
                today_str = datetime.now().strftime('%Y-%m-%d')
                # 如果最后一天是今天，则昨日是倒数第二条；否则最后一天就是昨日
                if trend_data_raw[-1].get('date') == today_str:
                    if len(trend_data_raw) >= 2:
                        yesterday_volume = trend_data_raw[-2].get('total_volume', 0)
                else:
                    yesterday_volume = trend_data_raw[-1].get('total_volume', 0)
            
            # 如果趋势数据中没拿到，再尝试从数据库上一交易日兜底
            if yesterday_volume <= 0:
                try:
                    from stock_ai_system.trading_utils import get_latest_trading_day
                    prev_trading_day = get_latest_trading_day(before_days=1)
                    yesterday_data = await self.db_manager.get_market_volume_data(trade_date=prev_trading_day)
                    if yesterday_data:
                        yesterday_volume = yesterday_data.get('total_volume', 0)
                except Exception as e:
                    logger.warning(f"从数据库获取昨日成交额失败: {e}")

            # 再次兜底：从 market_volume_data 取今天之前最近一条有效总成交额
            if yesterday_volume <= 0:
                try:
                    today_dt = datetime.now().date()
                    async with self.db_manager.pool.acquire() as conn:
                        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                            await cursor.execute(
                                "SELECT total_volume FROM market_volume_data WHERE trade_date < %s AND total_volume > 0 ORDER BY trade_date DESC, trade_time DESC LIMIT 1",
                                (today_dt,)
                            )
                            row = await cursor.fetchone()
                            if row and row.get('total_volume'):
                                yesterday_volume = float(row['total_volume'])
                except Exception as e:
                    logger.warning(f"从历史有效成交额记录兜底获取昨日成交额失败: {e}")
            
            # 早盘异常阈值防御拦截：
            # 如果处于早盘 09:25~09:30，但 total_volume 异常偏大（如接近昨日成交额的 50% 且 > 3000 亿），
            # 说明第三方行情源快照尚未重置清零，仍然是昨日全天快照残留！
            now_dt = datetime.now()
            now_min = now_dt.hour * 60 + now_dt.minute
            if now_min < 9 * 60 + 30 and yesterday_volume > 0 and total_volume > yesterday_volume * 0.5 and total_volume > 3000:
                logger.warning(f"检测到早盘行情快照残留脏数据 (总成交: {total_volume}亿 接近昨日: {yesterday_volume}亿)，拦截入库并回退使用昨日收盘数据")
                db_prev = await self.db_manager.get_market_volume_data()
                if db_prev:
                    formatted_prev = self._format_db_volume_for_frontend(db_prev)
                    formatted_prev["isHistorical"] = True
                    return {"success": True, "data": formatted_prev}

            # 异常零值防御拦截：
            # 若处于交易时段且计算出的 total_volume <= 0，说明行情快照源拉取失败或断网，
            # 必须严禁将 0 入库，阻断 -100% 负偏离，回退使用数据库中最近一条有效成交额！
            if total_volume <= 0:
                logger.warning("检测到计算成交额为 0 (快照异常或未就绪)，拦截零值入库，尝试从数据库获取最近有效记录兜底")
                db_valid = await self.db_manager.get_market_volume_data()
                if db_valid and float(db_valid.get('total_volume', 0)) > 0:
                    formatted_valid = self._format_db_volume_for_frontend(db_valid)
                    formatted_valid["isHistorical"] = True
                    return {"success": True, "data": formatted_valid}
                try:
                    async with self.db_manager.pool.acquire() as conn:
                        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                            await cursor.execute(
                                "SELECT * FROM market_volume_data WHERE total_volume > 0 ORDER BY trade_date DESC, trade_time DESC LIMIT 1"
                            )
                            row = await cursor.fetchone()
                            if row:
                                formatted_row = self._format_db_volume_for_frontend(row)
                                formatted_row["isHistorical"] = True
                                return {"success": True, "data": formatted_row}
                except Exception as ex:
                    logger.error(f"查询历史非零成交额失败: {ex}")

            # 5. 计算变化量
            volume_change = total_volume - yesterday_volume if yesterday_volume > 0 else 0
            volume_change_pct = (volume_change / yesterday_volume * 100) if yesterday_volume > 0 else 0
            
            trend_data = []
            for item in trend_data_raw:
                trend_data.append({
                    "date": item.get("date", ""),
                    "shVolume": round(item.get("sh_volume", 0), 2),
                    "szVolume": round(item.get("sz_volume", 0), 2),
                    "totalVolume": round(item.get("total_volume", 0), 2),
                    "northNet": 0 # 趋势数据中暂时补 0，前端需要该字段
                })
                
            # 确保当天的数据在趋势图中显示，并且使用 QMT 的最新实时数据
            today_str = datetime.now().strftime('%Y-%m-%d')
            if not trend_data or trend_data[-1]["date"] != today_str:
                trend_data.append({
                    "date": today_str,
                    "shVolume": round(sh_volume / 1e8, 2),
                    "szVolume": round(sz_volume / 1e8, 2),
                    "totalVolume": round(total_volume, 2),
                    "northNet": round(north_net, 2)
                })
            else:
                # 如果已经有今天的数据，用最新的 QMT 实时数据覆盖
                trend_data[-1].update({
                    "shVolume": round(sh_volume / 1e8, 2),
                    "szVolume": round(sz_volume / 1e8, 2),
                    "totalVolume": round(total_volume, 2),
                    "northNet": round(north_net, 2)
                })
            
            # 9. 构造适配前端的响应格式
            result = {
                "success": True,
                "data": {
                    "volumeData": {
                        "totalVolume": round(total_volume, 2),
                        "shVolume": round(sh_volume / 1e8, 2),
                        "szVolume": round(sz_volume / 1e8, 2),
                        "yesterdayVolume": round(yesterday_volume, 2),
                        "volumeChange": round(volume_change, 2),
                        "volumeChangePct": round(volume_change_pct, 2)
                    },
                    "fundsData": {
                        "northNet": round(north_net, 2),
                        "mainNet": round(main_net, 2)
                    },
                    "trendData": trend_data,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "dataSource": turnover_source
                }
            }
            
            # 10. 保存数据到数据库（严禁在盘前未开盘阶段入库今日数据，且严格禁止保存零成交额）
            from stock_ai_system.trading_utils import is_pre_market_or_holiday
            if not is_pre_market_or_holiday() and total_volume > 0:
                try:
                    db_data = {
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "data_source": turnover_source,
                        "sh_volume": round(sh_volume / 1e8, 2),
                        "sz_volume": round(sz_volume / 1e8, 2),
                        "total_volume": round(total_volume, 2),
                        "yesterday_volume": round(yesterday_volume, 2),
                        "volume_change": round(volume_change, 2),
                        "volume_change_pct": round(volume_change_pct, 2),
                        "north_net": round(north_net, 2),
                        "main_net": round(main_net, 2)
                    }
                    await self.db_manager.save_market_volume_data(db_data)
                    logger.info("成功将 QMT 市场成交额数据保存到数据库")
                except Exception as e:
                    logger.error(f"保存 QMT 市场成交额数据到数据库失败: {e}")
            elif total_volume <= 0:
                logger.warning("当前成交额为 0，跳过保存到数据库以防污染今日数据")
            else:
                logger.info("当前处于早盘未开盘阶段，跳过保存到数据库以防污染今日数据")
            
            return result
            
        except Exception as e:
            logger.error(f"QMTMarketService: 获取成交额数据失败: {e}", exc_info=True)
            return {"success": False, "message": str(e)}

    async def get_limit_up_detail(self) -> Dict[str, Any]:
        """获取当前涨停个股的详细强度分析"""
        if self._remote_url:
            return await self._get_limit_up_detail_remote()
        return await self._get_limit_up_detail_local()

    async def _get_limit_up_detail_remote(self) -> Dict[str, Any]:
        """通过 HTTP 调用远程 QMT API 获取涨停强度分析"""
        try:
            import asyncio
            url = f"{self._remote_url}/api/v1/qmt_market/limit_up"
            
            def _do_request():
                return self._http_client.get(url)
                
            resp = await asyncio.to_thread(_do_request)
            resp.raise_for_status()
            api_result = resp.json()

            if not api_result.get("success"):
                return {"success": False, "message": api_result.get("message", "远程 QMT API 返回失败")}

            data = api_result.get("data", [])
            return {"success": True, "count": len(data), "data": data}

        except httpx.RequestError as e:
            logger.error(f"远程 QMT 请求失败 ({url}): {e}")
            return {"success": False, "message": f"远程 QMT 请求失败: {str(e)}"}

    async def _get_limit_up_detail_local(self) -> Dict[str, Any]:
        try:
            import asyncio
            from stock_ai_system.market_data_adapter import MarketDataAdapter
            full_ticks = await MarketDataAdapter.get_full_tick()
            
            limit_up_stocks = []
            for symbol, tick in full_ticks.items():
                last_price = tick.get('lastPrice', 0)
                pre_close = tick.get('lastClose', 0)
                if pre_close <= 0 or last_price <= 0:
                    continue
                
                if (last_price - pre_close) / pre_close * 100 >= 9.9:
                    bid_price = tick.get('bidPrice', [0])
                    bid_vol = tick.get('bidVol', [0])
                    amount = tick.get('amount', 0)
                    
                    strength = 0
                    if bid_price and bid_vol and amount > 0:
                        strength = (bid_price[0] * bid_vol[0]) / amount
                    
                    limit_up_stocks.append({
                        "symbol": symbol,
                        "name": tick.get('em_name') or symbol,
                        "price": last_price,
                        "amount": round(amount / 1e8, 2),
                        "limit_up_strength": round(strength, 4),
                        "order_amount": round((bid_price[0] * bid_vol[0]) / 1e8, 2) if bid_price else 0
                    })
            
            # 按强度排序
            limit_up_stocks.sort(key=lambda x: x['limit_up_strength'], reverse=True)
            
            return {
                "success": True,
                "count": len(limit_up_stocks),
                "data": limit_up_stocks
            }
        except Exception as e:
            return {"success": False, "message": str(e)}


# 全局单例实例，供路由与后台调度器共享复用
qmt_market_service = QMTMarketService()
