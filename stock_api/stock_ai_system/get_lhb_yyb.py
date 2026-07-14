"""
龙虎榜营业部数据本地数据库操作封装
"""
import os
import sys
import math
import logging
import json
from datetime import date, datetime
from typing import List, Dict, Any, Optional
import asyncmy

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# 使用完整包路径，确保与 main.py 共享同一模块实例（避免双导入导致 _async_db_manager 为 None）
try:
    from stock_ai_system.db_manager_async import get_async_db
except ImportError:
    from db_manager_async import get_async_db

# ── 营业部列表 中文→英文字段映射 ──
YYB_LIST_KEY_MAPPING = {
    "序号": "seq",
    "营业部名称": "yyb_name",
    "上榜日": "trade_date",
    "买入个股数": "buy_stock_count",
    "卖出个股数": "sell_stock_count",
    "买入总金额": "buy_amount",
    "卖出总金额": "sell_amount",
    "总买卖净额": "net_amount",
    "买入股票": "buy_stocks",
    "营业部代码": "yyb_code",
}

# ── 营业部明细 中文→英文字段映射 ──
YYB_DETAIL_KEY_MAPPING = {
    "序号": "seq",
    "营业部代码": "yyb_code",
    "营业部名称": "yyb_name",
    "营业部简称": "yyb_short_name",
    "交易日期": "trade_date",
    "股票代码": "stock_code",
    "股票名称": "stock_name",
    "涨跌幅": "change_pct",
    "买入金额": "buy_amount",
    "卖出金额": "sell_amount",
    "净额": "net_amount",
    "上榜原因": "reason",
}
for i in [1, 2, 3, 5, 10, 20, 30]:
    YYB_DETAIL_KEY_MAPPING[f"{i}日后涨跌幅"] = f"post_{i}d"


def to_date_str(val) -> str:
    """统一转换为 YYYY-MM-DD 字符串格式"""
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")
    s_raw = str(val).strip()
    import re
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s_raw):
        return s_raw
        
    s = s_raw.replace("-", "").replace("/", "")
    if s.isdigit() and len(s) == 8:
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
        
    # 如果是纯数字，可能是一个Unix时间戳（毫秒或秒）
    if s.isdigit():
        val_num = int(s)
        # 如果时间戳太长，可能是毫秒级
        if val_num > 10000000000:
            val_num = val_num // 1000
        try:
            return datetime.fromtimestamp(val_num).strftime("%Y-%m-%d")
        except Exception:
            pass
    # 处理带有小数点的时间戳字符串，如 "1776816000000.0"
    if s.replace(".", "", 1).isdigit():
        try:
            val_num = int(float(s))
            if val_num > 10000000000:
                val_num = val_num // 1000
            return datetime.fromtimestamp(val_num).strftime("%Y-%m-%d")
        except Exception:
            pass
    if len(s) >= 8:
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    raise ValueError(f"无法识别的日期格式: {val}")


def _safe_float(val, ndigits: int = 4) -> Optional[float]:
    """安全转换为浮点数"""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, ndigits)
    except Exception:
        return None


def _safe_int(val) -> Optional[int]:
    """安全转换为整数"""
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


# ═══════════════════════════════════════════════════════════════
#  营业部列表 存取
# ═══════════════════════════════════════════════════════════════

