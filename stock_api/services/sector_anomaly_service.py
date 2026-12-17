"""
板块异动监控服务（真实数据源版）
- 板块实时异动榜：东财 getAllBKChanges（20s TTL + 单飞）+ 概念板块快照/MySQL 历史成交额对比
- 板块行情与图表：东财分时与 K 线，MySQL 缓存分时、归档收盘点位和历史资金
- 板块成分股：eastmoney_api.fetch_board_constituent_stocks + 流通市值加权贡献度公式
- 关联板块：基于成分股重合度（stock_concept_map）与多日收益率同向度计算，附明确口径说明
- 历史追踪：基于 concept_board_daily / fetch_board_kline 计算真实 T+1 / T+3 / T+5 / T+10 表现
- AI 复盘：复用 ai_llm_service 生成结构化板块复盘（带合规词过滤与明确降级标识）
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
import json
import logging
import math
import re
import time
from datetime import date, datetime, time as clock_time, timedelta
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import asyncmy
import httpx

from services.ai_llm_service import ai_llm_service
from services.anomaly_workbench_service import (
    AI_DISCLAIMER,
    CHANGE_TYPE_META,
    _fetch_em_board_changes,
    _format_trade_header,
    _is_limit_up,
    get_eastmoney_stock_event_sample,
)
from services.stock_workbench_service import check_compliance_forbidden_words
from stock_ai_system import eastmoney_api
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import is_a_share_session

logger = logging.getLogger(__name__)
SH_TZ = ZoneInfo("Asia/Shanghai")

_SECTOR_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{2,20}$")
_NAME_DIRECTION: Dict[str, int] = {meta[0]: meta[3] for meta in CHANGE_TYPE_META.values()}
_BROAD_POOL_EXACT = frozenset({
    "融资融券", "深股通", "沪股通", "富时罗素", "标普概念", "MSCI中国", "HS300_",
    "中证500", "上证50_", "上证180_", "创业板综", "微盘股", "ST股", "低价股",
    "百元股", "机构重仓", "基金重仓", "基金减仓", "证金持股", "社保重仓", "QFII重仓",
    "北向重仓", "转融券标的", "久不分红", "连续亏损", "疑似减持受限", "破净股",
    "高股息精选", "股权激励", "预盈预增", "预亏预减", "东方财富热股", "B股", "AH股",
    "送转预期", "高送转", "举牌概念", "参股新三板", "独角兽", "IPO受益", "历史新低",
    "历史新高", "AB股", "创投", "股权转让",
})
_BROAD_POOL_PATTERN = re.compile(r"^(?:昨日|疑似|\d{4}[中早晚季年]报预|HS300|上证\d+|深证\d+|中证\d+)")


def _is_broad_pool_sector(name: str) -> bool:
    clean = str(name or "").strip()
    return clean in _BROAD_POOL_EXACT or bool(_BROAD_POOL_PATTERN.match(clean))


_board_snapshot_cache: Dict[str, Any] = {"ts": 0.0, "fail_ts": 0.0, "by_name": {}, "by_code": {}}
_board_snapshot_lock: Optional[asyncio.Lock] = None
_sector_rows_cache: Dict[str, Any] = {"ts": 0.0, "rows": [], "degraded": False}
_sector_rows_task: Optional[asyncio.Task] = None
_timeseries_intraday_cache: Dict[str, Any] = {"ts": 0.0, "fail_ts": 0.0, "today": "", "date": "", "snapshots": []}
_timeseries_intraday_lock: Optional[asyncio.Lock] = None
_ai_review_guard = asyncio.Semaphore(2)
_ai_review_inflight: Dict[str, asyncio.Task] = {}
_sector_kline_cache: "OrderedDict[Tuple[str, int], Dict[str, Any]]" = OrderedDict()
_SECTOR_KLINE_CACHE_MAX = 256
DETAIL_BUDGET = 4.8

_sector_ai_cache: Dict[str, Dict[str, Any]] = {}


def _get_board_snapshot_lock() -> asyncio.Lock:
    global _board_snapshot_lock
    if _board_snapshot_lock is None:
        _board_snapshot_lock = asyncio.Lock()
    return _board_snapshot_lock


def _get_timeseries_lock() -> asyncio.Lock:
    global _timeseries_intraday_lock
    if _timeseries_intraday_lock is None:
        _timeseries_intraday_lock = asyncio.Lock()
    return _timeseries_intraday_lock


def validate_sector_code(raw_code: str) -> str:
    """校验板块代码格式，防止注入或路径穿越。"""
    cleaned = str(raw_code or "").strip()
    if not cleaned or not _SECTOR_CODE_RE.fullmatch(cleaned):
        raise ValueError("板块代码格式不合法")
    return cleaned


def _number(value: Any) -> Optional[float]:
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _age_seconds(observed_at: Optional[str]) -> float:
    if not observed_at:
        return math.inf
    return max(0, (datetime.now(SH_TZ) - datetime.fromisoformat(observed_at)).total_seconds())


async def _bounded(awaitable, timeout: float, fallback):
    try:
        return await asyncio.wait_for(awaitable, timeout=max(0, timeout))
    except asyncio.TimeoutError:
        return fallback


def _classify_board_anomaly(top_types: List[Dict[str, Any]], change_pct: Optional[float], total_changes: Optional[int]) -> Tuple[str, str]:
    """根据东财异动明细归纳主异动类型 key 与中文标签。"""
    if change_pct is not None and change_pct <= -1.5:
        return "warning", "异动预警"
    if top_types:
        top_name = str(top_types[0].get("name") or "")
        if any(word in top_name for word in ("跳水", "下跌", "卖盘", "打开涨停")):
            return "warning", top_name
        if change_pct is not None and change_pct > 0 and any(word in top_name for word in ("火箭发射", "快速反弹", "拉升")):
            return "rapid_rise", top_name
        if "大笔买入" in top_name or "买盘" in top_name:
            return "capital_inflow", top_name
        if "涨停" in top_name:
            return "limit_up_cluster", top_name
    if change_pct is not None:
        if change_pct >= 2.0 and total_changes is not None and total_changes >= 200:
            return "rapid_rise", "快速拉升"
        if change_pct >= 1.0:
            return "sustained_strong", "持续走强"
    if total_changes is None:
        return "realtime", "异动次数未知"
    return "realtime", "盘中异动" if total_changes else "常规跟踪"


def calc_sector_anomaly_score(
    change_pct: Optional[float],
    total_changes: Optional[int],
    main_net_inflow_wan: Optional[float],
    turnover_change_pct: Optional[float],
) -> Tuple[float, str, List[Dict[str, Any]]]:
    """
    可解释的规则异动强度评分（满分 10.0 分）：
    1. 涨跌幅动能 (0~3.5): min(3.5, |涨跌幅| * 0.5)
    2. 异动频次密度 (0~3.0): min(3.0, ln(1 + 异动次数) * 0.36)
    3. 主力资金共振 (0~2.5): 同向净流入按金额对数折算
    4. 成交额放量度 (0~1.0): 较前日放量幅度折算（无历史基准时记 0 并说明）
    """
    pct_score = round(min(3.5, abs(float(change_pct or 0.0)) * 0.5), 2)
    freq_score = round(min(3.0, math.log1p(max(0, int(total_changes or 0))) * 0.36), 2)

    cap_score = 0.0
    if main_net_inflow_wan is not None and change_pct is not None:
        inflow = float(main_net_inflow_wan)
        same_dir = (inflow > 0 and change_pct >= 0) or (inflow < 0 and change_pct < 0)
        if same_dir and abs(inflow) >= 1000:
            cap_score = round(min(2.5, math.log10(abs(inflow) / 1000.0 + 1.0) * 0.9), 2)

    vol_score = 0.0
    if turnover_change_pct is not None and turnover_change_pct > 0:
        vol_score = round(min(1.0, float(turnover_change_pct) / 150.0), 2)

    total = round(min(10.0, pct_score + freq_score + cap_score + vol_score), 1)
    level = "极强" if total >= 8.0 else ("强" if total >= 6.0 else ("中等" if total >= 4.0 else "一般"))
    breakdown = [
        {"factor": "涨跌幅动能", "score": pct_score, "max": 3.5, "basis": f"当前涨跌幅 {change_pct:+.2f}%" if change_pct is not None else "暂无涨跌幅数据"},
        {"factor": "异动频次密度", "score": freq_score, "max": 3.0, "basis": f"累计触发异动 {total_changes} 次" if total_changes is not None else "暂无异动次数数据"},
        {
            "factor": "主力资金共振",
            "score": cap_score,
            "max": 2.5,
            "basis": (
                f"主力净流入 {main_net_inflow_wan / 10000.0:+.2f} 亿元"
                if main_net_inflow_wan is not None
                else "暂无资金数据"
            ),
        },
        {
            "factor": "成交额放量度",
            "score": vol_score,
            "max": 1.0,
            "basis": (
                f"较前日成交额 {turnover_change_pct:+.1f}%"
                if turnover_change_pct is not None
                else "暂无历史成交额基准"
            ),
        },
    ]
    return total, level, breakdown


def calc_constituent_contributions(items: List[Dict[str, Any]], *, publish_contributions: bool = True) -> List[Dict[str, Any]]:
    """
    基于流通市值与涨跌幅计算成分股对板块表现的贡献度（%）。
    公式：|流通市值_i * 涨跌幅_i| 占全部有效成分股总影响权重之和的比例（保留正负方向）。
    若成分股缺少有效流通市值数据，contribution_pct 返回 None，不编造数值。
    """
    impacts: List[Optional[float]] = []
    total_abs = 0.0
    for row in items:
        cap = _number(row.get("circulatingMarketCap")) or 0.0
        chg = _number(row.get("changePct"))
        if cap > 0 and chg is not None:
            imp = cap * float(chg)
            impacts.append(imp)
            total_abs += abs(imp)
        else:
            impacts.append(None)

    enriched: List[Dict[str, Any]] = []
    for idx, row in enumerate(items):
        imp = impacts[idx]
        contrib = round((imp / total_abs) * 100.0, 2) if (publish_contributions and imp is not None and total_abs > 0) else None
        pct = float(row.get("changePct") or 0.0)
        tag = None
        if _is_limit_up(row.get("code", ""), row.get("name", ""), pct):
            tag = "接近涨停"
        elif float(row.get("turnoverRate") or 0.0) >= 12.0:
            tag = "放量"
        elif pct >= 5.0:
            tag = "快速拉升"
        elif pct <= -7.0:
            tag = "大幅回落"

        enriched.append({
            "stock_code": row.get("code", ""),
            "stock_name": row.get("name", ""),
            "latest_price": row.get("latestPrice"),
            "change_pct": row.get("changePct"),
            "turnover_rate": row.get("turnoverRate"),
            "circulating_market_cap_yi": round(float(row.get("circulatingMarketCap") or 0.0) / 1e8, 2)
            if _number(row.get("circulatingMarketCap")) is not None
            else None,
            "contribution_pct": contrib,
            "anomaly_type": tag,
        })
    return enriched


async def _fetch_board_snapshot_maps(ttl_seconds: int = 30) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """批量获取东财概念板块行情快照（按代码和名称索引，30s TTL + 单飞保护）。"""
    now = time.monotonic()
    if _board_snapshot_cache["by_code"] and (now - _board_snapshot_cache["ts"]) < ttl_seconds:
        return _board_snapshot_cache["by_code"], _board_snapshot_cache["by_name"]
    if _board_snapshot_cache["fail_ts"] and (now - _board_snapshot_cache["fail_ts"]) < 5:
        return _board_snapshot_cache["by_code"], _board_snapshot_cache["by_name"]

    lock = _get_board_snapshot_lock()
    async with lock:
        now = time.monotonic()
        if _board_snapshot_cache["by_code"] and (now - _board_snapshot_cache["ts"]) < ttl_seconds:
            return _board_snapshot_cache["by_code"], _board_snapshot_cache["by_name"]

        if _board_snapshot_cache["fail_ts"] and (now - _board_snapshot_cache["fail_ts"]) < 5:
            return _board_snapshot_cache["by_code"], _board_snapshot_cache["by_name"]

        by_code: Dict[str, Dict[str, Any]] = {}
        by_name: Dict[str, Dict[str, Any]] = {}
        try:
            snap = await asyncio.wait_for(
                eastmoney_api.fetch_concept_board_snapshot(
                    sort_field="f12",
                    page=1,
                    page_size=600,
                    sector_monitor=True,
                ),
                timeout=5.5,
            )
            observed_at = datetime.now(SH_TZ).isoformat(timespec="seconds")
            items = snap.get("items") or []
            for row in items:
                code = str(row.get("sectorCode") or row.get("boardCode") or row.get("code") or "").strip()
                name = str(row.get("sectorName") or row.get("boardName") or row.get("name") or "").strip()
                if not code or not name:
                    continue
                entry = {
                    "sector_code": code,
                    "sector_name": name,
                    "change_pct": row.get("changePct"),
                    "turnover": _number(row.get("turnover")),
                    "observedAt": observed_at,
                    "turnover_rate": row.get("turnoverRate"),
                    "up_count": row.get("upCount"),
                    "down_count": row.get("downCount"),
                    "leader_name": row.get("leaderStock") or row.get("leaderName"),
                    "leader_change_pct": row.get("leaderChange") if row.get("leaderChange") is not None else row.get("leaderChangePct"),
                }
                by_code[code] = entry
                by_name[name] = entry
            expected_total = int(snap.get("total") or 0)
            if by_code and (expected_total <= 0 or len(by_code) >= max(1, int(expected_total * 0.95))):
                _board_snapshot_cache["by_code"] = by_code
                _board_snapshot_cache["by_name"] = by_name
                _board_snapshot_cache["ts"] = time.monotonic()
                _board_snapshot_cache["fail_ts"] = 0.0
                return by_code, by_name
        except Exception as exc:
            logger.warning("获取东财概念板块快照失败: %s", type(exc).__name__)
        _board_snapshot_cache["fail_ts"] = time.monotonic()
        if not _board_snapshot_cache["by_code"] and by_code:
            return by_code, by_name

    return _board_snapshot_cache["by_code"] or {}, _board_snapshot_cache["by_name"] or {}


async def _load_prev_board_turnovers() -> Dict[str, Tuple[float, Optional[float]]]:
    """从 concept_board_daily 加载最近历史日成交额与近 5 日均成交额（用于计算成交额变化与量比）。"""
    db = get_async_db()
    pool = getattr(db, "pool", None)
    if not pool:
        return {}
    try:
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT sector_code, trade_date, turnover
                    FROM concept_board_daily
                    WHERE trade_date < CURDATE()
                      AND trade_date >= DATE_SUB(CURDATE(), INTERVAL 15 DAY)
                      AND turnover > 0
                    ORDER BY sector_name, trade_date DESC
                    """
                )
                rows = await cur.fetchall() or []
        by_name: Dict[str, List[float]] = {}
        for r in rows:
            if not is_a_share_session(r[1]):
                continue
            sname = str(r[0] or "").strip()
            tval = float(r[2] or 0.0)
            if sname and tval > 0:
                by_name.setdefault(sname, []).append(tval)
        result: Dict[str, Tuple[float, Optional[float]]] = {}
        for sname, vals in by_name.items():
            prev = vals[0]
            avg5 = sum(vals[:5]) / len(vals[:5]) if vals[:5] else None
            result[sname] = (prev, avg5)
        return result
    except Exception as exc:
        logger.warning("读取 concept_board_daily 历史成交额失败: %s", exc)
        return {}


