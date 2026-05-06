"""
分时数据服务层
封装原有的数据获取逻辑
"""
import sys
import os
from pathlib import Path

# 添加stock_ai_system目录到Python路径
current_dir = Path(__file__).parent.parent.parent
stock_ai_system_dir = current_dir / "stock_ai_system"
sys.path.insert(0, str(stock_ai_system_dir))

from stock_ai_system.get_intraday_data import get_intraday_data, get_intraday_data_with_fallback
from stock_ai_system.db_manager import DatabaseManager
import pandas as pd
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntradayService:
    """分时数据服务"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        # 确保数据库已初始化
        self.db_manager.init_database()
    
    def get_single_intraday_data(
        self, 
        em_code: str, 
        name: str, 
        target_date: Optional[date] = None,
        retry_count: int = 3
    ) -> Dict[str, Any]:
        """
        获取单个指数的分时数据
        
        Args:
            em_code: 东方财富指数代码
            name: 指数名称
            target_date: 目标日期
            retry_count: 重试次数
            
        Returns:
            包含数据和元信息的字典
        """
        try:
            logger.info(f"开始获取 {name} ({em_code}) 的分时数据")
            
            # 转换日期格式
            target_datetime = None
            if target_date:
                target_datetime = datetime.combine(target_date, datetime.min.time())
            
            # 调用原有逻辑获取数据
            df = get_intraday_data(em_code, name, target_datetime, retry_count)
            
            if df is None or df.empty:
                logger.warning(f"{name} 未获取到数据")
                return {
                    "success": False,
                    "message": f"未能获取到 {name} 的分时数据",
                    "data": [],
                    "index_name": name,
                    "trade_date": target_date or datetime.now().date(),
                    "total_count": 0
                }
            
            # 转换DataFrame为字典列表
            data_list = []
            for _, row in df.iterrows():
                data_point = {
                    "time": row['时间'],
                    "open_price": float(row['开盘']),
                    "high_price": float(row['最高']),
                    "low_price": float(row['最低']),
                    "close_price": float(row['收盘']),
                    "volume": int(row['成交量']) if '成交量' in row and pd.notna(row['成交量']) else 0,
                    "amount": float(row['成交额']) if '成交额' in row and pd.notna(row['成交额']) else 0
                }
                data_list.append(data_point)
            
            actual_date = df['时间'].iloc[0].date() if not df.empty else (target_date or datetime.now().date())
            
            logger.info(f"成功获取 {name} 分时数据，共 {len(data_list)} 条记录")
            
            return {
                "success": True,
                "message": f"成功获取 {name} 分时数据",
                "data": data_list,
                "index_name": name,
                "trade_date": actual_date,
                "total_count": len(data_list)
            }
            
        except Exception as e:
            logger.error(f"获取 {name} 分时数据失败: {str(e)}")
            return {
                "success": False,
                "message": f"获取 {name} 分时数据失败: {str(e)}",
                "data": [],
                "index_name": name,
                "trade_date": target_date or datetime.now().date(),
                "total_count": 0
            }
    
    def get_intraday_data_with_fallback_service(
        self, 
        em_code: str, 
        name: str, 
        max_days_back: int = 10
    ) -> Dict[str, Any]:
        """
        获取分时数据（带回溯功能）
        
        Args:
            em_code: 东方财富指数代码
            name: 指数名称
            max_days_back: 最大回溯天数
            
        Returns:
            包含数据和元信息的字典
        """
        try:
            logger.info(f"开始获取 {name} ({em_code}) 的分时数据（带回溯）")
            
            # 调用原有逻辑获取数据
            df = get_intraday_data_with_fallback(em_code, name, max_days_back)
            
            if df is None or df.empty:
                logger.warning(f"{name} 未获取到数据")
                return {
                    "success": False,
                    "message": f"未能获取到 {name} 最近 {max_days_back} 天内的分时数据",
                    "data": [],
                    "index_name": name,
                    "trade_date": datetime.now().date(),
                    "total_count": 0
                }
            
            # 转换DataFrame为字典列表
            data_list = []
            for _, row in df.iterrows():
                data_point = {
                    "time": row['时间'],
                    "open_price": float(row['开盘']),
                    "high_price": float(row['最高']),
                    "low_price": float(row['最低']),
                    "close_price": float(row['收盘']),
                    "volume": int(row['成交量']) if '成交量' in row and pd.notna(row['成交量']) else 0,
                    "amount": float(row['成交额']) if '成交额' in row and pd.notna(row['成交额']) else 0
                }
                data_list.append(data_point)
            
            actual_date = df['时间'].iloc[0].date() if not df.empty else datetime.now().date()
            
            logger.info(f"成功获取 {name} 分时数据，共 {len(data_list)} 条记录")
            
            return {
                "success": True,
                "message": f"成功获取 {name} 分时数据",
                "data": data_list,
                "index_name": name,
                "trade_date": actual_date,
                "total_count": len(data_list)
            }
            
        except Exception as e:
            logger.error(f"获取 {name} 分时数据失败: {str(e)}")
            return {
                "success": False,
                "message": f"获取 {name} 分时数据失败: {str(e)}",
                "data": [],
                "index_name": name,
                "trade_date": datetime.now().date(),
                "total_count": 0
            }
    
    def get_batch_intraday_data(
        self, 
        indices: List[Dict[str, str]], 
        target_date: Optional[date] = None,
        max_days_back: int = 10
    ) -> Dict[str, Any]:
        """
        批量获取多个指数的分时数据
        
        Args:
            indices: 指数列表，格式为 [{"em_code": "000001", "name": "上证指数"}, ...]
            target_date: 目标日期
            max_days_back: 最大回溯天数
            
        Returns:
            批量结果字典
        """
        logger.info(f"开始批量获取 {len(indices)} 个指数的分时数据")
        
        results = []
        success_count = 0
        
        for i, index_info in enumerate(indices):
            em_code = index_info.get("em_code")
            name = index_info.get("name")
            
            if not em_code or not name:
                logger.warning(f"跳过无效的指数配置: {index_info}")
                continue
            
            # 添加延迟避免请求过快
            if i > 0:
                import time
                time.sleep(1)
            
            # 根据是否指定日期选择不同的获取方法
            if target_date:
                result = self.get_single_intraday_data(em_code, name, target_date)
            else:
                result = self.get_intraday_data_with_fallback_service(em_code, name, max_days_back)
            
            results.append(result)
            if result["success"]:
                success_count += 1
        
        logger.info(f"批量获取完成，成功 {success_count}/{len(indices)} 个指数")
        
        return {
            "success": success_count > 0,
            "message": f"批量获取完成，成功 {success_count}/{len(indices)} 个指数",
            "results": results,
            "total_indices": len(indices),
            "success_count": success_count
        }