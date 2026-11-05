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
from stock_ai_system.db_manager_async import get_async_db
import pandas as pd
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import logging
import asyncio
from core.cache_utils import dashboard_cache

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntradayService:
    """分时数据服务"""
    
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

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
    
    async def get_intraday_data_with_fallback_service(
        self, 
        em_code: str, 
        name: str, 
        max_days_back: int = 10,
        force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        获取分时数据（带回溯功能）- 优先获取实时数据
        
        Args:
            em_code: 东方财富指数代码
            name: 指数名称
            max_days_back: 最大回溯天数
            
        Returns:
            包含数据和元信息的字典
        """
        try:
            logger.info(f"开始获取 {name} ({em_code}) 的分时数据（优先实时）")
            
            cache_key = f"intraday_{em_code}_{max_days_back}"
            
            # 1. 检查内存缓存
            if not force_refresh:
                cached_data = dashboard_cache.get(cache_key)
                if cached_data:
                    logger.info(f"从内存 TTL 缓存获取 {name} 分时数据")
                    return cached_data
                
                # 2. 如果内存没命中，优先查数据库当天的最新记录
                try:
                    today = datetime.now().date()
                    db_data = await self.db_manager.get_intraday_data(name, today)
                    if db_data is not None and not db_data.empty:
                        logger.info(f"从数据库获取到 {name} 今日分时数据(纯读库)")
                        result = self._convert_dataframe_to_response(db_data, name, today, from_db=True, is_historical=False)
                        dashboard_cache.set(cache_key, result, ttl_seconds=10)
                        return result
                except Exception as e:
                    logger.warning(f"从数据库获取今日数据失败: {e}")
            
            # 3. 强制刷新 或 数据库没数据时，拉取外网实时数据
            logger.info(f"拉取实时数据(强制刷新或数据库无数据)")
            df = await asyncio.to_thread(get_intraday_data_with_fallback, em_code, name, max_days_back)
            
            if df is not None and not df.empty:
                logger.info(f"成功获取 {name} 实时分时数据")
                # 保存到数据库
                try:
                    today = datetime.now().date()
                    await self.db_manager.save_intraday_data(df, name, today)
                    logger.info(f"{name} 实时数据已保存到数据库")
                except Exception as e:
                    logger.warning(f"保存 {name} 数据到数据库失败: {e}")
                # 标记为实时数据
                result = self._convert_dataframe_to_response(df, name, from_db=False, is_historical=False)
                dashboard_cache.set(cache_key, result, ttl_seconds=10)
                return result
            
            # 如果今日数据也没有，尝试从数据库获取最近的历史数据
            logger.warning(f"{name} 今日数据不存在，尝试获取最近的历史数据")
            return await self._get_latest_intraday_from_db(name, max_days_back)

        except Exception as e:
            logger.error(f"获取 {name} 分时数据失败: {str(e)}")
            # 最后的回退：尝试从数据库获取历史数据
            return await self._get_latest_intraday_from_db(name, max_days_back)
    
    async def _get_latest_intraday_from_db(self, name: str, days_back: int = 10) -> Dict[str, Any]:
        """从数据库获取最近的分时历史数据作为回退"""
        from datetime import timedelta
        
        current_date = datetime.now().date()
        
        for i in range(days_back):
            check_date = current_date - timedelta(days=i)
            # 跳过周末
            if check_date.weekday() >= 5:  # 5=周六, 6=周日
                continue
                
            try:
                historical_data = await self.db_manager.get_intraday_data(name, check_date)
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
        return {
            "success": False,
            "message": f"未能获取到 {name} 的分时数据，请检查网络连接或稍后重试",
            "data": [],
            "index_name": name,
            "trade_date": datetime.now().date(),
            "total_count": 0,
            "from_database": False,
            "is_historical": False
        }
    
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
    

    async def get_batch_intraday_data(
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
                await asyncio.sleep(0.3)
            
            # 根据是否指定日期选择不同的获取方法
            if target_date:
                result = await asyncio.to_thread(self.get_single_intraday_data, em_code, name, target_date)
            else:
                result = await self.get_intraday_data_with_fallback_service(em_code, name, max_days_back)
            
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

    @staticmethod
    def normalize_intraday_result(
        result: Dict[str, Any],
        current_price: float = 0.0,
        change: float = 0.0,
        change_percent: float = 0.0,
        data_source: str = "实时引擎",
        is_from_db: bool = False
    ) -> Dict[str, Any]:
        """
        统一将各种来源的分时数据结构规范化为前端标准驼峰结构 (HTTP/WebSocket 100% 同构)
        消除 datetime/date 序列化问题，统一时间字段为 HH:MM
        """
        if not result:
            return {}

        data_list = (
            result.get('intradayData')
            or result.get('intraday_data')
            or result.get('data')
            or []
        )

        intraday_data = []
        for item in data_list:
            time_val = item.get('time', '')
            formatted_time = ""

            if isinstance(time_val, datetime):
                formatted_time = time_val.strftime("%H:%M")
            elif isinstance(time_val, str):
                try:
                    if ' ' in time_val:
                        formatted_time = time_val.split(' ')[1][:5]
                    elif 'T' in time_val:
                        formatted_time = time_val.split('T')[1][:5]
                    else:
                        formatted_time = time_val[:5]
                except Exception:
                    formatted_time = str(time_val)
            else:
                formatted_time = str(time_val)

            close_val = (
                item.get('close')
                if item.get('close') is not None
                else item.get('close_price', 0.0)
            )
            try:
                close_val = round(float(close_val), 2)
            except (ValueError, TypeError):
                close_val = 0.0

            intraday_data.append({
                "time": formatted_time,
                "close": close_val
            })

        calc_current = current_price or result.get('current') or result.get('current_price', 0.0)
        calc_change = change or result.get('change', 0.0)
        calc_change_pct = change_percent or result.get('changePercent') or result.get('change_percent', 0.0)
        pre_close = float(result.get('pre_close') or result.get('preClose') or 0.0)

        if (not calc_current or calc_current == 0.0) and intraday_data:
            last_item = intraday_data[-1]
            first_item = intraday_data[0]
            calc_current = last_item.get('close', 0.0)
            if not pre_close or pre_close == 0.0:
                pre_close = first_item.get('close', 0.0)
            if pre_close and pre_close > 0:
                calc_change = round(calc_current - pre_close, 2)
                calc_change_pct = round((calc_change / pre_close) * 100, 2)

        if not pre_close or pre_close == 0.0:
            if calc_current and calc_change:
                pre_close = round(calc_current - calc_change, 2)

        trade_date_val = result.get('trade_date') or result.get('date') or date.today()
        if isinstance(trade_date_val, (date, datetime)):
            trade_date_val = trade_date_val.strftime("%Y-%m-%d")
        else:
            trade_date_val = str(trade_date_val)

        return {
            "current": round(float(calc_current or 0.0), 2),
            "change": round(float(calc_change or 0.0), 2),
            "changePercent": round(float(calc_change_pct or 0.0), 2),
            "preClose": round(float(pre_close or 0.0), 2),
            "pre_close": round(float(pre_close or 0.0), 2),
            "intradayData": intraday_data,
            "date": trade_date_val,
            "dataSource": data_source or result.get('dataSource', '实时引擎'),
            "fromDatabase": is_from_db
        }