async def _load_archived_board_amounts() -> Dict[str, float]:
    """优先使用当日已入库日终成交额；盘中或日终未就绪时回落当日最新 1 分钟快照成交额。"""
    day = datetime.now(SH_TZ).date()
    day_str = day.isoformat()
    pool = getattr(get_async_db(), "pool", None)
    if _format_trade_header()["tradingStatus"] == "已收盘" and pool:
        try:
            async with pool.acquire() as conn, conn.cursor() as cursor:
                await cursor.execute(
                    "SELECT sector_code, turnover FROM concept_board_daily WHERE trade_date = %s AND turnover > 0",
                    (day,),
                )
                daily_rows = await cursor.fetchall() or []
                if daily_rows:
                    return {str(code): float(amount) for code, amount in daily_rows}
        except Exception as exc:
            logger.warning("读取同日归档成交额失败: %s", type(exc).__name__)

    if _timeseries_intraday_cache["today"] == day_str and _timeseries_intraday_cache["snapshots"]:
        latest_items = _timeseries_intraday_cache["snapshots"][-1].get("data") or []
        return {
            str(it.get("sectorCode") or "").strip(): float(amt)
            for it in latest_items
            if it.get("sectorCode") and (amt := _number(it.get("turnover"))) is not None and amt > 0
        }

    if not pool:
        return {}
    try:
        async with pool.acquire() as conn, conn.cursor() as cursor:
            await cursor.execute(
                "SELECT data_json FROM sector_fund_flow_timeseries WHERE trade_date = %s ORDER BY snapshot_time DESC LIMIT 1",
                (day_str,),
            )
            row = await cursor.fetchone()
        if not row:
            return {}
        raw = row[0]
        if isinstance(raw, (str, bytes)):
            raw = json.loads(raw)
        if not isinstance(raw, list):
            return {}
        return {
            str(it.get("sectorCode") or "").strip(): float(amt)
            for it in raw
            if it.get("sectorCode") and (amt := _number(it.get("turnover"))) is not None and amt > 0
        }
    except Exception as exc:
        logger.warning("读取同日 1 分钟快照成交额失败: %s", type(exc).__name__)
        return {}


def _rows_are_cached() -> bool:
    now = time.monotonic()
    ttl = 20 if _sector_rows_cache["rows"] else 5
    return bool(_sector_rows_cache["ts"]) and now - _sector_rows_cache["ts"] < ttl


async def _build_sector_rows() -> Tuple[List[Dict[str, Any]], bool]:
    global _sector_rows_task
    if _rows_are_cached():
        return _sector_rows_cache["rows"], _sector_rows_cache["degraded"]
    if _sector_rows_task is None or _sector_rows_task.done():
        _sector_rows_task = asyncio.create_task(_refresh_and_cache_sector_rows())
    return await asyncio.shield(_sector_rows_task)


async def _refresh_and_cache_sector_rows() -> Tuple[List[Dict[str, Any]], bool]:
    try:
        rows, degraded = await _refresh_sector_rows()
    except Exception as exc:
        logger.warning("板块榜回源失败: %s", type(exc).__name__)
        rows, degraded = _sector_rows_cache["rows"], True
    _sector_rows_cache.update(rows=rows, degraded=degraded, ts=time.monotonic())
    return rows, degraded


