"""
东方财富原生 API 封装（异步版）

替代 AKShare，直接调用东方财富 HTTP 接口获取行情、K线、资金流向数据。
全部函数为 async def，使用 httpx.AsyncClient + asyncio.Semaphore 实现并发控制。
"""
import asyncio
import logging
import random
from typing import Dict, List, Optional, Set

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
BASE_FFLOW_INTRADAY = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"

# 全局 AsyncClient（惰性初始化，连接复用）
_shared_client: Optional[httpx.AsyncClient] = None


async def _get_shared_client() -> httpx.AsyncClient:
    """获取共享 AsyncClient（惰性初始化）"""
    global _shared_client
    if _shared_client is None:
        _shared_client = httpx.AsyncClient(
            headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
            timeout=httpx.Timeout(15.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _shared_client


async def close_shared_client():
    """关闭共享 AsyncClient"""
    global _shared_client
    if _shared_client:
        await _shared_client.aclose()
        _shared_client = None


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
    if code.startswith(("6", "9")):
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
        "fields": "f2,f3,f6,f8,f12,f14,f20,f21,f62",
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
                "mainNetFlow": _safe_float(s.get("f62")),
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


# 全市场快照日缓存（多个定时任务共享，避免重复拉取）
_snapshot_cache: Optional[Dict[str, dict]] = None
_snapshot_cache_date: Optional[str] = None


async def fetch_all_stocks_snapshot_cached(force_refresh: bool = False) -> Dict[str, dict]:
    """
    拉取全A股行情快照（当日缓存，多任务共享）。
    同一交易日只拉取一次，避免 56 页 API 重复请求。
    """
    global _snapshot_cache, _snapshot_cache_date
    today = __import__('datetime').datetime.now().strftime("%Y-%m-%d")
    if not force_refresh and _snapshot_cache is not None and _snapshot_cache_date == today:
        logger.info(f"全A股快照命中日缓存: {len(_snapshot_cache)} 只")
        return _snapshot_cache
    _snapshot_cache = await fetch_all_stocks_snapshot()
    _snapshot_cache_date = today
    return _snapshot_cache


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


def _parse_intraday_time_label(raw: str) -> str:
    """'2026-07-03 09:31' / '09:31' -> '09:31'"""
    s = str(raw or "").strip()
    if " " in s:
        s = s.split(" ")[-1]
    return s[:5] if len(s) >= 5 else s


def _in_a_share_session(hhmm: str) -> bool:
    """9:25-11:30, 13:00-15:00"""
    try:
        h, m = map(int, hhmm.split(":")[:2])
        mins = h * 60 + m
    except (ValueError, TypeError):
        return False
    return (9 * 60 + 25 <= mins <= 11 * 60 + 30) or (13 * 60 <= mins <= 15 * 60)


def _filter_session_bars(bars: List[dict], time_key: str = "time") -> List[dict]:
    out = []
    for bar in bars:
        label = _parse_intraday_time_label(bar.get(time_key, ""))
        if label and _in_a_share_session(label):
            bar = dict(bar)
            bar["time"] = label
            out.append(bar)
    return out


async def fetch_board_intraday_kline(board_code: str, trade_date: str) -> List[dict]:
    """概念板块 1 分钟 K 线（支持历史交易日）"""
    if not board_code:
        return []
    day = trade_date.replace("-", "")
    params = {
        "secid": f"90.{board_code}",
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "klt": "1",
        "fqt": "1",
        "beg": day,
        "end": day,
        "lmt": "1000",
        "ut": UT,
    }
    data = await _api_get(BASE_KLINE, params, timeout=15)
    if not data or not data.get("data"):
        return []

    result = []
    for line in data["data"].get("klines", []) or []:
        if not line:
            continue
        parts = line.split(",")
        if len(parts) < 10:
            continue
        result.append({
            "time": parts[0],
            "open": _safe_float(parts[1]),
            "close": _safe_float(parts[2]),
            "high": _safe_float(parts[3]),
            "low": _safe_float(parts[4]),
            "volume": _safe_float(parts[5]),
            "amount": _safe_float(parts[6]),
            "pct": _safe_float(parts[8]) if len(parts) > 8 else 0,
        })
    return _filter_session_bars(result)


async def fetch_board_intraday_fund_flow(board_code: str, trade_date: str) -> List[dict]:
    """概念板块 1 分钟资金流（主力/大单等为累计值）"""
    if not board_code:
        return []
    day = trade_date.replace("-", "")
    base_params = {
        "secid": f"90.{board_code}",
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57",
        "klt": "1",
        "lmt": "1000",
        "ut": UT,
    }

    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    attempts = []
    if trade_date == today:
        attempts.append((BASE_FFLOW_INTRADAY, dict(base_params)))
    else:
        p = dict(base_params)
        p["beg"] = day
        p["end"] = day
        attempts.append((BASE_FFLOW_INTRADAY, p))
        attempts.append((
            "https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get",
            p,
        ))

    for url, params in attempts:
        data = await _api_get(url, params, timeout=15)
        if not data or not data.get("data"):
            continue
        raw = data["data"].get("klines", []) or []
        if not raw:
            continue
        result = []
        for line in raw:
            if not line:
                continue
            parts = line.split(",")
            if len(parts) < 6:
                continue
            result.append({
                "time": parts[0],
                "mainNet": _safe_float(parts[1]),
                "smallNet": _safe_float(parts[2]),
                "midNet": _safe_float(parts[3]),
                "bigNet": _safe_float(parts[4]),
                "superBigNet": _safe_float(parts[5]),
            })
        filtered = _filter_session_bars(result)
        if filtered:
            return filtered
    return []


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


async def fetch_concept_board_snapshot(
    sort_field: str = "f3", page: int = 1, page_size: int = 200,
) -> dict:
    """获取概念板块实时行情快照（异步分页）"""
    FETCH_PZ = 100

    base_params = {
        "pn": "1", "pz": str(FETCH_PZ), "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": sort_field,
        "fs": "m:90+t:3+f:!50",
        "fields": "f2,f3,f6,f8,f12,f14,f20,f62,f104,f105,f128,f136,f140",
        "ut": UT,
    }

    data = await _api_get(BASE_SPOT, base_params, timeout=15)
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
            all_items.append({
                "sectorCode": code, "sectorName": name,
                "changePct": _safe_float(s.get("f3")),
                "fiveDayChange": 0,
                "turnoverRate": _safe_float(s.get("f8")),
                "upCount": int(_safe_float(s.get("f104"))),
                "downCount": int(_safe_float(s.get("f105"))),
                "stockCount": 0,
                "leaderStock": str(s.get("f128", "")).strip(),
                "leaderCode": str(s.get("f140", "")).strip(),
                "leaderChange": _safe_float(s.get("f136")),
                "turnover": round(_safe_float(s.get("f6")) / 1e8, 2),
                "mainNetFlow": _safe_float(s.get("f62")) / 100000000.0,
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
                return await _api_get(BASE_SPOT, p)

        tasks = [_fetch_page(pn) for pn in range(2, pages + 1)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for page_data in results:
            if page_data and not isinstance(page_data, Exception):
                _collect(page_data)

    logger.info(f"概念板块行情快照: {len(all_items)} 条 ({pages} 页)")
    return {"items": all_items, "total": total}


async def fetch_board_multi_day() -> dict:
    """获取概念板块多日行情快照（合并今日/5日/10日）"""
    snapshot = await fetch_concept_board_snapshot()
    snapshot_items = snapshot.get("items", [])
    base_map = {s["sectorCode"]: s for s in snapshot_items}

    stat_configs = [
        ("1", "f3", "f12,f14,f2,f3,f62,f104,f105,f128,f136,f140,f204,f205"),
        ("5", "f109", "f12,f2,f109,f164,f257,f258"),
        ("10", "f160", "f12,f2,f160,f174,f260,f261"),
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
            "laggardStock": str(stat5.get("f257", "")).strip(),
            "laggardCode": str(stat5.get("f258", "")).strip(),
            "laggardChange": 0,
            "netMoneyFlow": _safe_float(stat1.get("f62")),
            "fiveDayFlow": _safe_float(stat5.get("f164")),
            "tenDayFlow": _safe_float(stat10.get("f174")),
            "turnover": float(base.get("turnover", 0) or 0),
            "stockCount": base.get("stockCount", 0),
        })

    items.sort(key=lambda x: x.get("changePct", 0), reverse=True)
    for i, item in enumerate(items):
        item["rank"] = i + 1

    logger.info(f"板块多日行情: {len(items)} 条 (合并完成)")
    return {"items": items, "total": len(items)}


def _parse_board_constituent_rows(raw: list) -> list:
    items = []
    for s in raw or []:
        code = str(s.get("f12", "")).strip()
        name = str(s.get("f14", "")).strip()
        if not code or len(code) != 6:
            continue
        items.append({
            "code": code, "name": name,
            "latestPrice": _safe_float(s.get("f2")),
            "changePct": _safe_float(s.get("f3")),
            "amount": _safe_float(s.get("f6")),
            "turnoverRate": _safe_float(s.get("f8")),
            "circulatingMarketCap": _safe_float(s.get("f21")),
            "totalMarketCap": _safe_float(s.get("f20")),
            "industry": str(s.get("f100", "")).strip(),
            "region": str(s.get("f102", "")).strip(),
        })
    return items


async def fetch_board_constituent_stocks(board_code: str) -> dict:
    """获取概念板块成分股列表（分页拉全量后再排序）"""
    page_size = 100
    items: list = []
    total = 0
    pn = 1

    while True:
        params = {
            "pn": str(pn), "pz": str(page_size), "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": "f3",
            "fs": f"b:{board_code}+f:!50",
            "fields": "f2,f3,f6,f8,f12,f14,f20,f21,f100,f102",
            "ut": UT,
        }
        data = await _api_get(BASE_SPOT, params, timeout=15)
        if not data:
            break

        total = int(data.get("data", {}).get("total", 0) or 0)
        raw = data.get("data", {}).get("diff", []) or []
        if not raw:
            break

        items.extend(_parse_board_constituent_rows(raw))
        if len(raw) < page_size or (total and len(items) >= total):
            break
        pn += 1

    items.sort(key=lambda x: x.get("changePct", 0), reverse=True)
    return {"items": items, "total": total or len(items), "boardName": ""}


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
                sorted_items = sorted(items, key=lambda x: x.get("changePct", 0), reverse=True)

                def _to_stock(s: dict) -> dict:
                    return {
                        "code": s.get("code", ""),
                        "name": s.get("name", ""),
                        "changePct": s.get("changePct", 0),
                    }

                up_items = [s for s in sorted_items if (s.get("changePct") or 0) > 0]
                down_items = sorted(
                    [s for s in sorted_items if (s.get("changePct") or 0) < 0],
                    key=lambda x: x.get("changePct", 0),
                )
                flat_items = [s for s in sorted_items if (s.get("changePct") or 0) == 0]

                if up_items:
                    leader_stocks = [_to_stock(s) for s in up_items[:4]]
                else:
                    leader_stocks = [_to_stock(s) for s in sorted_items[:4]]

                if down_items:
                    laggard_stocks = [_to_stock(s) for s in down_items[:4]]
                elif flat_items:
                    laggard_stocks = [_to_stock(s) for s in flat_items[:4]]
                else:
                    laggard_stocks = [_to_stock(s) for s in sorted_items[-4:]]

                leader_codes = {s["code"] for s in leader_stocks if s.get("code")}
                laggard_stocks = [
                    s for s in laggard_stocks
                    if s.get("code") not in leader_codes
                ]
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
    """将6位股票代码转为F10接口所需格式：CODE.SH / CODE.SZ"""
    code = str(code).strip()
    if code.startswith(("6", "9")):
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
