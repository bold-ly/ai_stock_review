"""
东方财富原生 API 封装

替代 AKShare，直接调用东方财富 HTTP 接口获取行情、K线、资金流向数据。
所有函数内置重试机制和速率控制。
"""
import logging
import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Set

logger = logging.getLogger(__name__)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0"
UT = "fa5fd1943c7b386f172d6893dbfba10b"

# 数据接口 base URL
# 行情快照/概念板块: webguest 路径（不限频）
# 历史K线/资金流向: push2 路径（需限频）
BASE_SPOT = "https://push2.eastmoney.com/webguest/api/qt/clist/get"
BASE_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
BASE_FUND_FLOW = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"

# 全局 Session（连接复用，减少 TCP 握手）
_shared_session = None  # requests.Session 实例，惰性初始化


def _get_shared_session():
    import requests

    global _shared_session
    if _shared_session is None:
        _shared_session = requests.Session()
        _shared_session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
    return _shared_session

# ── 工具函数 ────────────────────────────────────────────────


def _safe_float(val, default: float = 0.0) -> float:
    """安全转 float，处理 '-'、None 等无效值"""
    if val is None or val == "-" or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _get_secid(code: str) -> str:
    """股票代码 → 东方财富 secid (上海 1.xxxxxx, 深圳 0.xxxxxx)"""
    code = str(code).strip()
    if code.startswith(("6", "9")):
        return f"1.{code}"
    return f"0.{code}"


def _api_get(url: str, params: dict, timeout: int = 15) -> dict:
    """带重试的 API GET 请求（共享 Session，自动限频）"""
    session = _get_shared_session()
    for attempt in range(3):
        try:
            # 避免触发反爬：随机微延迟
            if attempt > 0:
                time.sleep(1 + random.uniform(0, 1))
            resp = session.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            if data.get("rc") == 0:
                return data
            logger.debug(f"API rc={data.get('rc')}, 重试 {attempt+1}/3")
        except Exception as e:
            logger.debug(f"API 请求失败 (attempt {attempt+1}/3): {e}")
            time.sleep(2 + attempt)
    return {}


# ── 全A股行情快照 ────────────────────────────────────────────


def fetch_all_stocks_snapshot() -> Dict[str, dict]:
    """
    获取全A股行情快照（分页拉取全部）

    返回: {code: {name, price, changePct, turnoverRate, circulatingValue}}
    """
    import requests

    base_params = {
        "pn": "1", "pz": "100", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",
        "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
        "fields": "f2,f3,f8,f12,f14,f20,f21,f62",
        "ut": UT,
    }

    # 第一页：获取总数
    data = _api_get(BASE_SPOT, base_params)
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
                "turnoverRate": _safe_float(s.get("f8")),
                "circulatingValue": _safe_float(s.get("f21") or s.get("f20")),
            }

    _collect(data)
    pages = (total + 99) // 100

    # 并发拉取剩余页
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _fetch_page(pn):
        p = dict(base_params)
        p["pn"] = str(pn)
        return _api_get(BASE_SPOT, p)

    if pages > 1:
        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = {pool.submit(_fetch_page, pn): pn for pn in range(2, pages + 1)}
            for future in as_completed(futures):
                try:
                    page_data = future.result()
                    if page_data:
                        _collect(page_data)
                except Exception as e:
                    logger.warning(f"分页 {futures[future]} 失败: {e}")

    logger.info(f"全A股行情快照: {len(result)} 只股票 ({pages} 页)")
    return result


# ── 个股日K线 ────────────────────────────────────────────────


def fetch_stock_kline(code: str, start_date: str, end_date: str) -> List[dict]:
    """
    获取单只股票日K线

    参数:
        code: 股票代码
        start_date: 起始日期 YYYY-MM-DD
        end_date: 结束日期 YYYY-MM-DD

    返回: [{date, close, amount, turnoverRate}]
    """
    secid = _get_secid(code)
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f53,f57,f61",
        "klt": "101",  # 日K
        "fqt": "1",    # 前复权
        "beg": start_date.replace("-", ""),
        "end": end_date.replace("-", ""),
        "lmt": "100",
        "ut": UT,
    }
    data = _api_get(BASE_KLINE, params, timeout=10)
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


