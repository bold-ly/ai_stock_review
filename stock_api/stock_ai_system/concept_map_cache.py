"""
概念板块映射 — 文件缓存模块

数据源: 东方财富原生 API (替代 AKShare)
- 1 次调用获取全部 486 个概念板块列表
- 逐板块调用获取成分股，构建 股票代码→概念列表 反向映射
- 结果缓存到 JSON 文件，服务启动时加载到内存
"""
import json
import logging
import os
import time
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 缓存文件路径（相对于 stock_api 目录）
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cache")
CACHE_FILE = os.path.join(CACHE_DIR, "stock_concept_map.json")

# 东方财富 API 配置
EASTMONEY_API = "https://push2.eastmoney.com/webguest/api/qt/clist/get"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0"

# 内存缓存（进程生命周期内有效）
_memory_cache: Optional[Dict[str, List[str]]] = None


def _fetch_json(params: dict) -> dict:
    """带重试的东方财富 API 请求"""
    import requests

    for attempt in range(3):
        try:
            resp = requests.get(
                EASTMONEY_API,
                params=params,
                headers={"User-Agent": UA},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("rc") == 0:
                return data
            logger.warning(f"API 返回 rc={data.get('rc')}, 重试 {attempt+1}/3")
        except Exception as e:
            logger.warning(f"API 请求失败 (attempt {attempt+1}/3): {e}")
            time.sleep(1)
    return {}


def build_concept_map_via_eastmoney(max_sectors: int = 500) -> Dict[str, List[str]]:
    """
    通过东方财富原生 API 构建 股票代码→概念列表 反向映射

    参数:
        max_sectors: 最多扫描的概念板块数量

    返回:
        {code: [concept_name, ...]}
    """
    logger.info("开始通过东方财富 API 构建概念板块映射...")
    start_time = time.time()

    # 1. 获取全部概念板块列表（分页拉取，单页上限100）
    FETCH_PZ = 100
    base_params = {
        "timil": 1, "np": 1, "fltt": 1, "invt": 2,
        "fs": "m:90+t:3+f:!50",
        "fields": "f12,f14",
        "fid": "f3", "pn": 1, "pz": FETCH_PZ, "po": 1, "dect": 1,
        "ut": "fa5fd1943c7b386f172d6893dbfba10b",
        "wbp2u": "|0|0|0|web",
    }
    data = _fetch_json(base_params)
    if not data:
        logger.error("获取概念板块列表失败")
        return {}

    total = data.get("data", {}).get("total", 0)
    sectors = list(data.get("data", {}).get("diff", []))

    # 并发拉取剩余页
    pages = (total + FETCH_PZ - 1) // FETCH_PZ
    if pages > 1:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        def _fetch_page(pn):
            p = dict(base_params)
            p["pn"] = str(pn)
            return _fetch_json(p)

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = {pool.submit(_fetch_page, pn): pn for pn in range(2, pages + 1)}
            for future in as_completed(futures):
                try:
                    page_data = future.result()
                    if page_data:
                        sectors.extend(page_data.get("data", {}).get("diff", []))
                except Exception as e:
                    logger.warning(f"概念板块列表分页 {futures[future]} 失败: {e}")

    # 应用 max_sectors 限制
    if max_sectors and len(sectors) > max_sectors:
        sectors = sectors[:max_sectors]

    logger.info(f"获取到 {len(sectors)} 个概念板块 (共 {total} 个)")

    # 2. 逐板块获取成分股
    stock_map = defaultdict(set)
    success = 0
    fail = 0

    for i, sector in enumerate(sectors):
        code = sector.get("f12", "")
        name = sector.get("f14", "")
        if not code:
            continue

        params = {
            "timil": 1, "np": 1, "fltt": 1, "invt": 2,
            "fs": f"b:{code}+f:!50",
            "fields": "f12",
            "fid": "f3", "pn": 1, "pz": 500, "po": 1, "dect": 1,
            "ut": "fa5fd1943c7b386f172d6893dbfba10b",
            "wbp2u": "|0|0|0|web",
        }
        sector_data = _fetch_json(params)
        if not sector_data:
            fail += 1
            continue

        stocks = sector_data.get("data", {}).get("diff", [])
        for stock in stocks:
            stock_code = stock.get("f12", "")
            if stock_code and len(stock_code) == 6:
                stock_map[stock_code].add(name)

        success += 1

        if (i + 1) % 50 == 0:
            elapsed = time.time() - start_time
            logger.info(f"进度: {i+1}/{len(sectors)}, 已耗时 {elapsed:.1f}s")

        # 速率控制，避免被封
        time.sleep(0.05)

    result = {k: list(v)[:10] for k, v in stock_map.items()}
    elapsed = time.time() - start_time
    logger.info(f"概念映射构建完成: {len(result)} 只股票, "
                f"成功 {success}/{len(sectors)} 个板块, 耗时 {elapsed:.1f}s")

    # 3. 写入 JSON 文件缓存
    save_concept_map(result)

    return result


def save_concept_map(mapping: Dict[str, List[str]]) -> None:
    """将概念映射保存到 JSON 文件"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_data = {
        "update_date": datetime.now().strftime("%Y-%m-%d"),
        "stock_count": len(mapping),
        "map": mapping,
    }
    # 原子写入：先写临时文件再重命名
    tmp_path = CACHE_FILE + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False)
        os.replace(tmp_path, CACHE_FILE)
        logger.info(f"概念映射已缓存到 {CACHE_FILE}")
    except Exception as e:
        logger.error(f"写入缓存文件失败: {e}")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def load_concept_map(force_reload: bool = False) -> Dict[str, List[str]]:
    """
    从 JSON 文件加载概念映射到内存

    参数:
        force_reload: 是否强制重新从文件加载（忽略内存缓存）

    返回:
        {code: [concept_name, ...]}
    """
    global _memory_cache

    if _memory_cache is not None and not force_reload:
        return _memory_cache

    if not os.path.exists(CACHE_FILE):
        logger.warning(f"缓存文件不存在: {CACHE_FILE}")
        return {}

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        _memory_cache = data.get("map", {})
        update_date = data.get("update_date", "unknown")
        logger.info(f"概念映射加载完成: {len(_memory_cache)} 只股票 (日期: {update_date})")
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
