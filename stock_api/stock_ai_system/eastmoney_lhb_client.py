"""
东方财富数据中心（datacenter-web.eastmoney.com）异步客户端 — 龙虎榜专题

设计约束：
1. 复用按事件循环隔离的 httpx.AsyncClient（trust_env=False），设置连接/读写/池等待超时。
2. 正确识别 datacenter 接口响应契约（success == True / code == 0 / result.data），
   严格区分“合法无数据 (empty)”与“网络/协议异常 (error)”。
3. 分页拉取受 asyncio.Semaphore 与总时间预算约束，避免无界并发。
4. 数值解析保留原始缺失为 None，严禁猜测单位或将缺失值转为 0。
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
)

_clients: Dict[asyncio.AbstractEventLoop, httpx.AsyncClient] = {}


def _get_client() -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    if len(_clients) > 8:
        for closed in [lp for lp in list(_clients.keys()) if lp.is_closed()]:
            _clients.pop(closed, None)
    client = _clients.get(loop)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            headers={
                "User-Agent": UA,
                "Referer": "https://data.eastmoney.com/stock/lhb.html",
            },
            timeout=httpx.Timeout(connect=3.5, read=10.0, write=5.0, pool=3.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            trust_env=False,
        )
        _clients[loop] = client
    return client


async def close_lhb_client() -> None:
    try:
        loop = asyncio.get_running_loop()
        client = _clients.pop(loop, None)
        if client and not client.is_closed:
            await client.aclose()
    except RuntimeError:
        pass


def opt_float(val: Any) -> Optional[float]:
    """安全转为 float，缺失或非有限数值返回 None。"""
    if val is None or val == "" or val == "-":
        return None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def opt_int(val: Any) -> Optional[int]:
    if val is None or val == "" or val == "-":
        return None
    try:
        f = float(val)
        return int(f) if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def normalize_date_str(val: Any) -> Optional[str]:
    """将 '2026-12-18 00:00:00' / '20261218' / date 转为 'YYYY-MM-DD'。"""
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if " " in s:
        s = s.split(" ", 1)[0]
    if "T" in s:
        s = s.split("T", 1)[0]
    s_clean = s.replace("/", "-")
    if len(s_clean) == 8 and s_clean.isdigit():
        return f"{s_clean[:4]}-{s_clean[4:6]}-{s_clean[6:8]}"
    if len(s_clean) >= 10 and s_clean[4] == "-" and s_clean[7] == "-":
        return s_clean[:10]
    return None


def normalize_market(code: str, raw_market: Any = None) -> str:
    c = str(code or "").strip()
    if c.startswith(("4", "8", "92")):
        return "BJ"
    if c.startswith(("688", "689")):
        return "KCB"
    if c.startswith("30"):
        return "CYB"
    if c.startswith(("6", "90")):
        return "SH"
    if c.startswith(("0", "2")):
        return "SZ"
    m = str(raw_market or "").upper()
    if m in ("SH", "SZ", "BJ"):
        return m
    return "OTHER"


async def datacenter_get(
    report_name: str,
    params: Dict[str, Any],
    *,
    timeout: float = 10.0,
    retries: int = 2,
) -> Dict[str, Any]:
    """
    请求东财 datacenter 单页接口。
    返回 {"status": "ok"|"empty"|"error", "data": list, "pages": int, "count": int, "error": str|None}
    """
    client = _get_client()
    req_params = {
        "reportName": report_name,
        "columns": "ALL",
        "source": "WEB",
        "client": "WEB",
        **params,
    }
    last_err: Optional[str] = None
    for attempt in range(retries):
        try:
            if attempt > 0:
                await asyncio.sleep(0.4 * attempt)
            resp = await asyncio.wait_for(
                client.get(DATACENTER_URL, params=req_params, timeout=timeout),
                timeout=timeout + 2.0,
            )
            if resp.status_code in (429, 403):
                last_err = f"HTTP {resp.status_code}"
                logger.warning(f"东财数据中心限流/拒绝 ({report_name}): {last_err}")
                if resp.status_code == 403:
                    break
                continue
            resp.raise_for_status()
            payload = resp.json()
            if not isinstance(payload, dict):
                last_err = "响应JSON非对象"
                continue

            code = payload.get("code")
            success = payload.get("success")
            result = payload.get("result")

            # 东财无数据时常返回 success=False, code=9201, result=None
            if code == 9201 and success is False and result is None:
                return {"status": "empty", "data": [], "pages": 0, "count": 0, "error": None}

            if not success or code != 0 or not isinstance(result, dict):
                last_err = f"业务返回异常 code={code}, msg={payload.get('message')}"
                continue

            rows = result.get("data")
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                last_err = "result.data 缺失或结构无效"
                continue
            pages = result.get("pages")
            count = result.get("count")
            if (type(pages) is not int or type(count) is not int or pages < 0
                or count < len(rows) or (rows and pages == 0)):
                last_err = "分页元数据无效"
                continue
            if not rows:
                if count or pages:
                    last_err = "数据页为空，但上游声明存在记录"
                    continue
                return {"status": "empty", "data": [], "pages": pages, "count": count, "error": None}
            return {"status": "ok", "data": rows, "pages": pages, "count": count, "error": None}
        except asyncio.TimeoutError:
            last_err = "请求超时"
        except (httpx.HTTPError, ValueError) as exc:
            last_err = str(exc)

    logger.warning(f"东财数据中心请求失败 ({report_name}): {last_err}")
    return {"status": "error", "data": [], "pages": 0, "count": 0, "error": last_err or "未知错误"}


async def datacenter_fetch_all_pages(
    report_name: str,
    base_params: Dict[str, Any],
    *,
    max_pages: int = 10,
    concurrency: int = 3,
    per_page_timeout: float = 10.0,
) -> Dict[str, Any]:
    """
    受控分页拉取东财 datacenter 数据集。
    若第一页成功但后续页部分失败，返回 status='partial'，不静默丢弃错误标记。
    """
    p1 = {**base_params, "pageNumber": "1"}
    first = await datacenter_get(report_name, p1, timeout=per_page_timeout)
    if first["status"] != "ok":
        return {**first, "pages_fetched": 0, "total_pages": first.get("pages", 0)}

    all_rows = list(first["data"])
    declared_pages = first["pages"]
    total_pages = min(declared_pages, max_pages)

    sem = asyncio.Semaphore(concurrency)

    async def _fetch_page(pn: int):
        async with sem:
            return await datacenter_get(
                report_name,
                {**base_params, "pageNumber": str(pn)},
                timeout=per_page_timeout,
            )

    tasks = [_fetch_page(pn) for pn in range(2, total_pages + 1)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    fetched_pages = 1
    for res in results:
        if (isinstance(res, dict) and res.get("status") == "ok"
            and res["count"] == first["count"] and res["pages"] == declared_pages):
            all_rows.extend(res["data"])
            fetched_pages += 1

    fingerprints = {json.dumps(row, sort_keys=True) for row in all_rows}
    complete = fetched_pages == declared_pages and len(all_rows) == len(fingerprints) == first["count"]
    return {
        "status": "ok" if complete else "partial",
        "data": all_rows,
        "count": first["count"],
        "pages_fetched": fetched_pages,
        "total_pages": declared_pages,
        "error": None if complete else "东财分页结果不完整",
    }


def _fmt_dash_date(d: str) -> str:
    s = str(d).strip().replace("/", "-")
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10]


async def fetch_lhb_detail_range(start_date: str, end_date: Optional[str] = None) -> Dict[str, Any]:
    s = _fmt_dash_date(start_date)
    e = _fmt_dash_date(end_date or start_date)
    flt = f"(TRADE_DATE='{s}')" if s == e else f"(TRADE_DATE>='{s}')(TRADE_DATE<='{e}')"
    return await datacenter_fetch_all_pages(
        "RPT_DAILYBILLBOARD_DETAILSNEW",
        {
            "sortColumns": "TRADE_DATE,SECURITY_CODE",
            "sortTypes": "-1,1",
            "pageSize": "500",
            "filter": flt,
        },
        max_pages=20,
        concurrency=3,
    )


async def fetch_lhb_stock_history(stock_code: str, page_size: int = 100) -> Dict[str, Any]:
    code = str(stock_code or "").strip().zfill(6)
    return await datacenter_get(
        "RPT_DAILYBILLBOARD_DETAILSNEW",
        {
            "sortColumns": "TRADE_DATE,TRADE_ID",
            "sortTypes": "-1,-1",
            "pageSize": str(page_size),
            "pageNumber": "1",
            "filter": f'(SECURITY_CODE="{code}")',
        },
    )


async def fetch_lhb_stock_seats(stock_code: str, trade_date: str) -> Dict[str, Any]:
    """并发拉取单只股票指定交易日买卖前五席位完整金额明细。"""
    code = str(stock_code or "").strip().zfill(6)
    dt_str = _fmt_dash_date(trade_date)
    flt = f"(TRADE_DATE='{dt_str}')(SECURITY_CODE=\"{code}\")"

    buy_task = datacenter_get(
        "RPT_BILLBOARD_DAILYDETAILSBUY",
        {"filter": flt, "pageNumber": "1", "pageSize": "100", "sortColumns": "BUY", "sortTypes": "-1"},
        timeout=8.0,
    )
    sell_task = datacenter_get(
        "RPT_BILLBOARD_DAILYDETAILSSELL",
        {"filter": flt, "pageNumber": "1", "pageSize": "100", "sortColumns": "SELL", "sortTypes": "-1"},
        timeout=8.0,
    )
    buy_res, sell_res = await asyncio.gather(buy_task, sell_task)

    for result in (buy_res, sell_res):
        if result["status"] == "ok" and len(result["data"]) != result["count"]:
            result["status"] = "error"
            result["error"] = "席位数据不完整"

    if buy_res["status"] == "error" and sell_res["status"] == "error":
        return {"status": "error", "buy": [], "sell": [], "error": buy_res.get("error") or sell_res.get("error")}
    if buy_res["status"] == "empty" and sell_res["status"] == "empty":
        return {"status": "empty", "buy": [], "sell": [], "error": None}
    status = "partial" if (buy_res["status"] == "error" or sell_res["status"] == "error") else "ok"
    return {
        "status": status,
        "buy": buy_res.get("data", []),
        "sell": sell_res.get("data", []),
        "error": buy_res.get("error") or sell_res.get("error"),
    }


async def fetch_jg_trade_details(start_date: str, end_date: Optional[str] = None) -> Dict[str, Any]:
    s = _fmt_dash_date(start_date)
    e = _fmt_dash_date(end_date or start_date)
    flt = f"(TRADE_DATE='{s}')" if s == e else f"(TRADE_DATE>='{s}')(TRADE_DATE<='{e}')"
    return await datacenter_fetch_all_pages(
        "RPT_ORGANIZATION_TRADE_DETAILS",
        {
            "sortColumns": "TRADE_DATE,NET_BUY_AMT,SECURITY_CODE",
            "sortTypes": "-1,-1,1",
            "pageSize": "500",
            "filter": flt,
        },
        max_pages=20,
        concurrency=3,
    )


async def fetch_active_yyb(start_date: str, end_date: Optional[str] = None) -> Dict[str, Any]:
    s = _fmt_dash_date(start_date)
    e = _fmt_dash_date(end_date or start_date)
    flt = f"(ONLIST_DATE='{s}')" if s == e else f"(ONLIST_DATE>='{s}')(ONLIST_DATE<='{e}')"
    return await datacenter_fetch_all_pages(
        "RPT_OPERATEDEPT_ACTIVE",
        {
            "sortColumns": "ONLIST_DATE,TOTAL_NETAMT,OPERATEDEPT_CODE",
            "sortTypes": "-1,-1,1",
            "pageSize": "500",
            "filter": flt,
        },
        max_pages=20,
        concurrency=3,
    )


async def fetch_stock_statistic_cycle(cycle_code: str = "01") -> Dict[str, Any]:
    return await datacenter_fetch_all_pages(
        "RPT_BILLBOARD_TRADEALL",
        {
            "sortColumns": "BILLBOARD_TIMES,LATEST_TDATE,SECURITY_CODE",
            "sortTypes": "-1,-1,1",
            "pageSize": "500",
            "filter": f'(STATISTICS_CYCLE="{cycle_code}")',
        },
        max_pages=10,
        concurrency=3,
    )


async def fetch_jg_seat_tracking_cycle(cycle_code: str = "01") -> Dict[str, Any]:
    return await datacenter_fetch_all_pages(
        "RPT_ORGANIZATION_SEATNEW",
        {
            "sortColumns": "ONLIST_TIMES,SECURITY_CODE",
            "sortTypes": "-1,1",
            "pageSize": "500",
            "filter": f'(STATISTICSCYCLE="{cycle_code}")',
        },
        max_pages=10,
        concurrency=3,
    )


async def fetch_yyb_return_ranking_cycle(cycle_code: str = "01") -> Dict[str, Any]:
    return await datacenter_fetch_all_pages(
        "RPT_RATEDEPT_RETURNT_RANKING",
        {
            "sortColumns": "TOTAL_BUYER_SALESTIMES_1DAY,OPERATEDEPT_CODE",
            "sortTypes": "-1,1",
            "pageSize": "500",
            "filter": f'(STATISTICSCYCLE="{cycle_code}")',
        },
        max_pages=5,
        concurrency=3,
    )
