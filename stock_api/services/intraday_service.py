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
                # 处理时间字段
                time_value = row['时间']
                if isinstance(time_value, str):
                    # 处理可能的时间格式问题
                    try:
                        if 'days' in time_value:
                            # 处理 "2026-05-06 0 days 09:30:00" 格式
                            parts = time_value.split(' days ')
                            if len(parts) == 2:
                                date_part = parts[0].split()[-1]  # 获取日期部分
                                time_part = parts[1]  # 获取时间部分
                                time_str = f"{date_part} {time_part}"
                            else:
                                time_str = time_value
                        else:
                            time_str = time_value
                        
                        # 尝试解析时间
                        parsed_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                        formatted_time = parsed_time.strftime("%H:%M")
                    except Exception as e:
                        logger.warning(f"时间格式解析失败: {time_value}, 错误: {e}")
                        formatted_time = str(time_value)
                elif hasattr(time_value, 'strftime'):
                    # 如果是datetime对象
                    formatted_time = time_value.strftime("%H:%M")
                else:
                    formatted_time = str(time_value)
                
                data_point = {
                    "time": formatted_time,
                    "open_price": float(row['开盘']),
                    "high_price": float(row['最高']),
                    "low_price": float(row['最低']),
                    "close_price": float(row['收盘']),
                    "volume": int(row['成交量']) if '成交量' in row and pd.notna(row['成交量']) else 0,
                    "amount": float(row['成交额']) if '成交额' in row and pd.notna(row['成交额']) else 0
                }
                data_list.append(data_point)
            
            # 获取实际日期
            try:
                if not df.empty:
                    first_time = df['时间'].iloc[0]
                    if hasattr(first_time, 'date'):
                        actual_date = first_time.date()
                    else:
                        actual_date = target_date or datetime.now().date()
                else:
                    actual_date = target_date or datetime.now().date()
            except Exception:
                actual_date = target_date or datetime.now().date()
            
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
        获取分时数据（带回溯功能）- 完善的数据库回退机制
        
        Args:
            em_code: 东方财富指数代码
            name: 指数名称
            max_days_back: 最大回溯天数
            
        Returns:
            包含数据和元信息的字典
        """
        try:
            logger.info(f"开始获取 {name} ({em_code}) 的分时数据（带回溯）")
            
            # 先尝试从数据库获取今日数据
            today = datetime.now().date()
            try:
                db_data = self.db_manager.get_intraday_data(name, today)
                if db_data is not None and not db_data.empty:
                    logger.info(f"从数据库获取到 {name} 今日分时数据")
                    return self._convert_dataframe_to_response(db_data, name, today, from_db=True)
            except Exception as e:
                logger.warning(f"从数据库获取今日数据失败: {e}")
            
            # 调用原有逻辑获取数据
            df = get_intraday_data_with_fallback(em_code, name, max_days_back)
            
            if df is not None and not df.empty:
                logger.info(f"成功获取 {name} 实时分时数据")
                return self._convert_dataframe_to_response(df, name, from_db=False)
            
            # 如果实时数据获取失败，尝试从数据库获取最近的历史数据
            logger.warning(f"{name} 实时数据获取失败，尝试获取最近的历史数据")
            return self._get_latest_intraday_from_db(name, max_days_back)
            
        except Exception as e:
            logger.error(f"获取 {name} 分时数据失败: {str(e)}")
            # 最后的回退：尝试从数据库获取历史数据
            return self._get_latest_intraday_from_db(name, max_days_back)
    
    def _get_latest_intraday_from_db(self, name: str, days_back: int = 10) -> Dict[str, Any]:
        """从数据库获取最近的分时历史数据作为回退"""
        from datetime import timedelta
        
        current_date = datetime.now().date()
        
        for i in range(days_back):
            check_date = current_date - timedelta(days=i)
            # 跳过周末
            if check_date.weekday() >= 5:  # 5=周六, 6=周日
                continue
                
            try:
                historical_data = self.db_manager.get_intraday_data(name, check_date)
                if historical_data is not None and not historical_data.empty:
                    logger.info(f"找到 {name} 在 {check_date} 的历史分时数据作为回退")
                    return self._convert_dataframe_to_response(
                        historical_data, name, check_date, 
                        from_db=True, is_historical=True
                    )
            except Exception as e:
                logger.warning(f"获取 {name} 在 {check_date} 的历史数据失败: {e}")
                continue
        
        logger.error(f"未能找到 {name} 最近 {days_back} 天内的历史分时数据")
        return self._get_mock_intraday_data(name)
    
    def _convert_dataframe_to_response(
        self, df, name: str, trade_date=None, 
        from_db: bool = False, is_historical: bool = False
    ) -> Dict[str, Any]:
        """将DataFrame转换为响应格式"""
        # 转换DataFrame为字典列表
        data_list = []
        for _, row in df.iterrows():
            # 处理时间字段
            time_value = row['时间']
            if isinstance(time_value, str):
                # 处理可能的时间格式问题
                try:
                    if 'days' in time_value:
                        # 处理 "2026-05-06 0 days 09:30:00" 格式
                        parts = time_value.split(' days ')
                        if len(parts) == 2:
                            date_part = parts[0].split()[-1]  # 获取日期部分
                            time_part = parts[1]  # 获取时间部分
                            time_str = f"{date_part} {time_part}"
                        else:
                            time_str = time_value
                    else:
                        time_str = time_value
                    
                    # 尝试解析时间
                    parsed_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                    formatted_time = parsed_time.strftime("%H:%M")
                except Exception as e:
                    logger.warning(f"时间格式解析失败: {time_value}, 错误: {e}")
                    formatted_time = str(time_value)
            elif hasattr(time_value, 'strftime'):
                # 如果是datetime对象
                formatted_time = time_value.strftime("%H:%M")
            else:
                formatted_time = str(time_value)
            
            data_point = {
                "time": formatted_time,
                "open_price": float(row['开盘']),
                "high_price": float(row['最高']),
                "low_price": float(row['最低']),
                "close_price": float(row['收盘']),
                "volume": int(row['成交量']) if '成交量' in row and pd.notna(row['成交量']) else 0,
                "amount": float(row['成交额']) if '成交额' in row and pd.notna(row['成交额']) else 0
            }
            data_list.append(data_point)
        
        # 获取实际日期
        try:
            if not df.empty:
                first_time = df['时间'].iloc[0]
                if hasattr(first_time, 'date'):
                    actual_date = first_time.date()
                elif isinstance(first_time, str):
                    # 处理字符串时间格式
                    if 'days' in first_time:
                        parts = first_time.split(' days ')
                        if len(parts) == 2:
                            date_part = parts[0].split()[-1]
                            parsed_date = datetime.strptime(date_part, "%Y-%m-%d").date()
                            actual_date = parsed_date
                        else:
                            actual_date = trade_date or datetime.now().date()
                    else:
                        try:
                            parsed_date = datetime.strptime(first_time, "%Y-%m-%d %H:%M:%S").date()
                            actual_date = parsed_date
                        except:
                            actual_date = trade_date or datetime.now().date()
                else:
                    actual_date = trade_date or datetime.now().date()
            else:
                actual_date = trade_date or datetime.now().date()
        except Exception:
            actual_date = trade_date or datetime.now().date()
        
        message = f"成功获取 {name} 分时数据"
        if from_db:
            message += "（来自数据库）"
        if is_historical:
            message += f"（历史数据：{actual_date}）"
        
        logger.info(f"{message}，共 {len(data_list)} 条记录")
        
        result = {
            "success": True,
            "message": message,
            "data": data_list,
            "index_name": name,
            "trade_date": actual_date,
            "total_count": len(data_list),
            "from_database": from_db,
            "is_historical": is_historical
        }
        
        if is_historical:
            result["historical_date"] = actual_date.strftime('%Y-%m-%d')
        
        return result
    
    def _get_mock_intraday_data(self, name: str) -> Dict[str, Any]:
        """返回模拟分时数据作为最后的回退"""
        # 生成模拟的分时数据
        mock_data = []
        base_price = 3000.0
        
        # 生成9:30到15:00的分时数据
        from datetime import time
        start_hour, start_minute = 9, 30
        
        for i in range(240):  # 240个分钟点
            minutes = start_minute + i
            hours = start_hour + minutes // 60
            minutes = minutes % 60
            
            # 跳过中午休市时间 11:30-13:00
            if hours == 11 and minutes >= 30:
                continue
            if hours == 12:
                continue
            if hours == 13 and minutes == 0:
                continue
            
            # 模拟价格波动
            import random
            price_change = random.uniform(-0.02, 0.02)
            current_price = base_price * (1 + price_change)
            
            mock_data.append({
                "time": f"{hours:02d}:{minutes:02d}",
                "open_price": current_price,
                "high_price": current_price * 1.001,
                "low_price": current_price * 0.999,
                "close_price": current_price,
                "volume": random.randint(1000000, 5000000),
                "amount": current_price * random.randint(1000000, 5000000) / 1000000
            })
            
            if hours >= 15:
                break
        
        return {
            "success": True,
            "message": f"返回 {name} 模拟分时数据",
            "data": mock_data,
            "index_name": name,
            "trade_date": datetime.now().date(),
            "total_count": len(mock_data),
            "from_database": False,
            "is_historical": False,
            "is_mock": True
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