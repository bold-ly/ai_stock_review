"""
龙虎榜数据本地数据库操作封装
"""
import os
import sys
import math
import logging
from datetime import date, datetime
from typing import List, Dict, Any, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

try:
    from db_manager import DatabaseManager
except ImportError:
    current_dir = os.path.dirname(__file__)
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)
    from db_manager import DatabaseManager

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
    "上榜后5日": "post_5d",
    "上榜后10日": "post_10d"
}


def to_date_str(val) -> str:
    """统一转换为 YYYY-MM-DD 字符串格式"""
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")
    s = str(val).replace("-", "").replace("/", "").strip()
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
    从数据库获取指定日期或指定日期范围内的龙虎榜数据
    """
    db_manager = DatabaseManager()
    conn = db_manager.get_connection()
    if not conn:
        logger.error("数据库连接获取失败")
        return []
        
    try:
        cursor = conn.cursor(dictionary=True)
        start_str = to_date_str(start_date)
        
        if end_date:
            end_str = to_date_str(end_date)
            query = "SELECT * FROM lhb_detail WHERE trade_date BETWEEN %s AND %s ORDER BY trade_date DESC, `index` ASC"
            logger.info(f"执行查询 SQL: {query}，参数: ({start_str}, {end_str})")
            cursor.execute(query, (start_str, end_str))
        else:
            query = "SELECT * FROM lhb_detail WHERE trade_date = %s ORDER BY `index` ASC"
            logger.info(f"执行查询 SQL: {query}，参数: ({start_str},)")
            cursor.execute(query, (start_str,))
            
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        logger.info(f"数据库查询返回记录数: {len(rows)}")
        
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
                    # 返回前端所需的毫秒时间戳
                    item["上榜日"] = int(dt.timestamp() * 1000)
                    continue
                    
                chinese_key = reverse_mapping.get(col)
                if chinese_key:
                    item[chinese_key] = val
            lhb_list.append(item)
            
        return lhb_list
    except Exception as e:
        logger.error(f"读取数据库失败: {e}")
        if conn:
            conn.close()
        return []


def save_lhb_data_to_db(lhb_list: List[Dict[str, Any]]) -> bool:
    """
    保存龙虎榜数据到数据库 (根据每条记录的实际日期分组覆盖写入)
    """
    if not lhb_list:
        logger.warning("数据列表为空，跳过写入")
        return False
        
    db_manager = DatabaseManager()
    conn = db_manager.get_connection()
    if not conn:
        logger.error("数据库连接获取失败")
        return False
        
    try:
        cursor = conn.cursor()
        
        # 按记录中的实际日期对数据进行分组
        from collections import defaultdict
        grouped_records = defaultdict(list)
        
        for item in lhb_list:
            # 只针对 akshare 返回的 datetime.date 或 str 日期做转换和存储
            val = item.get("上榜日") or item.get("trade_date")
            if val:
                try:
                    date_str = to_date_str(val)
                    grouped_records[date_str].append(item)
                except Exception as e:
                    logger.error(f"解析上榜日失败: {val}, 错误: {e}")
                
        if not grouped_records:
            logger.warning("未能解析出任何含有有效上榜日期的数据")
            cursor.close()
            conn.close()
            return False

        sql = """
            INSERT INTO lhb_detail (
                trade_date, `index`, code, name, analysis, close_price, change_pct, 
                net_buy_amount, buy_amount, sell_amount, lhb_turnover, market_turnover, 
                net_buy_ratio, turnover_ratio, turnover_rate, circulating_market_cap, reason,
                post_1d, post_2d, post_5d, post_10d
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        for date_str, rows in grouped_records.items():
            logger.info(f"执行删除旧数据，SQL: DELETE FROM lhb_detail WHERE trade_date = '{date_str}'")
            cursor.execute("DELETE FROM lhb_detail WHERE trade_date = %s", (date_str,))
            
            insert_rows = []
            seen_keys = set()  # 批次内去重，唯一键: (code, reason[:100])
            for item in rows:
                normalized = {KEY_MAPPING.get(k, k): v for k, v in item.items()}
                index_val = _safe_int(normalized.get("index"))
                if index_val is None:
                    continue

                code_val = str(normalized.get("code", "")).strip()
                reason_raw = normalized.get("reason")
                reason_str = str(reason_raw) if reason_raw is not None else ""
                dedup_key = (code_val, reason_str[:100])
                if dedup_key in seen_keys:
                    logger.warning(
                        f"批次内重复龙虎榜记录已跳过: date={date_str} code={code_val} "
                        f"reason={reason_str[:50]}"
                    )
                    continue
                seen_keys.add(dedup_key)

                insert_rows.append((
                    date_str,
                    index_val,
                    code_val,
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
                    _safe_float(normalized.get("post_5d")),
                    _safe_float(normalized.get("post_10d"))
                ))
                
            if insert_rows:
                cursor.executemany(sql, insert_rows)
                logger.info(f"已批量写入 {date_str} 数据，共 {len(insert_rows)} 条记录")
                
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("数据库事务提交成功 (Commit completed)")
        return True
    except Exception as e:
        logger.error(f"批量保存失败: {e}")
        if conn:
            conn.rollback()
            conn.close()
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
        logger.info("✓ 混合列表写入与自动日期分组写入成功")
    else:
        logger.error("✗ 混合列表写入失败")
        return

    # 测试范围区间查询
    logger.info("【2/3】测试日期范围区间读取 (5月19日至5月20日)...")
    res = get_lhb_data_from_db(date1, date2)
    if res and len(res) == 2:
        logger.info("✓ 范围查询成功")
        for item in res:
            logger.info(f"读取到的记录: 日期戳={item.get('上榜日')}, 股票={item.get('名称')}, 解读={item.get('解读')}")
    else:
        logger.error(f"✗ 范围查询失败，返回记录数: {len(res) if res else 0}")

    logger.info("测试结束")


if __name__ == "__main__":
    main()