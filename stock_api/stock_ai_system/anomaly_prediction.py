"""Read and publish Eastmoney's public severe-anomaly prediction reports."""
import asyncio
from datetime import date, datetime
import logging
import math
import re

import httpx

from core.cache_utils import SingleflightGroup
from services.dark_pool_service import CollectorGuard, RateLimitError
from stock_ai_system.trading_utils import get_latest_closed_trading_day, shanghai_now

logger = logging.getLogger(__name__)

PREDICTION_API = "https://dycalchis.eastmoney.com/price-anomaly/list"
HISTORY_API = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
PREDICTION_SOURCE = "eastmoney_price_anomaly_list"
HISTORY_SOURCE = "RPT_WATCH_UNUSUAL_FLUCTUATE"
PREDICTION_TAB = "severe_predictions"
HISTORY_TAB = "severe_prediction_history"
HISTORY_PAGE_SIZE = 200
MAX_HISTORY_PAGES = 100
PREDICTION_FILTERS = {
    (False, True): "all",
    (True, True): "rising",
    (False, False): "excludeBse",
    (True, False): "risingExcludeBse",
}
RULES = {
    1: "主板 10 日内 4 次同向异常",
    2: "创业板 10 日内 3 次同向异常",
    3: "科创板 10 日内 3 次同向异常",
    4: "10 日累计偏离达到 +100%",
    5: "10 日累计偏离达到 -50%",
    6: "30 日累计偏离达到 +200%",
    7: "30 日累计偏离达到 -70%",
    8: "北交所 10 日内 3 次同向异常",
    40: "10 日累计偏离达到 +150%",
    50: "10 日累计偏离达到 -60%",
    60: "30 日累计偏离达到 +300%",
    70: "30 日累计偏离达到 -75%",
}
PREDICTION_STATES = {0: "未触发", 1: "已触发", 2: "次日预警"}
_singleflight = SingleflightGroup()
_guards = {
    "current": CollectorGuard("anomaly_prediction", base_interval_min=15),
    "history": CollectorGuard("anomaly_prediction_history", base_interval_min=15),
}


def _date(value) -> str:
    text = str(value or "").strip()
    try:
        if re.fullmatch(r"[0-9]{8}", text):
            return datetime.strptime(text, "%Y%m%d").date().isoformat()
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError as exc:
        raise RuntimeError("异动预测缺少有效交易日") from exc


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _code(value) -> str:
    text = str(value or "").strip()
    if not re.fullmatch(r"[0-9]{6}", text):
        raise RuntimeError("异动预测存在无效证券代码")
    return text


def _is_bse(code: str, security: str = "") -> bool:
    return security.endswith(".BJ") or code.startswith(("92", "83", "87", "88", "43", "82"))


async def _get_json(client: httpx.AsyncClient, url: str, params: dict) -> dict:
    response = await client.get(url, params=params)
    if response.status_code in (403, 429):
        raise RateLimitError(f"HTTP {response.status_code}")
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("异动预测响应结构无效")
    return payload


def _prediction(row: dict, trade_date: str) -> dict:
    code = _code(row.get("c"))
    rule_code = int(row["e"])
    rule_key = rule_code * 10 if str(row.get("s")) == "6" and 4 <= rule_code <= 7 else rule_code
    rule = RULES.get(rule_key, f"东财规则 {rule_code}")
    days = row.get("d")
    deviation = _number(row.get("x"))
    target = _number(row.get("t"))
    state = int(row["o"])
    if state not in PREDICTION_STATES:
        raise RuntimeError("东财预测返回未知状态")
    return {
        "id": f"{trade_date}|{code}|{rule_key}|{days}|{deviation}|{target}|{state}",
        "tradeDate": trade_date,
        "code": code,
        "name": row.get("n") or code,
        "rule": rule,
        "ruleCode": rule_code,
        "predictionState": PREDICTION_STATES[state],
        "todayChange": _number(row.get("a")),
        "rangeDeviation": deviation,
        "triggerChange": target,
        "window": f"{days}日周期" if days is not None else None,
        "threshold": rule,
        "isBse": _is_bse(code),
    }


async def _fetch_variant(client: httpx.AsyncClient, rise_only: bool, include_bse: bool):
    # These are the fixed public guest parameters used by the Eastmoney H5 page.
    params = {
        "team": "h5", "product": "EastMoney", "client": "WAP", "version": "9001",
        "name": "WAP", "user": "12", "pageSize": 200,
        "riseOnly": int(rise_only), "showBJS": int(include_bse),
    }
    records = []
    trade_date = None
    pages = None
    page = 1
    while True:
        data = await _get_json(client, PREDICTION_API, {**params, "pageNo": page})
        if data.get("result") != 0:
            raise RuntimeError("东财当期预测返回失败")
        day = _date(data.get("date"))
        page_count = data.get("pages")
        rows = data.get("data")
        if rows is None and data.get("count") == 0:
            rows = []
        if (
            type(page_count) is not int or not 0 <= page_count <= 30
            or not isinstance(rows, list) or len(rows) != data.get("count")
            or ((page_count > 1 or page > 1) and not rows)
            or (trade_date is not None and (trade_date != day or pages != page_count))
        ):
            raise RuntimeError("当期预测分页不完整或交易日不一致")
        trade_date, pages = day, page_count
        records.extend(_prediction(row, day) for row in rows)
        if page >= pages:
            break
        page += 1
    if len({row["id"] for row in records}) != len(records):
        raise RuntimeError("当期预测分页包含重复规则记录")
    return trade_date, records