async def _refresh_sector_rows() -> Tuple[List[Dict[str, Any]], bool]:
    bk_map, (snap_by_code, snap_by_name), prev_map, archived_amounts = await asyncio.gather(
        _fetch_em_board_changes(ttl_seconds=20),
        _fetch_board_snapshot_maps(ttl_seconds=30),
        _bounded(_load_prev_board_turnovers(), 1.2, {}),
        _bounded(_load_archived_board_amounts(), 1.2, {}),
    )
    degraded = not bool(bk_map)

    merged_list: List[Dict[str, Any]] = []
    seen_codes = set()

    # 优先以东财 getAllBKChanges 为主榜
    source_items = list(bk_map.values()) if bk_map else list(snap_by_name.values())
    for idx, item in enumerate(source_items):
        name = str(item.get("name") or item.get("sector_name") or "").strip()
        code = str(item.get("code") or item.get("sector_code") or "").strip()
        if not name or not code or code in seen_codes:
            continue
        seen_codes.add(code)

        snap = snap_by_code.get(code) or snap_by_name.get(name) or {}
        change_pct = _number(item.get("changePct"))
        if change_pct is None:
            change_pct = _number(snap.get("change_pct"))
        observed_at = item.get("observedAt") or snap.get("observedAt")
        live_amount = _number(snap.get("turnover"))
        turnover_val = live_amount if live_amount is not None and live_amount >= 0 and _age_seconds(snap.get("observedAt")) <= 60 else None
        turnover_source = "东方财富快照" if turnover_val is not None else None
        if turnover_val is None and code in archived_amounts:
            turnover_val = archived_amounts[code]
            turnover_source = "MySQL 当日归档" if _format_trade_header()["tradingStatus"] == "已收盘" else "1分钟分时快照"
        if (turnover_val is None or change_pct is None or _age_seconds(observed_at) > 60
                or (observed_at and datetime.fromisoformat(observed_at).date() != datetime.now(SH_TZ).date())):
            degraded = True
        main_inflow_wan = item.get("mainNetInflowWan")
        main_inflow_val = _number(main_inflow_wan)
        total_changes = item.get("totalChanges")
        if total_changes is None or main_inflow_val is None:
            degraded = True
        top_types = item.get("topTypes") or []
        norm_types = [
            {
                **t,
                "direction": t.get("direction") if t.get("direction") in (1, -1) else _NAME_DIRECTION.get(str(t.get("name") or ""), 0),
            }
            for t in top_types
        ]
        bullish_cnt = sum(int(t.get("count") or 0) for t in norm_types if t.get("direction") == 1)
        bearish_cnt = sum(int(t.get("count") or 0) for t in norm_types if t.get("direction") == -1)
        dir_total = bullish_cnt + bearish_cnt
        bullish_ratio = round((bullish_cnt / dir_total) * 100.0, 1) if dir_total > 0 else None

        turnover_change_pct: Optional[float] = None
        volume_ratio: Optional[float] = None
        if turnover_val is not None and code in prev_map:
            prev_t, avg5_t = prev_map[code]
            if prev_t > 0:
                turnover_change_pct = round((turnover_val / prev_t - 1) * 100, 2)
            if avg5_t and avg5_t > 0:
                volume_ratio = round(turnover_val / avg5_t, 2)

        anomaly_key, anomaly_label = _classify_board_anomaly(top_types, change_pct, total_changes)
        matched_top = next((t for t in norm_types if t.get("name") == anomaly_label), None)
        score, level, breakdown = calc_sector_anomaly_score(
            change_pct, total_changes, main_inflow_val, turnover_change_pct
        )

        merged_list.append({
            "rank": idx + 1,
            "sector_code": code,
            "sector_name": name,
            "sector_type": "概念/行业板块",
            "change_pct": round(change_pct, 2) if change_pct is not None else None,
            "turnover": turnover_val,
            "turnover_yi": round(turnover_val / 1e8, 4) if turnover_val is not None else None,
            "turnover_source": turnover_source,
            "change_source": "东方财富板块异动" if _number(item.get("changePct")) is not None else
                ("东方财富板块快照" if change_pct is not None else None),
            "turnover_observed_at": snap.get("observedAt") if turnover_source == "东方财富快照" else None,
            "turnover_change_pct": turnover_change_pct,
            "volume_ratio": volume_ratio,
            "main_net_inflow_wan": round(main_inflow_val, 2) if main_inflow_val is not None else None,
            "main_net_inflow_yi": round(main_inflow_val / 10000.0, 2) if main_inflow_val is not None else None,
            "total_changes": total_changes,
            "anomaly_score": score,
            "anomaly_level": level,
            "anomaly_type": anomaly_key,
            "anomaly_label": anomaly_label,
            "anomaly_label_source": "eastmoney" if matched_top else "rule",
            "anomaly_label_count": matched_top.get("count") if matched_top else None,
            "score_breakdown": breakdown,
            "top_stock": item.get("topStock") or {"code": "", "name": snap.get("leader_name") or "", "type": None, "direction": 0},
            "top_types": norm_types,
            "bullish_count": bullish_cnt,
            "bearish_count": bearish_cnt,
            "bullish_ratio": bullish_ratio,
            "is_broad_pool": _is_broad_pool_sector(name),
            "up_count": snap.get("up_count"),
            "down_count": snap.get("down_count"),
            "first_alert_at": None,
            "updated_at": observed_at,
        })

    return merged_list, degraded or not merged_list


def _matches_filter(row: dict, kind: str) -> bool:
    change = row.get("change_pct")
    if kind == "sustained_strong":
        flow = row.get("main_net_inflow_wan")
        return change is not None and change >= 1.5 and flow is not None and flow >= 0
    if kind == "rapid_rise":
        return change is not None and (change >= 2.5 or (change > 0 and row["anomaly_type"] == "rapid_rise"))
    if kind == "warning":
        return row["anomaly_type"] == "warning" or (change is not None and change <= -1.0)
    return True


async def get_sector_anomalies(
    filter_type: str = "realtime",
    anomaly_type: Optional[str] = None,
    keyword: Optional[str] = None,
    exclude_broad: bool = False,
    sort_by: str = "anomaly_score",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 30,
) -> Dict[str, Any]:
    """获取全市场板块异动榜（支持四种筛选Tab、异动类型、宽泛池过滤、关键词搜索、排序与分页）。"""
    rows, degraded = await _build_sector_rows()
    pool_rows = [r for r in rows if not r.get("is_broad_pool")] if exclude_broad else rows

    counts = {
        name: sum(_matches_filter(row, name) for row in pool_rows)
        for name in ("realtime", "sustained_strong", "rapid_rise", "warning")
    }
    filtered = [row for row in pool_rows if _matches_filter(row, filter_type)]

    if anomaly_type and anomaly_type != "all":
        filtered = [r for r in filtered if r["anomaly_type"] == anomaly_type]

    if keyword and keyword.strip():
        kw = keyword.strip().lower()
        filtered = [
            r for r in filtered
            if kw in r["sector_name"].lower() or kw in r["sector_code"].lower()
        ]

    reverse = sort_order.lower() != "asc"
    key = sort_by if sort_by in {"change_pct", "turnover", "anomaly_score", "total_changes", "main_net_inflow_wan"} else "anomaly_score"
    known = [row for row in filtered if row.get(key) is not None]
    unknown = [row for row in filtered if row.get(key) is None]
    filtered = sorted(known, key=lambda row: row[key], reverse=reverse) + unknown

    safe_page = max(1, int(page or 1))
    safe_size = min(100, max(10, int(page_size or 30)))
    start = (safe_page - 1) * safe_size
    page_items = [{**row, "rank": i} for i, row in enumerate(filtered[start : start + safe_size], start + 1)]

    return {
        "items": page_items,
        "total": len(filtered),
        "page": safe_page,
        "page_size": safe_size,
        "has_more": (start + safe_size) < len(filtered),
        "counts": counts,
        "degraded": degraded,
        "source": (
            "东方财富 / MySQL 当日归档"
            if any(row.get("turnover_source") == "MySQL 当日归档" for row in rows)
            else (
                "东方财富 / 1分钟分时快照"
                if any(row.get("turnover_source") == "1分钟分时快照" for row in rows)
                else "东方财富"
            )
        ) if rows else "暂无板块行情",
        "updated_at": max((row["updated_at"] for row in rows if row.get("updated_at")), default=None),
        "market_status": _format_trade_header()["tradingStatus"],
    }


