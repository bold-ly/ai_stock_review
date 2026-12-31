"""
东方财富原生 API 封装（异步版）

替代 AKShare，直接调用东方财富 HTTP 接口获取行情、K线、资金流向数据。
全部函数为 async def，使用 httpx.AsyncClient + asyncio.Semaphore 实现并发控制。
"""
import asyncio
import logging
import math
import random
from typing import Dict, List, Optional, Set, Any

import httpx

logger = logging.getLogger(__name__)

# 隐藏 httpx/httpcore 的 HTTP 请求日志（太吵）
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0"
UT = "fa5fd1943c7b386f172d6893dbfba10b"

BASE_SPOT = "https://push2.eastmoney.com/webguest/api/qt/clist/get"
BASE_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
BASE_FUND_FLOW = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"

# 全局 AsyncClient（惰性初始化，连接复用）
_shared_client: Optional[httpx.AsyncClient] = None


_clients = {}

async def _get_shared_client() -> httpx.AsyncClient:
    """获取共享 AsyncClient（惰性初始化，按事件循环隔离）"""
    loop = asyncio.get_running_loop()
    if loop not in _clients or _clients[loop].is_closed:
        _clients[loop] = httpx.AsyncClient(
            headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
            timeout=httpx.Timeout(15.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
            trust_env=False,
        )
    return _clients[loop]


async def close_shared_client():
    """关闭共享 AsyncClient"""
    try:
        loop = asyncio.get_running_loop()
        client = _clients.pop(loop, None)
        if client and not client.is_closed:
            await client.aclose()
    except RuntimeError:
        pass


# ── 工具函数 ────────────────────────────────────────────────


def _safe_float(val, default: float = 0.0) -> float:
    if val is None or val == "-" or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _get_secid(code: str) -> str:
    code = str(code).strip()
    if code.startswith(("6", "90")):
        return f"1.{code}"
    return f"0.{code}"


async def _api_get(url: str, params: dict, timeout: float = 15.0) -> dict:
    """带重试的异步 API GET 请求（asyncio.wait_for 硬超时保护）"""
    client = await _get_shared_client()
    for attempt in range(3):
        try:
            if attempt > 0:
                await asyncio.sleep(1 + random.uniform(0, 1))
            # asyncio.wait_for 提供硬超时保护，避免 httpx 在网络层卡住不返回
            resp = await asyncio.wait_for(
                client.get(url, params=params, timeout=timeout),
                timeout=timeout + 5,
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("rc") == 0:
                return data
            logger.debug(f"API rc={data.get('rc')}, 重试 {attempt+1}/3")
        except asyncio.TimeoutError:
            logger.warning(f"API 请求硬超时 (attempt {attempt+1}/3): {url}")
        except Exception as e:
            logger.debug(f"API 请求失败 (attempt {attempt+1}/3): {e}")
            await asyncio.sleep(2 + attempt)
    return {}


# ── 全A股行情快照 ────────────────────────────────────────────


async def fetch_all_stocks_snapshot() -> Dict[str, dict]:
    """获取全A股行情快照（异步分页）"""
    base_params = {
        "pn": "1", "pz": "100", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",
        "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
        "fields": "f2,f3,f4,f6,f8,f12,f14,f15,f16,f17,f18,f20,f21,f62",
        "ut": UT,
    }

    data = await _api_get(BASE_SPOT, base_params)
    if not data:
        logger.error("获取全A股行情快照失败")
        return {}

    total = data.get("data", {}).get("total", 0)
    logger.info(f"全A股行情快照: 共 {total} 只，开始分页拉取...")

    result = {}

    def _collect(d):
        for s in d.get("data", {}).get("diff", []):
            code = str(s.get("f12", "")).strip()
            if not code or len(code) != 6:
                continue
            result[code] = {
                "name": str(s.get("f14", "")),
                "price": _safe_float(s.get("f2")),
                "changePct": _safe_float(s.get("f3")),
                "amount": _safe_float(s.get("f6")),
                "turnoverRate": _safe_float(s.get("f8")),
                "circulatingValue": _safe_float(s.get("f21") or s.get("f20")),
                "open": _safe_float(s.get("f17")),
                "preClose": _safe_float(s.get("f18")),
                "high": _safe_float(s.get("f15")),
                "low": _safe_float(s.get("f16")),
                "netMoneyFlow": _safe_float(s.get("f62")),
            }

    _collect(data)
    pages = (total + 99) // 100

    if pages > 1:
        sem = asyncio.Semaphore(10)

        async def _fetch_page(pn):
            p = dict(base_params)
            p["pn"] = str(pn)
            async with sem:
                return await _api_get(BASE_SPOT, p)

        tasks = [_fetch_page(pn) for pn in range(2, pages + 1)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for page_data in results:
            if page_data and not isinstance(page_data, Exception):
                _collect(page_data)

    logger.info(f"全A股行情快照: {len(result)} 只股票 ({pages} 页)")
    return result


# 全市场快照缓存（增加 TTL，避免盘中数据不更新）
_snapshot_cache: Optional[Dict[str, dict]] = None
_snapshot_cache_time: float = 0
_snapshot_locks: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}

def _get_snapshot_lock() -> asyncio.Lock:
    """
    获取全A股快照并发防击穿锁。
    按当前运行的事件循环（Event Loop）严格隔离与自愈，彻底杜绝跨 Loop / 跨线程死锁与状态污染。
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.get_event_loop()

    # 清理已关闭的历史 loop 引用，防止内存泄漏
    if len(_snapshot_locks) > 10:
        for closed_loop in [lp for lp in list(_snapshot_locks.keys()) if lp.is_closed()]:
            _snapshot_locks.pop(closed_loop, None)

    lock = _snapshot_locks.get(loop)
    if lock is None or (getattr(lock, "_loop", None) is not None and getattr(lock, "_loop", None) is not loop):
        lock = asyncio.Lock()
        _snapshot_locks[loop] = lock
    return lock

async def fetch_all_stocks_snapshot_cached(force_refresh: bool = False, ttl_seconds: int = 60) -> Dict[str, dict]:
    """
    拉取全A股行情快照（增加 TTL 缓存机制，多任务共享）。
    具备防缓存投毒与防击穿保护：如果实时拉取失败/为空，绝不覆盖已有缓存。
    """
    global _snapshot_cache, _snapshot_cache_time
    import time
    now = time.time()
    if not force_refresh and _snapshot_cache is not None and (now - _snapshot_cache_time) < ttl_seconds:
        logger.info(f"全A股快照命中缓存 (TTL: {ttl_seconds}s): {len(_snapshot_cache)} 只")
        return _snapshot_cache

    async with _get_snapshot_lock():
        now = time.time()
        if not force_refresh and _snapshot_cache is not None and (now - _snapshot_cache_time) < ttl_seconds:
            return _snapshot_cache

        new_snapshot = await fetch_all_stocks_snapshot()
        if new_snapshot:
            _snapshot_cache = new_snapshot
            _snapshot_cache_time = now
            logger.info(f"全A股行情快照已更新缓存: {len(_snapshot_cache)} 只")
        else:
            if _snapshot_cache:
                logger.warning(f"全A股行情快照拉取失败/为空，触发防御拦截，继续保留已有缓存 ({len(_snapshot_cache)} 只) 避免全盘归零")
            else:
                logger.error("全A股行情快照拉取失败且尚无历史缓存")
        return _snapshot_cache or {}


# ── 个股日K线 ────────────────────────────────────────────────


async def fetch_stock_kline(code: str, start_date: str, end_date: str) -> List[dict]:
    secid = _get_secid(code)
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f53,f57,f61",
        "klt": "101",
        "fqt": "1",
        "beg": start_date.replace("-", ""),
        "end": end_date.replace("-", ""),
        "lmt": "100",
        "ut": UT,
    }
    data = await _api_get(BASE_KLINE, params, timeout=10)
    if not data or not data.get("data"):
        return []

    raw = data["data"].get("klines", [])
    result = []
    for line in raw:
        if not line:
            continue
        parts = line.split(",")
        if len(parts) < 4:
            continue
        result.append({
            "date": parts[0],
            "close": _safe_float(parts[1]),
            "amount": _safe_float(parts[2]),
            "turnoverRate": _safe_float(parts[3]),
        })
    return result


async def fetch_stocks_kline_batch(
    codes: List[str], start_date: str, end_date: str, max_workers: int = 5,
) -> Dict[str, List[dict]]:
    """并发获取多只股票日K线"""
    result: Dict[str, List[dict]] = {}
    if not codes:
        return result

    logger.info(f"并发拉取 {len(codes)} 只股票日K线 (concurrency={max_workers})...")
    sem = asyncio.Semaphore(max_workers)

    async def _fetch_one(code):
        async with sem:
            klines = await fetch_stock_kline(code, start_date, end_date)
            return code, klines

    tasks = [_fetch_one(c) for c in codes]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, Exception):
            continue
        code, klines = item
        result[code] = klines

    logger.info(f"K线拉取完成: {len(result)}/{len(codes)}")
    return result


# ── 概念板块日K线 ────────────────────────────────────────────


async def fetch_board_kline(
    board_code: str, start_date: str, end_date: str
) -> List[dict]:
    """
    获取概念板块日K线数据

    参数:
        board_code: 板块代码，如 "BK0890"
        start_date: 开始日期 "YYYY-MM-DD"
        end_date: 结束日期 "YYYY-MM-DD"

    返回:
        [{"date": "2026-05-06", "open": 1234.56, "close": 1245.67,
          "high": 1250.00, "low": 1230.00, "volume": 123456789,
          "amount": 1234567890.0, "turnoverRate": 3.45}, ...]
    """
    secid = f"90.{board_code}"  # 90 = 概念板块
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f61",
        "klt": "101",       # 日线
        "fqt": "1",         # 前复权
        "beg": start_date.replace("-", ""),
        "end": end_date.replace("-", ""),
        "lmt": "100",
        "ut": UT,
    }
    data = await _api_get(BASE_KLINE, params, timeout=10)
    if not data or not data.get("data"):
        return []

    raw = data["data"].get("klines", [])
    result = []
    for line in raw:
        if not line:
            continue
        parts = line.split(",")
        if len(parts) < 8:
            continue
        result.append({
            "date": parts[0],
            "open": _safe_float(parts[1]),
            "close": _safe_float(parts[2]),
            "high": _safe_float(parts[3]),
            "low": _safe_float(parts[4]),
            "volume": _safe_float(parts[5]),
            "amount": _safe_float(parts[6]),
            "turnoverRate": _safe_float(parts[7]),
        })
    return result


async def fetch_board_kline_batch(
    board_codes: List[str],
    start_date: str,
    end_date: str,
    max_workers: int = 10,
    batch_timeout: float = 60.0,
) -> Dict[str, List[dict]]:
    """并发获取多个概念板块日K线（含总超时保护）"""
    result: Dict[str, List[dict]] = {}
    if not board_codes:
        return result

    logger.info(f"并发拉取 {len(board_codes)} 个板块日K线 (concurrency={max_workers}, timeout={batch_timeout}s)...")
    sem = asyncio.Semaphore(max_workers)
    completed = 0
    lock = asyncio.Lock()

    async def _fetch_one(board_code: str):
        nonlocal completed
        try:
            async with sem:
                klines = await fetch_board_kline(board_code, start_date, end_date)
            async with lock:
                completed += 1
                if klines:
                    result[board_code] = klines
                if completed % 50 == 0:
                    logger.info(f"  板块K线拉取进度: {completed}/{len(board_codes)}")
        except Exception as e:
            logger.warning(f"获取板块 {board_code} K线失败: {e}")
            async with lock:
                completed += 1

    tasks = [_fetch_one(c) for c in board_codes]
    try:
        # 总超时保护：避免任何单个请求卡住导致整个批次无限等待
        await asyncio.wait_for(
            asyncio.gather(*tasks, return_exceptions=True),
            timeout=batch_timeout,
        )
    except asyncio.TimeoutError:
        logger.warning(f"板块K线批量拉取总超时 ({batch_timeout}s)，返回已获取的 {len(result)}/{len(board_codes)} 个板块数据")
        return result

    logger.info(f"板块K线拉取完成: {len(result)}/{len(board_codes)}")
    return result


# ── 个股资金流向 ──────────────────────────────────────────────


async def fetch_stock_fund_flow(code: str) -> List[dict]:
    secid = _get_secid(code)
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52",
        "lmt": "100",
        "ut": UT,
    }
    data = await _api_get(BASE_FUND_FLOW, params, timeout=10)
    if not data or not data.get("data"):
        return []

    raw = data["data"].get("klines", [])
    result = []
    for line in raw:
        if not line:
            continue
        parts = line.split(",")
        if len(parts) < 2:
            continue
        result.append({
            "date": parts[0],
            "mainNetInflow": _safe_float(parts[1]),
        })
    return result


async def fetch_stocks_fund_flow_batch(
    codes: List[str], max_workers: int = 10,
) -> Dict[str, List[dict]]:
    """并发获取多只股票资金流向"""
    result: Dict[str, List[dict]] = {}
    if not codes:
        return result

    logger.info(f"并发拉取 {len(codes)} 只股票资金流向 (concurrency={max_workers})...")
    sem = asyncio.Semaphore(max_workers)

    async def _fetch_one(code):
        async with sem:
            flows = await fetch_stock_fund_flow(code)
            return code, flows

    tasks = [_fetch_one(c) for c in codes]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, Exception):
            continue
        code, flows = item
        result[code] = flows

    logger.info(f"资金流向拉取完成: {len(result)}/{len(codes)}")
    return result


# ── 概念板块实时行情 ────────────────────────────────────────────

BOARD_FLOW_CATEGORIES = {"industry": 2, "concept": 3, "region": 1}
BOARD_FLOW_PERIODS = {
    1: ("f3", ("f62", "f184", "f66", "f69", "f72", "f75", "f78", "f81", "f84", "f87"), "f204", "f205"),
    5: ("f109", tuple(f"f{i}" for i in range(164, 174)), "f257", "f258"),
    10: ("f160", tuple(f"f{i}" for i in range(174, 184)), "f260", "f261"),
}
BOARD_FLOW_METRICS = (
    "mainNet", "mainRatio", "superLargeNet", "superLargeRatio",
    "largeNet", "largeRatio", "mediumNet", "mediumRatio", "smallNet", "smallRatio",
)


def _optional_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


async def _fetch_board_pages(client: httpx.AsyncClient, params: dict, max_pages: int) -> dict:
    """Do not publish pages with duplicate codes, drifting totals or incomplete coverage."""
    items = {}
    expected = None
    for page in range(1, max_pages + 1):
        response = await asyncio.wait_for(client.get(BASE_SPOT, params={**params, "pn": page}), 1.8)
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data")
        if payload.get("rc") != 0 or not data or not isinstance(data.get("diff"), list):
            raise ValueError("板块分页响应缺少有效数据")
        total = data.get("total")
        if not isinstance(total, int) or total <= 0 or (expected is not None and expected != total):
            raise ValueError("板块分页总数无效或已变化")
        expected = total
        for row in data["diff"]:
            code = row.get("f12")
            if not code or code in items:
                raise ValueError("板块分页缺少代码或返回重复记录")
            items[code] = row
        if len(items) >= expected:
            if len(items) != expected:
                raise ValueError("板块分页条数超过声明总数")
            return {"total": expected, "items": list(items.values())}
        if not data["diff"]:
            break
        await asyncio.sleep(0.12)
    raise ValueError("板块分页覆盖不完整")


async def fetch_board_fund_ranking(client: httpx.AsyncClient, category: str, period: int) -> dict:
    """Fetch one independently publishable Eastmoney ranking, retaining missing fields."""
    change, flows, max_name, max_code = BOARD_FLOW_PERIODS[period]
    fields = ("f12", "f14", change, *flows, max_name, max_code,
              "f104", "f105", "f106", "f128", "f140")
    result = await _fetch_board_pages(client, {
        "pz": 100, "po": 1, "np": 1, "fltt": 2, "invt": 2, "fid": "f12",
        "fs": f"m:90+t:{BOARD_FLOW_CATEGORIES[category]}", "stat": period,
        "fields": ",".join(fields), "ut": UT,
    }, max_pages=15)
    rows = []
    for item in result["items"]:
        row = {
            "boardId": item["f12"], "name": item.get("f14"),
            "changePct": _optional_number(item.get(change)),
            "upCount": _optional_number(item.get("f104")),
            "downCount": _optional_number(item.get("f105")),
            "flatCountCandidate": _optional_number(item.get("f106")),
            "leaderName": item.get("f128"), "leaderCode": item.get("f140"),
            "maxInflowNameCandidate": item.get(max_name), "maxInflowCodeCandidate": item.get(max_code),
        }
        row.update({name: _optional_number(item.get(field)) for name, field in zip(BOARD_FLOW_METRICS, flows)})
        if not row["name"] or row["mainNet"] is None or row["changePct"] is None:
            raise ValueError("资金榜缺少主力净额、板块名称或涨幅")
        rows.append(row)
    rows.sort(key=lambda row: (-row["mainNet"], row["boardId"]))
    return {"total": result["total"], "items": rows}


async def fetch_leader_board_members(client: httpx.AsyncClient, board_code: str) -> dict:
    """Read all members of a selected board or signal incomplete coverage."""
    result = await _fetch_board_pages(client, {
        "pz": 100, "po": 1, "np": 1, "fltt": 2, "invt": 2, "fid": "f12",
        "fs": f"b:{board_code}+f:!50", "fields": "f12,f14,f2,f3,f6,f8,f21,f100",
        "ut": UT,
    }, max_pages=12)
    return {"total": result["total"], "items": [
        {"code": row["f12"], "name": row.get("f14"), "price": _optional_number(row.get("f2")),
         "changePct": _optional_number(row.get("f3")), "amount": _optional_number(row.get("f6")),
         "turnoverRate": _optional_number(row.get("f8")),
         "floatCap": _optional_number(row.get("f21")), "industry": row.get("f100")}
        for row in result["items"]
    ]}


async def fetch_concept_board_snapshot(
    sort_field: str = "f3", page: int = 1, page_size: int = 200,
    *, sector_monitor: bool = False, strict_quotes: bool = False,
) -> dict:
    """获取概念板块实时行情快照（异步分页）。"""
    preserve_missing = sector_monitor or strict_quotes
    FETCH_PZ = 100

    base_params = {
        "pn": "1", "pz": str(FETCH_PZ), "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": sort_field,
        "fs": "m:90+t:1+f:!50,m:90+t:2+f:!50,m:90+t:3+f:!50" if sector_monitor else "m:90+t:3+f:!50",
        "fields": "f2,f3,f4,f6,f8,f12,f14,f20,f62,f64,f65,f70,f71,f104,f105,f128,f136,f140,f207,f208,f222",
        "ut": UT,
    }

    async def fetch(params):
        if not sector_monitor:
            return await _api_get(BASE_SPOT, params, timeout=15)
        client = await _get_shared_client()
        response = await client.get(BASE_SPOT, params=params, timeout=2.0)
        response.raise_for_status()
        payload = response.json()
        return payload if payload.get("rc") == 0 else {}

    data = await fetch(base_params)
    if not data:
        logger.warning("获取概念板块行情快照失败")
        return {"items": [], "total": 0}

    total = data.get("data", {}).get("total", 0)
    logger.info(f"概念板块行情快照: 共 {total} 个板块，开始分页拉取...")

    all_items = []

    def _collect(d):
        for s in d.get("data", {}).get("diff", []):
            code = str(s.get("f12", "")).strip()
            name = str(s.get("f14", "")).strip()
            if not code:
                continue
            main_flow = _optional_number(s.get("f62")) if preserve_missing else _safe_float(s.get("f62"))
            all_items.append({
                "sectorCode": code, "sectorName": name,
                "changePct": _optional_number(s.get("f3")) if preserve_missing else _safe_float(s.get("f3")),
                "fiveDayChange": 0,
                "turnoverRate": _safe_float(s.get("f8")),
                "upCount": int(_safe_float(s.get("f104"))),
                "downCount": int(_safe_float(s.get("f105"))),
                "stockCount": 0,
                "leaderStock": str(s.get("f128", "")).strip(),
                "leaderCode": str(s.get("f140", "")).strip(),
                "leaderChange": _safe_float(s.get("f136")),
                "laggardStock": "".join(str(s.get("f207", "")).split()),
                "laggardCode": str(s.get("f208", "")).strip(),
                "laggardChange": _safe_float(s.get("f222")),
                "turnover": _optional_number(s.get("f6")) if preserve_missing else (_safe_float(s.get("f6")) or _safe_float(s.get("f4"))),
                "boardIndex": _optional_number(s.get("f2")),
                "mainNetFlow": main_flow / 100000000.0 if main_flow is not None else None,
                "mainInflow": (_safe_float(s.get("f64")) + _safe_float(s.get("f70"))) / 100000000.0,
                "mainOutflow": (_safe_float(s.get("f65")) + _safe_float(s.get("f71"))) / 100000000.0,
                "totalValue": _safe_float(s.get("f20")),
            })

    _collect(data)
    pages = (total + FETCH_PZ - 1) // FETCH_PZ

    if pages > 1:
        sem = asyncio.Semaphore(5)

        async def _fetch_page(pn):
            p = dict(base_params)
            p["pn"] = str(pn)
            async with sem:
                return await fetch(p)

        tasks = [_fetch_page(pn) for pn in range(2, pages + 1)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for page_data in results:
            if page_data and not isinstance(page_data, Exception):
                _collect(page_data)

    logger.info(f"概念板块行情快照: {len(all_items)} 条 ({pages} 页)")
    return {"items": all_items, "total": total}


async def fetch_board_multi_day() -> dict:
    """获取概念板块多日行情快照（合并今日/5日/10日）。
    分页统一使用稳定的板块代码 f12 排序，避免盘中涨跌幅变动导致翻页漂移漏项。
    """
    snapshot = await fetch_concept_board_snapshot(sort_field="f12")
    snapshot_items = snapshot.get("items", [])
    base_map = {s["sectorCode"]: s for s in snapshot_items}

    stat_configs = [
        ("1", "f12", "f12,f14,f2,f3,f6,f62,f64,f65,f70,f71,f104,f105,f128,f136,f140,f204,f205"),
        ("5", "f12", "f12,f2,f109,f164,f207,f208,f222"),
        ("10", "f12", "f12,f2,f160,f174,f260,f261"),
    ]

    multi_data = {}

    for stat, fid, fields in stat_configs:
        base_params = {
            "pn": "1", "pz": "100", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": fid, "fs": "m:90+t:3",
            "stat": stat, "fields": fields, "ut": UT,
        }
        data_page = await _api_get(BASE_SPOT, base_params, timeout=15)
        if not data_page:
            continue

        def _collect(d):
            for s in d.get("data", {}).get("diff", []):
                code = str(s.get("f12", "")).strip()
                if not code:
                    continue
                if code not in multi_data:
                    multi_data[code] = {}
                multi_data[code][stat] = s

        _collect(data_page)

        total_pages = (data_page.get("data", {}).get("total", 0) + 99) // 100
        if total_pages > 1:
            sem = asyncio.Semaphore(5)

            async def _fetch_page(pn):
                p = dict(base_params)
                p["pn"] = str(pn)
                async with sem:
                    return await _api_get(BASE_SPOT, p)

            tasks = [_fetch_page(pn) for pn in range(2, total_pages + 1)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for page in results:
                if page and not isinstance(page, Exception):
                    _collect(page)

    # 合并
    items = []
    for code, base in base_map.items():
        stat1 = multi_data.get(code, {}).get("1", {})
        stat5 = multi_data.get(code, {}).get("5", {})
        stat10 = multi_data.get(code, {}).get("10", {})

        leader_stock = base.get("leaderStock", "")
        leader_code = base.get("leaderCode", "")
        if not leader_stock:
            leader_stock = str(stat1.get("f204", "")).strip()
            leader_code = str(stat1.get("f205", "")).strip()

        # 当日涨幅最低的成分股。优先用无 stat 的快照，stat=5 只在快照没有名称时兜底。
        laggard_stock = base.get("laggardStock") or "".join(str(stat5.get("f207", "")).split())
        laggard_code = base.get("laggardCode") or str(stat5.get("f208", "")).strip()
        laggard_change = base.get("laggardChange")
        stat5_change = _safe_float(stat5.get("f222"))
        if not laggard_change and stat5_change:
            laggard_change = stat5_change

        main_inflow = (
            _safe_float(stat1.get("f64")) + _safe_float(stat1.get("f70"))
            if ("f64" in stat1 or "f70" in stat1)
            else _safe_float(base.get("mainInflow", 0)) * 100000000.0
        )
        main_outflow = (
            _safe_float(stat1.get("f65")) + _safe_float(stat1.get("f71"))
            if ("f65" in stat1 or "f71" in stat1)
            else _safe_float(base.get("mainOutflow", 0)) * 100000000.0
        )
        turnover = _safe_float(stat1.get("f6")) or _safe_float(base.get("turnover", 0))

        items.append({
            "sectorCode": code,
            "sectorName": base.get("sectorName", ""),
            "changePct": _safe_float(stat1.get("f3")) or base.get("changePct", 0),
            "fiveDayChange": _safe_float(stat5.get("f109")),
            "tenDayChange": _safe_float(stat10.get("f160")),
            "boardIndex": _safe_float(stat1.get("f2")) or base.get("boardIndex", 0),
            "upCount": base.get("upCount", 0),
            "downCount": base.get("downCount", 0),
            "limitUpCount": 0,
            "leaderStock": leader_stock,
            "leaderCode": leader_code,
            "leaderChange": base.get("leaderChange", 0),
            "laggardStock": laggard_stock,
            "laggardCode": laggard_code,
            "laggardChange": laggard_change,
            "netMoneyFlow": _safe_float(stat1.get("f62")),
            "archive_quote": (
                {"changePct": _optional_number(stat1.get("f3")),
                 "boardIndex": _optional_number(stat1.get("f2")),
                 "netMoneyFlow": _optional_number(stat1.get("f62")),
                 "turnover": _optional_number(stat1.get("f6"))}
                if stat1 else None
            ),
            "mainInflow": main_inflow,
            "mainOutflow": main_outflow,
            "turnover": turnover,
            "fiveDayFlow": _safe_float(stat5.get("f164")),
            "tenDayFlow": _safe_float(stat10.get("f174")),
            "stockCount": base.get("stockCount", 0),
        })

    items.sort(key=lambda x: x.get("changePct", 0), reverse=True)
    for i, item in enumerate(items):
        item["rank"] = i + 1

    logger.info(f"板块多日行情: {len(items)} 条 (合并完成)")
    return {"items": items, "total": len(items), "source_total": snapshot.get("total")}


async def fetch_board_constituent_stocks(
    board_code: str, *, sector_monitor: bool = False, preserve_none: bool = False
) -> dict:
    """获取概念板块成分股列表"""
    use_optional = sector_monitor or preserve_none
    params = {
        "pn": "1", "pz": "500", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",
        "fs": f"b:{board_code}+f:!50",
        "fields": "f2,f3,f8,f12,f14,f20,f21,f100,f102",
        "ut": UT,
    }
    if sector_monitor:
        client = await _get_shared_client()
        response = await client.get(BASE_SPOT, params=params, timeout=2.5)
        response.raise_for_status()
        payload = response.json()
        data = payload if payload.get("rc") == 0 else {}
    else:
        data = await _api_get(BASE_SPOT, params, timeout=15)
    payload = (data or {}).get("data")
    if not isinstance(payload, dict):
        return {"items": [], "total": None if sector_monitor else 0, "boardName": ""}

    total = payload.get("total") if sector_monitor else payload.get("total", 0)
    raw = payload.get("diff") or []

    items = []
    for s in raw:
        code = str(s.get("f12", "")).strip()
        name = str(s.get("f14", "")).strip()
        if not code or len(code) != 6:
            continue
        items.append({
            "code": code, "name": name,
            "latestPrice": _optional_number(s.get("f2")) if use_optional else _safe_float(s.get("f2")),
            "changePct": _optional_number(s.get("f3")) if use_optional else _safe_float(s.get("f3")),
            "turnoverRate": _optional_number(s.get("f8")) if use_optional else _safe_float(s.get("f8")),
            "circulatingMarketCap": _optional_number(s.get("f21")) if use_optional else _safe_float(s.get("f21")),
            "totalMarketCap": _optional_number(s.get("f20")) if use_optional else _safe_float(s.get("f20")),
            "industry": str(s.get("f100", "")).strip(),
            "region": str(s.get("f102", "")).strip(),
        })

    logger.info(f"板块成分股: {board_code} 共 {len(items)} 只")
    return {"items": items, "total": total, "boardName": ""}


async def fetch_board_constituent_stocks_once(
    board_code: str,
    *,
    timeout: float = 6.0,
    max_pages: int = 8,
    sem: Optional[asyncio.Semaphore] = None,
) -> dict:
    """
    单次无盲重试、受控并发翻页获取概念板块成分股（供带共享熔断冷却的服务层调用）。
    - 首屏与后续页共用传入信号量 sem，单页上限 100，最多翻 max_pages 页
    - 并发翻页使用 FIRST_EXCEPTION：任一页失败立即取消兄弟页并优先归因 RateLimitError
    - 保留真实 None 语义与上游 total 字段
    """
    from services.dark_pool_service import RateLimitError

    client = await _get_shared_client()

    async def _fetch_page(pn: int):
        params = {
            "pn": str(pn), "pz": "100", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": "f12",  # Intraday percentage changes can move rows across page boundaries.
            "fs": f"b:{board_code}+f:!50",
            "fields": "f2,f3,f8,f12,f14,f20,f21,f100,f102",
            "ut": UT,
        }
        if sem is not None:
            async with sem:
                response = await client.get(BASE_SPOT, params=params, timeout=timeout)
        else:
            response = await client.get(BASE_SPOT, params=params, timeout=timeout)

        if response.status_code in (429, 403):
            raise RateLimitError(f"HTTP {response.status_code}")
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or data.get("rc") != 0:
            rc = data.get("rc") if isinstance(data, dict) else None
            raise RuntimeError(f"EastMoney rc={rc}")
        payload = data.get("data")
        if not isinstance(payload, dict):
            return 0, []

        raw_total = payload.get("total")
        total = (
            int(raw_total)
            if isinstance(raw_total, (int, float)) and not isinstance(raw_total, bool)
            else None
        )
        raw = payload.get("diff") or []
        page_items = []
        for s in raw:
            if not isinstance(s, dict):
                continue
            code = str(s.get("f12", "")).strip()
            name = str(s.get("f14", "")).strip()
            if not code or len(code) != 6:
                continue
            page_items.append({
                "code": code,
                "name": name,
                "latestPrice": _optional_number(s.get("f2")),
                "changePct": _optional_number(s.get("f3")),
                "turnoverRate": _optional_number(s.get("f8")),
                "circulatingMarketCap": _optional_number(s.get("f21")),
                "totalMarketCap": _optional_number(s.get("f20")),
                "industry": str(s.get("f100", "") or "").strip(),
                "region": str(s.get("f102", "") or "").strip(),
            })
        return total, page_items

    total, first_items = await _fetch_page(1)
    page_limit = max(1, int(max_pages or 1))
    all_pages = [first_items]
    capped = False
    pages_fetched = 1

    if total is not None and total > 100:
        total_pages = (total + 99) // 100
        target_pages = min(total_pages, page_limit)
        capped = total_pages > page_limit
        if target_pages > 1:
            tasks = [asyncio.create_task(_fetch_page(pn)) for pn in range(2, target_pages + 1)]
            pending = set(tasks)
            try:
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
            finally:
                if pending:
                    for t in pending:
                        t.cancel()
                    await asyncio.gather(*pending, return_exceptions=True)

            # 限流错误优先归因，其次抛出最先出现的异常（整批拒绝，不返回半截结果）
            rate_err = None
            first_err = None
            for t in tasks:
                if t.cancelled() or not t.done():
                    continue
                exc = t.exception()
                if exc is not None:
                    if isinstance(exc, RateLimitError) and rate_err is None:
                        rate_err = exc
                    elif first_err is None:
                        first_err = exc
            if rate_err is not None:
                raise rate_err
            if first_err is not None:
                raise first_err

            for t in tasks:
                page_total, page_items = t.result()
                if page_total != total:
                    raise RuntimeError("EastMoney constituent total changed between pages")
                all_pages.append(page_items)
            pages_fetched = target_pages

    merged = []
    seen_codes = set()
    for page_items in all_pages:
        for item in page_items:
            c = item["code"]
            if c not in seen_codes:
                seen_codes.add(c)
                merged.append(item)

    logger.info(
        f"板块成分股(单次): {board_code} 共 {len(merged)} 只 "
        f"(total={total}, pages={pages_fetched}, capped={capped})"
    )
    return {
        "items": merged,
        "total": total,
        "boardName": "",
        "capped": capped,
        "pagesFetched": pages_fetched,
    }


async def fetch_all_boards_leader_laggard(
    board_items: list, max_workers: int = 10,
) -> dict:
    """并发获取所有板块的成分股，提取领涨/领跌股"""
    result: dict = {}
    codes = [item.get("sectorCode", "") for item in board_items if item.get("sectorCode")]
    total = len(codes)
    logger.info(f"开始并发拉取 {total} 个板块的成分股 (concurrency={max_workers})...")

    sem = asyncio.Semaphore(max_workers)
    completed = 0
    lock = asyncio.Lock()

    async def _fetch_one(board_code: str):
        nonlocal completed
        try:
            async with sem:
                data = await fetch_board_constituent_stocks(board_code)
            items = data.get("items", [])
            leader_stocks = []
            laggard_stocks = []
            if items:
                for s in items[:4]:
                    leader_stocks.append({
                        "code": s.get("code", ""), "name": s.get("name", ""),
                        "changePct": s.get("changePct", 0),
                    })
                for s in items[-4:]:
                    laggard_stocks.append({
                        "code": s.get("code", ""), "name": s.get("name", ""),
                        "changePct": s.get("changePct", 0),
                    })
            async with lock:
                completed += 1
                if completed % 50 == 0:
                    logger.info(f"  成分股拉取进度: {completed}/{total}")
            return board_code, {"leaderStocks": leader_stocks, "laggardStocks": laggard_stocks}
        except Exception as e:
            logger.warning(f"获取板块 {board_code} 成分股失败: {e}")
            async with lock:
                completed += 1
            return board_code, {"leaderStocks": [], "laggardStocks": []}

    tasks = [_fetch_one(code) for code in codes]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, Exception):
            continue
        code, stocks = item
        result[code] = stocks

    logger.info(f"成分股拉取完成: {len(result)}/{total} 个板块")
    return result


async def fetch_lhb_stock_set(start_date: str, end_date: str) -> Set[str]:
    """获取区间内龙虎榜上榜股票代码集合"""
    codes: Set[str] = set()
    try:
        params = {
            "pn": "1", "pz": "5000", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": "f3",
            "fs": "m:0+t+1+f:!40",
            "fields": "f12",
            "ut": UT,
        }
        data = await _api_get(BASE_SPOT, params)
        if data:
            for s in data.get("data", {}).get("diff", []):
                c = str(s.get("f12", "")).strip()
                if c and len(c) == 6:
                    codes.add(c)
        logger.info(f"龙虎榜上榜: {len(codes)} 只股票 ({start_date}~{end_date})")
    except Exception as e:
        logger.warning(f"获取龙虎榜数据失败: {e}")
    return codes


# ── 个股F10基本信息 ──────────────────────────────────────────

def _code_to_f10_market(code: str) -> str:
    """将6位股票代码转为F10接口所需格式：CODE.SH / CODE.SZ / CODE.BJ"""
    code = str(code).strip()
    if code.startswith(("4", "8", "92")):
        return f"{code}.BJ"
    if code.startswith(("6", "90")):
        return f"{code}.SH"
    return f"{code}.SZ"

F10_URL = "https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/PageAjax"


async def fetch_stock_profile(code: str) -> dict:
    """
    获取个股F10基本信息（东方财富数据源）

    参数:
        code: 6位股票代码

    返回:
        {code, name, mainBusiness, operatingScope}
    """
    f10_code = _code_to_f10_market(code)
    try:
        data = await _api_get(F10_URL, {"code": f10_code}, timeout=10)
        if not data:
            return {}
        jbzl_list = data.get("jbzl", [])
        if not jbzl_list:
            return {}
        jbzl = jbzl_list[0]
        return {
            "code": code,
            "name": jbzl.get("SECURITY_NAME_ABBR", ""),
            "mainBusiness": jbzl.get("ORG_PROFILE", ""),
            "operatingScope": jbzl.get("BUSINESS_SCOPE", ""),
        }
    except Exception as e:
        logger.warning(f"获取F10信息失败 ({code}): {e}")
        return {}


async def fetch_stock_profile_batch(codes: List[str], max_workers: int = 10) -> Dict[str, dict]:
    """
    批量获取个股F10基本信息

    参数:
        codes: 股票代码列表
        max_workers: 并发数

    返回:
        {code: {code, name, mainBusiness, operatingScope}, ...}
    """
    if not codes:
        return {}
    result: Dict[str, dict] = {}
    sem = asyncio.Semaphore(max_workers)
    completed = 0
    total = len(codes)
    lock = asyncio.Lock()

    async def _fetch_one(code: str):
        nonlocal completed
        async with sem:
            profile = await fetch_stock_profile(code)
        async with lock:
            completed += 1
            if completed % 20 == 0:
                logger.info(f"  F10批量进度: {completed}/{total}")
        if profile:
            return code, profile
        return code, {}

    tasks = [_fetch_one(c) for c in codes]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, Exception):
            continue
        code, profile = item
        if profile:
            result[code] = profile

    logger.info(f"F10批量完成: {len(result)}/{total}")
    return result


async def fetch_board_intraday_kline(board_code: str, date_str: str) -> List[dict]:
    """
    获取板块分时 K 线 (基于 trends2)
    :param board_code: 类似 "BK0475"
    :param date_str: 类似 "2026-07-09"
    """
    secid = f"90.{board_code}"
    params = {
        "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58",
        "secid": secid,
        "ndays": 1,
        "iscr": 0,
        "iscca": 0
    }
    url = "https://push2.eastmoney.com/api/qt/stock/trends2/get"
    data = await _api_get(url, params)
    
    if not data or not data.get("data") or not data["data"].get("trends"):
        return []
    
    pre_close = _safe_float(data["data"].get("prePrice", 0))
    bars = []
    
    for line in data["data"]["trends"]:
        parts = line.split(",")
        if len(parts) >= 8:
            dt_time = parts[0]
            if not dt_time.startswith(date_str):
                continue
            time_str = dt_time.split(" ")[1]
            close_price = _safe_float(parts[2])
            pct = 0.0
            if pre_close > 0:
                pct = (close_price - pre_close) / pre_close * 100
                
            bars.append({
                "time": time_str,
                "open": _safe_float(parts[1]),
                "close": close_price,
                "high": _safe_float(parts[3]),
                "low": _safe_float(parts[4]),
                "volume": _safe_float(parts[5]),
                "amount": _safe_float(parts[6]),
                "avg_price": _safe_float(parts[7]),
                "pct": pct
            })
    return bars


async def fetch_board_intraday_fund_flow(board_code: str, date_str: str) -> List[dict]:
    """
    获取板块分时资金流
    因接口防护，暂时返回空数组以防止后端报错崩溃，不影响涨幅等主要图表
    """
    return []


# ── 大盘主力资金流向（原生高可用接口）───────────────────────


async def fetch_market_fund_flow_realtime() -> Optional[Dict[str, Any]]:
    """
    获取全市场大盘实时主力资金流向（分钟级实时分时线）
    口径：主力净流入 = 超大单净流入 + 大单净流入
    
    返回:
        dict: 包含 main_net (亿元), super_large_net, large_net, mid_net, small_net, time 等
    """
    url = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
    params = {
        "lmt": "5",
        "klt": "1",
        "secid": "1.000001",
        "secid2": "0.399001",
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
        "ut": "b2884a393a59ad64002292a3e90d46a5",
    }
    try:
        data = await _api_get(url, params, timeout=10.0)
        if not data or not data.get("data") or not data["data"].get("klines"):
            return None
        
        klines = data["data"]["klines"]
        if not klines:
            return None
            
        latest = klines[-1].split(",")
        if len(latest) >= 6:
            main_net_yuan = _safe_float(latest[1])
            small_net_yuan = _safe_float(latest[2])
            mid_net_yuan = _safe_float(latest[3])
            large_net_yuan = _safe_float(latest[4])
            super_large_net_yuan = _safe_float(latest[5])
            
            return {
                "time": latest[0],
                "main_net": round(main_net_yuan / 1e8, 2),
                "super_large_net": round(super_large_net_yuan / 1e8, 2),
                "large_net": round(large_net_yuan / 1e8, 2),
                "mid_net": round(mid_net_yuan / 1e8, 2),
                "small_net": round(small_net_yuan / 1e8, 2),
                "data_source": "东方财富实时分时"
            }
    except Exception as e:
        logger.warning(f"获取实时大盘资金流失败: {e}")
    return None


async def fetch_market_fund_flow_history(days: int = 30) -> List[Dict[str, Any]]:
    """
    获取大盘历史日K资金流向数据
    
    返回:
        list: 每日资金流向列表（按日期正序排列）
    """
    url = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
    params = {
        "lmt": str(days),
        "klt": "101",
        "secid": "1.000001",
        "secid2": "0.399001",
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
        "ut": "b2884a393a59ad64002292a3e90d46a5",
    }
    try:
        data = await _api_get(url, params, timeout=12.0)
        if not data or not data.get("data") or not data["data"].get("klines"):
            return []
            
        result = []
        for item in data["data"]["klines"]:
            parts = item.split(",")
            if len(parts) >= 6:
                main_net_yuan = _safe_float(parts[1])
                small_net_yuan = _safe_float(parts[2])
                mid_net_yuan = _safe_float(parts[3])
                large_net_yuan = _safe_float(parts[4])
                super_large_net_yuan = _safe_float(parts[5])
                
                record = {
                    "date": parts[0],
                    "main_net": round(main_net_yuan / 1e8, 2),
                    "super_large_net": round(super_large_net_yuan / 1e8, 2),
                    "large_net": round(large_net_yuan / 1e8, 2),
                    "mid_net": round(mid_net_yuan / 1e8, 2),
                    "small_net": round(small_net_yuan / 1e8, 2),
                }
                if len(parts) >= 15:
                    record["sh_close"] = _safe_float(parts[11])
                    record["sh_change_pct"] = _safe_float(parts[12])
                    record["sz_close"] = _safe_float(parts[13])
                    record["sz_change_pct"] = _safe_float(parts[14])
                result.append(record)
        return result
    except Exception as e:
        logger.warning(f"获取历史大盘资金流失败: {e}")
        return []


async def fetch_all_sector_fund_flows() -> Dict[str, float]:
    """
    获取全量行业与概念板块主力净流入（单位：亿元）。
    覆盖 fs=m:90+t:2+f:!50 (行业) 与 m:90+t:3+f:!50 (概念)，共约 1050 个板块（全量分页拉取）。
    """
    base_params = {
        "pn": "1",
        "pz": "100",
        "po": "1",
        "np": "1",
        "fltt": "2",
        "invt": "2",
        "fid": "f62",
        "fs": "m:90+t:2+f:!50,m:90+t:3+f:!50",
        "fields": "f12,f14,f62",
        "ut": UT,
    }
    try:
        data = await _api_get(BASE_SPOT, base_params, timeout=12.0)
        if not data:
            return {}
        items = list(data.get("data", {}).get("diff", []))
        total = data.get("data", {}).get("total", 0)
        pages = (total + 99) // 100

        if pages > 1:
            sem = asyncio.Semaphore(5)
            async def _fetch_page(pn: int):
                p = dict(base_params)
                p["pn"] = str(pn)
                async with sem:
                    return await _api_get(BASE_SPOT, p, timeout=10.0)

            tasks = [_fetch_page(pn) for pn in range(2, pages + 1)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for page_res in results:
                if page_res and not isinstance(page_res, Exception):
                    items.extend(page_res.get("data", {}).get("diff", []))

        result = {}
        for item in items:
            name = str(item.get("f14", "")).strip()
            if name:
                result[name] = round(_safe_float(item.get("f62")) / 1e8, 2)
        logger.info(f"成功获取全量行业与概念板块资金流: {len(result)} 个板块")
        return result
    except Exception as e:
        logger.warning(f"获取全量行业与概念板块资金流失败: {e}")
        return {}