def save_yyb_list_to_db(records: List[Dict[str, Any]]) -> bool:
    """保存营业部列表数据到数据库 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(save_yyb_list_to_db_async(records))


async def save_yyb_list_to_db_async(records: List[Dict[str, Any]]) -> bool:
    """保存营业部列表数据到数据库 (异步版)"""
    if not records:
        logger.warning("营业部列表数据为空，跳过写入")
        return False

    from collections import defaultdict
    grouped = defaultdict(list)
    for item in records:
        val = item.get("上榜日") or item.get("trade_date")
        if val:
            try:
                date_str = to_date_str(val)
                grouped[date_str].append(item)
            except Exception as e:
                logger.error(f"解析上榜日失败: {val}, 错误: {e}")
    if not grouped:
        logger.warning("未能解析出任何含有有效上榜日期的数据")
        return False

    sql = """INSERT INTO lhb_yyb_list (
        trade_date, yyb_code, yyb_name, buy_stock_count, sell_stock_count,
        buy_amount, sell_amount, net_amount, buy_stocks
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"""

    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                for date_str, rows in grouped.items():
                    await cursor.execute("DELETE FROM lhb_yyb_list WHERE trade_date = %s", (date_str,))
                    insert_rows = []
                    seen_keys = set()
                    for item in rows:
                        normalized = {YYB_LIST_KEY_MAPPING.get(k, k): v for k, v in item.items()}
                        yyb_code = str(normalized.get("yyb_code", "")).strip()
                        if not yyb_code or yyb_code in seen_keys:
                            if yyb_code in seen_keys: continue
                            continue
                        seen_keys.add(yyb_code)
                        buy_stocks = normalized.get("buy_stocks", "")
                        if isinstance(buy_stocks, list):
                            buy_stocks = json.dumps(buy_stocks, ensure_ascii=False)
                        elif buy_stocks is None:
                            buy_stocks = ""
                        insert_rows.append((
                            date_str, yyb_code, str(normalized.get("yyb_name", "")).strip(),
                            _safe_int(normalized.get("buy_stock_count", 0)) or 0,
                            _safe_int(normalized.get("sell_stock_count", 0)) or 0,
                            _safe_float(normalized.get("buy_amount"), 2),
                            _safe_float(normalized.get("sell_amount"), 2),
                            _safe_float(normalized.get("net_amount"), 2),
                            str(buy_stocks),
                        ))
                    if insert_rows:
                        await cursor.executemany(sql, insert_rows)
                        logger.info(f"已批量写入营业部列表 {date_str}，共 {len(insert_rows)} 条")
            await conn.commit()
        return True
    except Exception as e:
        logger.error(f"保存营业部列表失败: {e}")
        return False


def get_yyb_list_from_db(date_str: str, keyword: Optional[str] = None) -> List[Dict[str, Any]]:
    """从数据库获取营业部列表 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(get_yyb_list_from_db_async(date_str, keyword))


async def get_yyb_list_from_db_async(date_str: str, keyword: Optional[str] = None) -> List[Dict[str, Any]]:
    """从数据库获取营业部列表 (异步版)"""
    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                trade_date = to_date_str(date_str)
                if keyword:
                    await cursor.execute(
                        "SELECT * FROM lhb_yyb_list WHERE trade_date = %s AND yyb_name LIKE %s "
                        "ORDER BY net_amount DESC", (trade_date, f"%{keyword}%"))
                else:
                    await cursor.execute(
                        "SELECT * FROM lhb_yyb_list WHERE trade_date = %s ORDER BY net_amount DESC",
                        (trade_date,))
                rows = await cursor.fetchall()
        result = []
        for row in rows:
            item = {}
            for col, val in row.items():
                from decimal import Decimal
                if isinstance(val, Decimal): val = float(val)
                if isinstance(val, datetime): val = val.strftime("%Y-%m-%d %H:%M:%S")
                item[col] = val
            result.append(item)
        logger.info(f"营业部列表查询返回 {len(result)} 条记录")
        return result
    except Exception as e:
        logger.error(f"读取营业部列表失败: {e}")
        return []


def get_yyb_code_by_name(date_str: str, name: str) -> Optional[str]:
    """根据营业部名称查找营业部代码 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(get_yyb_code_by_name_async(date_str, name))


async def get_yyb_code_by_name_async(date_str: str, name: str) -> Optional[str]:
    """根据营业部名称查找营业部代码 (异步版)"""
    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                trade_date = to_date_str(date_str)
                await cursor.execute(
                    "SELECT yyb_code FROM lhb_yyb_list WHERE trade_date = %s AND yyb_name = %s LIMIT 1",
                    (trade_date, name))
                row = await cursor.fetchone()
                if not row:
                    await cursor.execute(
                        "SELECT yyb_code FROM lhb_yyb_list WHERE trade_date = %s AND yyb_name LIKE %s "
                        "ORDER BY LENGTH(yyb_name) ASC LIMIT 1", (trade_date, f"%{name}%"))
                    row = await cursor.fetchone()
        return str(row.get("yyb_code", "")) if row else None
    except Exception as e:
        logger.error(f"查找营业部代码失败: {e}")
        return None


# ═══════════════════════════════════════════════════════════════
#  营业部明细 存取
# ═══════════════════════════════════════════════════════════════

# 预生成 post 字段列表和 INSERT 语句
_POST_DAYS = [1, 2, 3, 5, 10, 20, 30]
_POST_FIELDS = [f"post_{i}d" for i in _POST_DAYS]
_POST_COLUMNS_SQL = ", ".join([f"`{f}`" for f in _POST_FIELDS])
_POST_PLACEHOLDERS_SQL = ", ".join(["%s"] * len(_POST_DAYS))

YYB_DETAIL_INSERT_SQL = f"""
    INSERT INTO lhb_yyb_detail (
        trade_date, yyb_code, yyb_name, yyb_short_name,
        stock_code, stock_name, change_pct, buy_amount, sell_amount, net_amount, reason,
        {_POST_COLUMNS_SQL}
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, {_POST_PLACEHOLDERS_SQL})
"""


def save_yyb_detail_to_db(records: List[Dict[str, Any]]) -> bool:
    """保存营业部明细数据到数据库 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(save_yyb_detail_to_db_async(records))


async def save_yyb_detail_to_db_async(records: List[Dict[str, Any]]) -> bool:
    """保存营业部明细数据到数据库 (异步版)"""
    if not records:
        logger.warning("营业部明细数据为空，跳过写入")
        return False

    from collections import defaultdict
    grouped = defaultdict(lambda: defaultdict(list))
    for item in records:
        val = item.get("交易日期") or item.get("trade_date")
        if val:
            try:
                date_str = to_date_str(val)
                yyb_code_raw = str(item.get("yyb_code", "") or item.get("营业部代码", "")).strip()
                grouped[date_str][yyb_code_raw].append(item)
            except Exception as e:
                logger.error(f"解析交易日期失败: {val}, 错误: {e}")

    if not grouped:
        logger.warning("未能解析出任何含有有效交易日期的数据")
        return False

    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                for date_str, yyb_groups in grouped.items():
                    for yyb_code, rows in yyb_groups.items():
                        await cursor.execute(
                            "DELETE FROM lhb_yyb_detail WHERE trade_date = %s AND yyb_code = %s",
                            (date_str, yyb_code))
                        insert_rows = []
                        seen_keys = set()
                        for item in rows:
                            normalized = {YYB_DETAIL_KEY_MAPPING.get(k, k): v for k, v in item.items()}
                            sc = str(normalized.get("stock_code", "")).strip()
                            yc = str(normalized.get("yyb_code", "")).strip()
                            if not sc or not yc: continue
                            reason_raw = normalized.get("reason")
                            reason_str = str(reason_raw) if reason_raw is not None else ""
                            dedup_key = (yc, sc, reason_str[:100])
                            if dedup_key in seen_keys: continue
                            seen_keys.add(dedup_key)
                            post_values = tuple(_safe_float(normalized.get(f"post_{i}d"), 4) for i in _POST_DAYS)
                            insert_rows.append((
                                date_str, yc, str(normalized.get("yyb_name", "")).strip(),
                                str(normalized.get("yyb_short_name", "")).strip(), sc,
                                str(normalized.get("stock_name", "")).strip(),
                                _safe_float(normalized.get("change_pct"), 4),
                                _safe_float(normalized.get("buy_amount"), 2),
                                _safe_float(normalized.get("sell_amount"), 2),
                                _safe_float(normalized.get("net_amount"), 2),
                                reason_str if reason_raw is not None else None,
                                *post_values,
                            ))
                        if insert_rows:
                            await cursor.executemany(YYB_DETAIL_INSERT_SQL, insert_rows)
                            logger.info(f"已批量写入营业部明细 {date_str}，共 {len(insert_rows)} 条")
            await conn.commit()
        return True
    except Exception as e:
        logger.error(f"保存营业部明细失败: {e}")
        return False


def get_yyb_detail_from_db(date_str: str, yyb_code: str) -> List[Dict[str, Any]]:
    """从数据库获取指定营业部明细数据 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(get_yyb_detail_from_db_async(date_str, yyb_code))


async def get_yyb_detail_from_db_async(date_str: str, yyb_code: str) -> List[Dict[str, Any]]:
    """从数据库获取指定营业部明细数据 (异步版)"""
    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    "SELECT * FROM lhb_yyb_detail WHERE trade_date = %s AND yyb_code = %s "
                    "ORDER BY net_amount DESC", (to_date_str(date_str), yyb_code))
                rows = await cursor.fetchall()
        result = []
        for row in rows:
            item = {}
            for col, val in row.items():
                from decimal import Decimal
                if isinstance(val, Decimal): val = float(val)
                if isinstance(val, datetime): val = val.strftime("%Y-%m-%d %H:%M:%S")
                item[col] = val
            result.append(item)
        logger.info(f"营业部明细查询返回 {len(result)} 条记录")
        return result
    except Exception as e:
        logger.error(f"读取营业部明细失败: {e}")
        return []


def get_close_price_from_lhb(date_str: str, stock_code: str) -> str:
    """从 lhb_detail 表查询收盘价 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(get_close_price_from_lhb_async(date_str, stock_code))


async def get_close_price_from_lhb_async(date_str: str, stock_code: str) -> str:
    """从 lhb_detail 表查询收盘价 (异步版)"""
    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    "SELECT close_price FROM lhb_detail WHERE trade_date = %s AND code = %s LIMIT 1",
                    (to_date_str(date_str), stock_code))
                row = await cursor.fetchone()
        if row and row.get("close_price") is not None:
            from decimal import Decimal
            price = row["close_price"]
            if isinstance(price, Decimal): price = float(price)
            return f"{price:.2f}"
        return ""
    except Exception as e:
        logger.error(f"查询收盘价失败 ({stock_code} {date_str}): {e}")
        return ""
