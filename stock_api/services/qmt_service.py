# coding:utf-8
"""
QMT 数据服务层
整合 xtquant 获取主要指数分时数据
支持本地模式 (xtquant) 和远程模式 (HTTP 调用已封装的 QMT API)
"""
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import logging
import httpx
from core.config import settings

try:
    from xtquant import xtdata
except ImportError:
    xtdata = None

import pandas as pd
from stock_ai_system.db_manager_async import get_async_db

# 配置日志
logger = logging.getLogger(__name__)

class QMTService:
    """QMT 数据服务（配置驱动：QMT_SERVER_URL 有值走远程 HTTP，否则走本地 xtquant）"""

    # 指数代码映射
    INDEX_MAP = {
        "sh": "000001.SH",      # 上证指数
        "sz": "399001.SZ",      # 深证成指
        "cyb": "399006.SZ",     # 创业板指
        "kczz": "000046.SH",    # 科创综指
        "kc50": "000688.SH"     # 科创50
    }

    def __init__(self):
        self._is_remote = False
        
        remote_url = settings.QMT_SERVER_URL.strip() if settings.QMT_SERVER_URL else ""
        if remote_url and not remote_url.startswith(("http://", "https://")):
            remote_url = "http://" + remote_url
        self._remote_url = remote_url.rstrip("/") if remote_url else ""
        self._http_client = None

        if self._remote_url:
            self._http_client = httpx.Client(timeout=300.0, trust_env=False, proxy=None)
            self._is_remote = True
            logger.info(f"QMTService: 使用远程模式，QMT 服务器地址: {self._remote_url}")
        else:
            if xtdata is None:
                logger.warning("QMTService: xtquant 不可用且未配置 QMT_SERVER_URL，QMT 功能将不可用")
            else:
                logger.info("QMTService: 使用本地 xtquant 模式")

    @property
    def db_manager(self):
        return get_async_db()

    async def get_index_intraday(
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

        if self._remote_url:
            return await self._get_index_intraday_remote(name, period, start_time, end_time, count, symbol)

        return await self.get_symbol_intraday(symbol, period, start_time, end_time, count, name.upper())

    async def get_pre_close(self, symbol: str) -> float:
        """获取指定代码的昨收价"""
        if self._remote_url:
            # 如果是远程模式，可以通过特殊接口或者暂时返回 0.0，等需要时完善
            return 0.0
        
        if xtdata is None:
            return 0.0
            
        try:
            import asyncio
            def _fetch_tick():
                return xtdata.get_full_tick([symbol])
            tick_data = await asyncio.to_thread(_fetch_tick)
            if tick_data and symbol in tick_data:
                return float(tick_data[symbol].get('preClose', 0.0))
        except Exception as e:
            logger.warning(f"获取 {symbol} 昨收价失败: {e}")
            
        return 0.0

    async def _get_index_intraday_remote(
        self,
        name: str,
        period: str,
        start_time: str,
        end_time: str,
        count: int,
        symbol: str
    ) -> Dict[str, Any]:
        """通过 HTTP 调用远程 QMT API 获取指数分时数据"""
        try:
            import asyncio
            params = {"period": period, "start_time": start_time, "end_time": end_time, "count": count}
            url = f"{self._remote_url}/api/v1/qmt/index/{name}"
            
            def _do_request():
                return self._http_client.get(url, params=params)
                
            resp = None
            last_err = None
            for attempt in range(5):
                try:
                    resp = await asyncio.to_thread(_do_request)
                    resp.raise_for_status()
                    break
                except httpx.RequestError as e:
                    last_err = e
                    logger.warning(f"远程 QMT 请求失败 ({url})，重试 {attempt+1}/5: {e}")
                    await asyncio.sleep(5)
            
            if resp is None and last_err is not None:
                raise last_err
                
            api_result = resp.json()

            if not api_result.get("success"):
                return {
                    "success": False,
                    "message": api_result.get("message", "远程 QMT API 返回失败"),
                    "data": [],
                    "index_name": name.upper(),
                    "symbol": symbol,
                    "total_count": 0
                }

            return self._parse_remote_intraday_response(api_result, name.upper(), symbol)

        except httpx.RequestError as e:
            logger.error(f"远程 QMT 请求失败 ({url}): {e}")
            return {
                "success": False,
                "message": f"远程 QMT 请求失败: {str(e)}",
                "data": [],
                "index_name": name.upper(),
                "symbol": symbol,
                "total_count": 0
            }

    async def get_symbol_intraday(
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
        if self._remote_url:
            return await self._get_symbol_intraday_remote(symbol, period, start_time, end_time, count, display_name)
        return await self._get_symbol_intraday_local(symbol, period, start_time, end_time, count, display_name)

    def _parse_remote_intraday_response(
        self, api_result: Dict[str, Any], display_name: str, symbol: str
    ) -> Dict[str, Any]:
        """将远程 QMT API 的 JSON 响应解析为与本地模式一致的格式"""
        raw_data = api_result.get("data", [])
        data_list = []
        for item in raw_data:
            time_val = item.get("time")
            if isinstance(time_val, str):
                try:
                    time_val = datetime.fromisoformat(time_val)
                except (ValueError, TypeError):
                    time_val = datetime.now()

            data_list.append({
                "time": time_val,
                "open_price": float(item.get("open_price", 0)),
                "high_price": float(item.get("high_price", 0)),
                "low_price": float(item.get("low_price", 0)),
                "close_price": float(item.get("close_price", 0)),
                "volume": int(item.get("volume", 0)),
                "amount": float(item.get("amount", 0))
            })

        trade_date = api_result.get("trade_date")
        if isinstance(trade_date, str):
            try:
                trade_date = date.fromisoformat(trade_date)
            except (ValueError, TypeError):
                trade_date = date.today()

        return {
            "success": True,
            "message": f"成功获取 {symbol} 分时数据 (远程 QMT)",
            "data": data_list,
            "index_name": display_name or symbol,
            "symbol": symbol,
            "trade_date": trade_date,
            "total_count": len(data_list),
            "pre_close": api_result.get("pre_close", 0.0)
        }

    async def _get_symbol_intraday_remote(
        self,
        symbol: str,
        period: str,
        start_time: str,
        end_time: str,
        count: int,
        display_name: str
    ) -> Dict[str, Any]:
        """通过 HTTP 调用远程 QMT API 获取 K 线数据"""
        try:
            import asyncio
            params = {"period": period, "start_time": start_time, "end_time": end_time, "count": count}
            url = f"{self._remote_url}/api/v1/qmt/kline/{symbol}"
            
            def _do_request():
                return self._http_client.get(url, params=params)
                
            resp = None
            last_err = None
            for attempt in range(5):
                try:
                    resp = await asyncio.to_thread(_do_request)
                    resp.raise_for_status()
                    break
                except httpx.RequestError as e:
                    last_err = e
                    logger.warning(f"远程 QMT 请求失败 ({url})，重试 {attempt+1}/5: {e}")
                    await asyncio.sleep(5)
            
            if resp is None and last_err is not None:
                raise last_err
                
            api_result = resp.json()

            if not api_result.get("success"):
                return {
                    "success": False,
                    "message": api_result.get("message", "远程 QMT API 返回失败"),
                    "data": [],
                    "index_name": display_name or symbol,
                    "symbol": symbol,
                    "total_count": 0
                }

            return self._parse_remote_intraday_response(api_result, display_name, symbol)

        except httpx.RequestError as e:
            logger.error(f"远程 QMT 请求失败 ({url}): {e}")
            return {
                "success": False,
                "message": f"远程 QMT 请求失败: {str(e)}",
                "data": [],
                "index_name": display_name or symbol,
                "symbol": symbol,
                "total_count": 0
            }

    async def _get_symbol_intraday_local(
        self,
        symbol: str,
        period: str = "1m",
        start_time: str = "",
        end_time: str = "",
        count: int = 240,
        display_name: str = ""
    ) -> Dict[str, Any]:
        """
        获取指定代码的分时数据（本地 xtquant 模式）
        """
        if xtdata is None:
            return {
                "success": False,
                "message": "xtquant 不可用，且未配置 QMT_SERVER_URL",
                "data": [],
                "index_name": display_name or symbol,
                "symbol": symbol,
                "total_count": 0
            }

        try:
            logger.info(f"正在从 QMT 获取 {symbol} ({period}) 数据...")
            
            import asyncio
            def _fetch_kline():
                # 下载历史数据（同步操作，xtdata 内部处理下载）
                xtdata.download_history_data(symbol, period=period, start_time=start_time, end_time=end_time)
                # 获取数据
                return xtdata.get_market_data_ex(
                    field_list=[],  # 获取所有字段
                    stock_list=[symbol],
                    period=period,
                    start_time=start_time,
                    end_time=end_time,
                    count=count,
                    dividend_type='front',
                    fill_data=True
                )
            
            # 使用 asyncio.to_thread 防止阻塞 FastAPI 事件循环
            kline_data = await asyncio.to_thread(_fetch_kline)
            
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
                    await self.db_manager.save_qmt_intraday_data(symbol, db_index_name, save_df, period)
                    logger.info(f"成功将 {symbol} ({db_index_name}) 的 {len(data_list)} 条分时数据保存至 QMT 专属表")
                except Exception as db_err:
                    logger.error(f"保存数据到 QMT 专属表失败: {db_err}")
            
            # 获取交易日期（以最后一条数据的时间为准）
            trade_date = date.today()
            if data_list:
                trade_date = data_list[-1]['time'].date()

            # 获取全量tick以取得昨收价 (preClose)
            pre_close = 0.0
            try:
                from stock_ai_system.market_data_adapter import MarketDataAdapter
                tick_data = await MarketDataAdapter.get_full_tick([symbol])
                if tick_data and symbol in tick_data:
                    pre_close = float(tick_data[symbol].get('preClose', 0.0))
            except Exception as e:
                logger.warning(f"获取 {symbol} tick数据(preClose)失败: {e}")

            return {
                "success": True,
                "message": f"成功获取 {symbol} 分时数据",
                "data": data_list,
                "index_name": display_name or symbol,
                "symbol": symbol,
                "trade_date": trade_date,
                "total_count": len(data_list),
                "pre_close": pre_close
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

    async def get_full_tick(self, symbols: List[str]) -> Dict[str, Any]:
        """获取指定代码列表的全量 tick 数据"""
        if self._remote_url:
            return await self._get_full_tick_remote(symbols)
        return await self._get_full_tick_local(symbols)

    async def _get_full_tick_local(self, symbols: List[str]) -> Dict[str, Any]:
        if xtdata is None:
            return {}
        try:
            import asyncio
            def _fetch():
                for code in symbols:
                    xtdata.subscribe_quote(code, period='tick', count=0, callback=None)
                import time
                time.sleep(0.5)
                return xtdata.get_full_tick(symbols)
            return await asyncio.to_thread(_fetch)
        except Exception as e:
            logger.error(f"本地获取 full_tick 失败: {e}")
            return {}

    async def _get_full_tick_remote(self, symbols: List[str]) -> Dict[str, Any]:
        try:
            import asyncio
            symbols_str = ",".join(symbols)
            url = f"{self._remote_url}/api/v1/qmt/full_tick"
            
            def _do_request():
                return self._http_client.get(url, params={"symbols": symbols_str})
                
            resp = await asyncio.to_thread(_do_request)
            resp.raise_for_status()
            
            api_result = resp.json()
            if api_result.get("success"):
                return api_result.get("data", {})
            return {}
        except Exception as e:
            logger.error(f"远程获取 full_tick 失败 ({url}): {e}")
            return {}
