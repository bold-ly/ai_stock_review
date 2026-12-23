"""
首页「今日 30 秒 AI 盘面总结」服务层

设计约束：
1. 独立调用 ai_llm_service.chat_completion（异步 httpx + 自动记录 Token 用量）。
2. 前台 GET 读路径只读内存 TTL 缓存与 MySQL `market_daily_ai_brief`，绝不触发 LLM 调用。
3. 交易日按 3 个窗口定时刷新并落库：pre（09:05 盘前）、midday（11:35 午盘）、post（15:20 盘后）。
4. Prompt 仅喂入公共盘面客观数据（涨跌家数、成交额、涨停连板、领涨行业、异动红线统计），
   严禁混入高阶 VIP 明细（如明天炒什么），并约束输出中性客观表述、不构成投资建议。
5. 先校验 JSON 并成功写入 DB，再淘汰内存缓存；失败时保留上次成功记录。
"""
import asyncio
import json
import logging
import re
import time
from datetime import datetime
from math import ceil
from typing import Any, Dict, List, Optional

import asyncmy

from core.cache_utils import SingleflightGroup, dashboard_cache
from services.ai_llm_service import ai_llm_service
from services.ai_token_budget import AITokenBudgetError
from services.stock_workbench_service import check_compliance_forbidden_words
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import shanghai_now

logger = logging.getLogger(__name__)

_CACHE_KEY_LATEST = "market_ai_brief:latest"
_CACHE_TTL_SECONDS = 60
_COOLDOWN_SECONDS = 300
_singleflight = SingleflightGroup()

SESSION_LABELS: Dict[str, str] = {
    "pre": "盘前",
    "midday": "午盘",
    "post": "盘后",
}

CARD_BRIEF_KEYS = (
    "distribution",
    "sentiment",
    "limitBoard",
    "limitBoardEffect",
    "hotSectors",
    "coreLeader",
)

_SYSTEM_PROMPT = (
    "你是严谨的 A 股市场数据解说员，面向普通投资者用简洁大白话总结当日客观盘面。"
    "严格遵守以下要求：\n"
    "1. 只能依据用户提供的真实数据陈述事实，禁止编造未提供的点位、个股、事件或政策；某项数据缺失时如实说明暂无该项最新统计；\n"
    "2. 禁止给出买卖指令、仓位建议、目标价或荐股，不得使用“买入/卖出/加仓/减仓/抄底/逃顶/满仓/清仓/必涨/稳赚/目标价/做多/做空”等投顾措辞；\n"
    "3. 只输出纯 JSON 对象，不要包含 Markdown 代码块或任何多余文字，结构如下：\n"
    '{"headline": "一句话客观总评(30-55字)", '
    '"temperature": "盘面水温/量能与涨跌冷暖(18-40字)", '
    '"mainline": "领涨与走弱行业及连板特征(18-40字)", '
    '"risk": "客观风险提示如异动红线/分化情况(18-40字)", '
    '"cards": {'
    '"distribution": "涨跌分布卡片解读(20-50字)", '
    '"sentiment": "短线情绪卡片解读(20-50字)", '
    '"limitBoard": "涨停板结构卡片解读(20-50字)", '
    '"limitBoardEffect": "打板效应卡片解读(20-50字)", '
    '"hotSectors": "热点题材卡片解读(20-50字)", '
    '"coreLeader": "核心龙头卡片解读(20-50字)"'
    "}}"
)


def infer_session_window(now: Optional[datetime] = None) -> str:
    cur = now or shanghai_now()
    hm = cur.hour * 100 + cur.minute
    if hm < 1100:
        return "pre"
    if hm < 1430:
        return "midday"
    return "post"