async def fetch_prediction_snapshot(client: httpx.AsyncClient) -> dict:
    views = {}
    trade_date = None
    for filters, name in PREDICTION_FILTERS.items():
        day, rows = await _fetch_variant(client, *filters)
        if trade_date is not None and day != trade_date:
            raise RuntimeError("当期预测筛选结果跨交易日")
        trade_date = day
        views[name] = rows
    cards = views.pop("all")
    return {
        "source": PREDICTION_SOURCE, "tradeDate": trade_date,
        "updateTime": shanghai_now().isoformat(sep=" ", timespec="seconds"),
        "total": len(cards), "cards": cards, "variants": views,
    }


def _archive_record(row: dict) -> dict:
    code = _code(row.get("SECURITY_CODE"))
    day = _date(row.get("TRADE_DATE"))
    security = str(row.get("SECUCODE") or code).upper()
    rule = str(row.get("UNUSUAL_TYPE") or "").strip()
    if (
        not rule or str(row.get("IS_HAPPEN")) not in ("0", "1")
        or str(row.get("IS_POSITIVE")) not in ("0", "1")
    ):
        raise RuntimeError("历史预测缺少有效规则、方向或状态")
    return {
        "id": f"{day}|{security}|{rule}", "tradeDate": day, "code": code,
        "name": row.get("SECURITY_NAME_ABBR") or code, "rule": rule,
        "todayChange": _number(row.get("CHANGE_RATE")),
        "rangeDeviation": _number(row.get("DEVUATION_VALUE")),
        "triggerChange": _number(row.get("CHANGE_RATE_TARGET")),
        "days": row.get("MAX_DAYS"),
        "predictionState": "已触发" if str(row["IS_HAPPEN"]) == "1" else "未触发",
        "isPositive": str(row.get("IS_POSITIVE")) == "1",
        "isBse": _is_bse(code, security),
    }


async def fetch_prediction_history(client: httpx.AsyncClient) -> dict:
    sort = "TRADE_DATE,SECUCODE,UNUSUAL_TYPE,MAX_DAYS,DEVUATION_VALUE,CHANGE_RATE_TARGET,IS_HAPPEN"
    params = {
        "reportName": HISTORY_SOURCE, "pageSize": HISTORY_PAGE_SIZE,
        "columns": "ALL", "source": "SECURITIES", "client": "APP",
        "sortColumns": sort, "sortTypes": "-1,1,1,1,1,1,1",
    }
    records = []
    total = pages = None
    page = 1
    while True:
        body = await _get_json(client, HISTORY_API, {**params, "pageNumber": page})
        result = body.get("result")
        if body.get("success") is not True or not isinstance(result, dict):
            raise RuntimeError("东财历史预测返回失败")
        count, page_count, rows = result.get("count"), result.get("pages"), result.get("data")
        if (
            type(count) is not int or count <= 0 or type(page_count) is not int
            or not 1 <= page_count <= MAX_HISTORY_PAGES
            or page_count != (count + HISTORY_PAGE_SIZE - 1) // HISTORY_PAGE_SIZE
            or (total is not None and (count != total or page_count != pages))
            or not isinstance(rows, list) or len(rows) != min(HISTORY_PAGE_SIZE, count - len(records))
        ):
            raise RuntimeError("历史预测分页总数或覆盖不一致")
        total, pages = count, page_count
        records.extend(_archive_record(row) for row in rows)
        if page >= pages:
            break
        page += 1
        await asyncio.sleep(0.20)
    if len({row["id"] for row in records}) != total:
        raise RuntimeError("历史预测包含重复规则记录")
    return {
        "source": HISTORY_SOURCE, "tradeDate": max(row["tradeDate"] for row in records),
        "updateTime": shanghai_now().isoformat(sep=" ", timespec="seconds"),
        "total": total, "pages": pages, "records": records,
    }


async def publish_prediction_history(db, client: httpx.AsyncClient) -> dict:
    data = await fetch_prediction_history(client)
    if not await db.save_anomaly_cache(data["tradeDate"], HISTORY_TAB, data):
        raise RuntimeError("历史预测快照保存失败")
    return data


async def _refresh_one(db, client, kind: str) -> None:
    guard = _guards[kind]
    if guard.is_cooling_down():
        return
    started = asyncio.get_running_loop().time()
    try:
        async with asyncio.timeout(24 if kind == "history" else 10):
            if kind == "history":
                latest = await db.get_anomaly_history_page(HISTORY_TAB)
                closed = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=15)
                if latest and latest.get("source") == HISTORY_SOURCE and latest.get("tradeDate", "") >= closed.isoformat():
                    return
                data = await publish_prediction_history(db, client)
            else:
                data = await fetch_prediction_snapshot(client)
                if not await db.save_anomaly_cache(data["tradeDate"], PREDICTION_TAB, data):
                    raise RuntimeError("当期预测快照保存失败")
        guard.record_success(asyncio.get_running_loop().time() - started)
        logger.info("东财严重异动 %s 已发布 %s，记录 %d", kind, data["tradeDate"], data["total"])
    except Exception as exc:
        guard.record_failure(exc)
        logger.warning("东财严重异动 %s 未发布，保留上版 (%s)", kind, type(exc).__name__)


async def refresh_anomaly_predictions(db) -> None:
    async def refresh():
        async with httpx.AsyncClient(
            trust_env=False, timeout=5,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://vipmoney.eastmoney.com/collect/watchstock/unusual.html"},
        ) as client:
            await asyncio.gather(_refresh_one(db, client, "current"), _refresh_one(db, client, "history"))

    await _singleflight.do("anomaly_predictions", refresh)
