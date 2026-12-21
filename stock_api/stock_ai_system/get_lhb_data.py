"""
龙虎榜数据本地数据库操作封装
"""
import os
import sys
import math
import logging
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

# 中文键名与数据库英文字段对应映射
KEY_MAPPING = {
    "序号": "index",
    "代码": "code",
    "名称": "name",
    "解读": "analysis",
    "收盘价": "close_price",
    "涨跌幅": "change_pct",
    "龙虎榜净买额": "net_buy_amount",
    "龙虎榜买入额": "buy_amount",
    "龙虎榜卖出额": "sell_amount",
    "龙虎榜成交额": "lhb_turnover",
    "市场总成交额": "market_turnover",
    "净买额占总成交比": "net_buy_ratio",
    "成交额占总成交比": "turnover_ratio",
    "换手率": "turnover_rate",
    "流通市值": "circulating_market_cap",
    "上榜原因": "reason",
    "上榜后1日": "post_1d",
    "上榜后2日": "post_2d",
    "上榜后3日": "post_3d",
    "上榜后5日": "post_5d",
    "上榜后10日": "post_10d",
    "buy_seats": "buy_seats",
    "sell_seats": "sell_seats",
    "max_buy_amount": "max_buy_amount",
    "trade_id": "trade_id",
    "market": "market",
    "trade_market": "trade_market",
    "inst_net_buy_amount": "inst_net_buy_amount",
    "source": "source",
}


def to_date_str(val) -> str:
    """统一转换为 YYYY-MM-DD 字符串格式"""
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")
    s_raw = str(val).strip()
    if " " in s_raw:
        s_raw = s_raw.split(" ", 1)[0]
    if "T" in s_raw:
        s_raw = s_raw.split("T", 1)[0]
    if len(s_raw) == 10 and s_raw[4] in ("-", "/") and s_raw[7] in ("-", "/"):
        return s_raw.replace("/", "-")
    s = s_raw.replace("-", "").replace("/", "").strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    # 处理带有小数点的时间戳字符串，或纯数字时间戳
    if s.replace(".", "", 1).isdigit():
        try:
            val_num = int(float(s))
            if 19000000 <= val_num <= 21000000:
                s_val = str(val_num)
                return f"{s_val[:4]}-{s_val[4:6]}-{s_val[6:8]}"
            if val_num > 10000000000:
                val_num = val_num // 1000
            if val_num > 0:
                return datetime.fromtimestamp(val_num).strftime("%Y-%m-%d")
        except Exception:
            pass
    raise ValueError(f"无法识别的日期格式: {val}")


def _safe_float(val) -> Optional[float]:
    """安全转换为浮点数"""
    if val is None:
        return None
    try:
        f = float(val)
        return None if math.isnan(f) or math.isinf(f) else f
    except (ValueError, TypeError):
        return None