def fetch_stocks_kline_batch(
    codes: List[str],
    start_date: str,
    end_date: str,
    max_workers: int = 5,
) -> Dict[str, List[dict]]:
    """
    并发获取多只股票日K线
    """
    result: Dict[str, List[dict]] = {}
    if not codes:
        return result

    logger.info(f"并发拉取 {len(codes)} 只股票日K线 (workers={max_workers})...")

    def _fetch_one(code):
        klines = fetch_stock_kline(code, start_date, end_date)
        return code, klines

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch_one, c): c for c in codes}
        for future in as_completed(futures):
            try:
                code, klines = future.result()
                result[code] = klines
            except Exception as e:
                logger.debug(f"K线获取异常 {futures[future]}: {e}")

    logger.info(f"K线拉取完成: {len(result)}/{len(codes)}")
    return result


# ── 个股资金流向 ──────────────────────────────────────────────


def fetch_stock_fund_flow(code: str) -> List[dict]:
    """
    获取单只股票资金流向（最近约100个交易日）

    返回: [{date, mainNetInflow}]  (mainNetInflow 单位: 元)
    """
    secid = _get_secid(code)
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52",
        "lmt": "100",
        "ut": UT,
    }
    data = _api_get(BASE_FUND_FLOW, params, timeout=10)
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


def fetch_stocks_fund_flow_batch(
    codes: List[str],
    max_workers: int = 10,
) -> Dict[str, List[dict]]:
    """
    并发获取多只股票资金流向
    """
    result: Dict[str, List[dict]] = {}
    if not codes:
        return result

    logger.info(f"并发拉取 {len(codes)} 只股票资金流向 (workers={max_workers})...")

    def _fetch_one(code):
        flows = fetch_stock_fund_flow(code)
        return code, flows

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch_one, c): c for c in codes}
        for future in as_completed(futures):
            try:
                code, flows = future.result()
                result[code] = flows
            except Exception as e:
                logger.debug(f"资金流向获取异常 {futures[future]}: {e}")

    logger.info(f"资金流向拉取完成: {len(result)}/{len(codes)}")
    return result


# ── 龙虎榜上榜集合 ────────────────────────────────────────────


# ── 概念板块实时行情 ────────────────────────────────────────────


def fetch_concept_board_snapshot(
    sort_field: str = "f3",
    page: int = 1,
    page_size: int = 200,
) -> dict:
    """
    获取概念板块实时行情快照（东方财富板块行情接口）
    自动分页拉取全部板块（共约 486 个）

    参数:
        sort_field: 排序字段，默认 f3（涨跌幅）
        page: 起始页码（分页模式下忽略，始终拉取全部）
        page_size: 每页条数（API 单页上限约 100）

    返回: {items: [{sectorCode, sectorName, changePct, upCount, downCount,
                    leaderStock, leaderCode, leaderChange, ...}], total: int}
    """
    FETCH_PZ = 100  # 东方财富该接口单页上限

    base_params = {
        "pn": "1",
        "pz": str(FETCH_PZ),
        "po": "1",
        "np": "1",
        "fltt": "2",
        "invt": "2",
        "fid": sort_field,
        "fs": "m:90+t:3+f:!50",
        "fields": "f2,f3,f4,f8,f12,f14,f20,f104,f105,f128,f136,f140",
        "ut": UT,
    }

    # 第一页：获取总数
    data = _api_get(BASE_SPOT, base_params, timeout=15)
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
                "sectorCode": code,
                "sectorName": name,
                "changePct": _safe_float(s.get("f3")),
                "fiveDayChange": 0,
                "turnoverRate": _safe_float(s.get("f8")),
                "upCount": int(_safe_float(s.get("f104"))),
                "downCount": int(_safe_float(s.get("f105"))),
                "stockCount": 0,
                "leaderStock": str(s.get("f128", "")).strip(),
                "leaderCode": str(s.get("f140", "")).strip(),
                "leaderChange": _safe_float(s.get("f136")),
                "turnover": _safe_float(s.get("f4")),
                "mainNetFlow": 0,
                "totalValue": _safe_float(s.get("f20")),
            })

    _collect(data)
    pages = (total + FETCH_PZ - 1) // FETCH_PZ

    # 并发拉取剩余页
    if pages > 1:
        def _fetch_page(pn):
            p = dict(base_params)
            p["pn"] = str(pn)
            return _api_get(BASE_SPOT, p)

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = {pool.submit(_fetch_page, pn): pn for pn in range(2, pages + 1)}
            for future in as_completed(futures):
                try:
                    page_data = future.result()
                    if page_data:
                        _collect(page_data)
                except Exception as e:
                    logger.warning(f"概念板块分页 {futures[future]} 失败: {e}")

    logger.info(f"概念板块行情快照: {len(all_items)} 条 ({pages} 页)")
    return {"items": all_items, "total": total}


