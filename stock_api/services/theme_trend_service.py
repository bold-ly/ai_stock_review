"""
题材趋势服务
提供散点图、折线图、表格、成分股四个核心接口
"""
import asyncio
import sys
import os
import logging
import math
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

logger = logging.getLogger(__name__)


def _calc_period_return(klines: List[dict]) -> float:
    """计算区间累计涨跌幅(%)"""
    if len(klines) < 2:
        return 0.0
    first_close = klines[0]["close"]
    last_close = klines[-1]["close"]
    if first_close == 0:
        return 0.0
    return round((last_close / first_close - 1) * 100, 2)


def _calc_annual_volatility(klines: List[dict]) -> float:
    """计算年化波动率(%)"""
    if len(klines) < 2:
        return 0.0
    closes = [k["close"] for k in klines]
    returns = []
    for i in range(1, len(closes)):
        if closes[i - 1] != 0:
            returns.append(closes[i] / closes[i - 1] - 1)
    if len(returns) < 2:
        return 0.0
    mean_r = sum(returns) / len(returns)
    variance = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
    std = math.sqrt(variance)
    annual_vol = std * math.sqrt(252) * 100
    return round(annual_vol, 2)


def _normalize_klines(klines: List[dict], base: float = 100) -> List[float]:
    """将收盘价序列归一化到起点=100"""
    if not klines:
        return []
    first_close = klines[0]["close"]
    if first_close == 0:
        return [base] * len(klines)
    return [round(base * k["close"] / first_close, 2) for k in klines]


