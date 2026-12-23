"""
沪深两市实时成交额轻量获取器（三级兜底的前两级）

链路优先级：
  L1: 腾讯 qt.gtimg.cn/q=sh000001,sz399001   （官方两市成交额，字段 [37] 单位：万元）
  L2: 新浪 hq.sinajs.cn/list=s_sh000001,s_sz399001（字段 [5] 单位：万元）
  L3: 调用方回退本地 MySQL market_volume_data 最近有效记录

设计约束：
- 全异步 httpx.AsyncClient，单次探测超时 <= 2.0s，绝不触发东财 56 页全市场快照。
- 20s 内存 TTL + SingleflightGroup 合并并发回源。
- 严格校验 sh_yi > 0 且 sz_yi > 0，拒绝零值或异常值污染下游。
- 注意：仅取沪深两市 (000001 + 399001)；新浪 s_bj899050 单位与沪深不同，不得混用。
"""
import logging
from typing import Any, Dict, Optional

import httpx

from core.cache_utils import SingleflightGroup, dashboard_cache

logger = logging.getLogger(__name__)

_CACHE_KEY = "live_two_market_turnover"
_TTL_SECONDS = 20
_PROBE_TIMEOUT = 2.0
_singleflight = SingleflightGroup()

TENCENT_URL = "https://qt.gtimg.cn/q=sh000001,sz399001"
SINA_URL = "https://hq.sinajs.cn/list=s_sh000001,s_sz399001"
SINA_HEADERS = {"Referer": "https://finance.sina.com.cn"}


def _safe_positive_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if num != num or num <= 0:
        return None
    return num


def parse_tencent_turnover(text: str) -> Optional[Dict[str, Any]]:
    """解析腾讯 qt.gtimg.cn 上证(000001)与深成(399001)成交额（字段[37]万元→亿元）。"""
    if not text:
        return None
    sh_yi: Optional[float] = None
    sz_yi: Optional[float] = None
    quote_time = ""

    for line in text.strip().splitlines():
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        fields = raw_val.strip().strip('";').split("~")
        if len(fields) <= 37:
            continue
        amt_wan = _safe_positive_float(fields[37])
        if amt_wan is None:
            continue
        amt_yi = amt_wan / 10000.0
        if key == "v_sh000001":
            sh_yi = amt_yi
            quote_time = str(fields[30] or "").strip() if len(fields) > 30 else quote_time
        elif key == "v_sz399001":
            sz_yi = amt_yi
            if not quote_time and len(fields) > 30:
                quote_time = str(fields[30] or "").strip()

    if sh_yi is None or sz_yi is None:
        return None

    return {
        "shYi": round(sh_yi, 2),
        "szYi": round(sz_yi, 2),
        "totalYi": round(sh_yi + sz_yi, 2),
        "source": "腾讯指数",
        "quoteTime": quote_time,
    }


def parse_sina_turnover(text: str) -> Optional[Dict[str, Any]]:
    """解析新浪 hq.sinajs.cn 简版上证(s_sh000001)与深成(s_sz399001)成交额（字段[5]万元→亿元）。"""
    if not text:
        return None
    sh_yi: Optional[float] = None
    sz_yi: Optional[float] = None

    for line in text.strip().splitlines():
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        fields = raw_val.strip().strip('";').split(",")
        if len(fields) < 6:
            continue
        amt_wan = _safe_positive_float(fields[5])
        if amt_wan is None:
            continue
        amt_yi = amt_wan / 10000.0
        if key.endswith("s_sh000001"):
            sh_yi = amt_yi
        elif key.endswith("s_sz399001"):
            sz_yi = amt_yi

    if sh_yi is None or sz_yi is None:
        return None

    return {
        "shYi": round(sh_yi, 2),
        "szYi": round(sz_yi, 2),
        "totalYi": round(sh_yi + sz_yi, 2),
        "source": "新浪指数",
        "quoteTime": "",
    }


async def _fetch_from_tencent(client: httpx.AsyncClient) -> Optional[Dict[str, Any]]:
    try:
        resp = await client.get(TENCENT_URL, timeout=_PROBE_TIMEOUT)
        resp.raise_for_status()
        text = resp.content.decode("gbk", errors="ignore")
        return parse_tencent_turnover(text)
    except Exception as e:
        logger.warning(f"L1 腾讯两市成交额获取失败，准备切新浪: {e}")
        return None


async def _fetch_from_sina(client: httpx.AsyncClient) -> Optional[Dict[str, Any]]:
    try:
        resp = await client.get(SINA_URL, headers=SINA_HEADERS, timeout=_PROBE_TIMEOUT)
        resp.raise_for_status()
        text = resp.content.decode("gbk", errors="ignore")
        return parse_sina_turnover(text)
    except Exception as e:
        logger.warning(f"L2 新浪两市成交额获取失败，交由本地 DB 兜底: {e}")
        return None


async def fetch_live_two_market_turnover(force_refresh: bool = False) -> Optional[Dict[str, Any]]:
    """
    获取沪深两市实时成交额（亿元）：L1 腾讯 -> L2 新浪 -> 返回 None（调用方走 L3 DB）。
    """
    if not force_refresh:
        cached = dashboard_cache.get(_CACHE_KEY)
        if isinstance(cached, dict) and cached.get("totalYi", 0) > 0:
            return cached

    async def _load() -> Optional[Dict[str, Any]]:
        if not force_refresh:
            again = dashboard_cache.get(_CACHE_KEY)
            if isinstance(again, dict) and again.get("totalYi", 0) > 0:
                return again

        async with httpx.AsyncClient(timeout=_PROBE_TIMEOUT) as client:
            result = await _fetch_from_tencent(client)
            if result is None:
                result = await _fetch_from_sina(client)

        if result is not None:
            dashboard_cache.set(_CACHE_KEY, result, ttl_seconds=_TTL_SECONDS)
        return result

    return await _singleflight.do(_CACHE_KEY, _load)
