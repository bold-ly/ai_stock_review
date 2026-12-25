"""
首页「高频投研导览」轻量聚合摘要服务

设计约束：
1. 只读内存 TTL 缓存与数据库现有归档/缓存表，绝不触发冷启动抓取或 LLM 生成。
2. 原始只读快照通过 Singleflight + 30s 内存缓存合并并发回源；每次请求再按
   effective_vip 生成全新的脱敏响应对象，杜绝跨权限缓存串台或明细泄露。
3. 严禁虚构市场事实；无数据时返回空/None 状态并标注真实数据日期。
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.cache_utils import SingleflightGroup, dashboard_cache
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import shanghai_now

logger = logging.getLogger(__name__)

_CACHE_KEY_RAW = "focus_guide:raw_snapshot"
_CACHE_TTL_SECONDS = 30
_singleflight = SingleflightGroup()

ATTACK_KEYS = ("addPos", "newIn", "turnBuy", "cover")
RETREAT_KEYS = ("reducePos", "turnSell", "contSell", "exit")

MODULE_META: List[Dict[str, Any]] = [
    {
        "id": "market_analysis",
        "step": "01",
        "phase": "看大盘",
        "title": "市场分析",
        "path": "/market-analysis",
        "requiredVip": 1,
        "guide": "看清连板高度与席位资金攻防节奏",
        "cta": "进入市场分析",
    },
    {
        "id": "industry_panorama",
        "step": "02",
        "phase": "看行业",
        "title": "行业全景",
        "path": "/industry-panorama",
        "requiredVip": 1,
        "guide": "追踪 90 个一级行业领涨主线与资金流向",
        "cta": "查看行业全景",
    },
    {
        "id": "news_analysis",
        "step": "03",
        "phase": "看新闻",
        "title": "AI新闻分析",
        "path": "/news-analysis",
        "requiredVip": 2,
        "guide": "提炼消息面情绪倾向与 AI 核心主线",
        "cta": "查看 AI 研判",
    },
    {
        "id": "hot_tomorrow",
        "step": "04",
        "phase": "看明天",
        "title": "明天炒什么",
        "path": "/hot-tomorrow",
        "requiredVip": 3,
        "guide": "追踪次日预期题材与资金催化",
        "cta": "查看明日预期",
    },
    {
        "id": "anomaly_monitor",
        "step": "05",
        "phase": "看异动",
        "title": "严重异动监控",
        "path": "/anomaly-monitor",
        "requiredVip": 0,
        "guide": "紧盯 10 日偏离红线与监管重点监控池",
        "cta": "查看异动监控",
    },
]


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None or val == "":
        return default
    try:
        num = float(val)
        return num if num == num else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    num = _safe_float(val, None)
    return int(round(num)) if num is not None else default


def _normalize_date_str(val: Any) -> str:
    if not val:
        return ""
    return str(val).strip()[:10]


def _normalize_ts_str(val: Any) -> str:
    if not val:
        return ""
    return str(val).strip()[:19]


def _calc_fund8_summary(row: Dict[str, Any]) -> Dict[str, Optional[float]]:
    if not row.get("hasFund8"):
        return {"attackRatio": None, "fundNetAmt": None}

    attack_count = 0
    attack_amt = 0.0
    for key in ATTACK_KEYS:
        item = row.get(key)
        if isinstance(item, dict):
            attack_count += _safe_int(item.get("c"), 0)
            attack_amt += _safe_float(item.get("a"), 0.0) or 0.0

    retreat_count = 0
    retreat_amt = 0.0
    for key in RETREAT_KEYS:
        item = row.get(key)
        if isinstance(item, dict):
            retreat_count += _safe_int(item.get("c"), 0)
            retreat_amt += _safe_float(item.get("a"), 0.0) or 0.0

    total_count = attack_count + retreat_count
    attack_ratio = round(attack_count / total_count * 100.0, 1) if total_count > 0 else None
    fund_net_amt = round(attack_amt + retreat_amt, 1) if total_count > 0 else None
    return {"attackRatio": attack_ratio, "fundNetAmt": fund_net_amt}


class FocusGuideService:
    """首页高频投研导览轻量摘要聚合服务"""

    @property
    def db_manager(self):
        return get_async_db()

    async def get_focus_guide(self, effective_vip: int = 0) -> Dict[str, Any]:
        """按当前用户有效 VIP 等级返回 5 张导览卡的脱敏摘要"""
        raw = await self._get_raw_snapshot()
        vip = max(0, _safe_int(effective_vip, 0))
        items = [self._build_module_payload(meta, raw, vip) for meta in MODULE_META]
        return {
            "updatedAt": raw.get("fetchedAt", ""),
            "serverDate": raw.get("serverDate", ""),
            "effectiveVip": vip,
            "modules": items,
        }

    async def _get_raw_snapshot(self) -> Dict[str, Any]:
        cached = dashboard_cache.get(_CACHE_KEY_RAW)
        if isinstance(cached, dict):
            return cached

        async def _load() -> Dict[str, Any]:
            again = dashboard_cache.get(_CACHE_KEY_RAW)
            if isinstance(again, dict):
                return again
            snapshot = await self._fetch_all_caches()
            dashboard_cache.set(_CACHE_KEY_RAW, snapshot, ttl_seconds=_CACHE_TTL_SECONDS)
            return snapshot

        return await _singleflight.do(_CACHE_KEY_RAW, _load)

    async def _fetch_all_caches(self) -> Dict[str, Any]:
        now = shanghai_now()
        today_str = now.strftime("%Y-%m-%d")
        fetched_at = now.strftime("%Y-%m-%d %H:%M:%S")
        db = self.db_manager

        if db is None:
            return {"serverDate": today_str, "fetchedAt": fetched_at}

        results = await asyncio.gather(
            self._read_market_analysis(db),
            self._read_industry_panorama(db),
            self._read_news_analysis(db),
            self._read_hot_tomorrow(db),
            self._read_anomaly_monitor(db, today_str),
            return_exceptions=True,
        )

        keys = (
            "market_analysis",
            "industry_panorama",
            "news_analysis",
            "hot_tomorrow",
            "anomaly_monitor",
        )
        snapshot: Dict[str, Any] = {
            "serverDate": today_str,
            "fetchedAt": fetched_at,
        }
        for key, res in zip(keys, results):
            if isinstance(res, Exception):
                logger.warning(f"首页导览读取 {key} 缓存失败: {res}")
                snapshot[key] = None
            else:
                snapshot[key] = res
        return snapshot

    async def _read_market_analysis(self, db) -> Optional[Dict[str, Any]]:
        rows = await db.get_market_analysis_cache(days=1)
        if not rows or not isinstance(rows[0], dict):
            return None
        row = rows[0]
        fund8 = _calc_fund8_summary(row)
        stocks: List[Dict[str, str]] = []
        raw_stocks = row.get("topStocks")
        if isinstance(raw_stocks, list):
            for st in raw_stocks[:1]:
                if isinstance(st, dict) and st.get("code") and st.get("name"):
                    stocks.append({
                        "code": str(st["code"]).strip(),
                        "name": str(st["name"]).strip(),
                    })
        return {
            "dataDate": _normalize_date_str(row.get("date")),
            "updatedAt": _normalize_date_str(row.get("date")),
            "limitUp": _safe_int(row.get("limitUp"), 0),
            "limitDown": _safe_int(row.get("limitDown"), 0),
            "maxBoard": _safe_int(row.get("maxBoard"), 0),
            "attackRatio": fund8["attackRatio"],
            "fundNetAmt": fund8["fundNetAmt"],
            "topStock": str(row.get("topStock") or "").strip(),
            "stocks": stocks,
        }

    async def _read_industry_panorama(self, db) -> Optional[Dict[str, Any]]:
        data = dashboard_cache.get("industry_panorama:overview_v3")
        if not isinstance(data, dict) or not data.get("aSectors"):
            data = await db.get_industry_panorama_cache("overview_v3")
        if not isinstance(data, dict) or not data.get("aSectors"):
            return None
        sectors = [s for s in data.get("aSectors", []) if isinstance(s, dict) and s.get("name")]
        if not sectors:
            return None
        sectors_sorted = sorted(
            sectors,
            key=lambda s: _safe_float(s.get("pct"), -9999.0) or -9999.0,
            reverse=True,
        )
        top_sectors = []
        for s in sectors_sorted[:2]:
            top_sectors.append({
                "name": str(s.get("name") or "").strip(),
                "pct": round(_safe_float(s.get("pct"), 0.0) or 0.0, 2),
                "flow": round(_safe_float(s.get("flow"), 0.0) or 0.0, 2) if s.get("flow") is not None else None,
                "leader": str(s.get("leader") or "").strip(),
            })
        updated_at = _normalize_ts_str(data.get("updatedAt"))
        return {
            "dataDate": _normalize_date_str(updated_at),
            "updatedAt": updated_at,
            "sectorCount": len(sectors),
            "topSectors": top_sectors,
        }

    async def _read_news_analysis(self, db) -> Optional[Dict[str, Any]]:
        data = await db.get_latest_news_overview_with_ai()
        if not isinstance(data, dict):
            return None
        raw_ai = data.get("ai_analysis") or data.get("ai_analysis_json")
        ai_obj: Dict[str, Any] = {}
        if isinstance(raw_ai, str) and raw_ai.strip():
            try:
                parsed = json.loads(raw_ai)
                if isinstance(parsed, dict):
                    ai_obj = parsed
            except (TypeError, ValueError):
                ai_obj = {}
        elif isinstance(raw_ai, dict):
            ai_obj = raw_ai

        cycle_pos = ai_obj.get("cycle_position") if isinstance(ai_obj.get("cycle_position"), dict) else {}
        cycle_stage = str(cycle_pos.get("stage") or "").strip()
        headline = str(ai_obj.get("market_characteristics") or "").strip()
        if not cycle_stage and not headline:
            return None

        return {
            "dataDate": _normalize_date_str(data.get("trade_date")),
            "updatedAt": _normalize_ts_str(data.get("update_time")),
            "totalCount": _safe_int(data.get("total_count"), 0),
            "positivePct": round(_safe_float(data.get("positive_pct"), 0.0) or 0.0, 1),
            "negativePct": round(_safe_float(data.get("negative_pct"), 0.0) or 0.0, 1),
            "cycleStage": cycle_stage,
            "headline": headline,
            "isAiGenerated": True,
        }

    async def _read_hot_tomorrow(self, db) -> Optional[Dict[str, Any]]:
        groups = await db.list_unified_cls_news_grouped(days=2)
        if not groups or not isinstance(groups, list):
            return None
        latest_group = groups[0] if isinstance(groups[0], dict) else None
        if not latest_group:
            return None
        raw_items = latest_group.get("items") or []
        valid_items = [it for it in raw_items if isinstance(it, dict) and str(it.get("title") or "").strip()]
        if not valid_items:
            return None

        top_items = []
        for it in valid_items[:2]:
            heat_val = _safe_float(it.get("heat"), None)
            fires_val = _safe_int(it.get("fires"), None) if it.get("fires") is not None else None
            top_items.append({
                "title": str(it.get("title") or "").strip(),
                "heat": round(heat_val, 1) if heat_val is not None else None,
                "fires": fires_val,
                "rank": _safe_int(it.get("rank"), 0),
            })
        return {
            "dataDate": _normalize_date_str(latest_group.get("date")),
            "updatedAt": _normalize_ts_str(valid_items[0].get("time")),
            "totalCount": len(valid_items),
            "items": top_items,
        }

    async def _read_anomaly_monitor(self, db, today_str: str) -> Optional[Dict[str, Any]]:
        severe = await db.get_anomaly_cache(today_str, "severe_cards")
        if not isinstance(severe, dict):
            severe = await db.get_latest_anomaly_cache("severe_cards")
        pool = await db.get_anomaly_cache(today_str, "monitor_pool")
        if not isinstance(pool, dict):
            pool = await db.get_latest_anomaly_cache("monitor_pool")

        if not isinstance(severe, dict) and not isinstance(pool, dict):
            return None

        cards = severe.get("cards", []) if isinstance(severe, dict) and isinstance(severe.get("cards"), list) else []
        valid_cards = [c for c in cards if isinstance(c, dict) and c.get("name")]

        triggered_count = sum(1 for c in valid_cards if c.get("status") == "已触发")
        warning_count = sum(1 for c in valid_cards if c.get("status") != "已触发")

        pool_list = pool.get("list", []) if isinstance(pool, dict) and isinstance(pool.get("list"), list) else []
        pool_total = _safe_int(pool.get("total"), len(pool_list)) if isinstance(pool, dict) else 0

        ranked_cards = sorted(
            valid_cards,
            key=lambda c: (
                1 if c.get("status") == "已触发" else 0,
                abs(_safe_float(c.get("redlineProgress"), 0.0) or 0.0),
                abs(_safe_float(c.get("rangeDeviation"), 0.0) or 0.0),
            ),
            reverse=True,
        )
        stocks: List[Dict[str, Any]] = []
        for c in ranked_cards[:2]:
            code = str(c.get("code") or "").strip()
            name = str(c.get("name") or "").strip()
            if not code or not name:
                continue
            stocks.append({
                "code": code,
                "name": name,
                "status": str(c.get("status") or "").strip(),
                "deviation10d": round(_safe_float(c.get("deviation10d"), 0.0) or 0.0, 1)
                if c.get("deviation10d") is not None
                else None,
            })

        updated_at = _normalize_ts_str(severe.get("updateTime") if isinstance(severe, dict) else "")
        return {
            "dataDate": _normalize_date_str(updated_at),
            "updatedAt": updated_at,
            "triggeredCount": triggered_count,
            "warningCount": warning_count,
            "poolTotal": pool_total,
            "cardCount": len(valid_cards),
            "stocks": stocks,
        }

    def _build_module_payload(
        self,
        meta: Dict[str, Any],
        raw: Dict[str, Any],
        effective_vip: int,
    ) -> Dict[str, Any]:
        mod_id = meta["id"]
        required_vip = int(meta["requiredVip"])
        unlocked = effective_vip >= required_vip
        data = raw.get(mod_id)

        payload: Dict[str, Any] = {
            **meta,
            "unlocked": unlocked,
            "hasData": bool(data),
            "dataDate": data.get("dataDate", "") if isinstance(data, dict) else "",
            "updatedAt": data.get("updatedAt", "") if isinstance(data, dict) else "",
            "lockedHint": "",
            "summary": None,
        }

        if not unlocked:
            payload["lockedHint"] = self._build_locked_hint(mod_id, data, required_vip)
            return payload

        if not isinstance(data, dict):
            return payload

        if mod_id == "market_analysis":
            payload["summary"] = {
                "limitUp": data["limitUp"],
                "limitDown": data["limitDown"],
                "maxBoard": data["maxBoard"],
                "attackRatio": data["attackRatio"],
                "fundNetAmt": data["fundNetAmt"],
                "topStock": data["topStock"],
                "stocks": list(data.get("stocks") or []),
            }
        elif mod_id == "industry_panorama":
            payload["summary"] = {
                "sectorCount": data["sectorCount"],
                "topSectors": [dict(s) for s in data.get("topSectors") or []],
            }
        elif mod_id == "news_analysis":
            payload["summary"] = {
                "totalCount": data["totalCount"],
                "positivePct": data["positivePct"],
                "negativePct": data["negativePct"],
                "cycleStage": data["cycleStage"],
                "headline": data["headline"],
                "isAiGenerated": True,
            }
        elif mod_id == "hot_tomorrow":
            payload["summary"] = {
                "totalCount": data["totalCount"],
                "items": [dict(it) for it in data.get("items") or []],
            }
        elif mod_id == "anomaly_monitor":
            payload["summary"] = {
                "triggeredCount": data["triggeredCount"],
                "warningCount": data["warningCount"],
                "poolTotal": data["poolTotal"],
                "cardCount": data["cardCount"],
                "stocks": [dict(s) for s in data.get("stocks") or []],
            }

        return payload

    @staticmethod
    def _build_locked_hint(mod_id: str, data: Optional[Dict[str, Any]], required_vip: int) -> str:
        vip_label = f"VIP{required_vip}"
        if not isinstance(data, dict):
            return f"升级 {vip_label} 解锁完整内容"
        if mod_id == "market_analysis":
            return f"数据已更新 · 升级 {vip_label} 查看连板与资金8态"
        if mod_id == "industry_panorama":
            cnt = _safe_int(data.get("sectorCount"), 0)
            if cnt > 0:
                return f"已追踪 {cnt} 个一级行业 · 升级 {vip_label} 查看领涨主线"
            return f"升级 {vip_label} 查看行业主线"
        if mod_id == "news_analysis":
            cnt = _safe_int(data.get("totalCount"), 0)
            if cnt > 0:
                return f"已研判 {cnt} 条新闻 · 升级 {vip_label} 查看 AI 主线结论"
            return f"升级 {vip_label} 查看 AI 新闻研判"
        if mod_id == "hot_tomorrow":
            cnt = _safe_int(data.get("totalCount"), 0)
            if cnt > 0:
                return f"已更新 {cnt} 条次日预期 · 升级 {vip_label} 查看热点方向"
            return f"升级 {vip_label} 查看次日预期热点"
        return f"升级 {vip_label} 解锁"


focus_guide_service = FocusGuideService()
