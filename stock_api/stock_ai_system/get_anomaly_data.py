"""
严重异动监控 — 东方财富数据采集
数据源:
  - 异动频率榜: https://dycalchis.eastmoney.com/price-anomaly/count
  - 重点监控池: https://datacenter.eastmoney.com/securities/api/data/v1/get
"""
import requests
import logging
from typing import List, Dict, Any, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

RADAR_RANK_API = "https://dycalchis.eastmoney.com/price-anomaly/count"
MONITOR_POOL_API = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0",
}
COOKIES = {
    "qgqp_b_id": "667288b63c35daa03558164571aa4ac3",
    "st_nvi": "hZJCT-hMWYRIPsFoDw98i570e",
    "st_si": "76278108293211",
    "st_psi": "20260525144233468-113807304294-3261013373",
    "st_asi": "20260525144138157-119122913307-1562396536-vip.yzydtx.dcyd.fqdj-2",
    "st_pvi": "04990917919706",
}

# UNUSUAL_TYPE 中文映射（后续确认触发条件后再调整）
UNUSUAL_TYPE_MAP = {
    "001": "异常波动",
    "002": "严重异常波动",
}


def _parse_price(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_date(val) -> str:
    """截取日期部分 YYYY-MM-DD，空值返回空字符串"""
    if not val:
        return ""
    return str(val)[:10]


# ======================== 异动频率榜 ========================

def fetch_radar_rank_from_api(
    page_size: int = 200,
    page_no: int = 1,
    sort_key: int = 0,
    sort_dir: int = 0,
) -> Optional[Dict[str, Any]]:
    """从东方财富接口获取异动频率榜原始数据"""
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
        resp = requests.get(RADAR_RANK_API, params=params, headers=HEADERS, cookies=COOKIES, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("result") != 0:
            logger.warning(f"东方财富异动频率榜接口返回异常: {data.get('msg')}")
            return None
        return data
    except requests.RequestException as e:
        logger.error(f"请求异动频率榜失败: {e}")
        return None
    except ValueError as e:
        logger.error(f"解析异动频率榜JSON失败: {e}")
        return None


def transform_radar_rank(api_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """将东方财富API原始数据转换为前端所需格式"""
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


# ======================== 重点监控池 ========================

def fetch_monitor_pool_from_api() -> Optional[Dict[str, Any]]:
    """
    从东方财富接口获取重点监控证券数据（全部页）
    """
    all_data = []
    page_no = 1

    while True:
        params = {
            "pageNumber": page_no,
            "pageSize": "50",
            "sortTypes": "-1,-1",
            "sortColumns": "NOTICE_DATE,END_DATE",
            "source": "SECURITIES",
            "client": "APP",
            "reportName": "RPT_APP_UNUSUALBASIC",
            "columns": "SECUCODE,SECURITY_CODE,SECURITY_NAME_ABBR,UNUSUAL_TYPE,START_DATE,END_DATE,INFO_CODE,NOTICE_DATE,UNUSUAL_REASON,UNUSUAL_REASON_TYPE,MRAKET_TYPE,PREDICT_START_DATE,PREDICT_END_DATE,IS_HIS",
            "filter": '(UNUSUAL_TYPE="002")(IS_HIS="1")',
            "v": "05474366780167972",
        }
        try:
            resp = requests.get(MONITOR_POOL_API, params=params, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            body = resp.json()
            if not body.get("success"):
                logger.warning(f"重点监控池接口返回失败")
                break

            result = body.get("result") or {}
            page_data = result.get("data") or []
            all_data.extend(page_data)

            total_pages = result.get("pages", 1)
            if page_no >= total_pages:
                break
            page_no += 1

        except requests.RequestException as e:
            logger.error(f"请求重点监控池失败: {e}")
            return None
        except ValueError as e:
            logger.error(f"解析重点监控池JSON失败: {e}")
            return None

    return {"data": all_data, "total": len(all_data)}


def transform_monitor_pool(api_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    将重点监控池API数据转换为前端格式
    字段映射: SECURITY_CODE→code, SECURITY_NAME_ABBR→name,
             PREDICT_START_DATE~PREDICT_END_DATE→监控区间,
             UNUSUAL_TYPE→status
    """
    records = api_data.get("data") or []

    items = []
    for r in records:
        start_date = _parse_date(r.get("PREDICT_START_DATE"))
        end_date = _parse_date(r.get("PREDICT_END_DATE"))
        unusual_type = r.get("UNUSUAL_TYPE", "")
        status = UNUSUAL_TYPE_MAP.get(unusual_type, "异常波动")

        items.append({
            "code": r.get("SECURITY_CODE", ""),
            "name": r.get("SECURITY_NAME_ABBR", ""),
            "startDate": start_date,
            "endDate": end_date,
            "status": status,
        })

    return {
        "total": api_data.get("total", len(items)),
        "list": items,
    }
