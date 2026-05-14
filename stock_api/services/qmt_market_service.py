# coding:utf-8
"""
QMT 全市场数据服务
利用 xtquant 获取全市场实时行情并计算各项市场指标
"""
from xtquant import xtdata
import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
import logging
from typing import Dict, Any, List, Optional
from stock_ai_system.db_manager import DatabaseManager
import akshare as ak

logger = logging.getLogger(__name__)

class QMTMarketService:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
        # 预先订阅沪深全推行情
        try:
            xtdata.subscribe_whole_quote('SH')
            xtdata.subscribe_whole_quote('SZ')
            logger.info("QMTMarketService: 已订阅沪深全推行情")
        except Exception as e:
            logger.error(f"QMTMarketService: 订阅行情失败: {e}")

    def _get_yesterday_trading_day(self):
        """获取最近一个交易日"""
        # 简单逻辑：如果是周一，返回周五；否则返回昨天
        # 实际项目中建议使用 trading_utils.get_latest_trading_day
        today = datetime.now()
        offset = 1
        if today.weekday() == 0: # Monday
            offset = 3
        elif today.weekday() == 6: # Sunday
            offset = 2
        
        yesterday = today - timedelta(days=offset)
        return yesterday.strftime("%Y%m%d")

    def get_full_market_metrics(self) -> Dict[str, Any]:
        """
        获取全市场核心指标，并按照原有逻辑计算情绪得分
        """
        try:
            # 1. 获取全市场股票池
            all_stocks = xtdata.get_stock_list_in_sector('沪深A股')
            if not all_stocks:
                return {"success": False, "message": "无法获取全市场股票列表"}

            # 2. 获取实时行情快照
            full_ticks = xtdata.get_full_tick(all_stocks)
            if not full_ticks:
                return {"success": False, "message": "无法获取实时行情快照"}

            # 3. 获取昨日涨停股票列表 (用于计算晋级率和昨日溢价)
            yesterday_str = self._get_yesterday_trading_day()
            try:
                df_zt_yesterday = ak.stock_zt_pool_previous_em(date=yesterday_str)
                yesterday_zt_codes = []
                if df_zt_yesterday is not None and not df_zt_yesterday.empty:
                    # 转换代码格式为 QMT 格式 (如 600519.SH)
                    for _, row in df_zt_yesterday.iterrows():
                        code = row['代码']
                        suffix = ".SH" if code.startswith('6') or code.startswith('11') else ".SZ"
                        if code.startswith('8') or code.startswith('4'): suffix = ".BJ"
                        yesterday_zt_codes.append(f"{code}{suffix}")
                logger.info(f"获取到昨日涨停家数: {len(yesterday_zt_codes)}")
            except Exception as e:
                logger.error(f"获取昨日涨停数据失败: {e}")
                yesterday_zt_codes = []

            # 4. 初始化统计变量
            total_amount = 0.0
            limit_up_count = 0
            limit_down_count = 0
            bomb_count = 0  # 炸板数量
            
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
                
                if pre_close <= 0: continue
                
                total_amount += amount
                change_pct = (last_price - pre_close) / pre_close * 100
                
                # 获取涨停价
                detail = xtdata.get_instrument_detail(symbol)
                up_stop = detail.get('UpStopPrice', 0)
                down_stop = detail.get('DownStopPrice', 0)
                
                # 判断涨停/炸板/跌停
                is_limit_up = (last_price >= up_stop > 0)
                is_limit_down = (last_price <= down_stop > 0)
                is_bomb = (not is_limit_up and high_price >= up_stop > 0)
                
                if is_limit_up:
                    limit_up_count += 1
                    dist_bins['limit_up'] += 1
                elif is_limit_down:
                    limit_down_count += 1
                    dist_bins['limit_down'] += 1
                
                if is_bomb:
                    bomb_count += 1

                # 统计昨日涨停股的表现
                if symbol in yesterday_zt_codes:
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
                        "promotion_rate": round(promotion_rate, 2),
                        "yesterday_premium": round(yesterday_premium, 2),
                        "yesterday_zt_count": len(yesterday_zt_codes)
                    }
                }
            }
            
            # 7. 保存到数据库
            self.db_manager.save_qmt_market_metrics(result['data'])
            
            return result

        except Exception as e:
            logger.error(f"QMTMarketService: 获取市场指标失败: {e}", exc_info=True)
            return {"success": False, "message": f"计算出错: {str(e)}"}

    def get_market_volume_data(self) -> Dict[str, Any]:
        """
        获取市场成交额及资金流向数据
        """
        try:
            # 1. 获取全市场股票池
            all_stocks = xtdata.get_stock_list_in_sector('沪深A股')
            sh_stocks = xtdata.get_stock_list_in_sector('上证A股')
            sz_stocks = xtdata.get_stock_list_in_sector('深证A股')
            
            # 2. 获取实时快照
            full_ticks = xtdata.get_full_tick(all_stocks)
            
            # 3. 计算今日成交额
            sh_volume = 0.0
            sz_volume = 0.0
            for symbol, tick in full_ticks.items():
                amount = tick.get('amount', 0)
                if symbol in sh_stocks:
                    sh_volume += amount
                elif symbol in sz_stocks:
                    sz_volume += amount
            
            total_volume = (sh_volume + sz_volume) / 1e8  # 亿元
            
            # 6. 获取北向资金 (回退至 akshare)
            north_net = 0
            try:
                from stock_ai_system.get_market_volume import get_northbound_funds
                north_data = get_northbound_funds()
                north_net = north_data.get('north_net', 0)
            except:
                pass
            
            # 7. 获取主力资金 (回退至 akshare)
            main_net = 0
            try:
                from stock_ai_system.get_market_volume import get_main_funds
                main_data = get_main_funds()
                main_net = main_data.get('main_net', 0)
                # 修复单位问题：如果 main_net 绝对值巨大，说明是元，转为亿
                if abs(main_net) > 1000000:
                    main_net = main_net / 1e8
            except:
                pass
            
            # 8. 获取趋势数据 (最近 10 天) 并适配前端 camelCase 格式
            trend_data_raw = []
            try:
                from stock_ai_system.get_market_volume import get_volume_trend
                trend_data_raw = get_volume_trend(days=10)
            except:
                pass
            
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
            
            # 如果趋势数据中没拿到，再尝试从数据库兜底
            if yesterday_volume <= 0:
                try:
                    # 获取上一交易日
                    from stock_ai_system.trading_utils import get_latest_trading_day
                    prev_trading_day = get_latest_trading_day(before_days=1)
                    yesterday_data = self.db_manager.get_market_volume_data(trade_date=prev_trading_day)
                    if yesterday_data:
                        yesterday_volume = yesterday_data.get('total_volume', 0)
                except Exception as e:
                    logger.warning(f"从数据库获取昨日成交额失败: {e}")
            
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
                    "dataSource": "QMT+AK"
                }
            }
            
            return result
            
        except Exception as e:
            logger.error(f"QMTMarketService: 获取成交额数据失败: {e}", exc_info=True)
            return {"success": False, "message": str(e)}

    def get_limit_up_detail(self) -> Dict[str, Any]:
        """
        获取当前涨停个股的详细强度分析
        """
        try:
            all_stocks = xtdata.get_stock_list_in_sector('沪深A股')
            full_ticks = xtdata.get_full_tick(all_stocks)
            
            limit_up_stocks = []
            for symbol, tick in full_ticks.items():
                last_price = tick.get('lastPrice', 0)
                pre_close = tick.get('lastClose', 0)
                if pre_close <= 0: continue
                
                if (last_price - pre_close) / pre_close * 100 >= 9.9:
                    bid_price = tick.get('bidPrice', [0])
                    bid_vol = tick.get('bidVol', [0])
                    amount = tick.get('amount', 0)
                    
                    strength = 0
                    if bid_price and bid_vol and amount > 0:
                        strength = (bid_price[0] * bid_vol[0]) / amount
                    
                    limit_up_stocks.append({
                        "symbol": symbol,
                        "name": xtdata.get_instrument_detail(symbol).get('InstrumentName', ''),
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