async def _fetch_sector_news(sector_name: str, top_stock_name: str = "") -> Optional[List[Dict[str, Any]]]:
    """从本地快讯按关键词查找标题或正文匹配的新闻。"""
    db = get_async_db()
    pool = getattr(db, "pool", None)
    if not pool:
        return None
    clean_kw = re.sub(r"(概念|板块|指数)$", "", str(sector_name or "").strip())
    if len(clean_kw) < 2:
        clean_kw = str(sector_name or "").strip()
    if not clean_kw:
        return []
    like_pat = f"%{clean_kw}%"
    items: List[Dict[str, Any]] = []
    try:
        async with pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT source, title, url, publish_time
                    FROM flash_news_item
                    WHERE publish_time >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                      AND (title LIKE %s OR content LIKE %s)
                    ORDER BY publish_time DESC
                    LIMIT 8
                    """,
                    (like_pat, like_pat),
                )
                rows = await cur.fetchall() or []
        for r in rows:
            title = str(r.get("title") or "").strip()
            if not title:
                continue
            src = str(r.get("source") or "财经快讯").upper()
            pub = str(r.get("publish_time") or "")[:16]
            items.append({
                "title": title,
                "source": src,
                "publish_time": pub,
                "url": str(r.get("url") or ""),
                "reason": f"标题或正文匹配「{clean_kw}」" + (f" / 领涨股 {top_stock_name}" if top_stock_name and top_stock_name in title else ""),
            })
    except Exception as exc:
        logger.warning("查询板块相关新闻失败: %s", type(exc).__name__)
        return None
    return items


async def _em_fast_get(url: str, params: Dict[str, Any], timeout: float = 3.5) -> Dict[str, Any]:
    """一次短超时请求，共享异步连接池；若遭遇东财复用连接断开，预算内立即换短连接重连 1 次。"""
    endpoint = url.split("?")[0].rsplit("/", 2)[-2]
    start_ts = asyncio.get_running_loop().time()
    first_timeout = min(2.2, timeout)
    should_reconnect = False
    try:
        client = await eastmoney_api._get_shared_client()
        resp = await asyncio.wait_for(
            client.get(url, params=params, headers={"Referer": "https://quote.eastmoney.com/"}, timeout=first_timeout),
            timeout=first_timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, dict) and payload.get("rc") == 0:
            return payload
        logger.info("板块行情 %s 未返回可用数据", endpoint)
    except (httpx.RemoteProtocolError, httpx.ReadError, httpx.ConnectError) as exc:
        should_reconnect = True
        logger.info("板块行情 %s 连接中断(%s)，尝试短连接重连", endpoint, type(exc).__name__)
    except (httpx.HTTPError, asyncio.TimeoutError, ValueError) as exc:
        logger.info("板块行情 %s 失败: %s", endpoint, type(exc).__name__)

    remaining_budget = timeout - (asyncio.get_running_loop().time() - start_ts)
    if should_reconnect and remaining_budget > 0.6:
        try:
            async with httpx.AsyncClient(
                headers={
                    "User-Agent": eastmoney_api.UA,
                    "Referer": "https://quote.eastmoney.com/",
                    "Connection": "close",
                },
                timeout=remaining_budget,
                trust_env=False,
            ) as short_client:
                resp = await asyncio.wait_for(
                    short_client.get(url, params=params),
                    timeout=remaining_budget,
                )
                resp.raise_for_status()
                payload = resp.json()
                if isinstance(payload, dict) and payload.get("rc") == 0:
                    return payload
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError) as exc:
            logger.info("板块行情 %s 短连接重连仍失败: %s", endpoint, type(exc).__name__)
    return {}


def _get_kline_cache_ttl() -> float:
    return 300.0 if _format_trade_header()["tradingStatus"] == "交易中" else 3600.0


def _read_sector_kline_cache(sector_code: str, range_days: int, today_str: str) -> Tuple[Optional[Dict[str, Any]], bool]:
    key = (sector_code, range_days)
    entry = _sector_kline_cache.get(key)
    if not entry:
        return None, False
    _sector_kline_cache.move_to_end(key)
    is_fresh = entry.get("date") == today_str and (time.monotonic() - entry.get("ts", 0.0)) < _get_kline_cache_ttl()
    return entry, is_fresh


def _write_sector_kline_cache(sector_code: str, range_days: int, today_str: str, daily: List[dict], weekly: List[dict]) -> None:
    key = (sector_code, range_days)
    _sector_kline_cache[key] = {
        "ts": time.monotonic(),
        "date": today_str,
        "daily": daily,
        "weekly": weekly,
    }
    _sector_kline_cache.move_to_end(key)
    while len(_sector_kline_cache) > _SECTOR_KLINE_CACHE_MAX:
        _sector_kline_cache.popitem(last=False)


async def _fetch_sector_quotes_payload(sector_code: str, range_days: int = 60) -> Dict[str, Any]:
    """并行拉取板块分时、日K、周K（单次短超时快速失败，避免阻塞前台请求）。"""
    today_str = datetime.now(SH_TZ).strftime("%Y-%m-%d")
    start_daily = (datetime.now(SH_TZ) - timedelta(days=max(60, range_days * 2))).strftime("%Y-%m-%d")
    start_weekly = (datetime.now(SH_TZ) - timedelta(days=365)).strftime("%Y-%m-%d")

    def _parse_kline_bars(raw: List[str]) -> List[dict]:
        out = []
        for line in raw:
            parts = str(line or "").split(",")
            if len(parts) < 8 or not _session_date(parts[0]) or parts[0] > today_str:
                continue
            prices = [_number(value) for value in parts[1:5]]
            if not all(price is not None and price > 0 for price in prices):
                continue
            op, close, high, low = prices
            out.append({
                "date": parts[0], "open": op, "close": close, "high": high, "low": low,
                "volume": _number(parts[5]), "amount": _number(parts[6]),
                "turnoverRate": _number(parts[7]),
            })
        return out

    async def _fetch_daily() -> List[dict]:
        params = {
            "secid": f"90.{sector_code}",
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f61",
            "klt": "101",
            "fqt": "1",
            "beg": start_daily.replace("-", ""),
            "end": today_str.replace("-", ""),
            "lmt": str(max(90, range_days)),
            "ut": eastmoney_api.UT,
        }
        data = await _em_fast_get(eastmoney_api.BASE_KLINE, params, timeout=3.5)
        return _parse_kline_bars(((data or {}).get("data") or {}).get("klines") or [])

    async def _fetch_weekly() -> List[dict]:
        params = {
            "secid": f"90.{sector_code}",
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f61",
            "klt": "102",
            "fqt": "1",
            "beg": start_weekly.replace("-", ""),
            "end": today_str.replace("-", ""),
            "lmt": "60",
            "ut": eastmoney_api.UT,
        }
        data = await _em_fast_get(eastmoney_api.BASE_KLINE, params, timeout=3.5)
        return _parse_kline_bars(((data or {}).get("data") or {}).get("klines") or [])

    async def _fetch_intraday_latest() -> List[dict]:
        params = {
            "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58",
            "secid": f"90.{sector_code}",
            "ndays": 1,
            "ut": eastmoney_api.UT,
            "iscr": 0,
            "iscca": 0,
        }
        data = await _em_fast_get("https://push2.eastmoney.com/api/qt/stock/trends2/get", params, timeout=3.5)
        trends = ((data or {}).get("data") or {}).get("trends") or []
        if not trends:
            return []
        pre_close = _number(((data or {}).get("data") or {}).get("prePrice"))
        latest_day = str(trends[-1]).split(",")[0][:10]
        if not _session_date(latest_day) or latest_day > today_str:
            return []
        out = {}
        for line in trends:
            parts = str(line).split(",")
            if len(parts) >= 8 and parts[0][:10] == latest_day:
                close_p = _number(parts[2])
                clock = parts[0].split(" ", 1)[-1][:5]
                if close_p is None or close_p <= 0 or not ("09:30" <= clock <= "11:30" or "13:00" <= clock <= "15:00"):
                    continue
                pct = (close_p / pre_close - 1) * 100 if pre_close is not None and pre_close > 0 else None
                out[clock] = {
                    "time": clock,
                    "open": _number(parts[1]),
                    "close": close_p,
                    "high": _number(parts[3]),
                    "low": _number(parts[4]),
                    "volume": _number(parts[5]),
                    "amount": _number(parts[6]),
                    "pct": round(pct, 2) if pct is not None else None,
                    "date": latest_day,
                }
        return [out[clock] for clock in sorted(out)]

    cached_entry, cache_fresh = _read_sector_kline_cache(sector_code, range_days, today_str)
    need_daily = not (cache_fresh and cached_entry and cached_entry.get("daily"))
    need_weekly = not (cache_fresh and cached_entry and cached_entry.get("weekly"))

    async def _noop() -> List[dict]:
        return []

    try:
        intraday, daily, weekly = await asyncio.wait_for(
            asyncio.gather(
                _fetch_intraday_latest(),
                _fetch_daily() if need_daily else _noop(),
                _fetch_weekly() if need_weekly else _noop(),
                return_exceptions=True,
            ),
            timeout=3.8,
        )
    except asyncio.TimeoutError:
        intraday, daily, weekly = [], [], []

    daily_list = daily[-range_days:] if isinstance(daily, list) and daily else []
    weekly_list = weekly if isinstance(weekly, list) and weekly else []
    kline_stale = False

    if not need_daily and cached_entry:
        daily_list = list(cached_entry["daily"])
    elif not daily_list and cached_entry and cached_entry.get("date") == today_str and cached_entry.get("daily"):
        daily_list = list(cached_entry["daily"])
        kline_stale = True

    if not need_weekly and cached_entry:
        weekly_list = list(cached_entry["weekly"])
    elif not weekly_list and cached_entry and cached_entry.get("date") == today_str and cached_entry.get("weekly"):
        weekly_list = list(cached_entry["weekly"])
        kline_stale = True

    if (need_daily and isinstance(daily, list) and daily) or (need_weekly and isinstance(weekly, list) and weekly):
        if daily_list or weekly_list:
            _write_sector_kline_cache(sector_code, range_days, today_str, daily_list, weekly_list)

    return {
        "intraday": intraday if isinstance(intraday, list) else [],
        "daily": daily_list,
        "weekly": weekly_list,
        "kline_stale": kline_stale,
    }


def _session_date(value: Any) -> Optional[date]:
    try:
        day = date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
    return day if is_a_share_session(day) else None


async def _fetch_sector_archive(sector_code: str, range_days: int) -> List[dict]:
    """读取同一板块的日终点位及资金，点位与完整 OHLC 分开。"""
    pool = getattr(get_async_db(), "pool", None)
    if not pool:
        return []
    async with pool.acquire() as conn, conn.cursor(asyncmy.cursors.DictCursor) as cur:
        await cur.execute(
            """SELECT trade_date, change_pct, board_index, turnover, net_money_flow, main_inflow, main_outflow
               FROM concept_board_daily WHERE sector_code = %s AND trade_date < %s
                 AND WEEKDAY(trade_date) < 5 AND board_index > 0
               ORDER BY trade_date DESC LIMIT %s""",
            (sector_code, datetime.now(SH_TZ).date(), max(20, range_days) + 30),
        )
        rows = [row for row in await cur.fetchall() or [] if _session_date(row["trade_date"])]
    return list(reversed(rows[:max(20, range_days)]))


async def _fetch_archived_intraday(sector_code: str) -> Optional[dict]:
    """复用近七天同一板块的真实分时缓存，保留所属交易日。"""
    pool = getattr(get_async_db(), "pool", None)
    if not pool:
        return None
    today = datetime.now(SH_TZ).date()
    async with pool.acquire() as conn, conn.cursor(asyncmy.cursors.DictCursor) as cur:
        await cur.execute(
            """SELECT trade_date, data_json FROM board_intraday_cache
               WHERE board_code = %s AND data_type = 'kline' AND trade_date BETWEEN %s AND %s
               ORDER BY trade_date DESC LIMIT 1""",
            (sector_code, today - timedelta(days=7), today),
        )
        return await cur.fetchone()


def _normalize_archived_intraday(record: Optional[dict], archive: List[dict]) -> List[dict]:
    if not record:
        return []
    day = _session_date(record["trade_date"])
    if day is None:
        return []
    trade_date = day.isoformat()
    raw = record["data_json"]
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    if not isinstance(raw, list):
        return []

    prev_close = next((
        close for row in reversed(archive)
        if str(row["trade_date"])[:10] < trade_date and (close := _number(row.get("board_index"))) and close > 0
    ), None)
    by_time = {}
    for row in raw:
        clock = str(row.get("time") or "")[:5]
        close = _number(row.get("close"))
        if close is None or close <= 0 or not ("09:30" <= clock <= "11:30" or "13:00" <= clock <= "15:00"):
            continue
        by_time[clock] = {
            "date": trade_date, "time": clock, "close": close,
            "amount": _number(row.get("amount")),
            "volume": _number(row.get("volume")),
            "pct": round((close / prev_close - 1) * 100, 2) if prev_close else None,
        }
    return [by_time[clock] for clock in sorted(by_time)]


async def _fetch_timeseries_intraday(sector_code: str, sector_name: str) -> List[dict]:
    """当东财 trends2 断连时，复用近 7 天内最近有效交易日的 3 分钟板块分时快照（带单飞锁与失败冷却）。"""
    db = get_async_db()
    if not hasattr(db, "get_sector_fund_flow_timeseries"):
        return []
    now_dt = datetime.now(SH_TZ)
    today_str = now_dt.strftime("%Y-%m-%d")
    now_mono = time.monotonic()

    if _timeseries_intraday_cache["today"] == today_str and _timeseries_intraday_cache["snapshots"] and (now_mono - _timeseries_intraday_cache["ts"]) < 30:
        snapshots = _timeseries_intraday_cache["snapshots"]
        matched_date = _timeseries_intraday_cache["date"]
    elif _timeseries_intraday_cache["today"] == today_str and _timeseries_intraday_cache["fail_ts"] and (now_mono - _timeseries_intraday_cache["fail_ts"]) < 10:
        return []
    else:
        snapshots = []
        matched_date = ""
        lock = _get_timeseries_lock()
        async with lock:
            now_mono = time.monotonic()
            if _timeseries_intraday_cache["today"] == today_str and _timeseries_intraday_cache["snapshots"] and (now_mono - _timeseries_intraday_cache["ts"]) < 30:
                snapshots = _timeseries_intraday_cache["snapshots"]
                matched_date = _timeseries_intraday_cache["date"]
            elif _timeseries_intraday_cache["today"] == today_str and _timeseries_intraday_cache["fail_ts"] and (now_mono - _timeseries_intraday_cache["fail_ts"]) < 10:
                return []
            else:
                try:
                    for offset in range(7):
                        probe_day = now_dt.date() - timedelta(days=offset)
                        if not is_a_share_session(probe_day):
                            continue
                        probe_date = probe_day.isoformat()
                        rows = await db.get_sector_fund_flow_timeseries(probe_date)
                        if rows:
                            snapshots = rows
                            matched_date = probe_date
                            break
                    if snapshots:
                        _timeseries_intraday_cache.update(
                            ts=time.monotonic(),
                            fail_ts=0.0,
                            today=today_str,
                            date=matched_date,
                            snapshots=snapshots,
                        )
                    else:
                        _timeseries_intraday_cache.update(
                            fail_ts=time.monotonic(),
                            today=today_str,
                            date="",
                            snapshots=[],
                        )
                except Exception as exc:
                    logger.info("读取 3 分钟分时快照降级失败: %s", type(exc).__name__)
                    _timeseries_intraday_cache.update(fail_ts=time.monotonic(), today=today_str)
                    snapshots = []
    if not snapshots or not matched_date:
        return []

    by_time: Dict[str, dict] = {}
    for snap in snapshots:
        clock = str(snap.get("time") or "")[:5]
        if not ("09:30" <= clock <= "11:30" or "13:00" <= clock <= "15:00"):
            continue
        for item in snap.get("data") or []:
            code = str(item.get("sectorCode") or "").strip()
            name = str(item.get("sectorName") or "").strip()
            if code == sector_code or (not code and name == sector_name):
                pct = _number(item.get("changePct"))
                idx_val = _number(item.get("boardIndex"))
                if pct is None and idx_val is None:
                    break
                cum_turnover = _number(item.get("turnover"))
                by_time[clock] = {
                    "date": matched_date,
                    "time": clock,
                    "close": idx_val,
                    "cum_turnover": cum_turnover if cum_turnover is not None and cum_turnover >= 0 else None,
                    "pct": round(pct, 2) if pct is not None else None,
                }
                break

    def _trading_minute_index(clock: str) -> int:
        hh, mm = int(clock[:2]), int(clock[3:5])
        total = hh * 60 + mm
        return total - 570 if total <= 690 else total - 660

    ordered = [by_time[clock] for clock in sorted(by_time)]
    prev_turnover: Optional[float] = None
    prev_idx: Optional[int] = None
    for pt in ordered:
        cum = pt.pop("cum_turnover")
        cur_idx = _trading_minute_index(pt["time"])
        minute_amt: Optional[float] = None
        if cum is not None:
            if prev_turnover is not None and prev_idx is not None:
                if (cur_idx - prev_idx) <= 5 and cum >= prev_turnover:
                    minute_amt = round(cum - prev_turnover, 2)
            elif pt["time"] <= "09:31":
                minute_amt = round(cum, 2)
            prev_turnover = cum
            prev_idx = cur_idx
        else:
            prev_turnover = None
            prev_idx = None
        pt["amount"] = minute_amt
    return ordered


def _select_intraday(direct: list, cached: list, snapshot: list) -> Tuple[list, Optional[str]]:
    # max 保留同日期同分钟的首项：同样新鲜时采用字段覆盖更多的序列。
    candidates = [(direct, "东方财富"), (cached, "分时快照"), (snapshot, "1分钟分时快照")]
    return max(
        ((rows, source) for rows, source in candidates if rows),
        key=lambda item: (item[0][-1]["date"], item[0][-1]["time"]),
        default=([], None),
    )


def _archive_series(archive: List[dict]) -> Dict[str, list]:
    closes, funds = [], []
    weekly_buckets: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for row in sorted(archive, key=lambda item: str(item["trade_date"])):
        session = _session_date(row["trade_date"])
        if session is None or session >= datetime.now(SH_TZ).date():
            continue
        day = session.isoformat()
        close = _number(row.get("board_index"))
        amount = _number(row.get("turnover"))
        flow_yuan = _number(row.get("net_money_flow"))
        if close is not None and close > 0:
            day_amt = amount if amount and amount > 0 else None
            point = {"date": day, "close": close, "amount": day_amt}
            closes.append(point)
            year, week, _ = datetime.fromisoformat(day).isocalendar()
            bucket = weekly_buckets.setdefault((year, week), {"last": point, "amounts": []})
            bucket["last"] = point
            bucket["amounts"].append(day_amt)
        # 归档字段以元存储。点位无效的全零占位记录不进入序列。
        if close is not None and close > 0 and flow_yuan is not None and (flow_yuan != 0 or _number(row.get("main_inflow")) or _number(row.get("main_outflow"))):
            funds.append({"date": day, "change_pct": _number(row.get("change_pct")), "main_net_flow": round(flow_yuan / 1e4, 4)})
    weekly_closes = [
        {
            **b["last"],
            "amount": (
                round(sum(b["amounts"]), 2)
                if b["amounts"] and all(a is not None for a in b["amounts"])
                else None
            ),
        }
        for b in weekly_buckets.values()
    ]
    return {"daily_close": closes, "weekly_close": weekly_closes, "fund_flow": funds[-20:]}


async def _compute_related_sectors(
    target_row: Dict[str, Any],
    all_rows: List[Dict[str, Any]],
    constituent_codes: List[str],
) -> Optional[List[Dict[str, Any]]]:
    """
    基于明确算法计算关联板块（按综合关联度排序，附带口径说明）：
    1. 成分股重合度 (0~60分): stock_concept_map 中与当前板块成分股重叠比例
    2. 盘中同向波动度 (0~40分): 涨跌幅方向一致且幅度接近度
    """
    db = get_async_db()
    pool = getattr(db, "pool", None)
    overlap_counts: Dict[str, int] = {}
    if pool and constituent_codes:
        sample_codes = constituent_codes[:40]
        try:
            fmt = ",".join(["%s"] * len(sample_codes))
            async with pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        f"SELECT concept_name, COUNT(DISTINCT code) AS cnt "
                        f"FROM stock_concept_map WHERE code IN ({fmt}) "
                        f"GROUP BY concept_name ORDER BY cnt DESC LIMIT 20",
                        tuple(sample_codes),
                    )
                    for r in await cur.fetchall() or []:
                        cname = str(r[0] or "").strip()
                        if cname and cname != target_row["sector_name"]:
                            overlap_counts[cname] = int(r[1] or 0)
        except Exception as exc:
            logger.warning("计算板块成分股重合度失败: %s", type(exc).__name__)
            return None

    row_by_name = {r["sector_name"]: r for r in all_rows}
    candidates = []
    denom = max(1, min(40, len(constituent_codes)))
    target_chg = _number(target_row.get("change_pct"))

    # 优先纳入成分股重叠高的板块，若库内暂无映射则退化为盘中同向强联动板块（明确标注口径）
    pool_names = list(overlap_counts.keys())
    for r in all_rows[:30]:
        if r["sector_name"] != target_row["sector_name"] and r["sector_name"] not in overlap_counts:
            pool_names.append(r["sector_name"])

    for cname in pool_names:
        peer = row_by_name.get(cname)
        if not peer:
            continue
        ov_cnt = overlap_counts.get(cname, 0)
        overlap_score = round(min(60.0, (ov_cnt / denom) * 120.0), 1)
        peer_chg = _number(peer.get("change_pct"))
        same_dir = target_chg is not None and peer_chg is not None and target_chg * peer_chg > 0
        comove_score = round(max(0.0, 40.0 - abs(target_chg - peer_chg) * 6.0), 1) if same_dir else 0.0
        rel_score = round(min(99.0, overlap_score + comove_score), 1)
        if rel_score <= 0:
            continue
        reason = (
            f"成分股重合 {ov_cnt} 只" + (" + 盘中同向共振" if same_dir else "")
            if ov_cnt > 0
            else "盘中涨跌幅同向共振（暂无成分股映射）"
        )
        candidates.append({
            "sector_code": peer["sector_code"],
            "sector_name": peer["sector_name"],
            "change_pct": peer["change_pct"],
            "relation_score": rel_score,
            "overlap_count": ov_cnt,
            "relation_reason": reason,
            "leader_stock": (peer.get("top_stock") or {}).get("name") or "--",
            "formula": "关联度 = min(60, 成分股重合比例*120) + 同向波动贴近度(0~40)",
        })

    candidates.sort(key=lambda x: x["relation_score"], reverse=True)
    return candidates[:6]


def _build_sector_history(
    sector_code: str,
    sector_name: str,
    cur_change_pct: Optional[float],
    daily_bars: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """基于真实日K线计算板块历史异动记录、阶段表现与历史相似案例。"""
    now = datetime.now(SH_TZ)
    last_allowed_day = now.date() if now.time() >= clock_time(15, 5) else now.date() - timedelta(days=1)
    closes = {}
    for bar in daily_bars:
        day = _session_date(bar.get("date"))
        close = _number(bar.get("close"))
        if day is not None and day <= last_allowed_day and close is not None and close > 0:
            closes[day] = close

    if len(closes) < 2:
        return {
            "records": [],
            "performance": {"avg_1d": None, "avg_3d": None, "avg_5d": None, "avg_10d": None, "sample_count": 0},
            "similar_cases": [],
            "insufficient": True,
            "notice": "历史日线样本不足，暂无法生成板块历史回溯",
        }

    records: List[Dict[str, Any]] = []
    day = min(closes)
    last_day = max(closes)
    sessions = []
    while day <= last_day:
        if is_a_share_session(day):
            sessions.append(day)
        day += timedelta(days=1)
    for i, session in enumerate(sessions[1:], start=1):
        prev_c = closes.get(sessions[i - 1])
        cur_c = closes.get(session)
        if prev_c is None or cur_c is None:
            continue
        day_pct = round(((cur_c - prev_c) / prev_c) * 100.0, 2)
        if abs(day_pct) < 1.8:
            continue

        def _fwd(offset: int) -> Optional[float]:
            future = closes.get(sessions[i + offset]) if i + offset < len(sessions) else None
            return round((future / cur_c - 1) * 100.0, 2) if future is not None else None

        ev_type = "大幅拉升" if day_pct >= 3.0 else ("显著走强" if day_pct > 0 else "快速回调")
        records.append({
            "sector_code": sector_code,
            "sector_name": sector_name,
            "event_time": session.isoformat(),
            "event_type": ev_type,
            "change_pct": day_pct,
            "event_description": f"{sector_name}单日{ev_type} {day_pct:+.2f}%",
            "return_1d": _fwd(1),
            "return_3d": _fwd(3),
            "return_5d": _fwd(5),
            "return_10d": _fwd(10),
        })

    records.reverse()

    def _avg_key(k: str) -> Optional[float]:
        vals = [r[k] for r in records if r[k] is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    similar = [
        r for r in records
        if cur_change_pct is not None and abs(r["change_pct"] - cur_change_pct) <= 2.0
    ][:10]

    return {
        "records": records[:20],
        "performance": {
            "avg_1d": _avg_key("return_1d"),
            "avg_3d": _avg_key("return_3d"),
            "avg_5d": _avg_key("return_5d"),
            "avg_10d": _avg_key("return_10d"),
            "sample_count": len(records),
        },
        "similar_cases": similar,
        "insufficient": len(records) == 0,
        "notice": "" if records else "近阶段板块未触发显著日线异动样本",
    }


class SectorDataUnavailable(Exception):
    """当前没有可用于校验板块的行情。"""


async def _find_archived_board(sector_code: str) -> Optional[dict]:
    pool = getattr(get_async_db(), "pool", None)
    if not pool:
        return None
    async with pool.acquire() as conn, conn.cursor(asyncmy.cursors.DictCursor) as cur:
        await cur.execute(
            """SELECT sector_name, change_pct, turnover, trade_date FROM concept_board_daily
               WHERE sector_code = %s AND board_index > 0 AND trade_date < %s
                 AND WEEKDAY(trade_date) < 5 ORDER BY trade_date DESC LIMIT 15""",
            (sector_code, datetime.now(SH_TZ).date()),
        )
        row = next((item for item in await cur.fetchall() or [] if _session_date(item["trade_date"])), None)
    if row:
        row["data_date"] = str(row.pop("trade_date"))
    return row


def _attach_constituent_events(constituents: List[dict], sample: Optional[dict]) -> dict:
    """只暴露与当前成分股匹配的东财事件。无事件时清除内部规则标签。"""
    feed = sample or {"source": "东方财富", "status": "unavailable", "observed_at": None}
    codes = {row["stock_code"] for row in constituents}
    latest_by_code = {}
    for event in feed.get("events", []):
        stock_code = event.get("code")
        type_code = event.get("typeCode")
        raw_time = event.get("rawTm")
        if stock_code not in codes or type_code not in CHANGE_TYPE_META or type(raw_time) is not int:
            continue
        if not 91500 <= raw_time <= 150559:
            continue
        hour, minute_digits = divmod(raw_time, 10000)
        minute, second = divmod(minute_digits, 100)
        if minute >= 60 or second >= 60:
            continue
        timestamp = f"{hour:02}:{minute:02}:{second:02}"
        existing = latest_by_code.get(stock_code)
        if existing is not None and existing["time"] >= timestamp:
            continue
        label, _, _, direction = CHANGE_TYPE_META[type_code]
        latest_by_code[stock_code] = {
            "label": label, "type_code": type_code, "time": timestamp, "direction": direction,
        }
    for stock in constituents:
        event = latest_by_code.get(stock["stock_code"])
        stock["anomaly_event"] = event
        stock["anomaly_type"] = event["label"] if event else None
    return {
        "source": feed["source"], "status": feed["status"], "observed_at": feed["observed_at"],
        "matched_count": len(latest_by_code),
        "pages_read": feed.get("pages_read"),
        "complete_types": feed.get("complete_types"),
        "total_types": feed.get("total_types"),
    }


async def get_sector_detail(
    sector_code: str,
    range_days: int = 60,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """获取指定板块的完整联动详情（行情图表、异动分析、成分股、关联板块、历史追踪与自选状态）。"""
    clean_code = validate_sector_code(sector_code)
    deadline = asyncio.get_running_loop().time() + DETAIL_BUDGET

    def remaining(reserve: float = 0.0) -> float:
        return deadline - asyncio.get_running_loop().time() - reserve

    all_rows, list_degraded = await _bounded(_build_sector_rows(), 1.4, ([], True))
    target = next((r for r in all_rows if r["sector_code"] == clean_code), None)
    if target is None:
        # 先用已有的快照，再用同一板块的真实归档名称作为详情入口。
        snap = _board_snapshot_cache["by_code"].get(clean_code)
        if not snap:
            snap = await _bounded(_find_archived_board(clean_code), .5, None)
        if not snap:
            if not all_rows:
                raise SectorDataUnavailable("行情源暂不可用，暂时无法校验板块")
            raise ValueError(f"未找到板块 {clean_code} 的行情数据")
        change = _number(snap.get("change_pct"))
        turnover = _number(snap.get("turnover"))
        score, level, breakdown = calc_sector_anomaly_score(change, None, None, None)
        target = {
            "rank": None, "sector_code": clean_code, "sector_name": snap["sector_name"],
            "sector_type": "概念/行业板块", "change_pct": change, "turnover": turnover,
            "turnover_yi": round(turnover / 1e8, 4) if turnover is not None else None,
            "turnover_change_pct": None, "volume_ratio": None,
            "main_net_inflow_wan": None, "main_net_inflow_yi": None, "total_changes": None,
            "anomaly_score": score, "anomaly_level": level, "anomaly_type": "realtime",
            "anomaly_label": "常规跟踪", "score_breakdown": breakdown,
            "top_stock": {"code": "", "name": snap.get("leader_name") or ""},
            "top_types": [], "up_count": snap.get("up_count"), "down_count": snap.get("down_count"),
            "first_alert_at": None, "updated_at": snap.get("observedAt"),
            "data_date": snap.get("data_date"),
        }

    async def lookup_watchlist():
        if user_id is None:
            return []
        return await get_async_db().get_user_sector_watchlist(user_id)

    async def fetch_part(label, call, budget):
        try:
            return await asyncio.wait_for(call, timeout=max(0, budget))
        except Exception as exc:
            logger.info("板块详情 %s %s 降级: %s", clean_code, label, type(exc).__name__)
            return None

    async def lookup_constituent_events():
        if user_id is not None:
            return await get_eastmoney_stock_event_sample()
        return None

    budget = remaining(.55)
    quotes_res, constituents_res, archive, intraday_record, news_list, wl, constituent_events = await asyncio.gather(
        fetch_part("行情", _fetch_sector_quotes_payload(clean_code, range_days=range_days), budget),
        fetch_part("成分股", eastmoney_api.fetch_board_constituent_stocks(clean_code, sector_monitor=True), budget),
        fetch_part("本地归档", _fetch_sector_archive(clean_code, range_days), budget),
        fetch_part("分时缓存", _fetch_archived_intraday(clean_code), budget),
        fetch_part("新闻", _fetch_sector_news(target["sector_name"], (target.get("top_stock") or {}).get("name", "")), budget),
        fetch_part("自选", lookup_watchlist(), budget),
        fetch_part("成分股东财异动", lookup_constituent_events(), min(budget, 2.5)),
    )
    quotes = dict(quotes_res or {"intraday": [], "daily": [], "weekly": []})
    kline_stale = bool(quotes.pop("kline_stale", False))
    today_str = datetime.now(SH_TZ).strftime("%Y-%m-%d")
    cached_entry, _ = _read_sector_kline_cache(clean_code, range_days, today_str)
    if cached_entry and cached_entry.get("date") == today_str:
        if not quotes.get("daily") and cached_entry.get("daily"):
            quotes["daily"] = list(cached_entry["daily"])
            kline_stale = True
        if not quotes.get("weekly") and cached_entry.get("weekly"):
            quotes["weekly"] = list(cached_entry["weekly"])
            kline_stale = True
    from_archive = _archive_series(archive or [])
    quotes["fund_flow"] = from_archive["fund_flow"]
    quotes["daily_close"] = [] if quotes.get("daily") else from_archive["daily_close"]
    quotes["weekly_close"] = [] if quotes.get("weekly") else from_archive["weekly_close"]
    kline_label = "东方财富(盘中缓存)" if kline_stale else "东方财富"
    quotes["sources"] = {
        name: (
            (kline_label if name in ("daily", "weekly") else "东方财富")
            if quotes.get(name)
            else ("历史收盘走势" if quotes.get(name + "_close") else None)
        )
        for name in ("intraday", "daily", "weekly")
    }
    quotes["sources"]["fund_flow"] = "日终归档" if quotes["fund_flow"] else None
    direct_intraday = quotes.get("intraday") or []
    cached_intraday = _normalize_archived_intraday(intraday_record, archive or [])
    snapshot_intraday = []
    local_now = datetime.now(SH_TZ)
    direct_last = direct_intraday[-1] if direct_intraday else None
    direct_stale = direct_last is None or direct_last["date"] != local_now.date().isoformat()
    if not direct_stale and _format_trade_header()["tradingStatus"] == "交易中":
        source_end = datetime.fromisoformat(f"{direct_last['date']}T{direct_last['time']}").replace(tzinfo=SH_TZ)
        direct_stale = (local_now - source_end).total_seconds() > 120
    if direct_stale:
        snapshot_intraday = await fetch_part(
            "1分钟分时", _fetch_timeseries_intraday(clean_code, target["sector_name"]), remaining(.2)
        ) or []
    quotes["intraday"], quotes["sources"]["intraday"] = _select_intraday(
        direct_intraday, cached_intraday, snapshot_intraday,
    )

    raw_constituents = constituents_res or {}
    if not isinstance(raw_constituents, dict):
        raw_constituents = {}
    by_stock = {
        row["code"]: row for row in raw_constituents.get("items") or []
        if row.get("code")
    }
    raw_cons = list(by_stock.values())
    total = raw_constituents.get("total")
    total = total if type(total) is int and total >= 0 else None
    complete = total is not None and len(raw_cons) == total
    contribution_available = complete and bool(raw_cons) and all(
        (_number(row.get("circulatingMarketCap")) or 0) > 0 and _number(row.get("changePct")) is not None
        for row in raw_cons
    ) and any(_number(row.get("changePct")) != 0 for row in raw_cons)
    constituents = calc_constituent_contributions(raw_cons, publish_contributions=contribution_available)
    cons_codes = [item["stock_code"] for item in constituents if item.get("stock_code")]
    related = await fetch_part("关联", _compute_related_sectors(target, all_rows, cons_codes), remaining())
    history = _build_sector_history(
        clean_code, target["sector_name"], target["change_pct"], quotes.get("daily") or quotes["daily_close"],
    )
    history["source"] = quotes["sources"]["daily"]

    is_watchlisted = None if wl is None else any(item.get("sector_code") == clean_code for item in wl)
    trigger_reasons = []
    change = target["change_pct"]
    if change is not None and change >= 1.5:
        trigger_reasons.append(f"板块涨幅 {change:+.2f}%")
    elif change is not None and change <= -1.5:
        trigger_reasons.append(f"板块涨跌幅 {change:+.2f}%")
    if target.get("turnover_change_pct") is not None and target["turnover_change_pct"] >= 20:
        trigger_reasons.append(f"成交额较前日放大 {target['turnover_change_pct']:+.1f}%")
    if target.get("total_changes"):
        trigger_reasons.append(f"盘口累计触发 {target['total_changes']} 次异动")
    near_limit = sum(1 for item in constituents if item.get("anomaly_type") == "接近涨停")
    if near_limit:
        trigger_reasons.append(f"{near_limit} 只成分股涨幅达到对应市场的近涨停筛选阈值")
    constituent_anomaly_feed = _attach_constituent_events(constituents, constituent_events)
    missing = [key for key in ("intraday", "daily", "weekly", "fund_flow") if not quotes.get(key)]
    degraded = bool(
        missing or list_degraded or quotes["sources"]["intraday"] in ("分时快照", "1分钟分时快照")
        or not complete or news_list is None or wl is None or related is None
        or bool(quotes["intraday"] and quotes["intraday"][-1]["date"] < local_now.date().isoformat())
    )

    return {
        "overview": {**target, "is_watchlisted": is_watchlisted},
        "quotes": quotes,
        "analysis": {
            "trigger_reasons": trigger_reasons,
            "capital": {
                "available": target.get("main_net_inflow_wan") is not None,
                "main_net_inflow_wan": target.get("main_net_inflow_wan"),
                "main_net_inflow_yi": target.get("main_net_inflow_yi"),
                "turnover_change_pct": target.get("turnover_change_pct"),
                "notice": "" if target.get("main_net_inflow_wan") is not None else "暂无可用资金数据",
            },
            "news": news_list if isinstance(news_list, list) else [],
            "score": target["anomaly_score"],
            "level": target["anomaly_level"],
            "score_breakdown": target["score_breakdown"],
        },
        "constituents": constituents,
        "constituent_anomaly_feed": constituent_anomaly_feed,
        "constituent_coverage": {
            "received": len(raw_cons),
            "total": total,
            "complete": complete,
            "contribution_available": contribution_available,
            "source": "东方财富" if total is not None or raw_cons else None,
        },
        "related_sectors": related or [],
        "history": history,
        "degraded": degraded,
        "missing_series": missing,
        "market_status": _format_trade_header()["tradingStatus"],
        "source": quotes["sources"],
        "updated_at": target.get("updated_at"),
    }


async def generate_sector_ai_review(
    sector_code: str,
    operator: str = "user",
    force: bool = False,
) -> Dict[str, Any]:
    """缓存按板块和交易日隔离，在途请求可共享，一次刷新不会并发调用模型。"""
    clean_code = validate_sector_code(sector_code)
    cache_key = f"{datetime.now(SH_TZ).date()}:{clean_code}"
    now = time.monotonic()
    cached = _sector_ai_cache.get(cache_key)
    if cached and not force and now - cached["ts"] < (30 if cached["data"]["is_fallback"] else 300):
        return cached["data"]
    task = _ai_review_inflight.get(cache_key)
    if task is None:
        if len(_ai_review_inflight) >= 8:
            raise SectorDataUnavailable("复盘请求较多，请稍后重试")
        task = asyncio.create_task(_prepare_review(cache_key, clean_code, operator))
        _ai_review_inflight[cache_key] = task
        def on_done(completed: asyncio.Task) -> None:
            _ai_review_inflight.pop(cache_key, None)
            if not completed.cancelled():
                completed.exception()
        task.add_done_callback(on_done)
    return await asyncio.shield(task)


async def _prepare_review(cache_key: str, clean_code: str, operator: str) -> Dict[str, Any]:
    result = await _generate_sector_ai_review(clean_code, operator)
    now = time.monotonic()
    expired = [key for key, entry in _sector_ai_cache.items() if now - entry["ts"] >= 300]
    for key in expired:
        _sector_ai_cache.pop(key, None)
    if len(_sector_ai_cache) >= 256:
        _sector_ai_cache.pop(next(iter(_sector_ai_cache)))
    _sector_ai_cache[cache_key] = {"ts": now, "data": result}
    return result


async def _generate_sector_ai_review(clean_code: str, operator: str) -> Dict[str, Any]:
    detail = await get_sector_detail(clean_code)
    ov = detail["overview"]
    an = detail["analysis"]
    top_cons = []
    for row in (detail["constituents"] or [])[:5]:
        change = _number(row.get("change_pct"))
        label = f"{change:+.2f}%" if change is not None else "涨跌幅缺失"
        top_cons.append(f"{row['stock_name']}({label})")
    change = _number(ov.get("change_pct"))
    change_label = f"{change:+.2f}%" if change is not None else "暂无可用涨跌幅"
    as_of = ov.get("data_date") or ov.get("updated_at") or "来源时间未提供"
    news_titles = [n["title"] for n in (an.get("news") or [])[:4]]
    hist_perf = (detail.get("history") or {}).get("performance") or {}

    base_fallback = {
        "sector_code": clean_code,
        "sector_name": ov["sector_name"],
        "is_simulated": False,
        "is_fallback": True,
        "model_label": "规则汇总降级",
        "event_summary": (
            f"{ov['sector_name']}涨跌幅 {change_label}（{as_of}），"
            + (f"主力净流入 {ov['main_net_inflow_yi']:+.2f} 亿元，" if ov.get("main_net_inflow_yi") is not None else "")
            + f"规则异动评分 {ov['anomaly_score']}/10（{ov['anomaly_level']}）。"
        ),
        "core_drivers": [
            *(an.get("trigger_reasons") or []),
            f"已获取成分股样本：{', '.join(top_cons) if top_cons else '暂无成分股数据'}",
        ],
        "risk_warnings": [
            "短线拉升后需留意板块内部分化及承接力度变化",
            "若后续成交额未能延续放量，需防范冲高回落风险",
        ],
        "follow_up_watch": [
            f"跟踪前排核心标的连续性：{', '.join(top_cons[:3]) if top_cons else '--'}",
            f"历史同幅度样本参考：次日均值 {hist_perf.get('avg_1d') if hist_perf.get('avg_1d') is not None else '暂无'}%",
        ],
        "disclaimer": AI_DISCLAIMER,
        "generated_at": datetime.now(SH_TZ).strftime("%Y-%m-%d %H:%M:%S"),
    }

    prompt = (
        "请作为资深 A 股行业复盘分析师，严格基于以下真实市场数据输出 JSON 格式复盘报告"
        "（字段：event_summary 字符串, core_drivers 字符串数组, risk_warnings 字符串数组, follow_up_watch 字符串数组），"
        "不得补写未提供的行情数值，相关新闻仅代表关键词匹配，禁止将其描述为已证实的异动原因。"
        "禁止使用“建议买入/满仓/必涨”等违规荐股词：\n"
        f"- 板块：{ov['sector_name']} ({clean_code})，涨跌幅：{change_label}，数据时间：{as_of}\n"
        f"- 成交额(亿)：{ov.get('turnover_yi')}，较前日变化(%)：{ov.get('turnover_change_pct')}\n"
        f"- 主力净流入(亿)：{ov.get('main_net_inflow_yi')}，异动评分：{ov['anomaly_score']}/10\n"
        f"- 前排成分股：{', '.join(top_cons) or '无'}\n"
        f"- 近期相关消息：{'; '.join(news_titles) or '暂无'}\n"
        f"- 历史相似样本均幅：T+1={hist_perf.get('avg_1d')}%, T+3={hist_perf.get('avg_3d')}%"
    )

    try:
        if change is None:
            return base_fallback
        async with asyncio.timeout(14):
            async with _ai_review_guard:
                raw_text = await ai_llm_service.chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=700,
                    call_type="sector_anomaly_review",
                    username=operator,
                )
        m = re.search(r"\{[\s\S]*\}", str(raw_text or ""))
        if not m:
            raise ValueError("LLM 未返回有效 JSON")
        parsed = json.loads(m.group(0))
        if not isinstance(parsed, dict) or not isinstance(parsed.get("event_summary"), str) or not parsed["event_summary"].strip():
            raise ValueError("JSON 结构不合法")
        for key in ("core_drivers", "risk_warnings", "follow_up_watch"):
            if not isinstance(parsed.get(key), list) or not parsed[key] or not all(isinstance(x, str) and x.strip() for x in parsed[key]):
                raise ValueError(f"{key} 格式不合法")

        all_texts = [parsed["event_summary"], *parsed["core_drivers"], *parsed["risk_warnings"], *parsed["follow_up_watch"]]
        for t in all_texts:
            forbidden = check_compliance_forbidden_words(t)
            if forbidden:
                raise ValueError(f"包含违规词: {forbidden}")

        result = {
            "sector_code": clean_code,
            "sector_name": ov["sector_name"],
            "is_simulated": False,
            "is_fallback": False,
            "model_label": "AI 深度复盘",
            "event_summary": parsed["event_summary"],
            "core_drivers": parsed["core_drivers"][:5],
            "risk_warnings": parsed["risk_warnings"][:5],
            "follow_up_watch": parsed["follow_up_watch"][:5],
            "disclaimer": AI_DISCLAIMER,
            "generated_at": datetime.now(SH_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }
        return result
    except Exception as exc:
        logger.info("板块 AI 复盘降级为规则摘要 (%s): %s", clean_code, type(exc).__name__)
        return base_fallback


async def get_sector_tab_view(tab: str) -> Dict[str, Any]:
    """为顶部二级导航（热点轮动 / 资金流向 / 板块排行 / 板块事件）提供真实后端数据视图。"""
    rows, degraded = await _build_sector_rows()
    db = get_async_db()
    pool = getattr(db, "pool", None)
    meta = {
        "tab": tab, "degraded": degraded,
        "market_status": _format_trade_header()["tradingStatus"],
        "updated_at": max((row["updated_at"] for row in rows if row.get("updated_at")), default=None),
    }

    if tab == "rotation":
        timeline: List[Dict[str, Any]] = []
        if pool:
            try:
                async with pool.acquire() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute(
                            """
                            SELECT trade_date, sector_name, change_pct
                            FROM concept_board_daily
                            WHERE trade_date >= DATE_SUB(CURDATE(), INTERVAL 10 DAY)
                            ORDER BY trade_date DESC, change_pct DESC
                            LIMIT 120
                            """
                        )
                        by_date: Dict[str, List[Dict[str, Any]]] = {}
                        for r in await cur.fetchall() or []:
                            d_str = str(r[0])[:10]
                            by_date.setdefault(d_str, [])
                            if len(by_date[d_str]) < 5:
                                by_date[d_str].append({"sector_name": r[1], "change_pct": round(float(r[2] or 0), 2)})
                        timeline = [{"date": d, "top_sectors": lst} for d, lst in sorted(by_date.items(), reverse=True)[:5]]
            except Exception as exc:
                logger.warning("读取热点轮动时间线失败: %s", exc)
        return {**meta, "timeline": timeline, "current_hot": sorted((row for row in rows if row["change_pct"] is not None and row["change_pct"] > 0), key=lambda row: row["change_pct"], reverse=True)[:12]}

    if tab == "fund_flow":
        with_flow = [r for r in rows if r.get("main_net_inflow_wan") is not None]
        inflow_top = sorted((row for row in with_flow if row["main_net_inflow_wan"] > 0), key=lambda x: x["main_net_inflow_wan"], reverse=True)[:15]
        outflow_top = sorted((row for row in with_flow if row["main_net_inflow_wan"] < 0), key=lambda x: x["main_net_inflow_wan"])[:15]
        return {
            **meta,
            "inflow_top": inflow_top,
            "outflow_top": outflow_top,
            "available": bool(with_flow),
        }

    if tab == "ranking":
        return {
            **meta,
            "by_change": sorted((row for row in rows if row["change_pct"] is not None), key=lambda row: row["change_pct"], reverse=True)[:20],
            "by_turnover": sorted((row for row in rows if row.get("turnover") is not None), key=lambda row: row["turnover"], reverse=True)[:20],
            "by_score": sorted(rows, key=lambda x: x["anomaly_score"], reverse=True)[:20],
        }

    if tab == "events":
        events: List[Dict[str, Any]] = []
        if pool:
            try:
                async with pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                        await cur.execute(
                            """
                            SELECT source, title, url, publish_time
                            FROM flash_news_item
                            WHERE publish_time >= DATE_SUB(NOW(), INTERVAL 48 HOUR)
                            ORDER BY publish_time DESC
                            LIMIT 60
                            """
                        )
                        news_rows = await cur.fetchall() or []
                sector_names = [(r["sector_code"], r["sector_name"], re.sub(r"(概念|板块|指数)$", "", r["sector_name"])) for r in rows[:40]]
                for nr in news_rows:
                    title = str(nr.get("title") or "")
                    matched_sec = None
                    for sc, sn, skw in sector_names:
                        if len(skw) >= 2 and skw in title:
                            matched_sec = {"sector_code": sc, "sector_name": sn}
                            break
                    if matched_sec or len(events) < 20:
                        events.append({
                            "title": title,
                            "source": str(nr.get("source") or "快讯").upper(),
                            "publish_time": str(nr.get("publish_time") or "")[:16],
                            "url": str(nr.get("url") or ""),
                            "sector_code": matched_sec["sector_code"] if matched_sec else "",
                            "sector_name": matched_sec["sector_name"] if matched_sec else "全市场要闻",
                        })
            except Exception as exc:
                logger.warning("读取板块事件时间线失败: %s", exc)
        return {**meta, "events": events[:30]}

    raise ValueError(f"不支持的 Tab 类型: {tab}")