class ThemeTrendService:
    """题材趋势服务"""

    @staticmethod
    def _get_db():
        try:
            from stock_ai_system.db_manager_async import get_async_db
            return get_async_db()
        except Exception:
            return None

    async def _get_board_items_cached(self) -> List[dict]:
        """获取全市场概念板块列表（内存缓存 600s + 硬超时 15s）"""
        from core.cache_utils import dashboard_cache
        cache_key = "theme_trend:board_items"
        cached = dashboard_cache.get(cache_key)
        if cached:
            return cached

        from stock_ai_system.eastmoney_api import fetch_board_multi_day
        try:
            board_result = await asyncio.wait_for(fetch_board_multi_day(), timeout=15.0)
            items = (board_result or {}).get("items", [])
            if items:
                dashboard_cache.set(cache_key, items, ttl_seconds=600)
            return items
        except asyncio.TimeoutError:
            logger.warning("获取板块列表超时(15s)")
            return []
        except Exception as e:
            logger.warning(f"获取板块列表失败: {e}")
            return []

    @staticmethod
    def _is_valid_cache_rows(data_type: str, rows: Any) -> bool:
        """校验缓存数据有效性，防止全零脏缓存污染"""
        if not rows or not isinstance(rows, list):
            return False
        if data_type == "table":
            return any((r.get("rangeDays") or 0) >= 2 for r in rows)
        return True

    async def _read_cache_aside(
        self, end_date: str, period: int, data_type: str, force_refresh: bool
    ) -> Optional[Dict[str, Any]]:
        """两级旁路缓存读取：内存(600s) -> DB 当日缓存（并回填内存）"""
        if force_refresh:
            return None
        from core.cache_utils import dashboard_cache
        mem_key = f"theme_trend:{data_type}:{end_date}:{period}"
        mem_hit = dashboard_cache.get(mem_key)
        if mem_hit and self._is_valid_cache_rows(data_type, mem_hit.get("data")):
            logger.info(f"{data_type} 命中内存缓存 ({end_date}, period={period})")
            return mem_hit

        db = self._get_db()
        if db:
            try:
                target_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
                cached = await db.get_theme_trend_cache(target_date_obj, period, data_type)
                if self._is_valid_cache_rows(data_type, cached):
                    res = {
                        "data": cached,
                        "total": len(cached),
                        "tradeDate": end_date,
                        "cachedAt": "",
                        "fromCache": True,
                    }
                    dashboard_cache.set(mem_key, res, ttl_seconds=600)
                    logger.info(f"{data_type} 命中DB缓存并回填内存: {len(cached)} 条 ({end_date}, period={period})")
                    return res
                elif cached:
                    logger.warning(f"{data_type} 检测到无效全零DB缓存({end_date})，已跳过")
            except Exception as e:
                logger.warning(f"{data_type} 读DB缓存失败: {e}")
        return None

    async def _fallback_latest_db(
        self, period: int, data_type: str, end_date: str
    ) -> Optional[Dict[str, Any]]:
        """当实时计算失败/超时时，回退读取最近交易日 DB 缓存"""
        db = self._get_db()
        if not db:
            return None
        try:
            latest = await db.get_latest_theme_trend_cache(period, data_type)
            if latest and self._is_valid_cache_rows(data_type, latest.get("data")):
                from core.cache_utils import dashboard_cache
                mem_key = f"theme_trend:{data_type}:{end_date}:{period}"
                res = {
                    "data": latest["data"],
                    "total": len(latest["data"]),
                    "tradeDate": latest["tradeDate"],
                    "cachedAt": "",
                    "fromCache": True,
                    "isFallback": True,
                }
                dashboard_cache.set(mem_key, res, ttl_seconds=60)
                logger.info(f"{data_type} 降级回退至最近交易日DB缓存: {latest['tradeDate']} ({len(latest['data'])}条)")
                return res
        except Exception as e:
            logger.warning(f"{data_type} 读取最近交易日DB缓存失败: {e}")
        return None

    async def _write_db_and_refresh_cache(
        self, end_date: str, period: int, data_type: str, rows: List[dict]
    ) -> Dict[str, Any]:
        """先更新数据库，仅在写库成功时才删除并刷新内存缓存"""
        from core.cache_utils import dashboard_cache
        mem_key = f"theme_trend:{data_type}:{end_date}:{period}"
        if not rows:
            return {
                "data": [],
                "total": 0,
                "tradeDate": end_date,
                "cachedAt": "",
                "fromCache": False,
                "dbSaved": False,
            }

        db = self._get_db()
        db_saved = False
        if db:
            try:
                target_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
                db_saved = bool(
                    await db.save_theme_trend_cache(
                        target_date_obj, period, data_type, rows, len(rows)
                    )
                )
            except Exception as e:
                logger.warning(f"{data_type} 写DB缓存失败: {e}")
                db_saved = False

        res = {
            "data": rows,
            "total": len(rows),
            "tradeDate": end_date,
            "cachedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "fromCache": False,
            "dbSaved": db_saved,
        }
        if db_saved:
            dashboard_cache.delete(mem_key)
            dashboard_cache.set(mem_key, res, ttl_seconds=600)
        else:
            logger.warning(f"{data_type} DB写入未成功，保留原有内存缓存({mem_key})")
        return res

    async def get_scatter_data(
        self, date: str = None, period: int = 20, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        获取散点图数据（板块波动率散点图：20日涨幅 × 年化波动率）
        旁路缓存：内存(600s) -> DB当日缓存 -> 东财实时计算(带硬超时与最近日DB兜底)
        """
        end_date = date or datetime.now().strftime("%Y-%m-%d")

        # 1. 优先读两级旁路缓存
        cached_res = await self._read_cache_aside(end_date, period, "scatter", force_refresh)
        if cached_res:
            return cached_res

        # 2. 缓存未命中或强制刷新，实时计算
        try:
            from stock_ai_system.eastmoney_api import fetch_board_kline_batch

            board_items = await self._get_board_items_cached()
            if not board_items:
                fallback = await self._fallback_latest_db(period, "scatter", end_date)
                return fallback or {"data": [], "total": 0, "tradeDate": end_date, "cachedAt": "", "fromCache": False}

            start_dt = datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=period * 2)
            start_date = start_dt.strftime("%Y-%m-%d")

            board_codes = [item["sectorCode"] for item in board_items if item.get("sectorCode")]
            logger.info(f"散点图: 拉取 {len(board_codes)} 个板块的 {period} 日K线...")
            kline_map = await asyncio.wait_for(
                fetch_board_kline_batch(board_codes, start_date, end_date, max_workers=15),
                timeout=65.0,
            )

            scatter_data = []
            for item in board_items:
                code = item.get("sectorCode", "")
                name = item.get("sectorName", "")
                klines = kline_map.get(code, [])

                if len(klines) > period:
                    klines = klines[-period:]
                if len(klines) < 2:
                    continue

                x = _calc_period_return(klines)
                y = _calc_annual_volatility(klines)
                scatter_data.append({
                    "name": name,
                    "x": x,
                    "y": y,
                    "isPositive": x > 0,
                })

            logger.info(f"散点图数据: {len(scatter_data)} 个板块")
            if not scatter_data:
                fallback = await self._fallback_latest_db(period, "scatter", end_date)
                if fallback:
                    return fallback

            # 3. 先写数据库，再删/刷新内存缓存
            return await self._write_db_and_refresh_cache(end_date, period, "scatter", scatter_data)
        except asyncio.TimeoutError:
            logger.warning(f"散点图拉取板块K线超时(25s)，尝试降级最近DB缓存")
            fallback = await self._fallback_latest_db(period, "scatter", end_date)
            return fallback or {"data": [], "total": 0, "tradeDate": end_date, "cachedAt": "", "fromCache": False}
        except Exception as e:
            logger.error(f"获取散点图数据失败: {e}", exc_info=True)
            fallback = await self._fallback_latest_db(period, "scatter", end_date)
            return fallback or {"data": [], "total": 0, "tradeDate": date or "", "cachedAt": "", "fromCache": False}

    async def get_line_data(
        self,
        sectors: List[str],
        start_date: str = None,
        end_date: str = None,
    ) -> Dict[str, Any]:
        """
        获取折线图数据（板块指数走势对比，归一化到起点=100）
        内存缓存 300s，按板块组合+日期范围缓存

        参数:
            sectors: 板块名称列表，最多10个
            start_date: 开始日期 YYYY-MM-DD
            end_date: 结束日期 YYYY-MM-DD
        """
        from core.cache_utils import dashboard_cache

        # 构建缓存键（板块名排序后拼接，确保相同组合命中）
        sector_key = ",".join(sorted(sectors[:10]))
        cache_key = f"theme_trend:line:{sector_key}:{start_date}:{end_date}"
        cached = dashboard_cache.get(cache_key)
        if cached:
            logger.info(f"折线图缓存命中: {len(sectors)} 个板块")
            return cached

        try:
            from stock_ai_system.eastmoney_api import fetch_board_kline_batch

            if not sectors or len(sectors) == 0:
                return {"dates": [], "sectors": [], "seriesData": {}}

            # 限制最多10个
            sectors = sectors[:10]

            # 1. 板块名称 → 板块代码映射（复用 600s 内存缓存）
            board_items = await self._get_board_items_cached()
            name_to_code = {
                item.get("sectorName", ""): item.get("sectorCode", "")
                for item in board_items
            }

            # 2. 查找板块代码
            board_codes = []
            matched_names = []
            for name in sectors:
                code = name_to_code.get(name)
                if code:
                    board_codes.append(code)
                    matched_names.append(name)

            if not board_codes:
                return {"dates": [], "sectors": [], "seriesData": {}}

            # 3. 默认日期范围：最近6个月
            if not end_date:
                end_date = datetime.now().strftime("%Y-%m-%d")
            if not start_date:
                start_dt = datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=180)
                start_date = start_dt.strftime("%Y-%m-%d")

            # 4. 批量拉取K线（带硬超时）
            logger.info(f"折线图: 拉取 {len(board_codes)} 个板块K线 ({start_date} ~ {end_date})...")
            kline_map = await asyncio.wait_for(
                fetch_board_kline_batch(board_codes, start_date, end_date, max_workers=5),
                timeout=15.0,
            )

            # 5. 归一化
            dates_set = None
            series_data = {}
            for name, code in zip(matched_names, board_codes):
                klines = kline_map.get(code, [])
                if not klines:
                    continue
                kdates = [k["date"] for k in klines]
                # 取所有板块日期的交集
                if dates_set is None:
                    dates_set = set(kdates)
                else:
                    dates_set = dates_set & set(kdates)
                series_data[name] = {
                    "dates": kdates,
                    "values": _normalize_klines(klines),
                }

            if not series_data:
                return {"dates": [], "sectors": [], "seriesData": {}}

            # 使用第一个板块的日期序列作为基准（按日期排序）
            first_name = list(series_data.keys())[0]
            dates = series_data[first_name]["dates"]

            # 构建最终 seriesData
            final_series = {}
            for name, info in series_data.items():
                final_series[name] = info["values"]

            result = {
                "dates": dates,
                "sectors": list(final_series.keys()),
                "seriesData": final_series,
            }
            if final_series:
                dashboard_cache.set(cache_key, result, ttl_seconds=300)
            return result
        except Exception as e:
            logger.error(f"获取折线图数据失败: {e}")
            return {"dates": [], "sectors": [], "seriesData": {}}

    async def get_table_data(
        self, date: str = None, period: int = 20, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        获取表格数据（板块排行 + 涨幅/波动率指标）
        旁路缓存：内存(600s) -> DB当日缓存 -> 东财实时计算(带硬超时与最近日DB兜底)
        """
        end_date = date or datetime.now().strftime("%Y-%m-%d")

        # 1. 优先读两级旁路缓存
        cached_res = await self._read_cache_aside(end_date, period, "table", force_refresh)
        if cached_res:
            return cached_res

        # 2. 缓存未命中或强制刷新，实时计算
        try:
            from stock_ai_system.eastmoney_api import fetch_board_kline_batch

            board_items = await self._get_board_items_cached()
            if not board_items:
                fallback = await self._fallback_latest_db(period, "table", end_date)
                return fallback or {"data": [], "total": 0, "tradeDate": end_date, "cachedAt": "", "fromCache": False}

            start_dt = datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=period * 2)
            start_date = start_dt.strftime("%Y-%m-%d")

            board_codes = [item["sectorCode"] for item in board_items if item.get("sectorCode")]
            logger.info(f"表格: 拉取 {len(board_codes)} 个板块K线...")
            kline_map = await asyncio.wait_for(
                fetch_board_kline_batch(board_codes, start_date, end_date, max_workers=15),
                timeout=65.0,
            )

            table_data = []
            for idx, item in enumerate(board_items):
                code = item.get("sectorCode", "")
                name = item.get("sectorName", "")
                klines = kline_map.get(code, [])

                klines_20 = klines[-period:] if len(klines) >= period else klines
                twenty_day_increase = _calc_period_return(klines_20)
                annual_volatility = _calc_annual_volatility(klines_20)

                range_increase = _calc_period_return(klines)
                range_volatility = _calc_annual_volatility(klines)
                range_days = len(klines)

                leader_change = item.get("leaderChange", 0)
                core_increase = f"+{leader_change:.2f}" if leader_change > 0 else f"{leader_change:.2f}"

                table_data.append({
                    "id": idx,
                    "name": name,
                    "sectorCode": code,
                    "coreIncrease": core_increase,
                    "twentyDayIncrease": twenty_day_increase,
                    "annualVolatility": annual_volatility,
                    "rangeIncrease": f"+{range_increase:.2f}" if range_increase > 0 else f"{range_increase:.2f}",
                    "rangeVolatility": f"{range_volatility:.2f}",
                    "rangeDays": range_days,
                })

            logger.info(f"表格数据: {len(table_data)} 个板块")
            if not self._is_valid_cache_rows("table", table_data):
                logger.warning("表格有效K线天数为0，拒绝写入全零脏缓存，尝试回退最近DB缓存")
                fallback = await self._fallback_latest_db(period, "table", end_date)
                return fallback or {"data": [], "total": 0, "tradeDate": end_date, "cachedAt": "", "fromCache": False}

            # 3. 先写数据库，再删/刷新内存缓存
            return await self._write_db_and_refresh_cache(end_date, period, "table", table_data)
        except asyncio.TimeoutError:
            logger.warning("表格拉取板块K线超时(25s)，尝试降级最近DB缓存")
            fallback = await self._fallback_latest_db(period, "table", end_date)
            return fallback or {"data": [], "total": 0, "tradeDate": end_date, "cachedAt": "", "fromCache": False}
        except Exception as e:
            logger.error(f"获取表格数据失败: {e}", exc_info=True)
            fallback = await self._fallback_latest_db(period, "table", end_date)
            return fallback or {"data": [], "total": 0, "tradeDate": date or "", "cachedAt": "", "fromCache": False}

    async def get_stocks_data(
        self, sector_code: str, period: int = 20
    ) -> Dict[str, Any]:
        """
        获取板块成分股数据（含20日涨幅/波动率）
        旁路缓存策略：内存缓存(1800s) → 数据库缓存(theme_trend_cache) → 本地 stock_kline_daily 批量查询(缺失才补拉) → 回写双缓存
        """
        from core.cache_utils import dashboard_cache
        from stock_ai_system.db_manager_async import get_async_db

        cache_key = f"theme_trend:stocks:{sector_code}:{period}"
        cached = dashboard_cache.get(cache_key)
        if cached:
            logger.info(f"成分股内存缓存命中: {sector_code} (period={period})")
            return cached

        today_obj = datetime.now().date()
        db_cache_type = f"stocks:{sector_code}"[:20]
        db = None
        try:
            db = get_async_db()
            if db:
                db_cached = await db.get_theme_trend_cache(today_obj, period, db_cache_type)
                if db_cached:
                    result = {"data": db_cached, "total": len(db_cached)}
                    dashboard_cache.set(cache_key, result, ttl_seconds=1800)
                    logger.info(f"成分股DB缓存命中并回写内存: {sector_code} ({len(db_cached)} 只)")
                    return result
        except Exception as e:
            logger.warning(f"成分股读DB缓存失败({sector_code}): {e}")

        try:
            from stock_ai_system.eastmoney_api import (
                fetch_board_constituent_stocks,
                fetch_stocks_kline_batch,
            )

            # 1. 获取成分股列表（带硬超时）
            stock_result = await asyncio.wait_for(
                fetch_board_constituent_stocks(sector_code), timeout=10.0
            )
            stock_items = (stock_result or {}).get("items", [])
            if not stock_items:
                return {"data": [], "total": 0}

            # 2. 计算日期范围
            end_date = datetime.now().strftime("%Y-%m-%d")
            start_dt = datetime.now() - timedelta(days=period * 2)
            start_date = start_dt.strftime("%Y-%m-%d")

            # 3. 优先从本地 stock_kline_daily 批量查询，缺失的再回退外部补拉
            stock_codes = [s["code"] for s in stock_items if s.get("code")]
            kline_map: Dict[str, List[dict]] = {}
            if db and db.pool and stock_codes:
                try:
                    placeholders = ",".join(["%s"] * len(stock_codes))
                    async with db.pool.acquire() as conn:
                        async with conn.cursor() as cur:
                            await cur.execute(
                                f"""
                                SELECT code, close_price
                                FROM stock_kline_daily
                                WHERE code IN ({placeholders})
                                  AND trade_date >= %s AND trade_date <= %s
                                ORDER BY code ASC, trade_date ASC
                                """,
                                (*stock_codes, start_date, end_date),
                            )
                            for c, close_p in await cur.fetchall():
                                kline_map.setdefault(c, []).append({"close": float(close_p or 0)})
                except Exception as e:
                    logger.warning(f"批量查 stock_kline_daily 失败({sector_code}): {e}")

            missing_codes = [c for c in stock_codes if len(kline_map.get(c, [])) < 2]
            if missing_codes:
                logger.info(f"成分股 {sector_code}: 本地命中 {len(stock_codes) - len(missing_codes)} 只，补拉缺失 {len(missing_codes)} 只")
                try:
                    extra_map = await asyncio.wait_for(
                        fetch_stocks_kline_batch(missing_codes, start_date, end_date, max_workers=10),
                        timeout=15.0,
                    )
                    kline_map.update(extra_map or {})
                except asyncio.TimeoutError:
                    logger.warning(f"成分股补拉K线超时(15s): {sector_code}")
                except Exception as e:
                    logger.warning(f"成分股补拉K线失败({sector_code}): {e}")
            else:
                logger.info(f"成分股 {sector_code}: 全部 {len(stock_codes)} 只命中本地 stock_kline_daily")

            # 4. 组装数据
            stocks_data = []
            for stock in stock_items:
                code = stock.get("code", "")
                klines = kline_map.get(code, [])

                # 取最近 period 根K线
                if len(klines) > period:
                    klines = klines[-period:]

                twenty_day_increase = _calc_period_return(klines)
                annual_volatility = _calc_annual_volatility(klines)

                # 流通市值/总市值格式化（亿元）
                float_cap = stock.get("circulatingMarketCap", 0)
                total_cap = stock.get("totalMarketCap", 0)
                float_cap_str = f"{float_cap / 1e8:.2f}亿" if float_cap else "-"
                total_cap_str = f"{total_cap / 1e8:.2f}亿" if total_cap else "-"

                # 个股描述
                industry = stock.get("industry", "")
                region = stock.get("region", "")
                desc = f"{region}-{industry}" if region and industry else (industry or region or "")

                daily_change = stock.get("changePct", 0)

                stocks_data.append({
                    "code": code,
                    "name": stock.get("name", ""),
                    "price": f"{stock.get('latestPrice', 0):.2f}" if stock.get("latestPrice") else "-",
                    "turnoverRate": stock.get("turnoverRate", 0),
                    "floatMarketCap": float_cap_str,
                    "totalMarketCap": total_cap_str,
                    "twentyDayIncrease": f"{twenty_day_increase:.2f}",
                    "annualVolatility": annual_volatility,
                    "dailyChange": f"{daily_change:.2f}" if daily_change else "0.00",
                    "desc": desc,
                })

            logger.info(f"成分股数据: {len(stocks_data)} 只 ({sector_code})")
            result = {
                "data": stocks_data,
                "total": len(stocks_data),
            }
            if stocks_data:
                if db:
                    try:
                        await db.save_theme_trend_cache(
                            today_obj, period, db_cache_type, stocks_data, len(stocks_data)
                        )
                    except Exception as e:
                        logger.warning(f"成分股写DB缓存失败({sector_code}): {e}")
                dashboard_cache.delete(cache_key)
                dashboard_cache.set(cache_key, result, ttl_seconds=1800)
            return result
        except Exception as e:
            logger.error(f"获取成分股数据失败 ({sector_code}): {e}")
            return {"data": [], "total": 0}

    async def get_available_sectors(self) -> List[str]:
        """
        获取所有可用板块名称列表（供折线图多选框使用）
        内存缓存 600s，板块列表不频繁变化
        """
        from core.cache_utils import dashboard_cache

        cache_key = "theme_trend:available_sectors"
        cached = dashboard_cache.get(cache_key)
        if cached:
            return cached

        try:
            items = await self._get_board_items_cached()
            sectors = [item.get("sectorName", "") for item in items if item.get("sectorName")]
            if sectors:
                dashboard_cache.set(cache_key, sectors, ttl_seconds=600)
                logger.info(f"板块名称列表缓存: {len(sectors)} 个板块")
            return sectors
        except Exception as e:
            logger.error(f"获取板块名称列表失败: {e}")
            return cached or []
