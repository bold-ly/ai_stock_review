"""
上证指数 (SH Index) 服务层
提供 K 线历史数据、涨停热点板块、实时行情
"""
import sys
import os
import math
import logging

import asyncio
import asyncmy
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import akshare as ak
import pandas as pd

# 数据库访问路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为浮点数，处理 NaN/None/空值"""
    if val is None:
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


def _safe_int(val, default: int = 0) -> int:
    """安全转换为整数"""
    if val is None:
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


class ShIndexService:
    """上证指数服务"""

    def __init__(self):
        pass

    @property
    def db_manager(self):
        try:
            return get_async_db()
        except Exception:
            logger.warning("DatabaseManager 不可用")
            return None

    # ── 1. K 线历史数据 ──────────────────────────────────────

    async def get_kline_history(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """
        获取上证指数日 K 线历史数据
        使用 ak.index_zh_a_hist(symbol="000001")

        参数:
            start_date: 开始日期 (YYYYMMDD 或 YYYY-MM-DD)
            end_date: 结束日期 (YYYYMMDD 或 YYYY-MM-DD)

        返回:
            K 线数据列表，每项包含 OHLCV 等字段
        """
        start = start_date.replace("-", "")
        end = end_date.replace("-", "")

        # 先查数据库
        db_data = await self._get_kline_from_db(start, end)
        if db_data and len(db_data) > 0:
            logger.info(f"从数据库获取到 {len(db_data)} 条 K 线数据")
            return db_data

        # 数据库无数据，调用 AkShare (腾讯数据源，不易被封)
        logger.info(f"调用 ak.stock_zh_index_daily_tx: {start} ~ {end}")
        try:
            df = ak.stock_zh_index_daily_tx(symbol="sh000001",
                                            start_date=start, end_date=end)
        except Exception as e:
            logger.error(f"AkShare stock_zh_index_daily_tx 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回 {start}~{end} 的 K 线数据")
            return []

        logger.info(f"获取到 {len(df)} 条上证指数 K 线数据")

        # 入库
        await self._save_kline_to_db(df)

        # 转换为前端格式
        return self._format_kline_data(df)

    def _format_kline_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将 AkShare DataFrame 转换为前端 K 线格式

        stock_zh_index_daily_tx 返回字段:
            date, open, close, high, low, amount(手)
        注意: 无成交额/振幅/涨跌幅/涨跌额/换手率，需本地计算
        """
        result = []
        prev_close = None

        for _, row in df.iterrows():
            trade_date = row.get("date")
            if hasattr(trade_date, "strftime"):
                trade_date = trade_date.strftime("%Y-%m-%d")
            trade_date = str(trade_date or "")

            open_price = _safe_float(row.get("open"))
            close_price = _safe_float(row.get("close"))
            high_price = _safe_float(row.get("high"))
            low_price = _safe_float(row.get("low"))
            volume = _safe_int(row.get("amount"))  # amount 字段是成交量(手)

            # 本地计算涨跌额/涨跌幅/振幅
            if prev_close and prev_close > 0:
                change_val = round(close_price - prev_close, 2)
                change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                amplitude = round((high_price - low_price) / prev_close * 100, 4)
            else:
                change_val = 0.0
                change_pct = 0.0
                amplitude = 0.0

            prev_close = close_price

            result.append({
                "date": trade_date,
                "open": round(open_price, 2),
                "close": round(close_price, 2),
                "high": round(high_price, 2),
                "low": round(low_price, 2),
                "volume": volume,
                "amount": 0.0,          # 腾讯接口无成交额
                "amplitude": amplitude,
                "changePct": change_pct,
                "changeVal": change_val,
                "turnover": 0.0,        # 腾讯接口无换手率
            })

        return result

    # ── 数据库操作：K 线 ─────────────────────────────────────

    async def _save_kline_to_db(self, df: pd.DataFrame):
        """将 K 线数据保存到 sh_index_kline 表

        stock_zh_index_daily_tx 返回字段: date, open, close, high, low, amount(手)
        涨跌幅/涨跌额/振幅 在 _format_kline_data 中本地计算
        """
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过 K 线入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    sql = """
                        INSERT INTO sh_index_kline
                        (trade_date, open_price, high_price, low_price, close_price,
                         volume, amount, amplitude, change_pct, change_val, turnover)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        open_price=VALUES(open_price), high_price=VALUES(high_price),
                        low_price=VALUES(low_price), close_price=VALUES(close_price),
                        volume=VALUES(volume), amount=VALUES(amount),
                        amplitude=VALUES(amplitude), change_pct=VALUES(change_pct),
                        change_val=VALUES(change_val), turnover=VALUES(turnover)
                    """

                    prev_close = None
                    count = 0
                    for _, row in df.iterrows():
                        trade_date = row.get("date")
                        if hasattr(trade_date, "strftime"):
                            trade_date = trade_date.strftime("%Y-%m-%d")
                        trade_date = str(trade_date or "")

                        open_price = _safe_float(row.get("open"))
                        close_price = _safe_float(row.get("close"))
                        high_price = _safe_float(row.get("high"))
                        low_price = _safe_float(row.get("low"))
                        volume = _safe_int(row.get("amount"))  # amount 字段是成交量(手)

                        # 本地计算
                        if prev_close and prev_close > 0:
                            change_val = round(close_price - prev_close, 2)
                            change_pct = round((close_price - prev_close) / prev_close * 100, 4)
                            amplitude = round((high_price - low_price) / prev_close * 100, 4)
                        else:
                            change_val = 0.0
                            change_pct = 0.0
                            amplitude = 0.0
                        prev_close = close_price

                        await cursor.execute(sql, (
                            trade_date,
                            open_price,
                            high_price,
                            low_price,
                            close_price,
                            volume,
                            0.0,           # 腾讯接口无成交额
                            amplitude,
                            change_pct,
                            change_val,
                            0.0,           # 腾讯接口无换手率
                        ))
                        count += 1

                    await conn.commit()
                    logger.info(f"K 线数据入库完成，共 {count} 条")
        except Exception as e:
            logger.error(f"K 线数据入库失败: {e}")

    async def _get_kline_from_db(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """从数据库读取 K 线数据"""
        if self.db_manager is None:
            return []

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(dictionary=True) as cursor:

                    query = """
                        SELECT trade_date, open_price, high_price, low_price, close_price,
                               volume, amount, amplitude, change_pct, change_val, turnover
                        FROM sh_index_kline
                        WHERE trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                    """
                    await cursor.execute(query, (start_date, end_date))
                    rows = await cursor.fetchall()

                    result = []
                    for row in rows:
                        result.append({
                            "date": str(row["trade_date"]),
                            "open": round(_safe_float(row.get("open_price")), 2),
                            "close": round(_safe_float(row.get("close_price")), 2),
                            "high": round(_safe_float(row.get("high_price")), 2),
                            "low": round(_safe_float(row.get("low_price")), 2),
                            "volume": _safe_int(row.get("volume")),
                            "amount": round(_safe_float(row.get("amount")), 2),
                            "amplitude": round(_safe_float(row.get("amplitude")), 4),
                            "changePct": round(_safe_float(row.get("change_pct")), 4),
                            "changeVal": round(_safe_float(row.get("change_val")), 2),
                            "turnover": round(_safe_float(row.get("turnover")), 4),
                        })
                    return result
        except Exception as e:
            logger.error(f"从数据库读取 K 线数据失败: {e}")
            return []

    # ── 2. 涨停热点板块 ──────────────────────────────────────

    async def get_zt_pool(self, date: str) -> List[Dict[str, Any]]:
        """
        获取涨停热点板块数据
        先查 DB → 无则调 ak.stock_zt_pool_em → 入库(原始格式) → 返回
        """
        ak_date = date.replace("-", "")

        # 先查数据库
        db_data = await self._get_zt_pool_from_db(date)
        if db_data:
            logger.info(f"从数据库获取到 {len(db_data)} 条涨停热点数据 ({date})")
            return db_data

        # 调用 AkShare
        logger.info(f"调用 ak.stock_zt_pool_em: date={ak_date}")
        try:
            df = ak.stock_zt_pool_em(date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_zt_pool_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"{date} 无涨停热点数据")
            return []

        logger.info(f"获取到 {len(df)} 条涨停热点数据")

        # 入库（原始格式）
        await self._save_zt_pool_to_db(df, date)

        # 返回前端格式
        return self._format_zt_pool_data(df)

    def _format_zt_pool_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """将涨停热点 DataFrame 转为前端格式"""
        result = []
        for _, row in df.iterrows():
            result.append({
                "rank": _safe_int(row.get("序号")),
                "code": str(row.get("代码", "") or "").strip(),
                "name": str(row.get("名称", "") or "").strip(),
                "changePct": round(_safe_float(row.get("涨跌幅")), 2),
                "latestPrice": round(_safe_float(row.get("最新价")), 2),
                "amount": round(_safe_float(row.get("成交额")), 2),
                "circulatingValue": round(_safe_float(row.get("流通市值")), 2),
                "totalValue": round(_safe_float(row.get("总市值")), 2),
                "turnoverRate": round(_safe_float(row.get("换手率")), 4),
                "sealAmount": round(_safe_float(row.get("封板资金")), 2),
                "firstSealTime": str(row.get("首次封板时间", "") or "").strip(),
                "lastSealTime": str(row.get("最后封板时间", "") or "").strip(),
                "bombCount": _safe_int(row.get("炸板次数")),
                "ztStat": str(row.get("涨停统计", "") or "").strip(),
                "boardCount": _safe_int(row.get("连板数")),
                "industry": str(row.get("所属行业", "") or "").strip(),
            })
        return result

    async def _save_zt_pool_to_db(self, df: pd.DataFrame, date: str):
        """保存涨停热点原始数据到 zt_pool 表"""
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过涨停热点入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    sql = """
                        INSERT INTO zt_pool
                        (trade_date, `rank`, code, name, change_pct, latest_price, amount,
                         circulating_value, total_value, turnover_rate, seal_amount,
                         first_seal_time, last_seal_time, bomb_count, zt_stat, board_count, industry)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        change_pct=VALUES(change_pct), latest_price=VALUES(latest_price),
                        amount=VALUES(amount), circulating_value=VALUES(circulating_value),
                        total_value=VALUES(total_value), turnover_rate=VALUES(turnover_rate),
                        seal_amount=VALUES(seal_amount), first_seal_time=VALUES(first_seal_time),
                        last_seal_time=VALUES(last_seal_time), bomb_count=VALUES(bomb_count),
                        zt_stat=VALUES(zt_stat), board_count=VALUES(board_count),
                        industry=VALUES(industry)
                    """

                    count = 0
                    for _, row in df.iterrows():
                        await cursor.execute(sql, (
                            date,
                            _safe_int(row.get("序号")),
                            str(row.get("代码", "") or "").strip(),
                            str(row.get("名称", "") or "").strip(),
                            _safe_float(row.get("涨跌幅")),
                            _safe_float(row.get("最新价")),
                            _safe_float(row.get("成交额")),
                            _safe_float(row.get("流通市值")),
                            _safe_float(row.get("总市值")),
                            _safe_float(row.get("换手率")),
                            _safe_float(row.get("封板资金")),
                            str(row.get("首次封板时间", "") or "").strip(),
                            str(row.get("最后封板时间", "") or "").strip(),
                            _safe_int(row.get("炸板次数")),
                            str(row.get("涨停统计", "") or "").strip(),
                            _safe_int(row.get("连板数")),
                            str(row.get("所属行业", "") or "").strip(),
                        ))
                        count += 1

                    await conn.commit()
                    logger.info(f"涨停热点数据入库完成，共 {count} 条")
        except Exception as e:
            logger.error(f"涨停热点数据入库失败: {e}")

    async def _get_zt_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从数据库读取涨停热点数据"""
        if self.db_manager is None:
            return []

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(dictionary=True) as cursor:

                    query = """
                        SELECT `rank`, code, name, change_pct, latest_price, amount,
                               circulating_value, total_value, turnover_rate, seal_amount,
                               first_seal_time, last_seal_time, bomb_count, zt_stat,
                               board_count, industry
                        FROM zt_pool
                        WHERE trade_date = %s
                        ORDER BY `rank` ASC
                    """
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()

                    result = []
                    for row in rows:
                        result.append({
                            "rank": _safe_int(row.get("rank")),
                            "code": str(row.get("code", "") or ""),
                            "name": str(row.get("name", "") or ""),
                            "changePct": round(_safe_float(row.get("change_pct")), 2),
                            "latestPrice": round(_safe_float(row.get("latest_price")), 2),
                            "amount": round(_safe_float(row.get("amount")), 2),
                            "circulatingValue": round(_safe_float(row.get("circulating_value")), 2),
                            "totalValue": round(_safe_float(row.get("total_value")), 2),
                            "turnoverRate": round(_safe_float(row.get("turnover_rate")), 4),
                            "sealAmount": round(_safe_float(row.get("seal_amount")), 2),
                            "firstSealTime": str(row.get("first_seal_time", "") or ""),
                            "lastSealTime": str(row.get("last_seal_time", "") or ""),
                            "bombCount": _safe_int(row.get("bomb_count")),
                            "ztStat": str(row.get("zt_stat", "") or ""),
                            "boardCount": _safe_int(row.get("board_count")),
                            "industry": str(row.get("industry", "") or ""),
                        })
                    return result
        except Exception as e:
            logger.error(f"从数据库读取涨停热点数据失败: {e}")
            return []

    # ── 2.5 跌停热点板块 ──────────────────────────────────────
    async def get_dt_pool(self, date: str) -> List[Dict[str, Any]]:
        """
        获取跌停热点板块数据
        先查 DB → 无则调 ak.stock_zt_pool_dtgc_em → 入库(原始格式) → 返回
        """
        ak_date = date.replace("-", "")

        # 先查数据库
        db_data = await self._get_dt_pool_from_db(date)
        if db_data:
            logger.info(f"从数据库获取到 {len(db_data)} 条跌停热点数据 ({date})")
            return db_data

        # 调用 AkShare
        try:
            logger.info(f"调用 ak.stock_zt_pool_dtgc_em: date={ak_date}")
            # akshare 是同步接口，放在线程池运行
            df = await asyncio.to_thread(ak.stock_zt_pool_dtgc_em, date=ak_date)
        except Exception as e:
            logger.error(f"调用 ak.stock_zt_pool_dtgc_em 失败: {e}")
            return []

        if df is None or df.empty:
            logger.info(f"今日({date}) 无跌停数据")
            return []

        # 异步存入数据库
        await self._save_dt_pool_to_db(df, date)

        # 这里不需要特意转为前端格式，因为主业务仅统计 count，或者你可以编写一个类似的 _format_dt_pool_data
        return df.to_dict(orient="records")

    async def _save_dt_pool_to_db(self, df: pd.DataFrame, date: str):
        """保存跌停热点原始数据到 dt_pool 表"""
        if self.db_manager is None:
            logger.warning("DatabaseManager 不可用，跳过跌停热点入库")
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO dt_pool
                        (trade_date, `rank`, code, name, change_pct, latest_price, amount,
                         circulating_value, total_value, turnover_rate, seal_amount,
                         first_seal_time, last_seal_time, bomb_count, zt_stat, board_count, industry)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        change_pct=VALUES(change_pct), latest_price=VALUES(latest_price),
                        amount=VALUES(amount), circulating_value=VALUES(circulating_value),
                        total_value=VALUES(total_value), turnover_rate=VALUES(turnover_rate),
                        seal_amount=VALUES(seal_amount), first_seal_time=VALUES(first_seal_time),
                        last_seal_time=VALUES(last_seal_time), bomb_count=VALUES(bomb_count),
                        zt_stat=VALUES(zt_stat), board_count=VALUES(board_count),
                        industry=VALUES(industry)
                    """
                    for _, row in df.iterrows():
                        await cursor.execute(sql, (
                            date,
                            _safe_int(row.get("序号")),
                            str(row.get("代码", "") or "").strip(),
                            str(row.get("名称", "") or "").strip(),
                            _safe_float(row.get("涨跌幅")),
                            _safe_float(row.get("最新价")),
                            _safe_float(row.get("成交额")),
                            _safe_float(row.get("流通市值")),
                            _safe_float(row.get("总市值")),
                            _safe_float(row.get("换手率")),
                            _safe_float(row.get("封板资金")),
                            str(row.get("首次封板时间", "") or "").strip() if "首次封板时间" in row else "",
                            str(row.get("最后封板时间", "") or "").strip(),
                            _safe_int(row.get("开板次数")) if "开板次数" in row else 0,
                            str(row.get("跌停统计", "") or "").strip() if "跌停统计" in row else "",
                            _safe_int(row.get("连续跌停")) if "连续跌停" in row else 0,
                            str(row.get("所属行业", "") or "").strip()
                        ))
                    await conn.commit()
            logger.info(f"保存了 {len(df)} 条跌停热点到 dt_pool ({date})")
        except Exception as e:
            logger.error(f"跌停热点数据入库失败: {e}")

    async def _get_dt_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从数据库读取跌停热点数据"""
        if self.db_manager is None:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(dictionary=True) as cursor:
                    query = "SELECT code, name FROM dt_pool WHERE trade_date = %s"
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()
                    return rows
        except Exception as e:
            logger.error(f"从数据库读取跌停热点数据失败: {e}")
            return []

    # ── 3. 实时行情 ─────────────────────────────────────────

    async def get_realtime_spot(self) -> Optional[Dict[str, Any]]:
        """
        获取上证指数实时行情
        使用 ak.stock_zh_index_spot_sina()，只取 "上证指数" (sh000001)
        先查 DB（当日缓存）→ 无则调接口 → 入库 → 返回
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # 先查数据库当日缓存
        db_data = await self._get_realtime_from_db(today)
        if db_data:
            logger.info(f"从数据库获取到 {today} 的实时行情")
            return db_data

        # 调用 AkShare
        logger.info("调用 ak.stock_zh_index_spot_sina()")
        try:
            df = ak.stock_zh_index_spot_sina()
        except Exception as e:
            logger.error(f"AkShare stock_zh_index_spot_sina 调用失败: {e}")
            return None

        if df is None or df.empty:
            logger.warning("stock_zh_index_spot_sina 返回空数据")
            return None

        # 筛选 sh000001
        target = df[df["代码"] == "sh000001"]
        if target.empty:
            logger.warning("未找到 sh000001 的实时行情")
            return None

        row = target.iloc[0]
        spot_data = {
            "code": "sh000001",
            "name": str(row.get("名称", "上证指数") or "上证指数"),
            "latestPrice": round(_safe_float(row.get("最新价")), 2),
            "changeVal": round(_safe_float(row.get("涨跌额")), 2),
            "changePct": round(_safe_float(row.get("涨跌幅")), 4),
            "prevClose": round(_safe_float(row.get("昨收")), 2),
            "open": round(_safe_float(row.get("今开")), 2),
            "high": round(_safe_float(row.get("最高")), 2),
            "low": round(_safe_float(row.get("最低")), 2),
            "volume": _safe_int(row.get("成交量")),
            "amount": round(_safe_float(row.get("成交额")), 2),
        }

        # 入库
        await self._save_realtime_to_db(today, spot_data)

        return spot_data

    async def _save_realtime_to_db(self, date: str, data: Dict[str, Any]):
        """保存实时行情到 sh_index_realtime 表"""
        if self.db_manager is None:
            return

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:

                    sql = """
                        INSERT INTO sh_index_realtime
                        (trade_date, code, name, latest_price, change_val, change_pct,
                         prev_close, open_price, high_price, low_price, volume, amount)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                        latest_price=VALUES(latest_price), change_val=VALUES(change_val),
                        change_pct=VALUES(change_pct), prev_close=VALUES(prev_close),
                        open_price=VALUES(open_price), high_price=VALUES(high_price),
                        low_price=VALUES(low_price), volume=VALUES(volume), amount=VALUES(amount)
                    """

                    await cursor.execute(sql, (
                        date,
                        data["code"],
                        data["name"],
                        data["latestPrice"],
                        data["changeVal"],
                        data["changePct"],
                        data["prevClose"],
                        data["open"],
                        data["high"],
                        data["low"],
                        data["volume"],
                        data["amount"],
                    ))

                    await conn.commit()
                    logger.info(f"实时行情入库完成: {date}")
        except Exception as e:
            logger.error(f"实时行情入库失败: {e}")

    async def _get_realtime_from_db(self, date: str) -> Optional[Dict[str, Any]]:
        """从数据库读取实时行情"""
        if self.db_manager is None:
            return None

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(dictionary=True) as cursor:

                    query = """
                        SELECT code, name, latest_price, change_val, change_pct,
                               prev_close, open_price, high_price, low_price, volume, amount
                        FROM sh_index_realtime
                        WHERE trade_date = %s
                        LIMIT 1
                    """
                    await cursor.execute(query, (date,))
                    row = await cursor.fetchone()

                    if not row:
                        return None

                    return {
                        "code": str(row.get("code", "")) or "",
                        "name": str(row.get("name", "")) or "",
                        "latestPrice": round(_safe_float(row.get("latest_price")), 2),
                        "changeVal": round(_safe_float(row.get("change_val")), 2),
                        "changePct": round(_safe_float(row.get("change_pct")), 4),
                        "prevClose": round(_safe_float(row.get("prev_close")), 2),
                        "open": round(_safe_float(row.get("open_price")), 2),
                        "high": round(_safe_float(row.get("high_price")), 2),
                        "low": round(_safe_float(row.get("low_price")), 2),
                        "volume": _safe_int(row.get("volume")),
                        "amount": round(_safe_float(row.get("amount")), 2),
                    }
        except Exception as e:
            logger.error(f"从数据库读取实时行情失败: {e}")
            return None

    # ── 4. 组合数据 ─────────────────────────────────────────

    async def get_full_data(
        self, start_date: str, end_date: str, zt_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        获取完整的上证指数页面数据：
        - K 线历史数据
        - 实时行情
        - 涨停热点板块

        返回:
            {
                "kline": [...],
                "spot": {...},
                "ztPool": [...],
                "summary": {...}
            }
        """
        kline_data = await self.get_kline_history(start_date, end_date)
        spot_data = await self.get_realtime_spot()

        # 涨停热点默认用最新 K 线日期
        if zt_date is None:
            if kline_data:
                zt_date = kline_data[-1]["date"]
            else:
                zt_date = datetime.now().strftime("%Y-%m-%d")
        zt_pool = await self.get_zt_pool(zt_date)

        # 构建 summary
        summary = self._build_summary(kline_data, spot_data)

        return {
            "kline": kline_data,
            "spot": spot_data,
            "ztPool": zt_pool,
            "summary": summary,
        }

    def _build_summary(
        self,
        kline_data: List[Dict[str, Any]],
        spot_data: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """构建顶部卡片统计摘要"""
        total_days = len(kline_data)

        if spot_data:
            latest_close = spot_data.get("latestPrice", 0)
            change_val = spot_data.get("changeVal", 0)
            change_pct = spot_data.get("changePct", 0)
        elif kline_data:
            latest = kline_data[-1]
            latest_close = latest.get("close", 0)
            change_val = latest.get("changeVal", 0)
            change_pct = latest.get("changePct", 0)
        else:
            latest_close = 0
            change_val = 0
            change_pct = 0

        return {
            "latestClose": latest_close,
            "changeVal": change_val,
            "changePct": change_pct,
            "totalDays": total_days,
        }