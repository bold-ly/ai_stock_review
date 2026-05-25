"""
严重异动监控 — 东方财富异动频率榜数据采集
数据源: https://dycalchis.eastmoney.com/price-anomaly/count
"""
import requests
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

try:
    from db_manager import DatabaseManager
except ImportError:
    import os, sys
    current_dir = os.path.dirname(__file__)
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)
    from db_manager import DatabaseManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

EASTMONEY_API = "https://dycalchis.eastmoney.com/price-anomaly/count"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0",
}
# Cookie 中的 st_si / st_psi / st_asi 等为会话级 token，有有效期，生产环境建议定期更新
COOKIES = {
    "qgqp_b_id": "667288b63c35daa03558164571aa4ac3",
    "st_nvi": "hZJCT-hMWYRIPsFoDw98i570e",
    "st_si": "76278108293211",
    "st_psi": "20260525144233468-113807304294-3261013373",
    "st_asi": "20260525144138157-119122913307-1562396536-vip.yzydtx.dcyd.fqdj-2",
    "st_pvi": "04990917919706",
}


def _parse_price(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def fetch_radar_rank_from_api(
    page_size: int = 200,
    page_no: int = 1,
    sort_key: int = 0,
    sort_dir: int = 0,
) -> Optional[Dict[str, Any]]:
    """
    从东方财富接口获取异动频率榜原始数据

    返回:
        dict: { date, count, data: [{m, c, n, s, p, a, t, x, d}, ...] }
    """
    params = {
        "team": "h5",
        "product": "EastMoney",
        "client": "WAP",
        "version": "9001",
        "name": "WAP",
        "user": "12",
        "pageSize": page_size,
        "pageNo": page_no,
        "sortKey": sort_key,
        "sortDir": sort_dir,
    }
    try:
        resp = requests.get(EASTMONEY_API, params=params, headers=HEADERS, cookies=COOKIES, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("result") != 0:
            logger.warning(f"东方财富接口返回异常: {data.get('msg')}")
            return None
        return data
    except requests.RequestException as e:
        logger.error(f"请求东方财富异动频率榜失败: {e}")
        return None
    except ValueError as e:
        logger.error(f"解析JSON失败: {e}")
        return None


def transform_radar_rank(api_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    将东方财富API原始数据转换为前端所需格式

    返回:
        list: [{ rank, code, name, gain, price, maxDeviation, abnormalCount, market, statDays, tradeDate }]
    """
    records = api_data.get("data") or []
    trade_date = str(api_data.get("date", ""))

    result = []
    for idx, item in enumerate(records):
        result.append({
            "rank": idx + 1,
            "code": item.get("c", ""),
            "name": item.get("n", ""),
            "gain": _parse_price(item.get("a")),
            "price": _parse_price(item.get("p")),
            "maxDeviation": _parse_price(item.get("x")),
            "abnormalCount": item.get("t", 0),
            "market": item.get("m", 0),
            "statDays": item.get("d", 0),
            "tradeDate": trade_date,
        })
    return result


def save_radar_rank_to_db(records: List[Dict[str, Any]]):
    """将异动频率榜数据存入数据库"""
    if not records:
        logger.info("无数据需要存储")
        return

    db = DatabaseManager()
    conn = db.get_connection()
    if not conn:
        logger.error("无法连接数据库")
        return

    try:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anomaly_radar_rank (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                rank_order INT NOT NULL,
                code VARCHAR(10) NOT NULL,
                name VARCHAR(50),
                market INT DEFAULT 0,
                price DECIMAL(10, 2),
                gain DECIMAL(10, 4),
                max_deviation DECIMAL(10, 4),
                abnormal_count INT DEFAULT 0,
                stat_days INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code (trade_date, code),
                INDEX idx_trade_date (trade_date),
                INDEX idx_rank (trade_date, rank_order)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        insert_sql = """
            INSERT INTO anomaly_radar_rank
                (trade_date, rank_order, code, name, market, price, gain, max_deviation, abnormal_count, stat_days)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                rank_order = VALUES(rank_order),
                name = VALUES(name),
                price = VALUES(price),
                gain = VALUES(gain),
                max_deviation = VALUES(max_deviation),
                abnormal_count = VALUES(abnormal_count),
                stat_days = VALUES(stat_days)
        """

        # 转换 tradeDate 格式：20260525 -> 2026-05-25
        td = records[0].get("tradeDate", "")
        trade_date_fmt = f"{td[:4]}-{td[4:6]}-{td[6:8]}" if len(td) >= 8 else td

        for r in records:
            cursor.execute(insert_sql, (
                trade_date_fmt,
                r.get("rank"),
                r.get("code"),
                r.get("name"),
                r.get("market"),
                r.get("price"),
                r.get("gain"),
                r.get("maxDeviation"),
                r.get("abnormalCount"),
                r.get("statDays"),
            ))

        conn.commit()
        logger.info(f"成功存储 {len(records)} 条异动频率榜数据")

    except Exception as e:
        conn.rollback()
        logger.error(f"存储异动频率榜数据失败: {e}")
        raise
    finally:
        cursor.close()
        conn.close()


def get_radar_rank_from_db(trade_date: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    从数据库读取异动频率榜数据

    参数:
        trade_date: 交易日 (YYYY-MM-DD)，默认取最新日期

    返回:
        list: [{ rank, code, name, gain, price, maxDeviation, abnormalCount, market, statDays, tradeDate }]
    """
    db = DatabaseManager()
    conn = db.get_connection()
    if not conn:
        logger.error("无法连接数据库")
        return []

    try:
        cursor = conn.cursor(dictionary=True)

        if trade_date:
            cursor.execute("""
                SELECT rank_order AS `rank`, code, name, market, price, gain,
                       max_deviation AS maxDeviation, abnormal_count AS abnormalCount,
                       stat_days AS statDays, trade_date AS tradeDate
                FROM anomaly_radar_rank
                WHERE trade_date = %s
                ORDER BY rank_order ASC
            """, (trade_date,))
        else:
            cursor.execute("""
                SELECT rank_order AS `rank`, code, name, market, price, gain,
                       max_deviation AS maxDeviation, abnormal_count AS abnormalCount,
                       stat_days AS statDays, trade_date AS tradeDate
                FROM anomaly_radar_rank
                WHERE trade_date = (SELECT MAX(trade_date) FROM anomaly_radar_rank)
                ORDER BY rank_order ASC
            """)

        rows = cursor.fetchall()
        # 将 Decimal 转为 float
        for r in rows:
            for k in ("price", "gain", "maxDeviation"):
                if r.get(k) is not None:
                    r[k] = float(r[k])
            if r.get("abnormalCount") is not None:
                r["abnormalCount"] = int(r["abnormalCount"])
            r["tradeDate"] = str(r.get("tradeDate", ""))
        return rows

    except Exception as e:
        logger.error(f"读取异动频率榜数据失败: {e}")
        return []
    finally:
        cursor.close()
        conn.close()


def fetch_and_save_radar_rank() -> Optional[List[Dict[str, Any]]]:
    """
    从东方财富拉取数据并存储到数据库（每日定时任务调用）
    """
    logger.info("开始采集异动频率榜数据...")
    api_data = fetch_radar_rank_from_api()
    if not api_data:
        logger.warning("采集失败，接口未返回有效数据")
        return None

    records = transform_radar_rank(api_data)
    if records:
        save_radar_rank_to_db(records)
        logger.info(f"采集完成: {len(records)} 条记录, 日期: {records[0].get('tradeDate')}")
    else:
        logger.info("当日无异动频率榜数据")
    return records


if __name__ == "__main__":
    fetch_and_save_radar_rank()
