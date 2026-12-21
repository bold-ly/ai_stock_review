"""
个股资金流向排行服务（直连东方财富 zjlx 服务端排序分页）

遵循项目红线：
1. 不扫描 56 页全市场快照：使用 push2.eastmoney.com clist/get 原生服务端排序 (fid + po) 与分页；
   关键词检索走 searchapi.eastmoney.com/api/suggest/get + ulist.np/get 单次批量查询（<=20 股）。
2. 全链路异步 httpx.AsyncClient(trust_env=False) + 硬超时 + 25s 内存 TTL + Singleflight 单飞保护。
3. 失败保留最近有效缓存并标注 degraded=True，缺失字段保留 None（前端显示 —），绝不估算或造假。
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, time as clock_time
import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx

from stock_ai_system.trading_utils import is_a_share_session

logger = logging.getLogger(__name__)
SH_TZ = ZoneInfo("Asia/Shanghai")

EM_CLIST_URL = "https://push2.eastmoney.com/webguest/api/qt/clist/get"
EM_ULIST_URL = "https://push2.eastmoney.com/webguest/api/qt/ulist.np/get"
EM_ULIST_FALLBACK_URL = "https://push2delay.eastmoney.com/api/qt/ulist.np/get"
EM_SUGGEST_URL = "https://searchapi.eastmoney.com/api/suggest/get"

EM_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0"
    ),
    "Referer": "https://data.eastmoney.com/zjlx/detail.html",
    "Connection": "close",
}
EM_UT = "fa5fd1943c7b386f172d6893dbfba10b"

CACHE_TTL_SECONDS = 25.0
STALE_MAX_SECONDS = 600.0
CACHE_MAX_ENTRIES = 128
HTTP_TIMEOUT_SECONDS = 3.5

# 东财 zjlx 各周期字段映射: period -> {metric_key: field_id}
PERIOD_FIELDS: Dict[int, Dict[str, str]] = {
    1: {
        "changePct": "f3",
        "mainNet": "f62",
        "mainRatio": "f184",
        "superNet": "f66",
        "superRatio": "f69",
        "largeNet": "f72",
        "largeRatio": "f75",
        "mediumNet": "f78",
        "mediumRatio": "f81",
        "smallNet": "f84",
        "smallRatio": "f87",
    },
    3: {
        "changePct": "f127",
        "mainNet": "f267",
        "mainRatio": "f268",
        "superNet": "f269",
        "superRatio": "f270",
        "largeNet": "f271",
        "largeRatio": "f272",
        "mediumNet": "f273",
        "mediumRatio": "f274",
        "smallNet": "f275",
        "smallRatio": "f276",
    },
    5: {
        "changePct": "f109",
        "mainNet": "f164",
        "mainRatio": "f165",
        "superNet": "f166",
        "superRatio": "f167",
        "largeNet": "f168",
        "largeRatio": "f169",
        "mediumNet": "f170",
        "mediumRatio": "f171",
        "smallNet": "f172",
        "smallRatio": "f173",
    },
    10: {
        "changePct": "f160",
        "mainNet": "f174",
        "mainRatio": "f175",
        "superNet": "f176",
        "superRatio": "f177",
        "largeNet": "f178",
        "largeRatio": "f179",
        "mediumNet": "f180",
        "mediumRatio": "f181",
        "smallNet": "f182",
        "smallRatio": "f183",
    },
}

MARKET_FS: Dict[str, str] = {
    "all": "m:0+t:6+f:!2,m:0+t:80+f:!2,m:1+t:2+f:!2,m:1+t:23+f:!2,m:0+t:81+s:2048",
    "main": "m:0+t:6+f:!2,m:1+t:2+f:!2",
    "cyb": "m:0+t:80+f:!2",
    "kcb": "m:1+t:23+f:!2",
    "bj": "m:0+t:81+s:2048",
}

SORT_FIELD_KEYS = {
    "price",
    "changePct",
    "mainNet",
    "mainRatio",
    "superNet",
    "superRatio",
    "largeNet",
    "largeRatio",
    "mediumNet",
    "mediumRatio",
    "smallNet",
    "smallRatio",
}

_clients: Dict[asyncio.AbstractEventLoop, httpx.AsyncClient] = {}
_cache: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_inflight: Dict[str, asyncio.Task] = {}


def _get_client() -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    client = _clients.get(loop)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            headers=EM_HEADERS,
            timeout=httpx.Timeout(HTTP_TIMEOUT_SECONDS + 1.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=0),
            trust_env=False,
        )
        _clients[loop] = client
    return client


async def close_stock_flow_client() -> None:
    client = _clients.pop(asyncio.get_running_loop(), None)
    if client is not None:
        await client.aclose()


def _opt_float(val: Any) -> Optional[float]:
    if val is None or val == "-" or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _is_st_name(name: str) -> bool:
    upper = str(name or "").upper().replace(" ", "")
    return "ST" in upper or upper.startswith("*")


def _market_of_code(code: str) -> str:
    c = str(code or "").strip()
    if c.startswith(("4", "8", "92")):
        return "bj"
    if c.startswith(("688", "689")):
        return "kcb"
    if c.startswith("30"):
        return "cyb"
    return "main"


def _market_status_label(now: Optional[datetime] = None) -> str:
    dt = now or datetime.now(SH_TZ)
    if not is_a_share_session(dt.date()):
        return "休市"
    t = dt.time()
    if t < clock_time(9, 25):
        return "盘前"
    if clock_time(9, 25) <= t <= clock_time(11, 30) or clock_time(13, 0) <= t <= clock_time(15, 0):
        return "交易中"
    if clock_time(11, 30) < t < clock_time(13, 0):
        return "午间休市"
    return "已收盘"


def _normalize_row(raw: Dict[str, Any], period: int) -> Optional[Dict[str, Any]]:
    code = str(raw.get("f12") or "").strip()
    name = str(raw.get("f14") or "").strip()
    if not code or not name:
        return None
    spec = PERIOD_FIELDS[period]
    industry = str(raw.get("f100") or "").strip()
    if industry == "-":
        industry = ""
    return {
        "code": code,
        "name": name,
        "market": _market_of_code(code),
        "industry": industry or None,
        "isSt": _is_st_name(name),
        "price": _opt_float(raw.get("f2")),
        "changePct": _opt_float(raw.get(spec["changePct"])),
        "mainNet": _opt_float(raw.get(spec["mainNet"])),
        "mainRatio": _opt_float(raw.get(spec["mainRatio"])),
        "superNet": _opt_float(raw.get(spec["superNet"])),
        "superRatio": _opt_float(raw.get(spec["superRatio"])),
        "largeNet": _opt_float(raw.get(spec["largeNet"])),
        "largeRatio": _opt_float(raw.get(spec["largeRatio"])),
        "mediumNet": _opt_float(raw.get(spec["mediumNet"])),
        "mediumRatio": _opt_float(raw.get(spec["mediumRatio"])),
        "smallNet": _opt_float(raw.get(spec["smallNet"])),
        "smallRatio": _opt_float(raw.get(spec["smallRatio"])),
    }


def _fields_for_period(period: int) -> str:
    spec = PERIOD_FIELDS[period]
    ordered = [
        "f12",
        "f14",
        "f2",
        "f100",
        spec["changePct"],
        spec["mainNet"],
        spec["mainRatio"],
        spec["superNet"],
        spec["superRatio"],
        spec["largeNet"],
        spec["largeRatio"],
        spec["mediumNet"],
        spec["mediumRatio"],
        spec["smallNet"],
        spec["smallRatio"],
    ]
    return ",".join(ordered)


def _sort_fid(period: int, sort_by: str) -> str:
    if sort_by == "price":
        return "f2"
    spec = PERIOD_FIELDS[period]
    return spec.get(sort_by, spec["mainNet"])


def _read_cache(key: str, *, allow_stale: bool = False) -> Optional[Dict[str, Any]]:
    entry = _cache.get(key)
    if not entry:
        return None
    age = time.monotonic() - entry["ts"]
    limit = STALE_MAX_SECONDS if allow_stale else CACHE_TTL_SECONDS
    if age > limit:
        return None
    _cache.move_to_end(key)
    return entry["data"]


def _write_cache(key: str, data: Dict[str, Any]) -> None:
    now = time.monotonic()
    expired = [k for k, v in _cache.items() if (now - v["ts"]) > STALE_MAX_SECONDS]
    for k in expired:
        _cache.pop(k, None)
    _cache[key] = {"ts": now, "data": data}
    _cache.move_to_end(key)
    while len(_cache) > CACHE_MAX_ENTRIES:
        _cache.popitem(last=False)


async def _run_singleflight(key: str, coro_factory):
    fresh = _read_cache(key, allow_stale=False)
    if fresh is not None:
        return fresh

    task = _inflight.get(key)
    if task is None:
        task = asyncio.create_task(coro_factory())
        _inflight[key] = task

        def _cleanup(done: asyncio.Task) -> None:
            _inflight.pop(key, None)
            if not done.cancelled():
                done.exception()

        task.add_done_callback(_cleanup)

    try:
        result = await asyncio.shield(task)
        return result
    except Exception:
        stale = _read_cache(key, allow_stale=True)
        if stale is not None:
            return {**stale, "degraded": True, "notice": "上游行情源暂波动，当前保留最近一次有效快照"}
        raise


async def _fetch_clist_page(
    *,
    period: int,
    market: str,
    fid: str,
    po: int,
    page: int,
    page_size: int,
) -> Tuple[int, List[Dict[str, Any]]]:
    client = _get_client()
    params = {
        "pn": str(page),
        "pz": str(page_size),
        "po": str(po),
        "np": "1",
        "fltt": "2",
        "invt": "2",
        "fid": fid,
        "fs": MARKET_FS[market],
        "fields": _fields_for_period(period),
        "ut": EM_UT,
    }
    resp = await asyncio.wait_for(client.get(EM_CLIST_URL, params=params), timeout=HTTP_TIMEOUT_SECONDS)
    resp.raise_for_status()
    payload = resp.json()
    data = payload.get("data") or {}
    raw_list = data.get("diff") or []
    total = int(data.get("total") or 0)
    rows: List[Dict[str, Any]] = []
    for raw in raw_list:
        parsed = _normalize_row(raw, period)
        if parsed is not None:
            rows.append(parsed)
    return total, rows


async def _fetch_top_filtered(
    *,
    period: int,
    market: str,
    fid: str,
    po: int,
    exclude_st: bool,
    limit: int,
    direction_sign: Optional[int] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """拉取经 ST 与方向过滤后的前 N 条（最多拉取 2 页，严禁全市场翻页）。"""
    buffer_size = min(100, limit + (15 if exclude_st else 5))
    total, rows = await _fetch_clist_page(
        period=period,
        market=market,
        fid=fid,
        po=po,
        page=1,
        page_size=buffer_size,
    )
    filtered = _apply_row_filters(rows, exclude_st=exclude_st, direction_sign=direction_sign)
    if len(rows) >= buffer_size and len(filtered) < limit and total > buffer_size:
        _, extra = await _fetch_clist_page(
            period=period,
            market=market,
            fid=fid,
            po=po,
            page=2,
            page_size=buffer_size,
        )
        seen = {r["code"] for r in filtered}
        for r in _apply_row_filters(extra, exclude_st=exclude_st, direction_sign=direction_sign):
            if r["code"] not in seen:
                seen.add(r["code"])
                filtered.append(r)
    return total, filtered[:limit]


def _apply_row_filters(
    rows: List[Dict[str, Any]],
    *,
    exclude_st: bool,
    direction_sign: Optional[int] = None,
) -> List[Dict[str, Any]]:
    result = []
    for row in rows:
        if exclude_st and row["isSt"]:
            continue
        main_net = row.get("mainNet")
        if direction_sign == 1 and (main_net is None or main_net <= 0):
            continue
        if direction_sign == -1 and (main_net is None or main_net >= 0):
            continue
        result.append(row)
    return result


async def _fetch_by_keyword(
    *,
    keyword: str,
    period: int,
    market: str,
    exclude_st: bool,
    sort_by: str,
    sort_order: str,
) -> List[Dict[str, Any]]:
    """关键词检索：东财 suggest 接口解析 A 股代码 -> ulist.np/get 单次批量查资金流。"""
    client = _get_client()
    suggest_resp = await asyncio.wait_for(
        client.get(EM_SUGGEST_URL, params={"input": keyword.strip(), "type": "14", "count": "20"}),
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    suggest_resp.raise_for_status()
    suggest_data = (suggest_resp.json().get("QuotationCodeTable") or {}).get("Data") or []
    secids: List[str] = []
    seen_codes = set()
    for item in suggest_data:
        if item.get("Classify") != "AStock":
            continue
        code = str(item.get("Code") or "").strip()
        quote_id = str(item.get("QuoteID") or "").strip()
        if not code or not quote_id or code in seen_codes:
            continue
        if market != "all" and _market_of_code(code) != market:
            continue
        if exclude_st and _is_st_name(str(item.get("Name") or "")):
            continue
        seen_codes.add(code)
        secids.append(quote_id)
        if len(secids) >= 20:
            break

    if not secids:
        return []

    ulist_params = {
        "fltt": "2",
        "invt": "2",
        "secids": ",".join(secids),
        "fields": _fields_for_period(period),
        "ut": EM_UT,
    }
    try:
        ulist_resp = await asyncio.wait_for(
            client.get(EM_ULIST_URL, params=ulist_params),
            timeout=1.8,
        )
        ulist_resp.raise_for_status()
    except (httpx.TransportError, httpx.HTTPStatusError, asyncio.TimeoutError):
        ulist_resp = await asyncio.wait_for(
            client.get(EM_ULIST_FALLBACK_URL, params=ulist_params),
            timeout=2.0,
        )
        ulist_resp.raise_for_status()
    raw_list = (ulist_resp.json().get("data") or {}).get("diff") or []
    rows = [parsed for raw in raw_list if (parsed := _normalize_row(raw, period)) is not None]
    rows = _apply_row_filters(rows, exclude_st=exclude_st, direction_sign=None)
    return _sort_rows(rows, sort_by, sort_order)


def _sort_rows(rows, sort_by, sort_order):
    reverse = sort_order != "asc"
    non_null = [r for r in rows if r.get(sort_by) is not None]
    nulls = [r for r in rows if r.get(sort_by) is None]
    non_null.sort(key=lambda r: float(r[sort_by]), reverse=reverse)
    return non_null + nulls


async def get_stock_flow_overview(
    *,
    period: int = 1,
    market: str = "all",
    exclude_st: bool = True,
    top_n: int = 20,
    inflow_sort: str = "net",
    outflow_sort: str = "net",
) -> Dict[str, Any]:
    """获取主力净流入与主力净流出双榜 Top N（支持今日/3日/5日/10日及按净额/净占比排序）。"""
    if period not in PERIOD_FIELDS:
        raise ValueError("不支持的统计周期")
    if market not in MARKET_FS:
        raise ValueError("不支持的市场范围")

    in_field = "mainRatio" if inflow_sort == "ratio" else "mainNet"
    out_field = "mainRatio" if outflow_sort == "ratio" else "mainNet"
    cache_key = f"overview:{period}:{market}:{int(exclude_st)}:{top_n}:{in_field}:{out_field}"

    async def _compute() -> Dict[str, Any]:
        in_fid = _sort_fid(period, in_field)
        out_fid = _sort_fid(period, out_field)
        (total_in, inflow_list), (total_out, outflow_list) = await asyncio.gather(
            _fetch_top_filtered(
                period=period,
                market=market,
                fid=in_fid,
                po=1,
                exclude_st=exclude_st,
                limit=top_n,
                direction_sign=1,
            ),
            _fetch_top_filtered(
                period=period,
                market=market,
                fid=out_fid,
                po=0,
                exclude_st=exclude_st,
                limit=top_n,
                direction_sign=-1,
            ),
        )
        now = datetime.now(SH_TZ)
        inflow_ranked = [{**r, "rank": idx + 1} for idx, r in enumerate(inflow_list)]
        outflow_ranked = [{**r, "rank": idx + 1} for idx, r in enumerate(outflow_list)]

        payload = {
            "period": period,
            "market": market,
            "excludeSt": exclude_st,
            "topN": top_n,
            "inflowSort": inflow_sort,
            "outflowSort": outflow_sort,
            "marketTotal": max(total_in, total_out),
            "marketStatus": _market_status_label(now),
            "source": "东方财富",
            "updatedAt": now.isoformat(timespec="seconds"),
            "degraded": False,
            "notice": None,
            "summary": {
                "topInflow": inflow_ranked[0] if inflow_ranked else None,
                "topOutflow": outflow_ranked[0] if outflow_ranked else None,
                "inflowSampleSum": round(sum(r["mainNet"] for r in inflow_ranked if r["mainNet"] is not None), 2),
                "outflowSampleSum": round(sum(r["mainNet"] for r in outflow_ranked if r["mainNet"] is not None), 2),
            },
            "inflowList": inflow_ranked,
            "outflowList": outflow_ranked,
        }
        _write_cache(cache_key, payload)
        return payload

    return await _run_singleflight(cache_key, _compute)


async def get_stock_flow_ranking(
    *,
    direction: str = "inflow",
    period: int = 1,
    market: str = "all",
    exclude_st: bool = True,
    sort_by: str = "mainNet",
    sort_order: str = "desc",
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    """获取个股资金流向全字段分页排行榜，或按关键词检索指定个股。"""
    if period not in PERIOD_FIELDS:
        raise ValueError("不支持的统计周期")
    if market not in MARKET_FS:
        raise ValueError("不支持的市场范围")
    if sort_by not in SORT_FIELD_KEYS:
        raise ValueError("不支持的排序字段")

    clean_kw = str(keyword or "").strip()
    cache_key = (
        f"ranking:{direction}:{period}:{market}:{int(exclude_st)}:"
        f"{sort_by}:{sort_order}:{clean_kw.lower()}:{page}:{page_size}"
    )

    async def _compute() -> Dict[str, Any]:
        now = datetime.now(SH_TZ)
        if clean_kw:
            matched = await _fetch_by_keyword(
                keyword=clean_kw,
                period=period,
                market=market,
                exclude_st=exclude_st,
                sort_by=sort_by,
                sort_order=sort_order,
            )
            ranked = [{**r, "rank": idx + 1} for idx, r in enumerate(matched)]
            payload = {
                "mode": "search",
                "direction": direction,
                "period": period,
                "market": market,
                "excludeSt": exclude_st,
                "sortBy": sort_by,
                "sortOrder": sort_order,
                "keyword": clean_kw,
                "page": 1,
                "pageSize": page_size,
                "total": len(ranked),
                "marketStatus": _market_status_label(now),
                "source": "东方财富",
                "updatedAt": now.isoformat(timespec="seconds"),
                "degraded": False,
                "notice": None,
                "items": ranked,
            }
            _write_cache(cache_key, payload)
            return payload

        fid = _sort_fid(period, sort_by)
        po = 1 if sort_order == "desc" else 0

        total, rows = await _fetch_clist_page(
            period=period,
            market=market,
            fid=fid,
            po=po,
            page=page,
            page_size=page_size,
        )
        filtered = _apply_row_filters(rows, exclude_st=exclude_st, direction_sign=None)
        offset = (page - 1) * page_size
        ranked = [{**r, "rank": offset + idx + 1} for idx, r in enumerate(filtered)]

        payload = {
            "mode": "ranking",
            "direction": direction,
            "period": period,
            "market": market,
            "excludeSt": exclude_st,
            "sortBy": sort_by,
            "sortOrder": sort_order,
            "keyword": "",
            "page": page,
            "pageSize": page_size,
            "total": total,
            "marketStatus": _market_status_label(now),
            "source": "东方财富",
            "updatedAt": now.isoformat(timespec="seconds"),
            "degraded": False,
            "notice": None,
            "items": ranked,
        }
        _write_cache(cache_key, payload)
        return payload

    return await _run_singleflight(cache_key, _compute)
