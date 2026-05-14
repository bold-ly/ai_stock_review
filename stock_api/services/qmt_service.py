# coding:utf-8
"""
QMT 数据服务层
整合 xtquant 获取主要指数分时数据
"""
from xtquant import xtdata
import pandas as pd
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import logging
from stock_ai_system.db_manager import DatabaseManager

# 配置日志
logger = logging.getLogger(__name__)

class QMTService:
    """QMT 数据服务"""
    
    # 指数代码映射
    INDEX_MAP = {
        "sh": "000001.SH",      # 上证指数
        "sz": "399001.SZ",      # 深证成指
        "cyb": "399006.SZ",     # 创业板指
        "kczz": "000046.SH",    # 科创综指
        "kc50": "000688.SH"     # 科创50
    }

    def __init__(self):
        # 初始化 QMT (xtdata 不需要显示连接，只要 QMT 客户端在运行即可)
        self.db_manager = DatabaseManager()
        # 确保数据库已初始化
        self.db_manager.init_database()

    def get_index_intraday(
        self, 
        name: str, 
        period: str = "1m", 
        start_time: str = "", 
        end_time: str = "", 
        count: int = 240
    ) -> Dict[str, Any]:
        """
        获取主要指数的分时数据
        
        Args:
            name: 指数简称 (sh, sz, cyb, kczz, kc50)
            period: K线周期
            start_time: 开始时间 YYYYMMDD
            end_time: 结束时间 YYYYMMDD
            count: 获取条数
            
        Returns:
            包含数据和元信息的字典
        """
        symbol = self.INDEX_MAP.get(name.lower())
        if not symbol:
            return {
                "success": False,
                "message": f"不支持的指数名称: {name}",
                "data": [],
                "index_name": name,
                "symbol": "",
                "total_count": 0
            }
            
        return self.get_symbol_intraday(symbol, period, start_time, end_time, count, name.upper())

    def get_symbol_intraday(
        self, 
        symbol: str, 
        period: str = "1m", 
        start_time: str = "", 
        end_time: str = "", 
        count: int = 240,
        display_name: str = ""
    ) -> Dict[str, Any]:
        """
        获取指定代码的分时数据
        """
        try:
            logger.info(f"正在从 QMT 获取 {symbol} ({period}) 数据...")
            
            # 下载历史数据（同步操作，xtdata 内部处理下载）
            xtdata.download_history_data(symbol, period=period, start_time=start_time, end_time=end_time)
            
            # 获取数据
            kline_data = xtdata.get_market_data_ex(
                field_list=[],  # 获取所有字段
                stock_list=[symbol],
                period=period,
                start_time=start_time,
                end_time=end_time,
                count=count,
                dividend_type='front',
                fill_data=True
            )
            
            if not kline_data or symbol not in kline_data:
                logger.warning(f"QMT 未获取到 {symbol} 的数据")
                return {
                    "success": False,
                    "message": f"未获取到 {symbol} 的数据",
                    "data": [],
                    "index_name": display_name or symbol,
                    "symbol": symbol,
                    "total_count": 0
                }
            
            df = kline_data[symbol]
            if df is None or df.empty:
                return {
                    "success": False,
                    "message": f"获取到 {symbol} 的数据为空",
                    "data": [],
                    "index_name": display_name or symbol,
                    "symbol": symbol,
                    "total_count": 0
                }

            # 转换数据格式
            data_list = []
            for timestamp, row in df.iterrows():
                # 确保时间格式正确
                if isinstance(timestamp, (pd.Timestamp, datetime)):
                    dt = timestamp
                else:
                    # 如果是字符串或毫秒戳，尝试转换
                    try:
                        dt = pd.to_datetime(timestamp)
                    except:
                        dt = datetime.now() # 降级处理
                
                data_point = {
                    "time": dt, # 返回 datetime 对象，符合 IntradayDataPoint 模型
                    "open_price": float(row['open']),
                    "high_price": float(row['high']),
                    "low_price": float(row['low']),
                    "close_price": float(row['close']),
                    "volume": int(row['volume']),
                    "amount": float(row.get('amount', 0))
                }
                data_list.append(data_point)

            logger.info(f"成功从 QMT 获取 {symbol} 数据，共 {len(data_list)} 条记录")

            # 异步保存数据到数据库（方便以后回测）
            if data_list:
                try:
                    save_df_rows = []
                    for dp in data_list:
                        save_df_rows.append({
                            "时间": dp['time'],
                            "开盘": dp['open_price'],
                            "最高": dp['high_price'],
                            "最低": dp['low_price'],
                            "收盘": dp['close_price'],
                            "成交量": dp['volume'],
                            "成交额": dp['amount']
                        })
                    save_df = pd.DataFrame(save_df_rows)
                    # 使用专门的 QMT 保存方法，存入 qmt_intraday_data 表
                    db_index_name = display_name or symbol
                    self.db_manager.save_qmt_intraday_data(symbol, db_index_name, save_df, period)
                    logger.info(f"成功将 {symbol} ({db_index_name}) 的 {len(data_list)} 条分时数据保存至 QMT 专属表")
                except Exception as db_err:
                    logger.error(f"保存数据到 QMT 专属表失败: {db_err}")
            
            # 获取交易日期（以最后一条数据的时间为准）
            trade_date = date.today()
            if data_list:
                trade_date = data_list[-1]['time'].date()

            return {
                "success": True,
                "message": f"成功获取 {symbol} 分时数据",
                "data": data_list,
                "index_name": display_name or symbol,
                "symbol": symbol,
                "trade_date": trade_date,
                "total_count": len(data_list)
            }
            
        except Exception as e:
            logger.error(f"从 QMT 获取 {symbol} 数据失败: {str(e)}")
            return {
                "success": False,
                "message": f"从 QMT 获取数据失败: {str(e)}",
                "data": [],
                "index_name": display_name or symbol,
                "symbol": symbol,
                "total_count": 0
            }
