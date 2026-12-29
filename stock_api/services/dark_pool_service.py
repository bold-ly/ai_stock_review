"""
暗盘资金业务服务

数据源：东方财富暗盘资金榜公开接口
  https://quotederivates.eastmoney.com/datacenter/darktrade
  请求头: rnProjectId=emrn.GrayMarketRank, gtoken=""

工程红线：
1. 全程异步 httpx.AsyncClient(trust_env=False) + 超时 + 并发信号量限速 + 重试退避。
2. 缺失字段严格返回 None（绝不伪造或补 0）；周末/节假日若上游回落到上一交易日，按实际返回的
   response["1"] 交易日落库，绝不张冠李戴。
3. 同键 singleflight 合并回源，先完整校验覆盖率并原子提交 DB，再更新内存 LRU 缓存。
4. 失败保留上次有效快照并标注 degraded=True。
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
import csv
from datetime import date, datetime, time as dt_time, timedelta
import io
import json
import logging
import math
from pathlib import Path
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from core.concept_display_filter import filter_theme_echelon_concepts
from stock_ai_system.dark_pool_repository import DarkPoolRepository, dark_pool_repository
from stock_ai_system.trading_utils import (
    get_recent_trading_days,
    is_trading_day,
    shanghai_now,
)

logger = logging.getLogger(__name__)

EM_DARKTRADE_URL = "https://quotederivates.eastmoney.com/datacenter/darktrade"
EM_DARKTRADE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
    ),
    "rnProjectId": "emrn.GrayMarketRank",
    "gtoken": "",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://emrnweb.eastmoney.com/graymarket/home?appfenxiang=1",
}

VALID_TABS = ("stock", "industry", "concept")
TAB_LABELS = {"stock": "个股", "industry": "行业板块", "concept": "概念板块"}
QUADRANT_LABELS = {
    "pp": "同向净流入",
    "pn": "暗进明出",
    "np": "明进暗出",
    "nn": "同向净流出",
    "zero": "方向持平",
    "unknown": "数据缺失",
}
SORT_FIELDS = {
    "name",
    "price",
    "changePct",
    "darkNet",
    "regularNet",
    "mainNet",
    "activity",
    "inflowCount",
    "inflowRatio",
    "sourceRank",
}

MAX_NUM_PER_PAGE = 100
FETCH_CONCURRENCY = 4
PAGE_DELAY_SECONDS = 0.06
COLLECTION_TIMEOUT_STOCK = 45.0
COLLECTION_TIMEOUT_BOARDS = 12.0
HTTP_TIMEOUT = httpx.Timeout(connect=3.0, read=6.0, write=4.0, pool=4.0)
COVERAGE_THRESHOLD = 0.90
FINAL_CUTOFF_TIME = dt_time(15, 30, 0)

_STOCK_CODE_RE = re.compile(r"^\d{6}$")
_BOARD_CODE_RE = re.compile(r"^BK\d{4,8}$")

_shared_fetch_sem: Optional[asyncio.Semaphore] = None
_shared_fetch_sem_loop: Optional[asyncio.AbstractEventLoop] = None
_local_map_lock = threading.Lock()


def _get_fetch_semaphore() -> asyncio.Semaphore:
    """进程级共享采集并发信号量（绑定当前事件循环），防止多任务叠加突破上限。"""
    global _shared_fetch_sem, _shared_fetch_sem_loop
    loop = asyncio.get_running_loop()
    if _shared_fetch_sem is None or _shared_fetch_sem_loop is not loop:
        _shared_fetch_sem = asyncio.Semaphore(FETCH_CONCURRENCY)
        _shared_fetch_sem_loop = loop
    return _shared_fetch_sem


def validate_code_for_tab(code: str, tab: str) -> str:
    """按榜单类型严格校验代码格式；非法时抛出 ValueError。"""
    clean = (code or "").strip().upper()
    if tab == "stock":
        if not _STOCK_CODE_RE.match(clean):
            raise ValueError("INVALID_CODE")
        return clean
    if not _BOARD_CODE_RE.match(clean):
        raise ValueError("INVALID_CODE")
    return clean

CACHE_TTL_LIVE_SECONDS = 45.0
CACHE_TTL_FINAL_SECONDS = 3600.0
CACHE_MAX_ENTRIES = 24
INTRADAY_RETENTION_TRADING_DAYS = 15
YI = 1e8

# 分级熔断冷却阶梯（分钟）：第 1/2/3+ 次触发分别冷却 5/10/15 分钟
_COOLDOWN_STEPS_MIN = (5, 10, 15)
_BOARD_INTERVAL_STEPS_MIN = (1, 3, 5)


class RateLimitError(RuntimeError):
    """上游明确返回 429/403 限流或拒绝时抛出，用于驱动熔断冷却与自适应降频。"""


class CollectorGuard:
    """
    暗盘采集熔断与自适应降频保护器（按采集组隔离：boards / stock）。
    - 连续 2 次失败或单次 429/403 即进入指数冷却（5m -> 10m -> 15m）
    - 板块采集发生限流/慢响应时自动从 1m 降频至 3m -> 5m，连续成功 5 轮后逐级恢复
    """

    def __init__(self, group: str, base_interval_min: int) -> None:
        self.group = group
        self.base_interval_min = base_interval_min
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self.cooldown_level = 0
        self.cooldown_until: Optional[datetime] = None
        self.interval_idx = 0
        self.last_run_at: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.last_success_at: Optional[datetime] = None

    @property
    def effective_interval_min(self) -> int:
        if self.group == "boards":
            return _BOARD_INTERVAL_STEPS_MIN[min(self.interval_idx, len(_BOARD_INTERVAL_STEPS_MIN) - 1)]
        return self.base_interval_min

    def is_cooling_down(self, now: Optional[datetime] = None) -> bool:
        cur = now or shanghai_now()
        return self.cooldown_until is not None and cur < self.cooldown_until

    def should_skip_by_interval(self, now: Optional[datetime] = None) -> bool:
        """若当前处于自适应降频状态，按当前有效间隔跳过过于密集的触发。"""
        if self.group != "boards" or self.interval_idx == 0 or self.last_run_at is None:
            return False
        cur = now or shanghai_now()
        elapsed_sec = (cur - self.last_run_at).total_seconds()
        return elapsed_sec < self.effective_interval_min * 60 - 5

    def record_success(self, cost_seconds: float, now: Optional[datetime] = None) -> None:
        cur = now or shanghai_now()
        self.last_run_at = cur
        self.last_success_at = cur
        self.consecutive_failures = 0
        self.cooldown_until = None
        self.cooldown_level = 0
        self.last_error = None
        # 仅在健康耗时(<4s)时累加恢复计数；慢响应立即清零计数并降频（绝不在慢响应时升频）
        if self.group == "boards":
            if cost_seconds >= 4.0:
                self.consecutive_successes = 0
                if self.interval_idx < len(_BOARD_INTERVAL_STEPS_MIN) - 1:
                    self.interval_idx += 1
                    logger.warning(
                        "[暗盘容灾] %s 响应偏慢(%.2fs)，降频至 %d 分钟",
                        self.group, cost_seconds, self.effective_interval_min,
                    )
                return
            self.consecutive_successes += 1
            if self.consecutive_successes >= 5 and self.interval_idx > 0:
                self.interval_idx -= 1
                self.consecutive_successes = 0
                logger.info(
                    "[暗盘容灾] %s 持续健康稳定，恢复采样间隔至 %d 分钟",
                    self.group, self.effective_interval_min,
                )
        else:
            self.consecutive_successes += 1

    def record_failure(self, err: Exception, now: Optional[datetime] = None) -> None:
        cur = now or shanghai_now()
        self.last_run_at = cur
        self.consecutive_failures += 1
        self.consecutive_successes = 0
        self.last_error = "上游限流" if isinstance(err, RateLimitError) else type(err).__name__
        if self.group == "boards" and self.interval_idx < len(_BOARD_INTERVAL_STEPS_MIN) - 1:
            self.interval_idx += 1
        # 单次 429/403 或连续 2 次失败立即触发指数冷却
        if isinstance(err, RateLimitError) or self.consecutive_failures >= 2:
            step = _COOLDOWN_STEPS_MIN[min(self.cooldown_level, len(_COOLDOWN_STEPS_MIN) - 1)]
            self.cooldown_level = min(self.cooldown_level + 1, len(_COOLDOWN_STEPS_MIN) - 1)
            self.cooldown_until = cur + timedelta(minutes=step)
            logger.warning(
                "[暗盘容灾] %s 触发熔断冷却 %d 分钟 (reason=%s, failures=%d, until=%s)",
                self.group,
                step,
                self.last_error,
                self.consecutive_failures,
                self.cooldown_until.strftime("%H:%M:%S"),
            )

    def snapshot(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        cur = now or shanghai_now()
        cooling = self.is_cooling_down(cur)
        if cooling:
            state = "cooldown"
        elif self.group == "boards" and self.interval_idx > 0:
            state = "throttled"
        else:
            state = "normal"
        return {
            "group": self.group,
            "state": state,
            "effectiveIntervalMin": self.effective_interval_min,
            "baseIntervalMin": self.base_interval_min,
            "consecutiveFailures": self.consecutive_failures,
            "cooldownUntil": self.cooldown_until.strftime("%H:%M:%S") if cooling and self.cooldown_until else None,
            "lastSuccessAt": self.last_success_at.strftime("%H:%M:%S") if self.last_success_at else None,
            "lastError": self.last_error,
        }


def resolve_session_and_sample_time(
    source_time: str,
    now: Optional[datetime] = None,
) -> Optional[Tuple[str, int]]:
    """
    将上游真实更新时间映射为 A 股分时采样点 (HH:MM, session: 0=上午/1=下午)。
    - 必须提供可信的 source_time (HH:MM:SS)，缺失或非法返回 None，绝不回落本机时钟。
    - 严格限定盘中窗口及紧邻尾点结算（11:31–11:35 归入 11:30，15:01–15:59 归入 15:00），
      午休（11:36–12:59）与盘前/盘后一律拒绝写入分时表。
    """
    text = (source_time or "").strip()
    if len(text) < 5 or ":" not in text:
        return None
    parts = text.split(":")
    if len(parts) < 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        return None
    hh, mm = int(parts[0]), int(parts[1])
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None

    minutes = hh * 60 + mm
    # 盘中上午 09:30–11:30（仅 11:31–11:35 撮合尾点归入 11:30，拒绝午休 11:36–12:59）
    if 570 <= minutes <= 690:
        return f"{hh:02d}:{mm:02d}", 0
    if 691 <= minutes <= 695:
        return "11:30", 0
    # 盘中下午 13:00–15:00（15:01–15:59 收盘定稿归入 15:00）
    if 780 <= minutes <= 900:
        return f"{hh:02d}:{mm:02d}", 1
    if 901 <= minutes <= 959:
        return "15:00", 1
    return None


def _minutes_of_hhmm(hhmm: str) -> int:
    try:
        return int(hhmm[:2]) * 60 + int(hhmm[3:5])
    except (TypeError, ValueError):
        return -1


def build_intraday_points_with_deltas(
    raw_points: List[Dict[str, Any]],
    expected_interval_min: int = 1,
) -> List[Dict[str, Any]]:
    """
    基于真实采样点计算同交易时段相邻差值（区间净额）。
    - 开盘首点、午后首点以及存在缺口（gapBefore=True）时，区间差值严格返回 None。
    - 绝不跨午休或跨缺口做差，也不插值伪造中间点。
    """
    out: List[Dict[str, Any]] = []
    prev: Optional[Dict[str, Any]] = None
    gap_threshold = max(2, expected_interval_min + 2)

    def _diff(cur_v: Optional[float], prev_v: Optional[float]) -> Optional[float]:
        if cur_v is None or prev_v is None:
            return None
        return round(cur_v - prev_v, 2)

    for p in raw_points:
        session = int(p.get("session") or 0)
        same_session = prev is not None and int(prev.get("session") or 0) == session
        t_cur = _minutes_of_hhmm(str(p.get("time") or ""))
        t_prev = _minutes_of_hhmm(str(prev.get("time") or "")) if prev else -1
        gap_before = bool(same_session and t_cur >= 0 and t_prev >= 0 and (t_cur - t_prev) > gap_threshold)
        can_diff = same_session and not gap_before

        d_dark = _diff(p.get("darkNet"), prev.get("darkNet")) if can_diff else None
        d_reg = _diff(p.get("regularNet"), prev.get("regularNet")) if can_diff else None
        d_main = _diff(p.get("mainNet"), prev.get("mainNet")) if can_diff else None

        out.append({
            "time": p["time"],
            "session": session,
            "darkNet": p.get("darkNet"),
            "regularNet": p.get("regularNet"),
            "mainNet": p.get("mainNet"),
            "darkNetYi": _to_yi(p.get("darkNet"), 3),
            "regularNetYi": _to_yi(p.get("regularNet"), 3),
            "mainNetYi": _to_yi(p.get("mainNet"), 3),
            "deltaDarkNet": d_dark,
            "deltaRegularNet": d_reg,
            "deltaMainNet": d_main,
            "deltaDarkNetYi": _to_yi(d_dark, 3),
            "deltaRegularNetYi": _to_yi(d_reg, 3),
            "deltaMainNetYi": _to_yi(d_main, 3),
            "gapBefore": gap_before,
        })
        prev = p
    return out

_CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
_INDUSTRY_MAP_PATH = _CACHE_DIR / "stock_industry_map.json"
_CONCEPT_MAP_PATH = _CACHE_DIR / "stock_concept_map.json"

# 共享 httpx 客户端
_shared_client: Optional[httpx.AsyncClient] = None
_client_lock = asyncio.Lock()

# 本地行业/概念映射缓存（按 mtime 自动失效）
_local_map_cache: Dict[str, Any] = {
    "industry_mtime": 0.0,
    "industry_map": {},
    "concept_mtime": 0.0,
    "concept_map": {},
}


async def _get_http_client() -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        return _shared_client
    async with _client_lock:
        if _shared_client is None or _shared_client.is_closed:
            _shared_client = httpx.AsyncClient(
                timeout=HTTP_TIMEOUT,
                trust_env=False,
                headers=EM_DARKTRADE_HEADERS,
                limits=httpx.Limits(max_connections=12, max_keepalive_connections=6),
            )
    return _shared_client


async def close_dark_pool_client() -> None:
    """应用关闭时释放共享 httpx 客户端。"""
    global _shared_client
    async with _client_lock:
        if _shared_client is not None and not _shared_client.is_closed:
            await _shared_client.aclose()
        _shared_client = None


# ── 纯函数工具（解析 / 派生 / 过滤 / 导出） ────────────────────────


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _safe_int(val: Any) -> Optional[int]:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        try:
            num = float(val)
            return int(num) if math.isfinite(num) else None
        except (TypeError, ValueError):
            return None


def parse_yyyymmdd(raw: Any) -> Optional[str]:
    text = str(raw or "").strip()
    if len(text) == 8 and text.isdigit():
        try:
            return datetime.strptime(text, "%Y%m%d").date().isoformat()
        except ValueError:
            return None
    if len(text) >= 10:
        try:
            return datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
        except ValueError:
            return None
    return None


def parse_hhmmss(raw: Any) -> Optional[str]:
    if raw is None or raw == "":
        return None
    text = str(raw).strip().split(".")[0]
    if not text.isdigit():
        return None
    padded = text.zfill(6)
    if len(padded) != 6:
        return None
    hh, mm, ss = int(padded[:2]), int(padded[2:4]), int(padded[4:6])
    if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
        return None
    return f"{hh:02d}:{mm:02d}:{ss:02d}"


def normalize_trade_date_param(raw: Optional[str]) -> Optional[str]:
    if raw is None or str(raw).strip() == "":
        return None
    parsed = parse_yyyymmdd(raw)
    if not parsed:
        raise ValueError("日期格式无效，应为 YYYY-MM-DD")
    return parsed


def classify_quadrant(dark_net: Optional[float], regular_net: Optional[float]) -> str:
    if dark_net is None or regular_net is None:
        return "unknown"
    if dark_net == 0 or regular_net == 0:
        return "zero"
    if dark_net > 0:
        return "pp" if regular_net > 0 else "pn"
    return "np" if regular_net > 0 else "nn"


def parse_darktrade_item(raw: Dict[str, Any], tab: str, trade_date: str) -> Optional[Dict[str, Any]]:
    """将东财 darktrade 单条 JSON 记录映射为统一内部结构，保留 None 区分缺失与真实 0。"""
    if not isinstance(raw, dict):
        return None
    code = str(raw.get("4") or "").strip()
    name = str(raw.get("16") or "").strip()
    if not code or not name:
        return None

    # 保留 6 位个股前导零
    if tab == "stock" and code.isdigit() and len(code) < 6:
        code = code.zfill(6)

    raw_price = _safe_float(raw.get("13"))
    price = round(raw_price / 1000.0, 4) if raw_price is not None else None

    raw_chg = _safe_float(raw.get("14"))
    change_pct = round(raw_chg * 100.0, 4) if raw_chg is not None else None

    dark_net = _safe_float(raw.get("6"))
    regular_net = _safe_float(raw.get("7"))
    main_net = _safe_float(raw.get("8"))

    raw_act = _safe_float(raw.get("11"))
    activity = round(raw_act * 100.0, 4) if raw_act is not None else None

    is_board = tab != "stock"
    inflow_count = _safe_int(raw.get("9")) if is_board else None
    outflow_count = _safe_int(raw.get("10")) if is_board else None
    raw_inflow_ratio = _safe_float(raw.get("12")) if is_board else None
    inflow_ratio = round(raw_inflow_ratio * 100.0, 4) if raw_inflow_ratio is not None else None

    leader_name = str(raw.get("15") or "").strip() or None if is_board else None
    leader_code_raw = str(raw.get("20") or "").strip() if is_board else ""
    if is_board and leader_code_raw.isdigit() and len(leader_code_raw) < 6:
        leader_code_raw = leader_code_raw.zfill(6)
    leader_code = leader_code_raw or None if is_board else None
    leader_market = _safe_int(raw.get("19")) if (is_board and leader_code) else None

    return {
        "code": code,
        "market": _safe_int(raw.get("3")),
        "name": name,
        "sourceTime": parse_hhmmss(raw.get("5")),
        "price": price,
        "changePct": change_pct,
        "darkNet": round(dark_net, 2) if dark_net is not None else None,
        "regularNet": round(regular_net, 2) if regular_net is not None else None,
        "mainNet": round(main_net, 2) if main_net is not None else None,
        "activity": activity,
        "inflowCount": inflow_count,
        "outflowCount": outflow_count,
        "inflowRatio": inflow_ratio,
        "leaderName": leader_name,
        "leaderCode": leader_code,
        "leaderMarket": leader_market,
        "sourceRank": _safe_int(raw.get("21")),
        "quadrant": classify_quadrant(dark_net, regular_net),
        "tradeDate": trade_date,
    }


def dedupe_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_code: Dict[str, Dict[str, Any]] = {}
    for item in items:
        code = item.get("code")
        if not code:
            continue
        # 若同 code 重复，保留更新时间较新或靠前者
        if code not in by_code:
            by_code[code] = item
        else:
            prev_t = by_code[code].get("sourceTime") or ""
            cur_t = item.get("sourceTime") or ""
            if cur_t > prev_t:
                by_code[code] = item
    return list(by_code.values())


def _is_snapshot_final(trade_date: str, source_time: str, now: Optional[datetime] = None) -> bool:
    """判定快照是否为收盘定稿：无论是否历史日，均要求可信收盘时间戳 >= 15:30:00。"""
    if not source_time:
        return False
    try:
        parts = [int(p) for p in source_time.split(":")]
        if len(parts) != 3:
            return False
        return dt_time(parts[0], parts[1], parts[2]) >= FINAL_CUTOFF_TIME
    except ValueError:
        return False


def _to_yi(val: Optional[float], digits: int = 2) -> Optional[float]:
    if val is None:
        return None
    return round(val / YI, digits)


def serialize_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """向前端输出统一字段（原始元 + 亿元便捷值均保留，缺失保持 None）。"""
    return {
        "code": item["code"],
        "market": item.get("market"),
        "name": item["name"],
        "sourceTime": item.get("sourceTime"),
        "tradeDate": item.get("tradeDate"),
        "price": item.get("price"),
        "changePct": item.get("changePct"),
        "darkNet": item.get("darkNet"),
        "regularNet": item.get("regularNet"),
        "mainNet": item.get("mainNet"),
        "darkNetYi": _to_yi(item.get("darkNet")),
        "regularNetYi": _to_yi(item.get("regularNet")),
        "mainNetYi": _to_yi(item.get("mainNet")),
        "activity": item.get("activity"),
        "inflowCount": item.get("inflowCount"),
        "outflowCount": item.get("outflowCount"),
        "inflowRatio": item.get("inflowRatio"),
        "leaderName": item.get("leaderName"),
        "leaderCode": item.get("leaderCode"),
        "leaderMarket": item.get("leaderMarket"),
        "sourceRank": item.get("sourceRank"),
        "quadrant": item.get("quadrant") or "unknown",
        "quadrantLabel": QUADRANT_LABELS.get(item.get("quadrant") or "unknown", "数据缺失"),
    }


def compute_kpis(items: List[Dict[str, Any]], tab: str) -> Dict[str, Any]:
    """基于全量有效样本计算核心 KPI（概念/行业不做全市场加总）。"""
    dark_vals = [x["darkNet"] for x in items if x.get("darkNet") is not None]
    reg_vals = [x["regularNet"] for x in items if x.get("regularNet") is not None]

    inflow_count = sum(1 for x in items if x.get("darkNet") is not None and x["darkNet"] > 0)
    outflow_count = sum(1 for x in items if x.get("darkNet") is not None and x["darkNet"] < 0)
    flat_count = sum(1 for x in items if x.get("darkNet") is not None and x["darkNet"] == 0)
    diverge_count = sum(1 for x in items if x.get("quadrant") in ("pn", "np"))
    high_activity_count = sum(
        1 for x in items if x.get("activity") is not None and x["activity"] >= 10.0
    )

    result: Dict[str, Any] = {
        "totalCount": len(items),
        "inflowCount": inflow_count,
        "outflowCount": outflow_count,
        "flatCount": flat_count,
        "divergeCount": diverge_count,
        "highActivityCount": high_activity_count,
    }

    if tab == "stock":
        dark_sum = round(sum(dark_vals), 2) if dark_vals else None
        reg_sum = round(sum(reg_vals), 2) if reg_vals else None
        result.update({
            "darkSum": dark_sum,
            "darkSumYi": _to_yi(dark_sum),
            "regularSum": reg_sum,
            "regularSumYi": _to_yi(reg_sum),
            "topInflow": None,
            "topOutflow": None,
        })
    else:
        valid_dark = [x for x in items if x.get("darkNet") is not None]
        top_in = max(valid_dark, key=lambda x: x["darkNet"], default=None)
        top_out = min(valid_dark, key=lambda x: x["darkNet"], default=None)
        result.update({
            "darkSum": None,
            "darkSumYi": None,
            "regularSum": None,
            "regularSumYi": None,
            "topInflow": (
                {
                    "code": top_in["code"],
                    "name": top_in["name"],
                    "darkNet": top_in["darkNet"],
                    "darkNetYi": _to_yi(top_in["darkNet"]),
                }
                if top_in and top_in["darkNet"] > 0
                else None
            ),
            "topOutflow": (
                {
                    "code": top_out["code"],
                    "name": top_out["name"],
                    "darkNet": top_out["darkNet"],
                    "darkNetYi": _to_yi(top_out["darkNet"]),
                }
                if top_out and top_out["darkNet"] < 0
                else None
            ),
        })
    return result


def compute_bars(items: List[Dict[str, Any]], mode: str = "in", limit: int = 8) -> List[Dict[str, Any]]:
    if mode == "out":
        candidates = [x for x in items if x.get("darkNet") is not None and x["darkNet"] < 0]
        candidates.sort(key=lambda x: (x["darkNet"], x["code"]))
    else:
        candidates = [x for x in items if x.get("darkNet") is not None and x["darkNet"] > 0]
        candidates.sort(key=lambda x: (-x["darkNet"], x["code"]))
    return [serialize_item(x) for x in candidates[:limit]]


def compute_scatter(
    items: List[Dict[str, Any]],
    tab: str,
    scope: str = "top200",
) -> Dict[str, Any]:
    """全量计算四象限计数；个股散点按 scope 抽样代表标的避免过密重叠。"""
    counts = {"pp": 0, "pn": 0, "np": 0, "nn": 0, "zero": 0, "unknown": 0}
    valid_points: List[Dict[str, Any]] = []
    for item in items:
        q = item.get("quadrant") or "unknown"
        counts[q] = counts.get(q, 0) + 1
        if item.get("darkNet") is not None and item.get("regularNet") is not None:
            valid_points.append(item)

    total_plottable = len(valid_points)
    if tab != "stock" or scope == "all":
        selected = valid_points
        applied_scope = "all"
    else:
        limit = 500 if scope == "top500" else 200
        applied_scope = "top500" if scope == "top500" else "top200"
        # 综合资金体量与暗盘活跃度选取代表标的（均衡覆盖流入与流出头部）
        ranked = sorted(
            valid_points,
            key=lambda x: (
                abs(x.get("darkNet") or 0.0) * 1.4
                + abs(x.get("regularNet") or 0.0) * 0.6,
                x.get("activity") or 0.0,
            ),
            reverse=True,
        )
        selected = ranked[:limit]

    points = [
        {
            "code": x["code"],
            "name": x["name"],
            "darkNet": x["darkNet"],
            "regularNet": x["regularNet"],
            "darkNetYi": _to_yi(x["darkNet"]),
            "regularNetYi": _to_yi(x["regularNet"]),
            "activity": x.get("activity"),
            "changePct": x.get("changePct"),
            "quadrant": x.get("quadrant") or "unknown",
            "quadrantLabel": QUADRANT_LABELS.get(x.get("quadrant") or "unknown", "数据缺失"),
        }
        for x in selected
    ]
    return {
        "counts": counts,
        "points": points,
        "plottedCount": len(points),
        "totalPlottable": total_plottable,
        "scope": applied_scope,
    }


def filter_and_sort_items(
    items: List[Dict[str, Any]],
    *,
    dir_filter: str = "all",
    quad_filter: str = "all",
    q: str = "",
    sort_by: str = "darkNet",
    sort_order: str = "desc",
) -> List[Dict[str, Any]]:
    keyword = (q or "").strip().lower()
    filtered: List[Dict[str, Any]] = []
    for item in items:
        if keyword:
            haystack = f"{item.get('name') or ''} {item.get('code') or ''} {item.get('leaderName') or ''} {item.get('leaderCode') or ''}".lower()
            if keyword not in haystack:
                continue
        if dir_filter == "in":
            if item.get("darkNet") is None or item["darkNet"] <= 0:
                continue
        elif dir_filter == "out":
            if item.get("darkNet") is None or item["darkNet"] >= 0:
                continue
        elif dir_filter == "diverge":
            if item.get("quadrant") not in ("pn", "np"):
                continue
        elif dir_filter == "active":
            if item.get("activity") is None or item["activity"] < 10.0:
                continue

        if quad_filter != "all" and item.get("quadrant") != quad_filter:
            continue

        filtered.append(item)

    field = sort_by if sort_by in SORT_FIELDS else "darkNet"
    reverse = sort_order != "asc"

    # 缺失值始终置底
    present = [x for x in filtered if x.get(field) is not None]
    missing = [x for x in filtered if x.get(field) is None]

    if field == "name":
        present.sort(key=lambda x: (str(x.get(field) or ""), x["code"]), reverse=reverse)
    else:
        present.sort(key=lambda x: (x.get(field), x["code"]), reverse=reverse)
    missing.sort(key=lambda x: x["code"])
    return present + missing


def _csv_safe(val: Any) -> str:
    """防 CSV/Excel 公式注入：对外部文本列统一转义 =、+、-、@、Tab、CR。"""
    if val is None:
        return ""
    text = str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def build_csv_bytes(
    items: List[Dict[str, Any]],
    tab: str,
    trade_date: str,
    source_time: str,
) -> bytes:
    """生成带 UTF-8 BOM 的 CSV（原始金额单位：元）。"""
    is_board = tab != "stock"
    buf = io.StringIO()
    writer = csv.writer(buf)

    headers = [
        "标的类型",
        "交易日",
        "代码",
        "名称",
        *(["最新价(元)"] if not is_board else ["板块指数"]),
        "涨跌幅(%)",
        "暗盘净额(元)",
        "明盘净额(元)",
        "主力净额(元)",
        "暗盘活跃度(%)",
        *(["流入家数", "流出家数", "流入占比(%)", "领涨股", "领涨股代码"] if is_board else []),
        "明暗方向",
        "更新时间",
        "数据来源",
    ]
    writer.writerow(headers)

    label = TAB_LABELS.get(tab, tab)
    for item in items:
        row = [
            label,
            trade_date,
            _csv_safe(item["code"]),
            _csv_safe(item["name"]),
            "" if item.get("price") is None else f"{item['price']:.2f}",
            "" if item.get("changePct") is None else f"{item['changePct']:.2f}",
            "" if item.get("darkNet") is None else f"{item['darkNet']:.2f}",
            "" if item.get("regularNet") is None else f"{item['regularNet']:.2f}",
            "" if item.get("mainNet") is None else f"{item['mainNet']:.2f}",
            "" if item.get("activity") is None else f"{item['activity']:.2f}",
        ]
        if is_board:
            row.extend([
                "" if item.get("inflowCount") is None else str(item["inflowCount"]),
                "" if item.get("outflowCount") is None else str(item["outflowCount"]),
                "" if item.get("inflowRatio") is None else f"{item['inflowRatio']:.2f}",
                _csv_safe(item.get("leaderName")),
                _csv_safe(item.get("leaderCode")),
            ])
        row.extend([
            QUADRANT_LABELS.get(item.get("quadrant") or "unknown", "数据缺失"),
            item.get("sourceTime") or source_time or "",
            "东方财富暗盘资金榜(eastmoney_darktrade)",
        ])
        writer.writerow(row)

    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def build_factual_summary(item: Dict[str, Any], tab: str) -> str:
    """仅描述客观数值关系，不推断机构意图、吸筹或出货行为。"""
    def _dir_word(v: Optional[float]) -> str:
        if v is None:
            return "缺失"
        if v > 0:
            return "净流入"
        if v < 0:
            return "净流出"
        return "持平"

    dark_v = item.get("darkNet")
    reg_v = item.get("regularNet")
    main_v = item.get("mainNet")
    q = item.get("quadrant") or "unknown"

    main_text = f"{main_v / YI:+.2f} 亿元" if main_v is not None else "—"
    act_text = f"{item['activity']:.2f}%" if item.get("activity") is not None else "—"

    if q in ("pn", "np"):
        relation = "两者方向相反（明暗背离）"
    elif q in ("pp", "nn"):
        relation = "两者方向一致"
    elif q == "zero":
        relation = "至少一方为 0（方向持平）"
    else:
        relation = "部分资金口径缺失，暂不判断背离"

    target = "当前个股" if tab == "stock" else f"当前{TAB_LABELS.get(tab, '板块')}"
    return (
        f"{target}暗盘方向为{_dir_word(dark_v)}，明盘方向为{_dir_word(reg_v)}，{relation}。"
        f"主力净额（含暗盘）为 {main_text}，暗盘活跃度为 {act_text}。"
        "本摘要仅陈述公开模型指标的数值关系，不构成任何投资建议或主体行为判断。"
    )


def _load_local_tags_sync(code: str) -> Dict[str, Any]:
    """在工作线程中读取并按 mtime 刷新本地行业/概念缓存，避免阻塞事件循环。"""
    industry: Optional[str] = None
    concepts: List[str] = []
    with _local_map_lock:
        try:
            if _INDUSTRY_MAP_PATH.exists():
                mtime = _INDUSTRY_MAP_PATH.stat().st_mtime
                if mtime != _local_map_cache["industry_mtime"]:
                    raw = json.loads(_INDUSTRY_MAP_PATH.read_text(encoding="utf-8"))
                    _local_map_cache["industry_map"] = raw.get("map", {}) if isinstance(raw, dict) else {}
                    _local_map_cache["industry_mtime"] = mtime
                industry = _local_map_cache["industry_map"].get(code)
        except Exception:
            logger.debug("读取本地行业映射缓存失败", exc_info=True)

        try:
            if _CONCEPT_MAP_PATH.exists():
                mtime = _CONCEPT_MAP_PATH.stat().st_mtime
                if mtime != _local_map_cache["concept_mtime"]:
                    raw = json.loads(_CONCEPT_MAP_PATH.read_text(encoding="utf-8"))
                    _local_map_cache["concept_map"] = raw.get("map", {}) if isinstance(raw, dict) else {}
                    _local_map_cache["concept_mtime"] = mtime
                found = _local_map_cache["concept_map"].get(code)
                if isinstance(found, list):
                    concepts = filter_theme_echelon_concepts([str(c) for c in found if c])[:12]
        except Exception:
            logger.debug("读取本地概念映射缓存失败", exc_info=True)

    return {"industry": industry, "concepts": concepts}


async def _load_local_tags(code: str) -> Dict[str, Any]:
    return await asyncio.to_thread(_load_local_tags_sync, code)


# ── 上游抓取 ──────────────────────────────────────────────────────


def _build_query_params(tab: str, page: int, page_size: int, yyyymmdd: str = "") -> Dict[str, Any]:
    if tab == "industry":
        market, datetype = "90", "2"
    elif tab == "concept":
        market, datetype = "90", "3"
    else:
        market, datetype = "", ""
    return {
        "version": 101,
        "cver": 100,
        "date": yyyymmdd,
        "StartPage": page,
        "NumPerPage": min(page_size, MAX_NUM_PER_PAGE),
        "sortflag": 6,
        "desc": 1,
        "market": market,
        "datetype": datetype,
    }


async def _fetch_page(
    client: httpx.AsyncClient,
    tab: str,
    page: int,
    yyyymmdd: str,
    page_size: int = MAX_NUM_PER_PAGE,
    retries: int = 2,
) -> Dict[str, Any]:
    params = _build_query_params(tab, page, page_size, yyyymmdd)
    last_exc: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            resp = await client.get(EM_DARKTRADE_URL, params=params)
            if resp.status_code in (429, 403):
                raise RateLimitError(f"上游限流/拒绝 ({resp.status_code})")
            resp.raise_for_status()
            payload = resp.json()
            if not isinstance(payload, dict):
                raise RuntimeError("上游返回非 JSON 对象")
            errid = payload.get("errid")
            if errid != 0:
                errmsg = str(payload.get("errmsg") or "unknown")
                if errid == -2:
                    # 明确超出历史范围或参数错误，不重试
                    raise LookupError(f"上游无该日期暗盘数据: {errmsg}")
                raise RuntimeError(f"上游返回错误 errid={errid}: {errmsg}")
            return payload
        except (LookupError, RateLimitError):
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                await asyncio.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"暗盘接口第 {page} 页抓取失败: {type(last_exc).__name__}")


async def fetch_darktrade_tab(tab: str, target_date: Optional[str] = None) -> Dict[str, Any]:
    """
    全量拉取指定 Tab（stock/industry/concept）与目标日期的暗盘榜单。
    首屏与后续页共用同一循环级并发信号量，并受单一采集总预算超时约束（覆盖排队、首屏、重试和翻页）。
    """
    if tab not in VALID_TABS:
        raise ValueError(f"不支持的榜单类型: {tab}")
    yyyymmdd = target_date.replace("-", "") if target_date else ""
    total_timeout = COLLECTION_TIMEOUT_STOCK if tab == "stock" else COLLECTION_TIMEOUT_BOARDS
    sem = _get_fetch_semaphore()

    async def _run_collection() -> Tuple[str, int, List[Dict[str, Any]]]:
        client = await _get_http_client()
        # 首屏与后续页共用同一个并发信号量，均处于 total_timeout 预算之内
        async with sem:
            first = await _fetch_page(client, tab, page=1, yyyymmdd=yyyymmdd)
        actual_date = parse_yyyymmdd(first.get("1"))
        if not actual_date:
            raise RuntimeError("上游未返回有效交易日")
        total_expected = int(_safe_int(first.get("2")) or 0)
        first_rows = first.get("data") or []
        if total_expected <= 0 or not first_rows:
            raise LookupError(f"交易日 {actual_date} 暗盘数据为空")

        all_raw = list(first_rows)
        total_pages = max(1, math.ceil(total_expected / MAX_NUM_PER_PAGE))

        if total_pages > 1:
            async def _load_one(pg: int) -> List[Dict[str, Any]]:
                async with sem:
                    if PAGE_DELAY_SECONDS > 0:
                        await asyncio.sleep(PAGE_DELAY_SECONDS)
                    # 后续翻页固定使用 actual_date 并逐页校验返回日期，防止混入其他交易日
                    data = await _fetch_page(client, tab, page=pg, yyyymmdd=actual_date.replace("-", ""))
                    page_date = parse_yyyymmdd(data.get("1"))
                    if page_date != actual_date:
                        raise RuntimeError(
                            f"暗盘翻页日期不一致 ({tab} page={pg}): expected={actual_date}, got={page_date}"
                        )
                    return data.get("data") or []

            tasks = [asyncio.create_task(_load_one(p)) for p in range(2, total_pages + 1)]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
                errors = [t.exception() for t in done if not t.cancelled()]
                limit_error = next((exc for exc in errors if isinstance(exc, RateLimitError)), None)
                failure = limit_error or next((exc for exc in errors if exc is not None), None)
                if failure is not None:
                    raise failure
                for t in tasks:
                    all_raw.extend(t.result())
            except BaseException:
                for t in tasks:
                    if not t.done():
                        t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise

        return actual_date, total_expected, all_raw

    actual_date, total_expected, all_raw = await asyncio.wait_for(_run_collection(), timeout=total_timeout)

    parsed_items: List[Dict[str, Any]] = []
    source_times: List[str] = []
    for raw in all_raw:
        item = parse_darktrade_item(raw, tab, actual_date)
        if item:
            parsed_items.append(item)
            if item.get("sourceTime"):
                source_times.append(item["sourceTime"])

    deduped = dedupe_items(parsed_items)
    # 精确浮点比例校验（修复 90/101=89.11% 因 int() 截断误通过的缺陷）
    if total_expected > 0 and len(deduped) < total_expected * COVERAGE_THRESHOLD:
        raise RuntimeError(
            f"暗盘数据覆盖不足 ({tab} {actual_date}): {len(deduped)}/{total_expected}"
        )

    latest_source_time = max(source_times) if source_times else ""
    return {
        "tab": tab,
        "requestedDate": target_date,
        "tradeDate": actual_date,
        "sourceTime": latest_source_time,
        "totalExpected": total_expected,
        "items": deduped,
        "isFinal": _is_snapshot_final(actual_date, latest_source_time),
        "dateMismatch": bool(target_date and actual_date != target_date),
    }


# ── 核心 Service（缓存 + Singleflight + DB） ──────────────────────


class DarkPoolService:
    def __init__(self, repository: Optional[DarkPoolRepository] = None) -> None:
        self._store = repository or dark_pool_repository
        # OrderedDict[(tab, trade_date)] = (version, expires_at, batch, items)
        self._cache: "OrderedDict[Tuple[str, str], Tuple[int, float, Dict[str, Any], List[Dict[str, Any]]]]" = OrderedDict()
        self._inflight: Dict[Tuple[str, str], asyncio.Task] = {}
        self._boards_inflight: Dict[Optional[str], asyncio.Task[Dict[str, Any]]] = {}
        self._guards: Dict[str, CollectorGuard] = {
            "boards": CollectorGuard("boards", base_interval_min=1),
            "stock": CollectorGuard("stock", base_interval_min=5),
        }

    def _guard_for(self, tab: str) -> CollectorGuard:
        return self._guards["stock"] if tab == "stock" else self._guards["boards"]

    def get_collector_status(self, tab: Optional[str] = None) -> Dict[str, Any]:
        if tab:
            return self._guard_for(tab).snapshot()
        return {k: g.snapshot() for k, g in self._guards.items()}

    def _cache_get(self, tab: str, trade_date: str) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
        key = (tab, trade_date)
        entry = self._cache.get(key)
        if not entry:
            return None
        _version, expires_at, batch, items = entry
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        self._cache.move_to_end(key)
        return batch, items

    def _cache_put(self, tab: str, trade_date: str, batch: Dict[str, Any], items: List[Dict[str, Any]]) -> None:
        key = (tab, trade_date)
        ttl = CACHE_TTL_FINAL_SECONDS if batch.get("isFinal") else CACHE_TTL_LIVE_SECONDS
        self._cache[key] = (int(batch["activeVersion"]), time.monotonic() + ttl, batch, items)
        self._cache.move_to_end(key)
        while len(self._cache) > CACHE_MAX_ENTRIES:
            self._cache.popitem(last=False)

    def _cache_invalidate_tab_date(self, tab: str, trade_date: str) -> None:
        self._cache.pop((tab, trade_date), None)

    async def sync_tab(
        self,
        tab: str,
        target_date: Optional[str] = None,
        force: bool = False,
        record_guard: bool = True,
    ) -> Dict[str, Any]:
        """
        同键 singleflight 同步单个榜单并原子发布至 MySQL。
        若另一个协程/worker 正在同步同一键，复用其任务结果。
        """
        normalized_date = normalize_trade_date_param(target_date)
        flight_key = (tab, normalized_date or "latest")
        task = self._inflight.get(flight_key)
        if task is None or task.done():
            task = asyncio.create_task(self._do_sync_tab(tab, normalized_date, force, record_guard))
            self._inflight[flight_key] = task

        def _cleanup(t: asyncio.Task) -> None:
            if self._inflight.get(flight_key) is t:
                self._inflight.pop(flight_key, None)

        task.add_done_callback(_cleanup)
        return await asyncio.shield(task)

    async def _do_sync_tab(
        self,
        tab: str,
        target_date: Optional[str],
        force: bool,
        record_guard: bool = True,
    ) -> Dict[str, Any]:
        lock_scope = f"{tab}:{target_date or 'latest'}"
        async with self._store.collection_lock(lock_scope) as acquired:
            if not acquired:
                # 若锁被占用，等待极短时间后返回 DB 最新结果
                batch = await self._store.get_batch(tab, target_date, allow_previous=True)
                return {
                    "tab": tab,
                    "tradeDate": batch["tradeDate"] if batch else target_date,
                    "published": False,
                    "reason": "locked",
                    "totalSaved": batch["totalSaved"] if batch else 0,
                }

            if not force and target_date:
                existing = await self._store.get_batch(tab, target_date, allow_previous=False)
                if existing and existing.get("isFinal") and existing.get("totalSaved", 0) > 0:
                    return {
                        "tab": tab,
                        "tradeDate": target_date,
                        "published": False,
                        "reason": "already_final",
                        "totalSaved": existing["totalSaved"],
                    }

            started = time.monotonic()
            guard = self._guard_for(tab)
            # 所有上游调用（无论最新或指定日期、是否强刷）均共享冷却保护
            if guard.is_cooling_down():
                st = guard.snapshot()
                return {
                    "tab": tab,
                    "tradeDate": target_date,
                    "published": False,
                    "reason": "cooldown",
                    "cooldownUntil": st.get("cooldownUntil"),
                    "totalSaved": 0,
                }

            try:
                fetched = await fetch_darktrade_tab(tab, target_date=target_date)
            except Exception as exc:
                if record_guard and not isinstance(exc, LookupError):
                    guard.record_failure(exc)
                raise

            actual_date = fetched["tradeDate"]
            version = int(time.time() * 1000)
            now = shanghai_now()
            published = await self._store.publish_snapshot(
                tab=tab,
                trade_date=actual_date,
                version=version,
                items=fetched["items"],
                source_time=fetched["sourceTime"],
                fetched_at=now,
                total_expected=fetched["totalExpected"],
                is_final=fetched["isFinal"],
            )
            intraday_saved = 0
            # 仅在日快照成功发布且处于当日合法交易窗口（含可信源时间）时写入分时点
            if published and actual_date == now.date().isoformat() and is_trading_day(now):
                mapped = resolve_session_and_sample_time(fetched["sourceTime"], now=now)
                if mapped:
                    sample_time, session = mapped
                    try:
                        intraday_saved = await self._store.save_intraday_points(
                            tab=tab,
                            trade_date=actual_date,
                            sample_time=sample_time,
                            source_time=fetched["sourceTime"],
                            session=session,
                            items=fetched["items"],
                        )
                    except Exception:
                        logger.warning("[暗盘] 写入盘中分时采样失败(%s %s %s)", tab, actual_date, sample_time, exc_info=True)

            if published:
                self._cache_invalidate_tab_date(tab, actual_date)
                batch = await self._store.get_batch(tab, actual_date, allow_previous=False)
                if batch:
                    self._cache_put(tab, actual_date, batch, fetched["items"])
            elapsed = round(time.monotonic() - started, 2)
            if record_guard:
                guard.record_success(elapsed, now=now)
            logger.info(
                "[暗盘] 同步 %s date=%s saved=%d/%d intra=%d time=%s final=%s published=%s cost=%.2fs",
                tab,
                actual_date,
                len(fetched["items"]),
                fetched["totalExpected"],
                intraday_saved,
                fetched["sourceTime"],
                fetched["isFinal"],
                published,
                elapsed,
            )
            return {
                "tab": tab,
                "requestedDate": target_date,
                "tradeDate": actual_date,
                "sourceTime": fetched["sourceTime"],
                "totalExpected": fetched["totalExpected"],
                "totalSaved": len(fetched["items"]),
                "intradaySaved": intraday_saved,
                "isFinal": fetched["isFinal"],
                "published": published,
                "dateMismatch": fetched["dateMismatch"],
                "costSeconds": elapsed,
            }

    async def _sync_boards_round(
        self,
        *,
        target_date: Optional[str] = None,
        force: bool = False,
        respect_interval: bool = False,
    ) -> Dict[str, Any]:
        """同一日期的板块采集入口共享整轮任务和熔断计数。"""
        target_date = normalize_trade_date_param(target_date)
        task = self._boards_inflight.get(target_date)
        if task is None or task.done():
            guard = self._guards["boards"]
            now = shanghai_now()
            if respect_interval and not force and not guard.is_cooling_down(now) and guard.should_skip_by_interval(now):
                return {"skipped": True, "reason": "throttled", "results": {}, "status": guard.snapshot(now)}

            task = asyncio.create_task(self._collect_boards_round(target_date, force))
            self._boards_inflight[target_date] = task

            def _cleanup(finished: asyncio.Task) -> None:
                if self._boards_inflight.get(target_date) is finished:
                    self._boards_inflight.pop(target_date, None)

            task.add_done_callback(_cleanup)

        return await asyncio.shield(task)

    async def _collect_boards_round(self, target_date: Optional[str], force: bool) -> Dict[str, Any]:
        guard = self._guards["boards"]
        now = shanghai_now()
        if guard.is_cooling_down(now):
            st = guard.snapshot(now)
            return {
                "skipped": True,
                "reason": "cooldown",
                "results": {
                    t: {
                        "tab": t,
                        "tradeDate": target_date,
                        "published": False,
                        "reason": "cooldown",
                        "cooldownUntil": st.get("cooldownUntil"),
                        "totalSaved": 0,
                    }
                    for t in ("industry", "concept")
                },
                "status": st,
            }
        round_started = time.monotonic()
        results: Dict[str, Any] = {}
        first_err: Optional[Exception] = None
        rate_limit_err: Optional[RateLimitError] = None
        for idx, tab in enumerate(("industry", "concept")):
            try:
                results[tab] = await self.sync_tab(tab, target_date=target_date, force=force, record_guard=False)
                if results[tab].get("reason") == "cooldown":
                    break
            except Exception as exc:
                logger.warning("[暗盘分时] 同步 %s 失败: %s", tab, exc)
                results[tab] = {"tab": tab, "published": False, "error": type(exc).__name__}
                if isinstance(exc, RateLimitError):
                    rate_limit_err = exc
                    break
                if first_err is None and not isinstance(exc, LookupError):
                    first_err = exc
            if idx == 0:
                await asyncio.sleep(0.15)
        round_cost = round(time.monotonic() - round_started, 2)
        failure_err = rate_limit_err or first_err
        if failure_err is not None:
            guard.record_failure(failure_err)
        elif len(results) == 2 and all(not (r.get("error") or r.get("reason")) for r in results.values()):
            guard.record_success(round_cost)
        return {"skipped": False, "results": results, "status": guard.snapshot()}

    async def sync_boards_intraday(self, force: bool = False) -> Dict[str, Any]:
        """高频轻量采集行业(50)+概念(137)（仅 3 req/min），按完整轮次计熔断冷却与自适应降频。"""
        return await self._sync_boards_round(target_date=None, force=force, respect_interval=True)

    async def prune_intraday_retention(self, keep_trading_days: int = INTRADAY_RETENTION_TRADING_DAYS) -> Dict[str, Any]:
        """清理超出留存交易日窗口的盘中分时采样记录（不影响日终定稿表）。"""
        recent_days = get_recent_trading_days(shanghai_now().date(), keep_trading_days)
        if not recent_days:
            return {"deleted": 0, "cutoffDate": None}
        cutoff = recent_days[0]
        deleted = await self._store.prune_intraday_before(cutoff)
        if deleted:
            logger.info("[暗盘] 清理过期分时采样: cutoff=%s deleted=%d", cutoff, deleted)
        return {"deleted": deleted, "cutoffDate": cutoff}

    async def sync_all_tabs(
        self,
        target_date: Optional[str] = None,
        force: bool = False,
    ) -> Dict[str, Any]:
        """顺序/温和节流同步 industry+concept（整轮计数）与 stock。"""
        board_round = await self._sync_boards_round(target_date=target_date, force=force, respect_interval=False)
        results: Dict[str, Any] = dict(board_round.get("results") or {})
        await asyncio.sleep(0.3)
        try:
            results["stock"] = await self.sync_tab("stock", target_date=target_date, force=force)
        except Exception as exc:
            logger.warning("[暗盘] 同步 stock (%s) 失败: %s", target_date or "latest", exc)
            results["stock"] = {"tab": "stock", "published": False, "error": type(exc).__name__}
        return results

    async def backfill_recent_days(self, days: int = 5) -> Dict[str, Any]:
        """回补最近 N 个 A 股交易日的全部暗盘榜单（已定稿完整日期自动跳过）。"""
        now = shanghai_now()
        today = now.date()
        # 盘前 09:30 前只回补上一交易日及之前
        end_date = today
        if is_trading_day(today) and now.time() < dt_time(9, 30):
            target_days = get_recent_trading_days(today, days + 1)[:-1]
        else:
            target_days = get_recent_trading_days(end_date, days)

        summary: Dict[str, Any] = {}
        for d in target_days:
            # 跳过非今日且全部 3 个 tab 均已定稿的日期
            if d < today.isoformat():
                all_ready = True
                for tab in VALID_TABS:
                    b = await self._store.get_batch(tab, d, allow_previous=False)
                    if not (b and b.get("isFinal") and b.get("totalSaved", 0) > 0):
                        all_ready = False
                        break
                if all_ready:
                    summary[d] = {"skipped": True, "reason": "already_final"}
                    continue
            summary[d] = await self.sync_all_tabs(target_date=d, force=False)
            await asyncio.sleep(0.4)
        return summary

    async def ensure_today_intraday_seed(self) -> Dict[str, Any]:
        """若当前为交易日盘中/午休/盘后（09:30–15:59）且分时表尚无点位，触发一次真实快照补种。"""
        now = shanghai_now()
        minutes = now.hour * 60 + now.minute
        if not (is_trading_day(now) and (570 <= minutes <= 959)):
            return {"seeded": False, "reason": "outside_window"}
        today_iso = now.date().isoformat()
        results: Dict[str, Any] = {}
        for tab in ("industry", "concept", "stock"):
            meta = await self._store.count_intraday_samples(tab, today_iso)
            if meta.get("pointCount", 0) == 0:
                results[tab] = await self.sync_tab(tab, target_date=None, force=False)
            else:
                results[tab] = {"skipped": True, "pointCount": meta["pointCount"]}
        return {"seeded": True, "results": results}

    async def _load_tab_data(
        self,
        tab: str,
        trade_date: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]], bool, Optional[str]]:
        """
        加载指定榜单与交易日的有效快照。
        返回: (batch, items, degraded, notice)
        """
        if tab not in VALID_TABS:
            raise ValueError(f"不支持的榜单类型: {tab}")
        req_date = normalize_trade_date_param(trade_date)
        degraded = False
        notice: Optional[str] = None

        # 管理员显式强刷：先尝试回源（受全局熔断冷却约束），失败保留 DB 上次有效结果并标 degraded
        if force_refresh:
            try:
                res = await self.sync_tab(tab, target_date=req_date, force=True)
                if res.get("reason") == "cooldown":
                    degraded = True
                    notice = f"上游限流熔断冷却中（预计 {res.get('cooldownUntil') or '稍后'} 恢复），已展示上次有效快照"
            except LookupError:
                degraded = True
                notice = f"所选日期 {req_date} 暂无上游暗盘数据，已回退至最近有效快照"
            except Exception:
                degraded = True
                notice = "上游暗盘接口暂不可用，已展示上次成功快照"

        # 1. 先查内存缓存 / DB 精确日期（普通 GET 仅读库与回退，不触发上游采集与写入）
        if req_date:
            cached = self._cache_get(tab, req_date)
            if cached:
                return cached[0], cached[1], degraded, notice
            batch = await self._store.get_batch(tab, req_date, allow_previous=False)
            if batch:
                items = await self._store.load_snapshot(tab, batch["tradeDate"], batch["activeVersion"])
                if items:
                    self._cache_put(tab, batch["tradeDate"], batch, items)
                    return batch, items, degraded, notice

        # 2. 回退最新有效快照（allow_previous=True）
        batch = await self._store.get_batch(tab, req_date, allow_previous=True)
        if batch:
            cached = self._cache_get(tab, batch["tradeDate"])
            if cached and cached[0]["activeVersion"] == batch["activeVersion"]:
                if req_date and batch["tradeDate"] != req_date and not notice:
                    notice = f"所选日期 {req_date} 暂无快照，已展示最近有效交易日 {batch['tradeDate']}"
                return cached[0], cached[1], degraded or bool(req_date and batch["tradeDate"] != req_date), notice
            items = await self._store.load_snapshot(tab, batch["tradeDate"], batch["activeVersion"])
            if items:
                self._cache_put(tab, batch["tradeDate"], batch, items)
                if req_date and batch["tradeDate"] != req_date and not notice:
                    notice = f"所选日期 {req_date} 暂无快照，已展示最近有效交易日 {batch['tradeDate']}"
                return batch, items, degraded or bool(req_date and batch["tradeDate"] != req_date), notice

        raise LookupError("暂无可用暗盘资金快照")

    async def get_dates(self) -> Dict[str, Any]:
        dates = await self._store.get_available_dates(limit=60)
        latest = dates[0]["date"] if dates else None
        # 若库中暂无日期，补充最近交易日提示
        today_iso = shanghai_now().date().isoformat()
        return {
            "dates": dates,
            "latestDate": latest,
            "today": today_iso,
            "isTradingDay": is_trading_day(shanghai_now()),
            "sourceName": "eastmoney_darktrade",
        }

    async def get_overview(
        self,
        *,
        tab: str = "stock",
        trade_date: Optional[str] = None,
        bar_mode: str = "in",
        scatter_scope: str = "top200",
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        batch, items, degraded, notice = await self._load_tab_data(
            tab, trade_date=trade_date, force_refresh=force_refresh
        )
        intraday_meta = await self._store.count_intraday_samples(tab, batch["tradeDate"])
        guard_status = self.get_collector_status(tab)
        if guard_status["state"] == "cooldown" and not notice:
            degraded = True
            notice = f"上游限流熔断冷却中（预计 {guard_status['cooldownUntil']} 恢复），已展示上次有效快照"
        return {
            "tab": tab,
            "tradeDate": batch["tradeDate"],
            "requestedDate": normalize_trade_date_param(trade_date) or batch["tradeDate"],
            "sourceTime": batch["sourceTime"],
            "fetchedAt": batch["fetchedAt"],
            "totalExpected": batch["totalExpected"],
            "totalSaved": batch["totalSaved"],
            "isFinal": batch["isFinal"],
            "sourceName": batch["sourceName"],
            "degraded": degraded,
            "notice": notice,
            "collectorStatus": guard_status,
            "intradayMeta": intraday_meta,
            "kpis": compute_kpis(items, tab),
            "bars": {
                "mode": "out" if bar_mode == "out" else "in",
                "items": compute_bars(items, mode=bar_mode, limit=8),
            },
            "scatter": compute_scatter(items, tab=tab, scope=scatter_scope),
        }

    async def get_intraday(
        self,
        *,
        tab: str = "stock",
        code: Optional[str] = None,
        trade_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """获取指定榜单及标的当日的真实盘中暗盘分时曲线与区间净额。"""
        if tab not in VALID_TABS:
            raise ValueError(f"不支持的榜单类型: {tab}")
        batch, items, degraded, notice = await self._load_tab_data(tab, trade_date=trade_date)
        actual_date = batch["tradeDate"]
        guard_status = self.get_collector_status(tab)
        expected_interval = int(guard_status["effectiveIntervalMin"])
        intraday_meta = await self._store.count_intraday_samples(tab, actual_date)

        # 构建候选标的（按暗盘净流入优先 + 绝对体量，控制下拉简洁）
        sorted_items = sorted(
            items,
            key=lambda x: (x.get("darkNet") if x.get("darkNet") is not None else -1e18),
            reverse=True,
        )
        symbol_pool = sorted_items if tab != "stock" else sorted_items[:60]

        if code is not None and str(code).strip() != "":
            clean_code = validate_code_for_tab(code, tab)
            target = next((x for x in items if x["code"] == clean_code), None)
            if not target:
                raise LookupError("NOT_FOUND")
        else:
            target = sorted_items[0] if sorted_items else None

        symbols = [
            {
                "code": x["code"],
                "name": x["name"],
                "darkNetYi": _to_yi(x.get("darkNet")),
            }
            for x in symbol_pool
        ]
        if target and not any(s["code"] == target["code"] for s in symbols):
            symbols.insert(
                0,
                {
                    "code": target["code"],
                    "name": target["name"],
                    "darkNetYi": _to_yi(target.get("darkNet")),
                },
            )

        points: List[Dict[str, Any]] = []
        if target and intraday_meta["pointCount"] > 0:
            raw_points = await self._store.get_intraday_series(
                tab=tab,
                trade_date=actual_date,
                code=target["code"],
            )
            points = build_intraday_points_with_deltas(raw_points, expected_interval_min=expected_interval)

        return {
            "tab": tab,
            "tradeDate": actual_date,
            "code": target["code"] if target else None,
            "name": target["name"] if target else None,
            "sampleCount": len(points),
            "firstTime": intraday_meta["firstTime"],
            "lastTime": intraday_meta["lastTime"],
            "expectedIntervalMin": expected_interval,
            "intervalLabel": f"{guard_status['effectiveIntervalMin']}分钟采样" if tab != "stock" else "5分钟采样",
            "collectorStatus": guard_status,
            "degraded": degraded or guard_status["state"] == "cooldown",
            "notice": notice,
            "symbols": symbols,
            "points": points,
        }

    async def get_ranking(
        self,
        *,
        tab: str = "stock",
        trade_date: Optional[str] = None,
        dir_filter: str = "all",
        quad_filter: str = "all",
        q: str = "",
        sort_by: str = "darkNet",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        batch, items, degraded, notice = await self._load_tab_data(tab, trade_date=trade_date)
        filtered = filter_and_sort_items(
            items,
            dir_filter=dir_filter,
            quad_filter=quad_filter,
            q=q,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        total = len(filtered)
        safe_size = max(10, min(int(page_size), 50))
        total_pages = max(1, math.ceil(total / safe_size))
        safe_page = max(1, min(int(page), total_pages))
        start = (safe_page - 1) * safe_size
        page_rows = [
            {**serialize_item(x), "rank": start + idx + 1}
            for idx, x in enumerate(filtered[start:start + safe_size])
        ]
        return {
            "tab": tab,
            "tradeDate": batch["tradeDate"],
            "sourceTime": batch["sourceTime"],
            "fetchedAt": batch["fetchedAt"],
            "isFinal": batch["isFinal"],
            "degraded": degraded,
            "notice": notice,
            "total": total,
            "allTotal": len(items),
            "page": safe_page,
            "pageSize": safe_size,
            "totalPages": total_pages,
            "sortBy": sort_by if sort_by in SORT_FIELDS else "darkNet",
            "sortOrder": "asc" if sort_order == "asc" else "desc",
            "items": page_rows,
        }

    async def get_detail(
        self,
        *,
        tab: str,
        code: str,
        trade_date: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        clean_code = validate_code_for_tab(code, tab)
        batch, items, degraded, notice = await self._load_tab_data(tab, trade_date=trade_date)
        target = next((x for x in items if x["code"] == clean_code), None)
        if not target:
            return None
        history = await self._store.get_item_history(
            tab=tab,
            code=clean_code,
            end_date=batch["tradeDate"],
            limit=5,
        )
        tags = await _load_local_tags(clean_code) if tab == "stock" else {"industry": None, "concepts": []}
        return {
            "tab": tab,
            "tradeDate": batch["tradeDate"],
            "sourceTime": target.get("sourceTime") or batch["sourceTime"],
            "isFinal": batch["isFinal"],
            "degraded": degraded,
            "notice": notice,
            "item": serialize_item(target),
            "summary": build_factual_summary(target, tab),
            "tags": tags,
            "history": [serialize_item(h) for h in history],
            "historyNote": (
                f"展示已落库最近 {len(history)} 个交易日真实快照"
                if history
                else "暂无更多历史快照，将随每日收盘归档持续积累"
            ),
        }

    async def export_csv(
        self,
        *,
        tab: str = "stock",
        trade_date: Optional[str] = None,
        dir_filter: str = "all",
        quad_filter: str = "all",
        q: str = "",
        sort_by: str = "darkNet",
        sort_order: str = "desc",
    ) -> Tuple[bytes, str]:
        batch, items, _degraded, _notice = await self._load_tab_data(tab, trade_date=trade_date)
        filtered = filter_and_sort_items(
            items,
            dir_filter=dir_filter,
            quad_filter=quad_filter,
            q=q,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        data = build_csv_bytes(filtered, tab, batch["tradeDate"], batch["sourceTime"])
        filename = f"暗盘资金_{TAB_LABELS.get(tab, tab)}_{batch['tradeDate']}.csv"
        return data, filename


dark_pool_service = DarkPoolService()