def _strip_json_fences(raw_text: str) -> str:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_and_validate_brief(raw_text: str, *, require_cards: bool = False) -> Optional[Dict[str, Any]]:
    """解析并严格校验大模型返回的 4 个主字段及可选/必选的 6 张卡片研判 JSON。"""
    cleaned = _strip_json_fences(raw_text)
    if not cleaned:
        return None
    try:
        parsed = json.loads(cleaned)
    except (TypeError, ValueError):
        # 容错提取首个 {...} JSON 块
        m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not m:
            return None
        try:
            parsed = json.loads(m.group(0))
        except (TypeError, ValueError):
            return None

    if not isinstance(parsed, dict):
        return None

    required = ("headline", "temperature", "mainline", "risk")
    max_lens = {"headline": 100, "temperature": 80, "mainline": 80, "risk": 80}
    out: Dict[str, Any] = {}
    for key in required:
        val = parsed.get(key)
        if not isinstance(val, str):
            return None
        s = " ".join(val.strip().split())
        if not s or len(s) > max_lens[key]:
            return None
        if check_compliance_forbidden_words(s):
            return None
        out[key] = s

    raw_cards = parsed.get("cards")
    if require_cards and not isinstance(raw_cards, dict):
        return None
    if isinstance(raw_cards, dict):
        cards: Dict[str, str] = {}
        for key in CARD_BRIEF_KEYS:
            val = raw_cards.get(key)
            if not isinstance(val, str):
                if require_cards:
                    return None
                continue
            s = " ".join(val.strip().split())
            if not s or len(s) > 100:
                if require_cards:
                    return None
                continue
            if check_compliance_forbidden_words(s):
                if require_cards:
                    return None
                continue
            cards[key] = s
        if cards:
            out["cards"] = cards
    return out