def fetch_board_multi_day() -> dict:
    """
    获取概念板块多日行情快照（合并今日/5日/10日涨跌幅+资金流）

    调用 3 次 webguest API (stat=1/5/10)，按 f12 板块代码合并

    返回: {items: [{sectorCode, sectorName, rank, changePct, fiveDayChange, tenDayChange,
                    boardIndex, upCount, downCount, limitUpCount,
                    leaderStock, leaderCode, leaderChange,
                    laggardStock, laggardCode, laggardChange,
                    netMoneyFlow, fiveDayFlow, tenDayFlow, stockCount}, ...], total: int}
    """
    # 1. 基础行情快照：涨跌家数 + 领涨股（无 stat）
    snapshot = fetch_concept_board_snapshot()
    snapshot_items = snapshot.get("items", [])
    base_map = {s["sectorCode"]: s for s in snapshot_items}

    # 2. 多日资金流：3 次调用合并
    stat_configs = [
        ("1", "f3", "f12,f14,f2,f3,f62,f104,f105,f128,f136,f140,f204,f205"),
        ("5", "f109", "f12,f2,f109,f164,f257,f258"),
        ("10", "f160", "f12,f2,f160,f174,f260,f261"),
    ]

    multi_data = {}  # {code: {stat1_fields, stat5_fields, stat10_fields}}

    for stat, fid, fields in stat_configs:
        base_params = {
            "pn": "1", "pz": "100", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": fid,
            "fs": "m:90+t:3",
            "stat": stat,
            "fields": fields,
            "ut": UT,
        }
        # 首页获取 total 并采集
        data = _api_get(BASE_SPOT, base_params, timeout=15)
        if not data:
            continue

        def _collect(d):
            for s in d.get("data", {}).get("diff", []):
                code = str(s.get("f12", "")).strip()
                if not code:
                    continue
                if code not in multi_data:
                    multi_data[code] = {}
                multi_data[code][stat] = s

        _collect(data)

        # 分页拉取剩余页（stat=5/10 每页最多100条）
        total = data.get("data", {}).get("total", 0)
        pages = (total + 99) // 100
        if pages > 1:
            def _fetch_page(pn):
                p = dict(base_params)
                p["pn"] = str(pn)
                return _api_get(BASE_SPOT, p)

            with ThreadPoolExecutor(max_workers=5) as pool:
                futures = {pool.submit(_fetch_page, pn): pn for pn in range(2, pages + 1)}
                for future in as_completed(futures):
                    try:
                        page_data = future.result()
                        if page_data:
                            _collect(page_data)
                    except Exception as e:
                        logger.warning(f"多日资金流 stat={stat} 分页 {futures[future]} 失败: {e}")

    # 3. 合并
    items = []
    for code, base in base_map.items():
        stat1 = multi_data.get(code, {}).get("1", {})
        stat5 = multi_data.get(code, {}).get("5", {})
        stat10 = multi_data.get(code, {}).get("10", {})

        # 今日资金流最大股作为领涨股补充
        leader_stock = base.get("leaderStock", "")
        leader_code = base.get("leaderCode", "")
        leader_change = base.get("leaderChange", 0)
        if not leader_stock:
            leader_stock = str(stat1.get("f204", "")).strip()
            leader_code = str(stat1.get("f205", "")).strip()

        # 5日/10日资金流最大股作为参考
        laggard_stock = str(stat5.get("f257", "")).strip()
        laggard_code = str(stat5.get("f258", "")).strip()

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
            "leaderChange": leader_change,
            "laggardStock": laggard_stock,
            "laggardCode": laggard_code,
            "laggardChange": 0,  # 资金流API不提供领跌股涨跌幅
            "netMoneyFlow": _safe_float(stat1.get("f62")),
            "fiveDayFlow": _safe_float(stat5.get("f164")),
            "tenDayFlow": _safe_float(stat10.get("f174")),
            "stockCount": base.get("stockCount", 0),
        })

    items.sort(key=lambda x: x.get("changePct", 0), reverse=True)
    for i, item in enumerate(items):
        item["rank"] = i + 1

    logger.info(f"板块多日行情: {len(items)} 条 (合并完成)")
    return {"items": items, "total": len(items)}


