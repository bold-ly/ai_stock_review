# coding:utf-8
"""
QMT 数据服务层
整合 xtquant 获取主要指数分时数据
支持本地模式 (xtquant) 和远程模式 (HTTP 调用已封装的 QMT API)
"""
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import asyncio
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
        self._http_client = httpx.AsyncClient(timeout=15.0, trust_env=False)
        self._is_remote = False

        if self._remote_url:
            self._is_remote = True
            logger.info(f"QMTService: 使用远程模式，QMT 服务器地址: {self._remote_url}")
        else:
            if xtdata is None or getattr(settings, "DATA_SOURCE_MODE", "") == "standalone":
                logger.info("QMTService: 使用免客户端独立模式 (公网金融数据源平替)")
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
        """获取指定代码的昨收价（优先腾讯财经直连，其次 xtdata 本地兜底）"""
        try:
            tc_code = self._to_tencent_symbol(symbol)
            url = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={tc_code}"
            resp = await self._http_client.get(url)
            if resp.status_code == 200:
                result_json = resp.json()
                qt_info = result_json.get("data", {}).get(tc_code, {}).get("qt", {}).get(tc_code, [])
                if len(qt_info) > 4 and qt_info[4]:
                    return float(qt_info[4])
        except Exception as e:
            logger.debug(f"腾讯行情获取昨收价失败 ({symbol}): {e}")

        if xtdata is None:
            return 0.0

        try:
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
        url = f"{self._remote_url}/api/v1/qmt/index/{name}"
        try:
            params = {"period": period, "start_time": start_time, "end_time": end_time, "count": count}

            resp = None
            last_err = None
            for attempt in range(5):
                try:
                    resp = await self._http_client.get(url, params=params)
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
        url = f"{self._remote_url}/api/v1/qmt/kline/{symbol}"
        try:
            params = {"period": period, "start_time": start_time, "end_time": end_time, "count": count}

            resp = None
            last_err = None
            for attempt in range(5):
                try:
                    resp = await self._http_client.get(url, params=params)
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

    @staticmethod
    def _to_tencent_symbol(symbol: str) -> str:
        s = symbol.upper().strip()
        if s.endswith(".SH"):
            return f"sh{s[:-3]}"
        elif s.endswith(".SZ"):
            return f"sz{s[:-3]}"
        elif s.endswith(".BJ"):
            return f"bj{s[:-3]}"
        if s.startswith(("4", "8", "92")):
            return f"bj{s}"
        elif s.startswith(("6", "90")):
            return f"sh{s}"
        elif s.startswith(("0", "3")):
            return f"sz{s}"
        return s.lower()

    async def _fetch_symbol_intraday_tencent(self, symbol: str, display_name: str = "") -> Optional[Dict[str, Any]]:
        """从腾讯财经行情接口获取 1 分钟分时行情（免 QMT 依赖）"""
        tc_code = self._to_tencent_symbol(symbol)
        url = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={tc_code}"
        try:
            resp = await self._http_client.get(url)
            if resp.status_code != 200:
                return None
            result_json = resp.json()
            if result_json.get("code") != 0:
                return None
            
            sub_data = result_json.get("data", {}).get(tc_code, {})
            minute_block = sub_data.get("data", {})
            trade_date_str = str(minute_block.get("date", datetime.now().strftime("%Y%m%d")))
            try:
                trade_date_obj = datetime.strptime(trade_date_str, "%Y%m%d").date()
            except Exception:
                trade_date_obj = datetime.now().date()

            qt_info = sub_data.get("qt", {}).get(tc_code, [])
            pre_close = 0.0
            if len(qt_info) > 4 and qt_info[4]:
                try:
                    pre_close = float(qt_info[4])
                except (ValueError, TypeError):
                    pre_close = 0.0

            raw_points = minute_block.get("data", [])
            if not raw_points:
                return None

            data_list = []
            prev_vol = 0
            prev_amt = 0.0
            for pt in raw_points:
                parts = str(pt).strip().split(" ")
                if len(parts) >= 2:
                    hm = parts[0]
                    try:
                        time_obj = datetime.strptime(f"{trade_date_str}{hm}", "%Y%m%d%H%M")
                    except Exception:
                        time_obj = datetime.now()
                    price = float(parts[1])
                    cum_vol = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
                    cum_amt = float(parts[3]) if len(parts) > 3 else 0.0

                    vol = max(0, cum_vol - prev_vol) if prev_vol > 0 else cum_vol
                    amt = max(0.0, cum_amt - prev_amt) if prev_amt > 0 else cum_amt
                    prev_vol = cum_vol
                    prev_amt = cum_amt

                    data_list.append({
                        "time": time_obj,
                        "open_price": price,
                        "high_price": price,
                        "low_price": price,
                        "close_price": price,
                        "volume": vol,
                        "amount": amt
                    })

            return {
                "success": True,
                "message": f"成功获取 {symbol} 分时数据",
                "data": data_list,
                "index_name": display_name or symbol,
                "symbol": symbol,
                "trade_date": trade_date_obj,
                "total_count": len(data_list),
                "pre_close": pre_close
            }
        except Exception as e:
            logger.warning(f"从腾讯财经解析分时数据异常 ({symbol}): {e}")
            return None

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
        获取指定代码的分时数据（优先独立腾讯行情源，其次本地 xtquant 模式）
        """
        # 1. 优先尝试腾讯直连分时行情引擎（免除 QMT 客户端强依赖）
        try:
            tc_res = await self._fetch_symbol_intraday_tencent(symbol, display_name)
            if tc_res and tc_res.get("success") and len(tc_res.get("data", [])) > 0:
                # 实时落库：将获取到的分时行情数据同步保存至 qmt_intraday_data 表
                try:
                    tc_data_list = tc_res.get("data", [])
                    save_df_rows = []
                    for dp in tc_data_list:
                        save_df_rows.append({
                            "时间": dp['time'],
                            "开盘": dp['open_price'],
                            "最高": dp['high_price'],
                            "最低": dp['low_price'],
                            "收盘": dp['close_price'],
                            "成交量": dp['volume'],
                            "成交额": dp['amount']
                        })
                    if save_df_rows:
                        save_df = pd.DataFrame(save_df_rows)
                        db_index_name = display_name or symbol
                        await self.db_manager.save_qmt_intraday_data(symbol, db_index_name, save_df, period)
                        logger.info(f"成功将独立行情源 {symbol} ({db_index_name}) 的 {len(save_df_rows)} 条分时数据保存至 QMT 专属表")
                except Exception as db_err:
                    logger.error(f"独立行情源保存分时数据到 QMT 专属表失败: {db_err}")
                return tc_res
        except Exception as e:
            logger.warning(f"独立行情引擎获取 {symbol} 分时失败，回退尝试: {e}")

        # 2. 本地 xtdata 兜底
        if xtdata is None:
            return {
                "success": False,
                "message": f"行情源暂无数据且未连接本地 QMT: {symbol}",
                "data": [],
                "index_name": display_name or symbol,
                "symbol": symbol,
                "total_count": 0
            }

        try:
            logger.info(f"正在从本地 QMT 尝试获取 {symbol} ({period}) 数据...")
            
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
        is_standalone = getattr(settings, "DATA_SOURCE_MODE", "") == "standalone" or not getattr(settings, "USE_QMT", False)
        if not is_standalone and xtdata is not None:
            try:
                def _fetch():
                    for code in symbols:
                        xtdata.subscribe_quote(code, period='tick', count=0, callback=None)
                    import time
                    time.sleep(0.3)
                    return xtdata.get_full_tick(symbols)
                ticks = await asyncio.to_thread(_fetch)
                if ticks:
                    return ticks
            except Exception as e:
                logger.warning(f"本地 xtdata 获取 full_tick 失败，转走适配器: {e}")

        # 优先通过腾讯财经极速批量行情接口获取（适用于指数及个股，免客户端且极速）
        try:
            tc_map = {self._to_tencent_symbol(s): s for s in symbols}
            tc_codes_str = ",".join(tc_map.keys())
            url = f"https://qt.gtimg.cn/q={tc_codes_str}"
            resp = await self._http_client.get(url)
            if resp.status_code == 200:
                result_ticks = {}
                lines = resp.text.strip().split("\n")
                for line in lines:
                    if not line:
                        continue
                    parts = line.split("~")
                    if len(parts) > 37:
                        prefix_part = line.split("=")[0]
                        tc_id = prefix_part.split("_")[-1].lower() if "_" in prefix_part else ""
                        orig_symbol = tc_map.get(tc_id)
                        if not orig_symbol:
                            code = parts[2]
                            for s in symbols:
                                if s.startswith(code):
                                    orig_symbol = s
                                    break
                        if orig_symbol:
                            last_price = float(parts[3]) if parts[3] else 0.0
                            pre_close = float(parts[4]) if parts[4] else 0.0
                            open_p = float(parts[5]) if parts[5] else last_price
                            high_p = float(parts[33]) if len(parts) > 33 and parts[33] else last_price
                            low_p = float(parts[34]) if len(parts) > 34 and parts[34] else last_price
                            volume = float(parts[36]) if len(parts) > 36 and parts[36] else 0.0
                            amount = float(parts[37]) * 10000 if len(parts) > 37 and parts[37] else 0.0
                            result_ticks[orig_symbol] = {
                                "lastPrice": last_price,
                                "lastClose": pre_close,
                                "open": open_p,
                                "high": high_p,
                                "low": low_p,
                                "volume": volume,
                                "amount": amount,
                                "em_name": parts[1]
                            }
                if result_ticks:
                    return result_ticks
        except Exception as e:
            logger.warning(f"腾讯行情获取 full_tick 失败 ({symbols}): {e}")

        # 走 MarketDataAdapter 东方财富快照兜底（完全免 QMT 依赖）
        try:
            from stock_ai_system.market_data_adapter import MarketDataAdapter
            return await MarketDataAdapter.get_full_tick(symbols)
        except Exception as e:
            logger.error(f"MarketDataAdapter 获取 full_tick 失败: {e}")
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
