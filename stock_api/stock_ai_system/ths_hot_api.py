import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

import httpx

logger = logging.getLogger(__name__)

THS_STOCK_URL = "https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock"
THS_PLATE_URL = "https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/plate"
THS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://eq.10jqka.com.cn/",
    "Origin": "https://eq.10jqka.com.cn",
}
_HTTP_TIMEOUT = httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _is_ths_ok(payload: Any) -> bool:
    if not isinstance(payload, dict):
        return False
    status = payload.get("status_code", payload.get("code", 0))
    return _safe_int(status, -1) == 0 and isinstance(payload.get("data"), dict)


def parse_ths_hot_stocks(
    payload: Optional[Dict[str, Any]],
    query_type: str,
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """解析同花顺热股 JSON 为入库记录列表。"""
    if not _is_ths_ok(payload):
        return []
    stock_list = (payload.get("data") or {}).get("stock_list") or []
    if not isinstance(stock_list, list):
        return []

    current_time = now or datetime.now()
    trade_date = current_time.date()
    parsed: List[Dict[str, Any]] = []
    for item in stock_list:
        if not isinstance(item, dict):
            continue
        tags: List[str] = []
        tag_info = item.get("tag")
        if isinstance(tag_info, dict):
            if tag_info.get("popularity_tag"):
                tags.append(str(tag_info["popularity_tag"]))
            concept_tags = tag_info.get("concept_tag")
            if isinstance(concept_tags, list):
                tags.extend(str(t) for t in concept_tags if t)

        analyse_title = str(item.get("analyse_title") or "").strip()
        analyse = str(item.get("analyse") or "").strip()
        reason = analyse_title
        if analyse:
            reason = f"{reason}\n{analyse}" if reason else analyse

        heat_val = _safe_float(item.get("rate"), 0.0) / 10000.0 if item.get("rate") else 0.0
        code = str(item.get("code") or "").strip()
        name = str(item.get("name") or "").strip()
        if not code:
            continue

        parsed.append({
            "trade_date": trade_date,
            "update_time": current_time,
            "type": query_type,
            "rank": _safe_int(item.get("order"), 0),
            "code": code,
            "name": name,
            "tags": tags,
            "reason": reason,
            "change_rate": _safe_float(item.get("rise_and_fall"), 0.0),
            "heat": heat_val,
            "raw": item,
        })
    return parsed


def parse_ths_hot_plates(
    payload: Optional[Dict[str, Any]],
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """解析同花顺热门概念板块 JSON 为入库记录列表。"""
    if not _is_ths_ok(payload):
        return []
    plate_list = (payload.get("data") or {}).get("plate_list") or []
    if not isinstance(plate_list, list):
        return []

    current_time = now or datetime.now()
    trade_date = current_time.date()
    parsed: List[Dict[str, Any]] = []
    for item in plate_list:
        if not isinstance(item, dict):
            continue
        tags: List[str] = []
        if item.get("hot_tag"):
            tags.append(str(item["hot_tag"]))
        if item.get("tag"):
            tags.append(str(item["tag"]))

        etf_info = ""
        if item.get("etf_name"):
            etf_info = str(item["etf_name"])
            if item.get("etf_rise_and_fall") not in (None, ""):
                chg = _safe_float(item["etf_rise_and_fall"], 0.0)
                sign = "+" if chg > 0 else ""
                etf_info += f" {sign}{chg:.2f}%"

        heat_val = _safe_float(item.get("rate"), 0.0) / 10000.0 if item.get("rate") else 0.0
        code = str(item.get("code") or "").strip()
        name = str(item.get("name") or "").strip()
        if not code:
            continue

        parsed.append({
            "trade_date": trade_date,
            "update_time": current_time,
            "rank": _safe_int(item.get("order"), 0),
            "code": code,
            "name": name,
            "tags": tags,
            "etf_info": etf_info,
            "change_rate": _safe_float(item.get("rise_and_fall"), 0.0),
            "heat": heat_val,
            "raw": item,
        })
    return parsed


class THSHotCrawler:
    """同花顺热股及热门板块异步 HTTP 客户端（纯 httpx，无需浏览器内核）。"""

    def __init__(self, db_manager):
        self.db = db_manager

    @staticmethod
    async def _fetch_json(
        client: httpx.AsyncClient,
        url: str,
        params: Dict[str, str],
        label: str,
    ) -> Optional[Dict[str, Any]]:
        try:
            resp = await client.get(url, params=params, headers=THS_HEADERS)
            resp.raise_for_status()
            payload = resp.json()
            if not _is_ths_ok(payload):
                logger.warning("同花顺%s接口返回异常状态: %s", label, str(payload)[:200])
                return None
            return payload
        except Exception as exc:
            logger.error("请求同花顺%s接口失败: %s", label, exc or type(exc).__name__)
            return None

    async def fetch_and_save_all(self, client: Optional[httpx.AsyncClient] = None) -> bool:
        """一次复用连接并发抓取 hour/day 热股与 concept 热门板块，避免板块重复抓取。"""
        logger.info("开始通过 httpx 抓取同花顺热点数据 (hour + day + plate)...")
        owns_client = client is None
        if owns_client:
            client = httpx.AsyncClient(
                timeout=_HTTP_TIMEOUT,
                trust_env=False,
                headers=THS_HEADERS,
            )

        try:
            hour_payload, day_payload, plate_payload = await asyncio.gather(
                self._fetch_json(
                    client,
                    THS_STOCK_URL,
                    {"stock_type": "a", "type": "hour", "list_type": "normal"},
                    "1小时热股",
                ),
                self._fetch_json(
                    client,
                    THS_STOCK_URL,
                    {"stock_type": "a", "type": "day", "list_type": "normal"},
                    "24小时热股",
                ),
                self._fetch_json(
                    client,
                    THS_PLATE_URL,
                    {"type": "concept"},
                    "热门概念板块",
                ),
            )
        finally:
            if owns_client:
                await client.aclose()

        now = datetime.now()
        success = True

        for query_type, payload in (("hour", hour_payload), ("day", day_payload)):
            parsed_stocks = parse_ths_hot_stocks(payload, query_type=query_type, now=now)
            if parsed_stocks:
                await self.db.save_ths_hot_stocks(parsed_stocks)
                logger.info("保存了 %d 条同花顺热股数据 (type=%s)", len(parsed_stocks), query_type)
            else:
                logger.warning("未获取到有效同花顺热股数据 (type=%s)", query_type)
                success = False

        parsed_plates = parse_ths_hot_plates(plate_payload, now=now)
        if parsed_plates:
            await self.db.save_ths_hot_sectors(parsed_plates)
            logger.info("保存了 %d 条同花顺板块数据", len(parsed_plates))
        else:
            logger.warning("未获取到有效同花顺板块数据")
            success = False

        return success

    async def fetch_and_save_data(
        self,
        query_type: str = "hour",
        include_plate: bool = True,
        client: Optional[httpx.AsyncClient] = None,
    ) -> bool:
        """
        抓取并保存指定周期的热股（以及可选的板块数据）。
        保留向后兼容签名，内部纯异步 httpx 请求。
        """
        logger.info("开始通过 httpx 抓取同花顺热点数据 (type=%s)...", query_type)
        owns_client = client is None
        if owns_client:
            client = httpx.AsyncClient(
                timeout=_HTTP_TIMEOUT,
                trust_env=False,
                headers=THS_HEADERS,
            )

        try:
            tasks = [
                self._fetch_json(
                    client,
                    THS_STOCK_URL,
                    {"stock_type": "a", "type": query_type, "list_type": "normal"},
                    f"{query_type}热股",
                )
            ]
            if include_plate:
                tasks.append(
                    self._fetch_json(
                        client,
                        THS_PLATE_URL,
                        {"type": "concept"},
                        "热门概念板块",
                    )
                )
            results = await asyncio.gather(*tasks)
        finally:
            if owns_client:
                await client.aclose()

        now = datetime.now()
        success = True
        stock_payload = results[0]
        parsed_stocks = parse_ths_hot_stocks(stock_payload, query_type=query_type, now=now)
        if parsed_stocks:
            await self.db.save_ths_hot_stocks(parsed_stocks)
            logger.info("保存了 %d 条同花顺热股数据 (type=%s)", len(parsed_stocks), query_type)
        else:
            logger.warning("未获取到有效同花顺热股数据 (type=%s)", query_type)
            success = False

        if include_plate:
            plate_payload = results[1]
            parsed_plates = parse_ths_hot_plates(plate_payload, now=now)
            if parsed_plates:
                await self.db.save_ths_hot_sectors(parsed_plates)
                logger.info("保存了 %d 条同花顺板块数据", len(parsed_plates))
            else:
                logger.warning("未获取到有效同花顺板块数据")
                success = False

        return success