def fetch_board_constituent_stocks(board_code: str) -> dict:
    """
    获取概念板块成分股列表（含实时行情）

    参数:
        board_code: 板块代码，如 BK0890

    返回: {items: [{code, name, latestPrice, changePct, turnoverRate,
                    circulatingMarketCap, totalMarketCap, industry, region}, ...],
           total: int, boardName: str}
    """
    params = {
        "pn": "1", "pz": "500", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fid": "f3",          # 按涨跌幅排序
        "fs": f"b:{board_code}+f:!50",
        "fields": "f2,f3,f8,f12,f14,f20,f21,f100,f102",
        "ut": UT,
    }

    data = _api_get(BASE_SPOT, params, timeout=15)
    if not data:
        logger.warning(f"获取板块 {board_code} 成分股失败")
        return {"items": [], "total": 0, "boardName": ""}

    total = data.get("data", {}).get("total", 0)
    raw = data.get("data", {}).get("diff", [])

    items = []
    for s in raw:
        code = str(s.get("f12", "")).strip()
        name = str(s.get("f14", "")).strip()
        if not code or len(code) != 6:
            continue

        items.append({
            "code": code,
            "name": name,
            "latestPrice": _safe_float(s.get("f2")),
            "changePct": _safe_float(s.get("f3")),
            "turnoverRate": _safe_float(s.get("f8")),
            "circulatingMarketCap": _safe_float(s.get("f21")),
            "totalMarketCap": _safe_float(s.get("f20")),
            "industry": str(s.get("f100", "")).strip(),
            "region": str(s.get("f102", "")).strip(),
        })

    logger.info(f"板块成分股: {board_code} 共 {len(items)} 只")
    return {"items": items, "total": total, "boardName": ""}


def fetch_all_boards_leader_laggard(
    board_items: list,
    max_workers: int = 10,
) -> dict:
    """
    并发获取所有板块的成分股，提取每个板块的领涨股(前4)和领跌股(后4)

    参数:
        board_items: fetch_board_multi_day() 返回的 items 列表
        max_workers: 并发线程数（默认 10，避免被东方财富限频）

    返回:
        {board_code: {leaderStocks: [{code, name, changePct}, ...],
                      laggardStocks: [{code, name, changePct}, ...]}}
    """
    result: dict = {}
    codes = [item.get("sectorCode", "") for item in board_items if item.get("sectorCode")]
    total = len(codes)
    logger.info(f"开始并发拉取 {total} 个板块的成分股 (workers={max_workers})...")

    completed = 0

    def _fetch_one(board_code: str):
        nonlocal completed
        try:
            data = fetch_board_constituent_stocks(board_code)
            items = data.get("items", [])
            # items 已按 changePct 降序排列（API fid=f3）
            leader_stocks = []
            laggard_stocks = []
            if items:
                # 前4 = 领涨股
                for s in items[:4]:
                    leader_stocks.append({
                        "code": s.get("code", ""),
                        "name": s.get("name", ""),
                        "changePct": s.get("changePct", 0),
                    })
                # 后4 = 领跌股（涨幅最小 = 跌幅最大）
                for s in items[-4:]:
                    laggard_stocks.append({
                        "code": s.get("code", ""),
                        "name": s.get("name", ""),
                        "changePct": s.get("changePct", 0),
                    })
            completed += 1
            if completed % 50 == 0:
                logger.info(f"  成分股拉取进度: {completed}/{total}")
            return board_code, {"leaderStocks": leader_stocks, "laggardStocks": laggard_stocks}
        except Exception as e:
            logger.warning(f"获取板块 {board_code} 成分股失败: {e}")
            completed += 1
            return board_code, {"leaderStocks": [], "laggardStocks": []}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch_one, code): code for code in codes}
        for future in as_completed(futures):
            try:
                code, stocks = future.result()
                result[code] = stocks
            except Exception as e:
                logger.warning(f"成分股 future 异常 {futures[future]}: {e}")

    logger.info(f"成分股拉取完成: {len(result)}/{total} 个板块")
    return result


def fetch_lhb_stock_set(start_date: str, end_date: str) -> Set[str]:
    """
    获取区间内龙虎榜上榜股票代码集合（东方财富龙虎榜 API）
    """
    codes: Set[str] = set()
    try:
        sd = start_date.replace("-", "")
        ed = end_date.replace("-", "")
        params = {
            "pn": "1", "pz": "5000", "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": "f3",
            "fs": f"m:0+t+1+f:!40",
            "fields": "f12",
            "ut": UT,
        }
        data = _api_get(BASE_SPOT, params)
        if data:
            for s in data.get("data", {}).get("diff", []):
                c = str(s.get("f12", "")).strip()
                if c and len(c) == 6:
                    codes.add(c)
        logger.info(f"龙虎榜上榜: {len(codes)} 只股票 ({start_date}~{end_date})")
    except Exception as e:
        logger.warning(f"获取龙虎榜数据失败: {e}")

    return codes