class MarketAiBriefService:
    """首页今日 30 秒 AI 盘面总结服务"""

    def __init__(self) -> None:
        self._manual_in_flight = False
        self._manual_cooldown_until = 0.0

    @property
    def db_manager(self):
        return get_async_db()

    async def get_latest_brief(self) -> Dict[str, Any]:
        """前台只读接口：优先读 60s 内存缓存，未命中读 DB 最近一期记录，绝不调用 LLM。"""
        now = shanghai_now()
        today_str = now.strftime("%Y-%m-%d")

        cached = dashboard_cache.get(_CACHE_KEY_LATEST)
        if isinstance(cached, dict):
            return {
                **cached,
                "isStale": bool(cached.get("tradeDate") and cached["tradeDate"] < today_str),
            }

        db = self.db_manager
        empty_payload = {
            "hasData": False,
            "tradeDate": "",
            "sessionWindow": "",
            "sessionLabel": "",
            "sourceSnapshotDate": "",
            "modelName": "",
            "generatedAt": "",
            "isStale": False,
            "summary": None,
        }
        if db is None:
            return empty_payload

        try:
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, session_window, summary_json,
                                  source_snapshot_date, model_name, generated_at
                           FROM market_daily_ai_brief
                           ORDER BY trade_date DESC, generated_at DESC
                           LIMIT 1"""
                    )
                    row = await cursor.fetchone()
        except Exception as e:
            logger.error("读取最新 AI 盘面总结失败 (%s)", type(e).__name__)
            return empty_payload

        if not row:
            return empty_payload

        try:
            summary = json.loads(row["summary_json"])
        except Exception:
            return empty_payload
        if not isinstance(summary, dict) or not summary.get("headline"):
            return empty_payload

        trade_date = str(row["trade_date"])[:10]
        window = str(row["session_window"] or "").strip()
        generated_at = str(row["generated_at"])[:19] if row.get("generated_at") else ""
        payload = {
            "hasData": True,
            "tradeDate": trade_date,
            "sessionWindow": window,
            "sessionLabel": SESSION_LABELS.get(window, window),
            "sourceSnapshotDate": str(row.get("source_snapshot_date") or "").strip(),
            "modelName": str(row.get("model_name") or "").strip(),
            "generatedAt": generated_at,
            "isStale": trade_date < today_str,
            "summary": summary,
        }
        dashboard_cache.set(_CACHE_KEY_LATEST, payload, ttl_seconds=_CACHE_TTL_SECONDS)
        return payload

    async def collect_public_snapshot(self, session_window: str) -> Dict[str, Any]:
        """仅采集公共盘面客观数据（零 VIP 明细、零外网重拉）。"""
        db = self.db_manager
        today_str = shanghai_now().strftime("%Y-%m-%d")
        snapshot: Dict[str, Any] = {
            "todayDate": today_str,
            "sessionWindow": session_window,
            "sessionLabel": SESSION_LABELS.get(session_window, session_window),
            "sourceSnapshotDate": "",
            "market": None,
            "industries": None,
            "anomaly": None,
            "coreLeader": None,
        }
        if db is None:
            return snapshot

        async def _read_market():
            rows = await db.get_market_analysis_cache(days=2)
            return rows[0] if rows else None

        async def _read_industry():
            data = dashboard_cache.get("industry_panorama:overview_v3")
            if not isinstance(data, dict) or not data.get("aSectors"):
                data = await db.get_industry_panorama_cache("overview_v3")
            return data

        async def _read_anomaly():
            severe = await db.get_anomaly_cache(today_str, "severe_cards")
            if not isinstance(severe, dict):
                severe = await db.get_latest_anomaly_cache("severe_cards")
            pool = await db.get_anomaly_cache(today_str, "monitor_pool")
            if not isinstance(pool, dict):
                pool = await db.get_latest_anomaly_cache("monitor_pool")
            return severe, pool

        async def _read_core_leader():
            get_fn = getattr(db, "get_core_leader", None)
            if not callable(get_fn):
                return None
            return await get_fn(trade_date=shanghai_now().date())

        ma_res, ip_res, an_res, cl_res = await asyncio.gather(
            _read_market(),
            _read_industry(),
            _read_anomaly(),
            _read_core_leader(),
            return_exceptions=True,
        )

        dates: List[str] = []

        if isinstance(ma_res, dict):
            dt = str(ma_res.get("date") or "")[:10]
            if dt:
                dates.append(dt)
            snapshot["market"] = {
                "date": dt,
                "marketChangePct": ma_res.get("marketChange"),
                "marketAmountYi": ma_res.get("marketAmount"),
                "riseCount": ma_res.get("riseCount"),
                "fallCount": ma_res.get("fallCount"),
                "limitUp": ma_res.get("limitUp"),
                "limitDown": ma_res.get("limitDown"),
                "maxBoard": ma_res.get("maxBoard"),
                "consecutive": ma_res.get("consecutive"),
                "brokenRatePct": ma_res.get("brokenRate"),
                "consecutiveRatePct": ma_res.get("consecutiveRate"),
            }

        if isinstance(ip_res, dict) and ip_res.get("aSectors"):
            updated_at = str(ip_res.get("updatedAt") or "")[:10]
            if updated_at:
                dates.append(updated_at)
            sectors = [s for s in ip_res["aSectors"] if isinstance(s, dict) and s.get("name")]
            sectors_sorted = sorted(sectors, key=lambda x: float(x.get("pct") or 0.0), reverse=True)
            top_up = [
                {"name": s["name"], "pct": s.get("pct"), "flowYi": s.get("flow")}
                for s in sectors_sorted[:3]
            ]
            top_down = [
                {"name": s["name"], "pct": s.get("pct"), "flowYi": s.get("flow")}
                for s in sectors_sorted[-2:]
            ]
            snapshot["industries"] = {
                "date": updated_at,
                "totalSectors": len(sectors),
                "topGainers": top_up,
                "topLosers": top_down,
            }

        if isinstance(an_res, tuple):
            severe, pool = an_res
            cards = severe.get("cards", []) if isinstance(severe, dict) else []
            triggered = sum(1 for c in cards if isinstance(c, dict) and c.get("status") == "已触发")
            warning = sum(1 for c in cards if isinstance(c, dict) and c.get("status") != "已触发")
            pool_total = int(pool.get("total", len(pool.get("list") or []))) if isinstance(pool, dict) else 0
            snapshot["anomaly"] = {
                "date": str((severe or {}).get("updateTime") or "")[:10],
                "triggeredRedlineCount": triggered,
                "warningCount": warning,
                "monitorPoolCount": pool_total,
            }

        if not isinstance(cl_res, dict) and isinstance(ma_res, dict):
            market_dt_str = str(ma_res.get("date") or "")[:10]
            get_fn = getattr(db, "get_core_leader", None)
            if market_dt_str and market_dt_str != today_str and callable(get_fn):
                try:
                    market_dt = datetime.strptime(market_dt_str, "%Y-%m-%d").date()
                    cl_res = await get_fn(trade_date=market_dt)
                except Exception:
                    cl_res = None

        if isinstance(cl_res, dict) and cl_res.get("leaders"):
            top_leaders = [
                {
                    "name": item.get("name"),
                    "boardCount": item.get("board_count"),
                    "leaderType": item.get("leader_type"),
                    "theme": item.get("theme"),
                    "isYizi": bool(item.get("is_yizi")),
                }
                for item in cl_res["leaders"][:3]
                if isinstance(item, dict) and item.get("name")
            ]
            snapshot["coreLeader"] = {
                "date": str(cl_res.get("update_time") or "")[:10],
                "totalLimitUp": cl_res.get("total_limit_up"),
                "topLeaders": top_leaders,
            }

        snapshot["sourceSnapshotDate"] = max(dates) if dates else today_str
        return snapshot

    async def generate_brief(
        self,
        session_window: Optional[str] = None,
        force: bool = False,
        operator: str = "scheduler",
        *,
        manual: bool = False,
    ) -> Dict[str, Any]:
        """生成并落库指定时段窗口的 AI 盘面总结（含 singleflight 与手动冷却）。"""
        now = shanghai_now()
        today_str = now.strftime("%Y-%m-%d")
        window = session_window if session_window in SESSION_LABELS else infer_session_window(now)

        is_manual = force and (manual or operator != "scheduler")

        async def run_generation():
            if not is_manual:
                return await self._do_generate_brief(today_str, window, force, operator)

            remaining = ceil(self._manual_cooldown_until - time.monotonic())
            if self._manual_in_flight or remaining > 0:
                return {
                    "success": False,
                    "message": (
                        f"全站 AI 盘面总结刚触发过重算（全局冷却剩余 {remaining} 秒），已为您展示当前最新内容"
                        if remaining > 0 else "全站 AI 盘面总结正在重算中，已为您展示当前最新内容，请稍后再试"
                    ),
                    "cooldownRemaining": max(remaining, 1),
                }

            # 预检和采集前占用全局名额，同一时段仍由 singleflight 合并。
            self._manual_in_flight = True
            try:
                return await self._do_generate_brief(today_str, window, force, operator, manual=True)
            finally:
                self._manual_in_flight = False

        sf_key = f"market_ai_brief:gen:{today_str}:{window}"
        return await _singleflight.do(sf_key, run_generation)

    async def _do_generate_brief(
        self,
        trade_date: str,
        window: str,
        force: bool,
        operator: str,
        *,
        manual: bool = False,
    ) -> Dict[str, Any]:
        if not force:
            existing = await self._get_by_date_window(trade_date, window)
            if existing:
                return {"success": True, "message": "当前窗口已生成，跳过重复调用", "skipped": True, "data": existing}

        if not ai_llm_service.api_key:
            return {"success": False, "message": "未配置大模型 API Key"}

        snapshot = await self.collect_public_snapshot(window)
        if not snapshot.get("market") and not snapshot.get("industries"):
            return {"success": False, "message": "缺乏可用公共盘面快照数据，跳过生成"}

        user_prompt = (
            f"请基于以下 A 股客观盘面快照（当前时段：{SESSION_LABELS.get(window, window)}，日期：{trade_date}），"
            f"输出严格 JSON 总结：\n{json.dumps(snapshot, ensure_ascii=False)}"
        )

        previous_cooldown = self._manual_cooldown_until
        if manual:
            self._manual_cooldown_until = time.monotonic() + _COOLDOWN_SECONDS

        try:
            raw_text = await ai_llm_service.chat_completion(
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=950,
                call_type="dashboard_ai_brief",
                operator=operator,
            )
        except AITokenBudgetError:
            if manual:
                self._manual_cooldown_until = previous_cooldown
            raise
        except Exception as e:
            logger.error("调用大模型生成首页 AI 总结失败 (%s %s): %s", trade_date, window, type(e).__name__)
            return {"success": False, "message": "大模型调用失败，请稍后再试"}

        parsed = parse_and_validate_brief(raw_text, require_cards=True)
        if not parsed:
            logger.warning("首页 AI 总结返回格式校验失败 (%s %s)", trade_date, window)
            return {"success": False, "message": "AI 输出未通过 JSON 格式校验，保留上次成功记录"}

        generated_at = shanghai_now().strftime("%Y-%m-%d %H:%M:%S")
        saved = await self._save_brief(
            trade_date=trade_date,
            window=window,
            summary=parsed,
            source_snapshot_date=snapshot["sourceSnapshotDate"],
            model_name=ai_llm_service.model,
            generated_at=generated_at,
        )
        if not saved:
            return {"success": False, "message": "AI 总结落库失败，保留上次成功记录"}

        # 先成功提交 DB，再淘汰内存缓存
        dashboard_cache.delete(_CACHE_KEY_LATEST)
        data = {
            "hasData": True,
            "tradeDate": trade_date,
            "sessionWindow": window,
            "sessionLabel": SESSION_LABELS.get(window, window),
            "sourceSnapshotDate": snapshot["sourceSnapshotDate"],
            "modelName": ai_llm_service.model,
            "generatedAt": generated_at,
            "isStale": False,
            "summary": parsed,
        }
        return {"success": True, "message": "生成成功", "data": data}

    async def _get_by_date_window(self, trade_date: str, window: str) -> Optional[Dict[str, Any]]:
        db = self.db_manager
        if db is None:
            return None
        try:
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, session_window, summary_json,
                                  source_snapshot_date, model_name, generated_at
                           FROM market_daily_ai_brief
                           WHERE trade_date = %s AND session_window = %s
                           LIMIT 1""",
                        (trade_date, window),
                    )
                    row = await cursor.fetchone()
            if not row:
                return None
            return {
                "hasData": True,
                "tradeDate": str(row["trade_date"])[:10],
                "sessionWindow": row["session_window"],
                "sessionLabel": SESSION_LABELS.get(row["session_window"], row["session_window"]),
                "sourceSnapshotDate": str(row.get("source_snapshot_date") or ""),
                "modelName": str(row.get("model_name") or ""),
                "generatedAt": str(row.get("generated_at") or "")[:19],
                "isStale": False,
                "summary": json.loads(row["summary_json"]),
            }
        except Exception:
            return None

    async def _save_brief(
        self,
        trade_date: str,
        window: str,
        summary: Dict[str, str],
        source_snapshot_date: str,
        model_name: str,
        generated_at: str,
    ) -> bool:
        db = self.db_manager
        if db is None:
            return False
        try:
            async with db.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO market_daily_ai_brief
                           (trade_date, session_window, summary_json, source_snapshot_date, model_name, generated_at)
                           VALUES (%s, %s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             summary_json = VALUES(summary_json),
                             source_snapshot_date = VALUES(source_snapshot_date),
                             model_name = VALUES(model_name),
                             generated_at = VALUES(generated_at)""",
                        (
                            trade_date,
                            window,
                            json.dumps(summary, ensure_ascii=False),
                            source_snapshot_date,
                            model_name,
                            generated_at,
                        ),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error("写入 market_daily_ai_brief 失败 (%s)", type(e).__name__)
            return False


market_ai_brief_service = MarketAiBriefService()
