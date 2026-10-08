import logging
from typing import Dict, Any, List
import asyncio
import pandas as pd
from core.config import settings

logger = logging.getLogger(__name__)

# 尝试导入 QMT
try:
    from xtquant import xtdata
    QMT_AVAILABLE = True
except ImportError:
    xtdata = None
    QMT_AVAILABLE = False


class MarketDataAdapter:
    """
    智能行情适配器：
    QMT 优先，东财兜底。在需要完全脱离 QMT 时，可调整 DATA_SOURCE_MODE 或仅依赖降级。
    """
    
    @classmethod
    def is_eastmoney_only(cls) -> bool:
        mode = getattr(settings, "DATA_SOURCE_MODE", "standalone")
        use_qmt = getattr(settings, "USE_QMT", False)
        return (not use_qmt) or (mode in ("standalone", "eastmoney_only"))

    @classmethod
    def get_stock_list_in_sector(cls, sector_name: str) -> List[str]:
        """获取板块成份股 (替代 xtdata.get_stock_list_in_sector)"""
        if not cls.is_eastmoney_only() and QMT_AVAILABLE:
            try:
                stocks = xtdata.get_stock_list_in_sector(sector_name)
                if stocks:
                    return stocks
            except Exception as e:
                logger.warning(f"QMT get_stock_list_in_sector 失败，准备走东财兜底: {e}")

        # 东财兜底
        if sector_name in ['沪深A股', '上证A股', '深证A股']:
            # 由于这通常用于获取全部代码以查询快照，
            # 兜底情况下可以直接返回空，并在调用 get_full_tick 时自动处理
            return []
            
        return []

    @classmethod
    async def get_full_tick(cls, stock_list: List[str] = None) -> Dict[str, Any]:
        """获取快照 (替代 xtdata.get_full_tick)"""
        if not cls.is_eastmoney_only() and QMT_AVAILABLE:
            try:
                # 若外部未传且要求全部，则尝试通过 QMT 获取全市场股票
                if not stock_list:
                    stock_list = xtdata.get_stock_list_in_sector('沪深A股')
                ticks = await asyncio.to_thread(xtdata.get_full_tick, stock_list)
                if ticks:
                    return ticks
            except Exception as e:
                logger.warning(f"QMT get_full_tick 失败，准备走东财兜底: {e}")

        # 东方财富兜底
        logger.info("触发东方财富快照兜底机制...")
        from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
        em_data = await fetch_all_stocks_snapshot_cached(force_refresh=False, ttl_seconds=60)
        
        qmt_format_ticks = {}
        for code, info in em_data.items():
            symbol = f"{code}.SH" if code.startswith(('6', '11')) else f"{code}.SZ"
            if code.startswith(('8', '4', '92')):
                symbol = f"{code}.BJ"
            qmt_format_ticks[symbol] = {
                'lastPrice': info.get('price', 0.0),
                'lastClose': info.get('preClose', 0.0),
                'high': info.get('high', info.get('price', 0.0)),
                'low': info.get('low', info.get('price', 0.0)),
                'open': info.get('open', info.get('price', 0.0)),
                'amount': info.get('amount', 0.0),
                'volume': info.get('turnoverRate', 0.0),
                'bidPrice': [info.get('price', 0.0)],
                'bidVol': [0],
                'askPrice': [info.get('price', 0.0)],
                'askVol': [0],
                'em_name': info.get('name', '')
            }
            
        if stock_list:
            return {k: v for k, v in qmt_format_ticks.items() if k in stock_list}
        return qmt_format_ticks

    @classmethod
    async def get_market_data_ex_async(
        cls, field_list: List[str], stock_list: List[str], period: str, 
        start_time: str, end_time: str, count: int = -1
    ) -> Dict[str, pd.DataFrame]:
        """获取 K 线历史数据 (替代 xtdata.get_market_data_ex)"""
        if not cls.is_eastmoney_only() and QMT_AVAILABLE:
            try:
                def _fetch():
                    for symbol in stock_list:
                        xtdata.download_history_data(symbol, period=period, start_time=start_time, end_time=end_time)
                    return xtdata.get_market_data_ex(
                        field_list=field_list, stock_list=stock_list, period=period, 
                        start_time=start_time, end_time=end_time, count=count
                    )
                data = await asyncio.to_thread(_fetch)
                if data:
                    return data
            except Exception as e:
                logger.warning(f"QMT get_market_data_ex 失败，走东财兜底: {e}")

        # 东财兜底
        logger.info("触发东方财富 K线 兜底机制...")
        from stock_ai_system.eastmoney_api import fetch_stock_kline
        
        start_date = start_time[:8] if len(start_time) >= 8 else start_time
        end_date = end_time[:8] if len(end_time) >= 8 else end_time
        if not start_date: start_date = "20200101"
        if not end_date: end_date = "20990101"
        
        result_dict = {}
        for symbol in stock_list:
            code = symbol.split('.')[0]
            kline_list = await fetch_stock_kline(code, start_date, end_date)
            if not kline_list:
                result_dict[symbol] = pd.DataFrame()
                continue
                
            df = pd.DataFrame(kline_list)
            if not df.empty:
                df.rename(columns={"tradeDate": "time", "date": "time"}, inplace=True)
                if 'time' in df.columns:
                    df['time'] = pd.to_datetime(df['time']).dt.strftime('%Y%m%d%H%M%S')
                    df.set_index('time', inplace=True)
            result_dict[symbol] = df
            
        return result_dict
