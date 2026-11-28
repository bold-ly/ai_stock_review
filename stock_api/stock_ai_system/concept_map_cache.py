"""
概念板块映射 — 文件缓存模块（异步版）

数据源: 东方财富原生 API
- 并发获取全部概念板块成分股，构建 股票代码→概念列表 反向映射
- 结果缓存到 JSON 文件，仅当日有效
- 加载时自动校验缓存日期，过期则触发重建
"""
import asyncio
import json
import logging
import os
import time
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cache")
CACHE_FILE = os.path.join(CACHE_DIR, "stock_concept_map.json")

# 内存缓存（进程生命周期内有效）
_memory_cache: Optional[Dict[str, List[str]]] = None


async def _fetch_json(params: dict) -> dict:
    """带重试的异步 API 请求（复用 eastmoney_api）"""
    from stock_ai_system.eastmoney_api import _api_get
    return await _api_get("https://push2.eastmoney.com/webguest/api/qt/clist/get", params)


async def build_concept_map_via_eastmoney(max_sectors: int = 2000) -> Dict[str, List[str]]:
    """通过东方财富 API 构建 股票代码→概念列表 反向映射（异步并发）"""
    logger.info("开始通过东方财富 API 构建概念板块映射...")
    start_time = time.time()

    # 1. 获取全部概念板块列表（分页并发拉取）
    FETCH_PZ = 100
    base_params = {
        "timil": 1, "np": 1, "fltt": 1, "invt": 2,
        "fs": "m:90+t:3,m:90+t:2,m:90+t:1",
        "fields": "f12,f14",
        "fid": "f3", "pn": 1, "pz": FETCH_PZ, "po": 1, "dect": 1,
        "ut": "fa5fd1943c7b386f172d6893dbfba10b",
        "wbp2u": "|0|0|0|web",
    }
    data = await _fetch_json(base_params)
    if not data:
        logger.error("获取概念板块列表失败")
        return {}

    total = data.get("data", {}).get("total", 0)
    sectors = list(data.get("data", {}).get("diff", []))

    pages = (total + FETCH_PZ - 1) // FETCH_PZ
    if pages > 1:
        sem = asyncio.Semaphore(5)

        async def _fetch_page(pn):
            p = dict(base_params)
            p["pn"] = str(pn)
            async with sem:
                return await _fetch_json(p)

        tasks = [_fetch_page(pn) for pn in range(2, pages + 1)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for page_data in results:
            if page_data and not isinstance(page_data, Exception):
                sectors.extend(page_data.get("data", {}).get("diff", []))

    if max_sectors and len(sectors) > max_sectors:
        sectors = sectors[:max_sectors]

    logger.info(f"获取到 {len(sectors)} 个概念板块 (共 {total} 个)")

    # 2. 并发获取每个板块的成分股（Semaphore=5 限流）
    stock_map = defaultdict(set)
    success = 0
    fail = 0
    completed = 0
    lock = asyncio.Lock()
    sem = asyncio.Semaphore(5)

    async def _fetch_one_sector(i: int, code: str, name: str):
        nonlocal success, fail, completed
        async with sem:
            params = {
                "timil": 1, "np": 1, "fltt": 1, "invt": 2,
                "fs": f"b:{code}+f:!50",
                "fields": "f12",
                "fid": "f3", "pn": 1, "pz": 500, "po": 1, "dect": 1,
                "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                "wbp2u": "|0|0|0|web",
            }
            sector_data = await _fetch_json(params)
            if not sector_data:
                async with lock:
                    fail += 1
                return
            stocks_list = sector_data.get("data", {}).get("diff", [])
            async with lock:
                for stock in stocks_list:
                    stock_code = stock.get("f12", "")
                    if stock_code and len(stock_code) == 6:
                        stock_map[stock_code].add(name)
                success += 1
                completed += 1
                if completed % 50 == 0:
                    elapsed = time.time() - start_time
                    logger.info(f"进度: {completed}/{len(sectors)}, 已耗时 {elapsed:.1f}s")
            # 速率控制
            await asyncio.sleep(0.05)

    tasks = []
    for i, sector in enumerate(sectors):
        code = sector.get("f12", "")
        name = sector.get("f14", "")
        if not code:
            continue
        tasks.append(_fetch_one_sector(i, code, name))

    await asyncio.gather(*tasks, return_exceptions=True)

    result = {k: list(v)[:10] for k, v in stock_map.items()}
    elapsed = time.time() - start_time
    logger.info(f"概念映射构建完成: {len(result)} 只股票, "
                f"成功 {success}/{len(sectors)} 个板块, 耗时 {elapsed:.1f}s")

    # 3. 写入 JSON 文件缓存
    save_concept_map(result)

    return result


def save_concept_map(mapping: Dict[str, List[str]]) -> None:
    """将概念映射保存到 JSON 文件（同步，IO 毫秒级）"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_data = {
        "update_date": datetime.now().strftime("%Y-%m-%d"),
        "stock_count": len(mapping),
        "map": mapping,
    }
    tmp_path = CACHE_FILE + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False)
        os.replace(tmp_path, CACHE_FILE)
        logger.info(f"概念映射已缓存到 {CACHE_FILE} ({len(mapping)} 只股票)")
    except Exception as e:
        logger.error(f"写入缓存文件失败: {e}")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def load_concept_map(force_reload: bool = False, allow_stale: bool = True) -> Dict[str, List[str]]:
    """
    从 JSON 文件加载概念映射到内存

    参数:
        force_reload: 是否强制重新从文件加载（忽略内存缓存）
        allow_stale: 是否允许使用过期的缓存文件作为兜底（默认 True，防止换日/周末导致系统全量失效）

    返回:
        {code: [concept_name, ...]}  或 {} 表示缓存不可用/不存在
    """
    global _memory_cache

    if _memory_cache is not None and len(_memory_cache) > 0 and not force_reload:
        return _memory_cache

    today = datetime.now().strftime("%Y-%m-%d")

    if not os.path.exists(CACHE_FILE):
        logger.warning(f"缓存文件不存在: {CACHE_FILE}")
        return {}

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cache_date = data.get("update_date", "")
        cached_map = data.get("map", {})
        
        if cache_date != today:
            logger.info(f"概念映射缓存日期非当天 ({cache_date} != {today})")
            if not allow_stale:
                return {}
            logger.info(f"启用非当天概念映射缓存作为降级热备: {len(cached_map)} 只股票 (缓存日期: {cache_date})")

        _memory_cache = cached_map
        logger.info(f"概念映射加载完成: {len(_memory_cache)} 只股票 (日期: {cache_date})")
        return _memory_cache
    except Exception as e:
        logger.error(f"加载缓存文件失败: {e}")
        return {}


def get_concept_map_age() -> Optional[str]:
    """获取缓存的更新日期"""
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("update_date")
    except Exception:
        return None