def _safe_int(val) -> Optional[int]:
    """安全转换为整数"""
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def get_lhb_data_from_db(start_date: str, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    从数据库获取指定日期或指定日期范围内的龙虎榜数据 (同步兼容包装)
    """
    import asyncio
    return asyncio.get_event_loop().run_until_complete(
        get_lhb_data_from_db_async(start_date, end_date)
    )


async def get_lhb_data_from_db_async(start_date: str, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    从数据库获取指定日期或指定日期范围内的龙虎榜数据 (异步版)
    """
    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                start_str = to_date_str(start_date)
                if end_date:
                    end_str = to_date_str(end_date)
                    await cursor.execute(
                        "SELECT * FROM lhb_detail WHERE trade_date BETWEEN %s AND %s "
                        "ORDER BY trade_date DESC, `index` ASC", (start_str, end_str))
                else:
                    await cursor.execute(
                        "SELECT * FROM lhb_detail WHERE trade_date = %s ORDER BY `index` ASC",
                        (start_str,))
                rows = await cursor.fetchall()

        reverse_mapping = {v: k for k, v in KEY_MAPPING.items()}
        lhb_list = []
        for row in rows:
            item = {}
            for col, val in row.items():
                from decimal import Decimal
                if isinstance(val, Decimal):
                    val = float(val)
                if col == "trade_date":
                    val_date = val.date() if isinstance(val, datetime) else val
                    dt = datetime.combine(val_date, datetime.min.time())
                    item["上榜日"] = int(dt.timestamp() * 1000)
                    continue
                chinese_key = reverse_mapping.get(col)
                if chinese_key:
                    item[chinese_key] = val
            lhb_list.append(item)
        logger.info(f"数据库查询返回记录数: {len(lhb_list)}")
        return lhb_list
    except Exception as e:
        logger.error(f"读取数据库失败: {e}")
        return []


def save_lhb_data_to_db(lhb_list: List[Dict[str, Any]]) -> bool:
    """保存龙虎榜数据到数据库 (同步兼容包装)"""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(save_lhb_data_to_db_async(lhb_list))


async def save_lhb_data_to_db_async(lhb_list: List[Dict[str, Any]]) -> bool:
    """保存龙虎榜数据到数据库 (异步版)"""
    if not lhb_list:
        logger.warning("数据列表为空，跳过写入")
        return False

    from collections import defaultdict
    grouped_records = defaultdict(list)
    for item in lhb_list:
        val = item.get("上榜日") or item.get("trade_date")
        if val:
            try:
                date_str = to_date_str(val)
                grouped_records[date_str].append(item)
            except Exception as e:
                logger.error(f"解析上榜日失败: {val}, 错误: {e}")

    if not grouped_records:
        logger.warning("未能解析出任何含有有效上榜日期的数据")
        return False

    sql = """INSERT INTO lhb_detail (
        trade_date, `index`, code, name, analysis, close_price, change_pct,
        net_buy_amount, buy_amount, sell_amount, lhb_turnover, market_turnover,
        net_buy_ratio, turnover_ratio, turnover_rate, circulating_market_cap, reason,
        post_1d, post_2d, post_3d, post_5d, post_10d,
        buy_seats, sell_seats, max_buy_amount,
        trade_id, market, trade_market, inst_net_buy_amount, source
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE 
        name=VALUES(name), analysis=VALUES(analysis), close_price=VALUES(close_price), 
        change_pct=VALUES(change_pct), net_buy_amount=VALUES(net_buy_amount), 
        buy_amount=VALUES(buy_amount), sell_amount=VALUES(sell_amount), 
        lhb_turnover=VALUES(lhb_turnover), market_turnover=VALUES(market_turnover), 
        net_buy_ratio=VALUES(net_buy_ratio), turnover_ratio=VALUES(turnover_ratio), 
        turnover_rate=VALUES(turnover_rate), circulating_market_cap=VALUES(circulating_market_cap), 
        reason=VALUES(reason),
        post_1d=COALESCE(VALUES(post_1d), post_1d),
        post_2d=COALESCE(VALUES(post_2d), post_2d),
        post_3d=COALESCE(VALUES(post_3d), post_3d),
        post_5d=COALESCE(VALUES(post_5d), post_5d),
        post_10d=COALESCE(VALUES(post_10d), post_10d),
        buy_seats=COALESCE(VALUES(buy_seats), buy_seats),
        sell_seats=COALESCE(VALUES(sell_seats), sell_seats),
        max_buy_amount=COALESCE(VALUES(max_buy_amount), max_buy_amount),
        trade_id=COALESCE(VALUES(trade_id), trade_id),
        market=COALESCE(VALUES(market), market),
        trade_market=COALESCE(VALUES(trade_market), trade_market),
        inst_net_buy_amount=COALESCE(VALUES(inst_net_buy_amount), inst_net_buy_amount),
        source=VALUES(source)"""

    db = get_async_db()
    try:
        async with db.pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    for date_str, rows in grouped_records.items():
                        insert_rows = []
                        seen_keys = set()
                        for idx, item in enumerate(rows):
                            normalized = {KEY_MAPPING.get(k, k): v for k, v in item.items()}
                            index_val = _safe_int(normalized.get("index"))
                            if index_val is None:
                                index_val = idx + 1
                            code_val = str(normalized.get("code", "")).strip()
                            reason_raw = normalized.get("reason")
                            reason_str = str(reason_raw) if reason_raw is not None else ""
                            dedup_key = (code_val, reason_str[:100])
                            if dedup_key in seen_keys:
                                continue
                            seen_keys.add(dedup_key)
                            raw_buy_seats = normalized.get("buy_seats")
                            raw_sell_seats = normalized.get("sell_seats")
                            buy_seats_val = str(raw_buy_seats) if raw_buy_seats not in (None, "") else None
                            sell_seats_val = str(raw_sell_seats) if raw_sell_seats not in (None, "") else None
                            insert_rows.append((
                                date_str, index_val, code_val,
                                str(normalized.get("name", "")).strip(),
                                str(normalized.get("analysis")) if normalized.get("analysis") is not None else None,
                                _safe_float(normalized.get("close_price")),
                                _safe_float(normalized.get("change_pct")),
                                _safe_float(normalized.get("net_buy_amount")),
                                _safe_float(normalized.get("buy_amount")),
                                _safe_float(normalized.get("sell_amount")),
                                _safe_float(normalized.get("lhb_turnover")),
                                _safe_float(normalized.get("market_turnover")),
                                _safe_float(normalized.get("net_buy_ratio")),
                                _safe_float(normalized.get("turnover_ratio")),
                                _safe_float(normalized.get("turnover_rate")),
                                _safe_float(normalized.get("circulating_market_cap")),
                                reason_str if reason_raw is not None else None,
                                _safe_float(normalized.get("post_1d")),
                                _safe_float(normalized.get("post_2d")),
                                _safe_float(normalized.get("post_3d")),
                                _safe_float(normalized.get("post_5d")),
                                _safe_float(normalized.get("post_10d")),
                                buy_seats_val,
                                sell_seats_val,
                                _safe_float(normalized.get("max_buy_amount")),
                                str(normalized.get("trade_id")) if normalized.get("trade_id") is not None else None,
                                str(normalized.get("market")) if normalized.get("market") is not None else None,
                                str(normalized.get("trade_market")) if normalized.get("trade_market") is not None else None,
                                _safe_float(normalized.get("inst_net_buy_amount")),
                                str(normalized.get("source") or "eastmoney"),
                            ))
                        if insert_rows:
                            await cursor.executemany(sql, insert_rows)
                            logger.info(f"已批量写入 {date_str} 数据，共 {len(insert_rows)} 条")
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        logger.info("数据库事务提交成功")
        return True
    except Exception as e:
        logger.error(f"批量保存失败: {e}")
        return False


def main():
    """测试入口函数"""
    logger.info("=" * 60)
    logger.info("开始对 get_lhb_data.py 分组与范围查询新逻辑进行测试")
    logger.info("=" * 60)

    db_manager = DatabaseManager()
    db_manager.init_database()

    # 构造跨越两个日期的测试数据 (使用 datetime.date 对象)
    date1 = "2026-05-19"
    date2 = "2026-05-20"

    test_data = [
        {
            "序号": 8001,
            "代码": "000001",
            "名称": "平安银行",
            "上榜日": date(2026, 5, 19),
            "解读": "5月19日测试数据",
            "收盘价": 11.5,
            "涨跌幅": 2.5,
            "龙虎榜净买额": 1000000.0,
            "上榜原因": "原因一"
        },
        {
            "序号": 8002,
            "代码": "000002",
            "名称": "万科A",
            "上榜日": date(2026, 5, 20),
            "解读": "5月20日测试数据",
            "收盘价": 8.2,
            "涨跌幅": -1.2,
            "龙虎榜净买额": -2000000.0,
            "上榜原因": "原因二"
        }
    ]

    # 测试分组写入
    logger.info("【1/3】测试混合多日期数据自动识别并覆盖写入...")
    if save_lhb_data_to_db(test_data):
        logger.info("[OK] 混合列表写入与自动日期分组写入成功")
    else:
        logger.error("[FAIL] 混合列表写入失败")
        return

    # 测试范围区间查询
    logger.info("【2/3】测试日期范围区间读取 (5月19日至5月20日)...")
    res = get_lhb_data_from_db(date1, date2)
    if res and len(res) == 2:
        logger.info("[OK] 范围查询成功")
        for item in res:
            logger.info(f"读取到的记录: 日期戳={item.get('上榜日')}, 股票={item.get('名称')}, 解读={item.get('解读')}")
    else:
        logger.error(f"[FAIL] 范围查询失败，返回记录数: {len(res) if res else 0}")

    logger.info("测试结束")


if __name__ == "__main__":
    main()