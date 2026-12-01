"""
自选股与站内个股诊断服务层
"""
import asyncio
import logging
import os
import re
import sys
import time
from datetime import date, datetime
from typing import Any, Dict, List, Optional

import httpx

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if os.path.abspath(stock_ai_system_path) not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from core.cache_utils import dashboard_cache
from core.config import settings
from services.ai_llm_service import AILLMService
from services.vip_service import VipService
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

FREE_WATCHLIST_LIMIT = 15
AI_DAILY_QUOTA_BY_VIP = {
    0: 5,
    1: 20,
    2: 50,
}


def _is_valid_stock_code(code: str) -> bool:
    return bool(re.fullmatch(r"\d{6}", str(code or "").strip()))


class WatchlistService:
    """自选股与个股诊断服务"""

    def __init__(self):
        self.llm = AILLMService()
        # 每日 AI 体检配额内存计数 {(user_id, date_str): count}
        self._daily_ai_usage: Dict[tuple, int] = {}

    @property
    def db(self):
        return get_async_db()

    def _load_concept_map(self) -> Dict[str, List[str]]:
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            return load_concept_map() or {}
        except Exception as e:
            logger.warning(f"加载概念映射失败: {e}")
            return {}

    async def _get_snapshot_safe(self) -> Dict[str, dict]:
        try:
            from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
            return await fetch_all_stocks_snapshot_cached()
        except Exception as e:
            logger.warning(f"获取全市场快照失败: {e}")
            return {}

    async def _get_today_limit_up_map(self) -> Dict[str, dict]:
        try:
            rows = await self.db.get_limit_up_stocks(trade_date=date.today())
            return {str(r.get("code", "")).strip(): r for r in (rows or [])}
        except Exception as e:
            logger.warning(f"获取今日涨停池失败: {e}")
            return {}

    async def _get_anomaly_codes(self) -> Dict[str, str]:
        """从异动监控缓存表提取个股异动状态 {code: level}"""
        try:
            cached = await self.db.get_anomaly_monitor_cache()
            if not cached or not isinstance(cached, dict):
                return {}
            result: Dict[str, str] = {}
            for item in cached.get("monitorPool", []) or []:
                code = str(item.get("code", "")).strip()
                if code:
                    result[code] = "danger"
            for item in cached.get("severeMonitor", []) or []:
                code = str(item.get("code", "")).strip()
                if code and code not in result:
                    result[code] = "warn"
            return result
        except Exception:
            return {}

    # ── 自选股管理 ──────────────────────────────────────────

    async def search_stocks(self, keyword: str, limit: int = 15) -> List[Dict[str, Any]]:
        """按代码或名称模糊检索 A 股（仅读取内存/TTL快照）"""
        q = str(keyword or "").strip().lower()
        if not q:
            return []
        snapshot = await self._get_snapshot_safe()
        matched: List[Dict[str, Any]] = []
        for code, info in snapshot.items():
            name = str(info.get("name", ""))
            if q in code.lower() or q in name.lower():
                matched.append({
                    "code": code,
                    "name": name,
                    "price": info.get("price", 0),
                    "changePct": info.get("changePct", 0),
                })
                if len(matched) >= limit:
                    break
        return matched

    async def get_watchlist(self, user_id: int) -> Dict[str, Any]:
        """获取当前用户的自选股看板数据"""
        rows = await self.db.get_user_watchlist(user_id)
        if not rows:
            return {
                "items": [],
                "summary": {"total": 0, "strongCount": 0, "anomalyCount": 0, "lhbCount": 0},
            }

        snapshot, concept_map, zt_map, anomaly_map = await asyncio.gather(
            self._get_snapshot_safe(),
            asyncio.to_thread(self._load_concept_map),
            self._get_today_limit_up_map(),
            self._get_anomaly_codes(),
        )

        # 批量查每只自选股近期是否有龙虎榜记录
        lhb_results = await asyncio.gather(
            *[self.db.get_stock_recent_lhb(r["code"], days=10) for r in rows],
            return_exceptions=True,
        )

        items: List[Dict[str, Any]] = []
        strong_count = 0
        anomaly_count = 0
        lhb_count = 0

        for idx, r in enumerate(rows):
            code = r["code"]
            snap = snapshot.get(code) or {}
            price = float(snap.get("price") or 0)
            change_pct = float(snap.get("changePct") or 0)
            amount = float(snap.get("amount") or 0)
            name = str(snap.get("name") or r["name"] or code)
            concepts = (concept_map.get(code) or [])[:3]
            zt_info = zt_map.get(code)
            board_tag = ""
            if zt_info:
                bc = int(zt_info.get("board_count") or 1)
                board_tag = zt_info.get("limit_stat") or (f"{bc}连板" if bc > 1 else "涨停")

            anomaly_level = anomaly_map.get(code, "safe")
            lhb_rows = lhb_results[idx] if not isinstance(lhb_results[idx], Exception) else []
            has_lhb = len(lhb_rows) > 0

            if change_pct >= 5.0 or zt_info:
                strong_count += 1
            if anomaly_level != "safe":
                anomaly_count += 1
            if has_lhb:
                lhb_count += 1

            items.append({
                "code": code,
                "name": name,
                "groupName": r["groupName"],
                "price": price,
                "changePct": round(change_pct, 2),
                "turnover": f"{amount / 1e8:.2f}亿" if amount > 0 else "--",
                "concepts": concepts,
                "boardTag": board_tag,
                "anomalyLevel": anomaly_level,
                "hasLhb": has_lhb,
                "createdAt": r["createdAt"],
            })

        return {
            "items": items,
            "summary": {
                "total": len(items),
                "strongCount": strong_count,
                "anomalyCount": anomaly_count,
                "lhbCount": lhb_count,
            },
        }

    async def add_watchlist(
        self, user: dict, code: str, name: str = "", group_name: str = "主线核心"
    ) -> Dict[str, Any]:
        """添加自选股（含 VIP0 15只上限校验，user_id 仅取自登录态）"""
        clean_code = str(code or "").strip()
        if not _is_valid_stock_code(clean_code):
            return {"success": False, "status_code": 400, "message": "股票代码必须是6位数字"}

        user_id = int(user["id"])
        existing = await self.db.get_user_watchlist(user_id)
        already_exists = any(item["code"] == clean_code for item in existing)

        effective_vip = await VipService.calculate_effective_vip_level(user)
        is_admin = bool(user.get("is_admin")) or user.get("role") == "admin"

        if not already_exists and not is_admin and effective_vip == 0 and len(existing) >= FREE_WATCHLIST_LIMIT:
            return {
                "success": False,
                "status_code": 403,
                "message": f"免费用户最多支持 {FREE_WATCHLIST_LIMIT} 只自选股，升级 VIP 可享不限数量",
            }

        clean_name = str(name or "").strip()
        if not clean_name:
            snapshot = await self._get_snapshot_safe()
            clean_name = str(snapshot.get(clean_code, {}).get("name") or "")

        ok = await self.db.add_user_watchlist(
            user_id=user_id,
            stock_code=clean_code,
            stock_name=clean_name,
            group_name=(group_name or "主线核心").strip(),
        )
        if not ok:
            return {"success": False, "status_code": 500, "message": "添加自选股失败"}
        return {"success": True, "message": "已加入自选"}

    async def remove_watchlist(self, user_id: int, code: str) -> Dict[str, Any]:
        clean_code = str(code or "").strip()
        if not _is_valid_stock_code(clean_code):
            return {"success": False, "status_code": 400, "message": "股票代码格式不正确"}
        ok = await self.db.remove_user_watchlist(user_id, clean_code)
        if not ok:
            return {"success": False, "status_code": 404, "message": "自选股不存在或无权限删除"}
        return {"success": True, "message": "已移出自选"}

    async def update_group(self, user_id: int, code: str, group_name: str) -> Dict[str, Any]:
        clean_code = str(code or "").strip()
        clean_group = str(group_name or "").strip()
        if not _is_valid_stock_code(clean_code) or not clean_group:
            return {"success": False, "status_code": 400, "message": "参数不正确"}
        ok = await self.db.update_user_watchlist_group(user_id, clean_code, clean_group)
        if not ok:
            return {"success": False, "status_code": 404, "message": "自选股不存在或无权限修改"}
        return {"success": True, "message": "分组已更新"}

    # ── 个股四段式诊断与 AI 体检 ───────────────────────────

    async def get_stock_diagnosis(self, user_id: int, code: str) -> Dict[str, Any]:
        """获取个股四段式诊断数据"""
        clean_code = str(code or "").strip()
        if not _is_valid_stock_code(clean_code):
            return {}

        snapshot, concept_map, zt_map, anomaly_map, lhb_list, user_watchlist = await asyncio.gather(
            self._get_snapshot_safe(),
            asyncio.to_thread(self._load_concept_map),
            self._get_today_limit_up_map(),
            self._get_anomaly_codes(),
            self.db.get_stock_recent_lhb(clean_code, days=10),
            self.db.get_user_watchlist(user_id),
        )

        snap = snapshot.get(clean_code, {})
        zt_info = zt_map.get(clean_code)
        in_watchlist = any(w["code"] == clean_code for w in user_watchlist)

        name = str(snap.get("name") or (zt_info.get("name") if zt_info else "") or clean_code)
        price = float(snap.get("price") or (zt_info.get("latest_price") if zt_info else 0) or 0)
        change_pct = float(snap.get("changePct") or (zt_info.get("change_pct") if zt_info else 0) or 0)
        amount = float(snap.get("amount") or (zt_info.get("amount") if zt_info else 0) or 0)
        turnover_rate = float(snap.get("turnoverRate") or (zt_info.get("turnover_rate") if zt_info else 0) or 0)

        board_tag = ""
        if zt_info:
            bc = int(zt_info.get("board_count") or 1)
            board_tag = f"{bc}连板" if bc > 1 else "今日涨停"

        anomaly_level = anomaly_map.get(clean_code, "safe")
        if anomaly_level == "danger":
            anomaly_info = {
                "level": "danger",
                "title": "已列入严重异动监控池",
                "desc": "该股近期偏离度触及交易所重点监控阈值，短线接力波动风险极高。",
            }
        elif anomaly_level == "warn":
            anomaly_info = {
                "level": "warn",
                "title": "接近严重异动偏离阈值",
                "desc": "近期累计涨幅较大，若继续连续拉升需防范触及异动监管问询。",
            }
        else:
            anomaly_info = {
                "level": "safe",
                "title": "异动状态正常",
                "desc": "暂未触发或逼近交易所严重异动重点监控线。",
            }

        concepts = concept_map.get(clean_code, [])[:8]

        return {
            "code": clean_code,
            "name": name,
            "price": round(price, 2),
            "changePct": round(change_pct, 2),
            "turnover": f"{amount / 1e8:.2f}亿" if amount > 0 else "--",
            "turnoverRate": f"{turnover_rate:.2f}%" if turnover_rate > 0 else "--",
            "boardTag": board_tag,
            "inWatchlist": in_watchlist,
            "concepts": concepts,
            "anomaly": anomaly_info,
            "lhb": lhb_list,
        }

    async def _prepare_ai_diagnosis_context(self, user: dict, code: str) -> Dict[str, Any]:
        """校验代码、缓存、VIP每日配额并组装 AI 体检提示词"""
        clean_code = str(code or "").strip()
        if not _is_valid_stock_code(clean_code):
            return {"success": False, "status_code": 400, "message": "股票代码格式不正确"}

        today_str = date.today().isoformat()
        cache_key = f"stock_ai_diag_{clean_code}_{today_str}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return {"success": True, "cached": cached, "code": clean_code}

        user_id = int(user["id"])
        effective_vip = await VipService.calculate_effective_vip_level(user)
        is_admin = bool(user.get("is_admin")) or user.get("role") == "admin"

        usage_key = (user_id, today_str)
        used = self._daily_ai_usage.get(usage_key, 0)
        quota = None if (is_admin or effective_vip >= 3) else AI_DAILY_QUOTA_BY_VIP.get(effective_vip, 5)
        if quota is not None and used >= quota:
            return {
                "success": False,
                "status_code": 403,
                "message": f"今日 AI 个股体检次数已达上限（{quota}次/日），升级 VIP 可获取更多配额",
            }

        diag = await self.get_stock_diagnosis(user_id, clean_code)
        if not diag:
            return {"success": False, "status_code": 404, "message": "未找到该股票信息"}

        if not self.llm.api_key:
            return {"success": False, "status_code": 503, "message": "AI 模型服务未配置"}

        lhb_desc = (
            f"近10日上榜{len(diag['lhb'])}次，最近一次净买入{diag['lhb'][0]['netBuyAmount'] / 1e4:.0f}万元"
            if diag["lhb"]
            else "近10日暂无龙虎榜上榜记录"
        )
        prompt = (
            "你是一位面向普通A股股民的投顾助手，请用通俗易懂的大白话（禁止堆砌晦涩术语），"
            "根据以下客观数据输出 150 字以内的个股体检结论。\n"
            "排版要求：使用规范的 Markdown 格式，标题和加粗标签内部不要留多余空格，严格按以下三段输出：\n"
            f"### {diag['name']}（{diag['code']}）个股体检结论\n"
            "**核心看点**：...\n\n"
            "**风险提示**：...\n\n"
            "客观数据如下：\n"
            f"- 股票：{diag['name']}（{diag['code']}），最新价 {diag['price']}，涨跌幅 {diag['changePct']}%\n"
            f"- 连板/涨停状态：{diag['boardTag'] or '未涨停'}\n"
            f"- 所属概念：{', '.join(diag['concepts']) or '暂无'}\n"
            f"- 异动监控：{diag['anomaly']['title']}\n"
            f"- 龙虎榜资金：{lhb_desc}\n"
        )
        return {
            "success": True,
            "cached": None,
            "code": clean_code,
            "cache_key": cache_key,
            "usage_key": usage_key,
            "used": used,
            "operator": str(user.get("username", "user")),
            "prompt": prompt,
        }

    async def generate_ai_diagnosis(self, user: dict, code: str) -> Dict[str, Any]:
        """生成 AI 一键大白话体检（含 30 分钟缓存与每日配额控制）"""
        ctx = await self._prepare_ai_diagnosis_context(user, code)
        if not ctx["success"]:
            return ctx
        if ctx["cached"] is not None:
            return {"success": True, "data": {**ctx["cached"], "fromCache": True}}

        start_t = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.llm.base_url}/chat/completions",
                    headers=self.llm.headers,
                    json={
                        "model": self.llm.model,
                        "messages": [{"role": "user", "content": ctx["prompt"]}],
                        "temperature": 0.4,
                    },
                )
                resp.raise_for_status()
                res_json = resp.json()
        except Exception as e:
            logger.error(f"AI 个股体检调用失败 ({ctx['code']}): {e}")
            return {"success": False, "status_code": 500, "message": "AI 体检服务暂时繁忙，请稍后再试"}

        duration_ms = int((time.perf_counter() - start_t) * 1000)
        usage = res_json.get("usage") or {}
        asyncio.create_task(
            self.llm._async_record_usage(
                call_type="stock_diagnosis",
                prompt_tokens=usage.get("prompt_tokens") or 0,
                completion_tokens=usage.get("completion_tokens") or 0,
                total_tokens=usage.get("total_tokens") or 0,
                duration_ms=duration_ms,
                operator=ctx["operator"],
                status="success",
            )
        )

        content = (res_json.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        if not content:
            return {"success": False, "status_code": 500, "message": "AI 未返回有效诊断内容"}

        self._daily_ai_usage[ctx["usage_key"]] = ctx["used"] + 1
        result_payload = {
            "code": ctx["code"],
            "summary": content,
            "generatedAt": datetime.now().strftime("%H:%M:%S"),
            "fromCache": False,
        }
        dashboard_cache.set(ctx["cache_key"], result_payload, ttl_seconds=1800)
        return {"success": True, "data": result_payload}

    async def stream_ai_diagnosis_events(self, ctx: Dict[str, Any]):
        """以 SSE 事件流输出 AI 个股体检内容，结束后记录 Token 消耗与 30 分钟缓存"""
        import json as _json

        def _sse(payload: Dict[str, Any]) -> str:
            return f"data: {_json.dumps(payload, ensure_ascii=False)}\n\n"

        if ctx.get("cached") is not None:
            cached = ctx["cached"]
            yield _sse({"type": "delta", "content": cached["summary"]})
            yield _sse({
                "type": "done",
                "code": ctx["code"],
                "generatedAt": cached["generatedAt"],
                "fromCache": True,
            })
            return

        start_t = time.perf_counter()
        chunks: List[str] = []
        usage: Dict[str, Any] = {}
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.llm.base_url}/chat/completions",
                    headers=self.llm.headers,
                    json={
                        "model": self.llm.model,
                        "messages": [{"role": "user", "content": ctx["prompt"]}],
                        "temperature": 0.4,
                        "stream": True,
                        "stream_options": {"include_usage": True},
                    },
                ) as resp:
                    resp.raise_for_status()
                    async for raw_line in resp.aiter_lines():
                        line = (raw_line or "").strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            evt = _json.loads(data_str)
                        except Exception:
                            continue
                        if evt.get("usage"):
                            usage = evt["usage"]
                        choices = evt.get("choices") or []
                        if choices:
                            delta = (choices[0].get("delta") or {}).get("content") or ""
                            if delta:
                                chunks.append(delta)
                                yield _sse({"type": "delta", "content": delta})
        except Exception as e:
            logger.error(f"AI 个股体检流式调用失败 ({ctx['code']}): {e}")
            yield _sse({"type": "error", "message": "AI 体检服务暂时繁忙，请稍后再试"})
            return

        content = "".join(chunks).strip()
        if not content:
            yield _sse({"type": "error", "message": "AI 未返回有效诊断内容"})
            return

        duration_ms = int((time.perf_counter() - start_t) * 1000)
        asyncio.create_task(
            self.llm._async_record_usage(
                call_type="stock_diagnosis",
                prompt_tokens=usage.get("prompt_tokens") or 0,
                completion_tokens=usage.get("completion_tokens") or 0,
                total_tokens=usage.get("total_tokens") or 0,
                duration_ms=duration_ms,
                operator=ctx["operator"],
                status="success",
            )
        )

        self._daily_ai_usage[ctx["usage_key"]] = ctx["used"] + 1
        generated_at = datetime.now().strftime("%H:%M:%S")
        result_payload = {
            "code": ctx["code"],
            "summary": content,
            "generatedAt": generated_at,
            "fromCache": False,
        }
        dashboard_cache.set(ctx["cache_key"], result_payload, ttl_seconds=1800)
        yield _sse({
            "type": "done",
            "code": ctx["code"],
            "generatedAt": generated_at,
            "fromCache": False,
        })


watchlist_service = WatchlistService()
