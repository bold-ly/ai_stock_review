"""Leader-analysis reads. User requests consume published data and bounded Tencent quotes."""
import asyncio
import logging
from collections import OrderedDict
from datetime import date, datetime, time
from time import monotonic
from zoneinfo import ZoneInfo

import httpx

from services.leader_analysis_store import LeaderAnalysisStore, is_generic_concept
from services.watchlist_service import watchlist_service
from stock_ai_system.eastmoney_api import UA, fetch_leader_board_members

logger = logging.getLogger(__name__)
MARKET_TZ = ZoneInfo("Asia/Shanghai")
store = LeaderAnalysisStore()


def market_now():
    return datetime.now(MARKET_TZ)


def iso_time(value):
    return value.replace(tzinfo=MARKET_TZ).isoformat() if value else None


def _average(values):
    known = [value for value in values if value is not None]
    return round(sum(known) / len(known), 2) if known else None


def market_metrics(row, feedback):
    if not row:
        return None
    up, down, broken = row["limit_up_count"], row["limit_down_count"], row["bomb_count"]
    return {
        "asOf": iso_time(row["trade_time"]), "limitUp": up, "limitDown": down, "broken": broken,
        "maxBoard": row["max_board_count"],
        "strength": round(up / (up + down), 4) if up is not None and down is not None and up + down else None,
        "brokenRate": round(100 * broken / (up + broken), 2) if up is not None and broken is not None and up + broken else None,
        "previousLimitAvg": _average(feedback.values()),
        "previousLimitCovered": sum(value is not None for value in feedback.values()),
        "previousLimitTotal": len(feedback),
    }


def sentiment_stage(current, previous):
    metrics = ("strength", "previousLimitAvg", "brokenRate")
    if (not current or not previous or
            any(row[m] is None for row in (current, previous) for m in metrics) or
            any(row["previousLimitCovered"] == 0 or row["previousLimitCovered"] * 2 < row["previousLimitTotal"]
                for row in (current, previous))):
        return "数据不足"
    strength = current["strength"] - previous["strength"]
    effect = current["previousLimitAvg"] - previous["previousLimitAvg"]
    broken = previous["brokenRate"] - current["brokenRate"]
    if strength >= 0.01 and effect >= 0.1 and broken >= 1:
        return "回暖"
    if strength <= -0.01 and effect <= -0.1 and broken <= -1:
        return "退潮"
    return "分歧"


async def tencent_quotes(codes, day):
    codes = sorted(set(codes))
    if not codes:
        return {}
    batches = [codes[offset:offset + 20] for offset in range(0, len(codes), 20)]

    async def _fetch_one(batch_codes):
        try:
            return await asyncio.wait_for(watchlist_service._fetch_tencent_batch_quotes(
                batch_codes, include_fund_flow=False), timeout=1.35)
        except asyncio.TimeoutError:
            return {}

    results = await asyncio.gather(*(_fetch_one(b) for b in batches), return_exceptions=True)
    merged = {}
    day_str = day.strftime("%Y%m%d")
    for res in results:
        if not isinstance(res, dict):
            continue
        for code, row in res.items():
            if row["price"] > 0 and (row.get("quoteTime") or "")[:8] == day_str:
                merged[code] = row
    return merged


def _metadata(day, actual=None, as_of=None, source=None, final=False):
    return {
        "requestedTradeDate": day.isoformat() if day else None,
        "dataTradeDate": actual.isoformat() if actual else None,
        "asOf": iso_time(as_of), "source": source, "final": bool(final),
        "status": ("missing" if not actual else "stale" if actual != day else
                   "archived" if final else "snapshot"),
    }


class LeaderAnalysisService:
    def __init__(self):
        self.inflight = {}
        self.cache = OrderedDict()
        self.version = 0
        self._on_demand_cooldown = {}
        self._on_demand_sems = {}

    def _on_demand_sem(self):
        loop = asyncio.get_running_loop()
        sem = self._on_demand_sems.get(loop)
        if sem is None:
            sem = asyncio.Semaphore(2)
            self._on_demand_sems[loop] = sem
        return sem

    def invalidate(self):
        self.version += 1
        self.cache.clear()

    async def cached(self, key, loader, ttl=25):
        cache_key = (self.version, key)
        cached = self.cache.pop(cache_key, None)
        if cached and cached[0] > monotonic():
            self.cache[cache_key] = cached
            return cached[1]
        if cache_key not in self.inflight:
            async def load():
                try:
                    value = await loader()
                    if cache_key[0] == self.version:
                        self.cache[cache_key] = (monotonic() + ttl, value)
                        if len(self.cache) > 384:
                            self.cache.popitem(last=False)
                    return value
                finally:
                    self.inflight.pop(cache_key, None)
            self.inflight[cache_key] = asyncio.create_task(load())
        return await asyncio.shield(self.inflight[cache_key])

    async def _days(self):
        today = market_now().date()
        return await self.cached(f"dates:{today}", lambda: store.dates(today), 45)

    async def _calendar(self):
        from services.leader_analysis_jobs import loaded_trading_days

        if (days := loaded_trading_days()):
            return days

        async def load():
            today = market_now().date()
            snapshot = await store.snapshot(today, "calendar", allow_previous=True)
            return frozenset(date.fromisoformat(day) for day in snapshot["payload"]["days"]) if snapshot else frozenset()

        return await self.cached("calendar", load, 120)

    async def dates(self):
        days, calendar = await asyncio.gather(self._days(), self._calendar())
        if calendar:
            filtered = [d for d in days if d in calendar]
        else:
            filtered = [d for d in days if d.weekday() < 5]
        return {"dates": [day.isoformat() for day in filtered]}

    async def _day(self, requested):
        if requested:
            return requested
        days = await self._days()
        return days[0] if days else market_now().date()

    async def _live_limit_feedback(self, day, previous_day):
        if not previous_day:
            return {}

        async def load():
            pool = await store.limit_up_pool(previous_day)
            codes = list(dict.fromkeys(row["code"] for row in pool))[:120]
            if not codes:
                return {}
            tasks = [tencent_quotes(codes[offset:offset + 20], day)
                     for offset in range(0, len(codes), 20)]
            batches = await asyncio.gather(*tasks, return_exceptions=True)
            observed = {
                code: row["changePct"]
                for batch in batches if isinstance(batch, dict)
                for code, row in batch.items()
                if row.get("changePct") is not None
            }
            return {code: observed.get(code) for code in codes}

        return await self.cached(f"live_feedback:{day}:{previous_day}", load, 30)

    async def overview(self, requested):
        day = await self._day(requested)

        async def load():
            dates = sorted((value for value in (await self._calendar() or await self._days()) if value < day),
                           reverse=True)
            previous = dates[0] if dates else None
            before = dates[1] if len(dates) > 1 else None
            current, prev_market, feedback, prev_feedback, snapshot = await asyncio.gather(
                store.latest_market(day), store.latest_market(previous) if previous else asyncio.sleep(0),
                store.previous_limit_feedback(day, previous), store.previous_limit_feedback(previous, before)
                if previous else asyncio.sleep(0, result={}), store.snapshot(day, "leaders"),
            )
            fb_covered = sum(v is not None for v in feedback.values())
            if snapshot and snapshot["payload"].get("marketFeedback"):
                snap_fb = snapshot["payload"]["marketFeedback"]
                snap_covered = sum(v is not None for v in snap_fb.values())
                if snap_covered > fb_covered:
                    feedback = snap_fb
                    fb_covered = snap_covered
            if day == market_now().date() and previous and (not feedback or fb_covered * 2 < len(feedback)):
                live_fb = await self._live_limit_feedback(day, previous)
                if sum(v is not None for v in live_fb.values()) > fb_covered:
                    feedback = live_fb

            metrics = market_metrics(current, feedback)
            if metrics:
                metrics["stage"] = sentiment_stage(metrics, market_metrics(prev_market, prev_feedback))
            if snapshot:
                groups = snapshot["payload"]["groups"]
            else:
                groups = await store.legacy_leaders(day)
            groups = [
                {**{key: value for key, value in group.items() if key != "stocks"},
                 "stocks": [{key: stock.get(key) for key in ("code", "name", "role", "label", "changePct", "trend")}
                            for stock in group["stocks"]]}
                for group in groups
                if not (group.get("category") == "concept" and is_generic_concept(group.get("name")))
            ]
            as_of = current["trade_time"] if current else snapshot["as_of"] if snapshot else None
            return {**_metadata(day, day if current or snapshot or groups else None, as_of,
                                 "本地涨停统计与板块快照", bool(as_of and as_of.time() >= time(15, 0))),
                    "metrics": metrics, "groups": groups}

        return await self.cached(f"overview:{day}", load)

    async def sectors(self, requested, category, period):
        day = await self._day(requested)

        async def load():
            snapshot = await store.snapshot(day, f"sectors:{category}:{period}")
            if snapshot:
                payload = snapshot["payload"]
                return {**_metadata(day, snapshot["trade_date"], snapshot["as_of"],
                                    "东方财富", snapshot["is_final"]),
                        "rows": payload["items"], "coverage": payload["total"],
                        "fullFlow": payload["fullFlow"]}
            if category == "concept":
                rows = await store.legacy_concept(day, period)
                if rows:
                    return {**_metadata(day, day, source="东财概念日表（存量）"),
                            "rows": rows, "coverage": len(rows), "fullFlow": False}
            if day == market_now().date():
                snapshot = await store.snapshot(day, f"sectors:{category}:{period}", allow_previous=True)
                if snapshot:
                    payload = snapshot["payload"]
                    return {**_metadata(day, snapshot["trade_date"], snapshot["as_of"],
                                        "东方财富", snapshot["is_final"]),
                            "rows": payload["items"], "coverage": payload["total"],
                            "fullFlow": payload["fullFlow"]}
            return {**_metadata(day), "rows": [], "coverage": 0, "fullFlow": False}

        return await self.cached(f"sectors:{day}:{category}:{period}", load, 35)

    async def breadth(self, requested, category, window):
        day = await self._day(requested)

        async def load():
            confirmed = await self._calendar()
            observed = await self._days()
            days = sorted((value for value in (confirmed or observed) if value <= day), reverse=True)[:window]
            published = await store.breadth(category, days)
            if category == "concept":
                legacy = await store.legacy_concept_breadth([value for value in days if value not in published])
            else:
                legacy = {}
            items = [{"tradeDate": value.isoformat(), "leaders": published.get(value, legacy.get(value, [])),
                      "source": "东方财富" if value in published else "东财概念日表（存量）"
                      if value in legacy else None} for value in reversed(days)]
            return {"requestedTradeDate": day.isoformat(), "window": window, "items": items,
                    "basis": "交易日历" if confirmed else "已观测交易日",
                    "coverage": sum(bool(row["leaders"]) for row in items)}

        return await self.cached(f"breadth:{day}:{category}:{window}", load, 60)

    async def _board_meta(self, day, category, board_id):
        if not board_id:
            return None
        try:
            sec = await self.sectors(day, category, 1)
            for row in (sec or {}).get("rows") or []:
                if row.get("boardId") == board_id:
                    return row
        except Exception:
            logger.warning("读取板块元数据失败 day=%s category=%s board=%s", day, category, board_id)
        return None

    @staticmethod
    def _build_board_hint(board_meta):
        if not board_meta:
            return None
        return {
            "boardId": board_meta.get("boardId"),
            "name": board_meta.get("name"),
            "changePct": board_meta.get("changePct"),
            "upCount": board_meta.get("upCount"),
            "downCount": board_meta.get("downCount"),
            "leaderName": board_meta.get("leaderName"),
            "leaderCode": board_meta.get("leaderCode"),
            "maxInflowName": board_meta.get("maxInflowName"),
            "maxInflowCode": board_meta.get("maxInflowCode"),
        }

    @staticmethod
    def _shape_group(group, enriched_rows=None):
        if not group:
            return None
        by_code = {r["code"]: r for r in (enriched_rows or []) if r.get("code")}
        stocks = []
        for stock in group.get("stocks") or []:
            row = by_code.get(stock.get("code"), {})
            stocks.append({
                "code": stock.get("code"),
                "name": stock.get("name"),
                "role": stock.get("role"),
                "label": stock.get("label"),
                "changePct": row.get("changePct") if row.get("changePct") is not None else stock.get("changePct"),
                "trend": row.get("trend") or stock.get("trend"),
            })
        return {
            **{k: v for k, v in group.items() if k != "stocks"},
            "stocks": stocks,
        }

    async def _resolve_missing_board_group(self, day, category, board_id, board_meta):
        """Resolve a clicked board not present in the top-15 leaders snapshot.

        Returns (group, source_label, as_of, is_final, unarchived_history).
        """
        dataset = f"board_group:{category}:{board_id}"
        saved = await store.snapshot(day, dataset)
        if saved and (saved.get("payload") or {}).get("stocks"):
            grp = saved["payload"]
            src = "概念领涨样本" if grp.get("coverage") == "concept_sample" else "按需成分补全"
            return grp, src, saved.get("as_of"), bool(saved.get("is_final")), False

        if category == "concept":
            concept_group = await store.board_concept_group(day, board_id, board_meta)
            if concept_group and concept_group.get("stocks"):
                return concept_group, "概念领涨样本", None, day < market_now().date(), False

        days = await self._days()
        latest_day = days[0] if days else None
        calendar = await self._calendar()
        if calendar:
            valid_days = [d for d in days if d in calendar]
            latest_day = valid_days[0] if valid_days else latest_day
        else:
            valid_days = [d for d in days if d.weekday() < 5]
            latest_day = valid_days[0] if valid_days else latest_day

        if not latest_day or day < latest_day:
            return None, "历史未归档", None, True, True

        cooldown_key = (day, category, board_id)
        if monotonic() < self._on_demand_cooldown.get(cooldown_key, 0.0):
            return None, "按需补全暂不可用", None, False, False

        if not board_meta or board_meta.get("changePct") is None:
            return None, "按需补全暂不可用", None, False, False

        async with self._on_demand_sem():
            if monotonic() < self._on_demand_cooldown.get(cooldown_key, 0.0):
                return None, "按需补全暂不可用", None, False, False
            try:
                async with httpx.AsyncClient(
                    trust_env=False,
                    timeout=httpx.Timeout(2.5),
                    limits=httpx.Limits(max_connections=2),
                    headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
                ) as client:
                    members = await asyncio.wait_for(fetch_leader_board_members(client, board_id), timeout=4.5)
            except (httpx.HTTPError, asyncio.TimeoutError, ValueError) as exc:
                self._on_demand_cooldown[cooldown_key] = monotonic() + 60
                logger.warning("按需拉取板块成分股失败 day=%s board=%s err=%s", day, board_id, exc)
                return None, "按需补全暂不可用", None, False, False

        items = [
            row for row in (members or {}).get("items") or []
            if str(row.get("code") or "").isdigit() and len(str(row["code"])) == 6
            and row.get("price") and row["price"] > 0 and row.get("changePct") is not None
        ]
        if not items:
            self._on_demand_cooldown[cooldown_key] = monotonic() + 60
            return None, "按需补全暂不可用", None, False, False

        # Verify Eastmoney member quotes genuinely match the requested trade_date via bounded Tencent check.
        sample_codes = [row["code"] for row in sorted(items, key=lambda r: -(r.get("amount") or 0))[:5]]
        tx = await tencent_quotes(sample_codes, day)
        if not tx:
            self._on_demand_cooldown[cooldown_key] = monotonic() + 60
            logger.warning("按需板块成分行情交易日校验未通过 day=%s board=%s", day, board_id)
            return None, "交易日校验未通过", None, False, False
        items_by_code = {row["code"]: row for row in items}
        price_matched = any(
            abs((items_by_code[c].get("price") or 0) - q["price"]) <= 0.02
            or abs((items_by_code[c].get("changePct") or 0) - (q.get("changePct") or 0)) <= 0.15
            for c, q in tx.items()
            if c in items_by_code
        )
        if not price_matched:
            self._on_demand_cooldown[cooldown_key] = monotonic() + 60
            logger.warning("按需板块成分行情价格校验未匹配 day=%s board=%s", day, board_id)
            return None, "交易日校验未通过", None, False, False

        from services.leader_analysis_jobs import build_group

        limit_rows = await store.limit_up_pool(day)
        limit_by_code = {row["code"]: row for row in limit_rows}
        group = build_group(board_meta, category, members["items"], limit_by_code, [])
        group["coverage"] = "on_demand"
        now = market_now()
        is_final = day < now.date() or now.time() >= time(15, 5)
        as_of = now.replace(tzinfo=None)
        if is_final and group.get("stocks"):
            try:
                await store.publish(day, dataset, as_of, True, group)
            except Exception:
                logger.warning("持久化按需板块梯队失败 day=%s board=%s", day, board_id, exc_info=True)
        return group, "按需成分补全", as_of, is_final, False

    async def stocks(self, requested, category, board_id):
        day = await self._day(requested)

        async def load():
            snapshot = await store.snapshot(day, "leaders")
            groups = snapshot["payload"]["groups"] if snapshot else await store.legacy_leaders(day)
            role_priority = {"龙头": 0, "先锋": 1, "中军": 2, "跟风": 3}
            matched_groups = [
                group for group in groups
                if group["category"] == category
                and (not board_id or group["boardId"] == board_id)
                and (board_id or not (category == "concept" and is_generic_concept(group.get("name"))))
            ]
            source_label = "已发布梯队" if snapshot else "历史领涨样本"
            as_of = snapshot["as_of"] if snapshot and matched_groups else None
            final = bool(snapshot and snapshot["is_final"])
            selected_group = matched_groups[0] if board_id and matched_groups else None
            board_hint = None

            if board_id and not matched_groups:
                board_meta = await self._board_meta(day, category, board_id)
                board_hint = self._build_board_hint(board_meta)
                fallback_group, fb_source, fb_as_of, fb_final, unarchived = await self._resolve_missing_board_group(
                    day, category, board_id, board_meta
                )
                source_label = fb_source
                as_of = fb_as_of
                final = fb_final
                if fallback_group:
                    matched_groups = [fallback_group]
                    selected_group = fallback_group
                elif unarchived:
                    return {
                        **_metadata(day, None, None, source_label, True),
                        "rows": [],
                        "group": None,
                        "boardHint": board_hint,
                    }

            dedup = {}
            for group in matched_groups:
                for stock in group["stocks"]:
                    code = stock["code"]
                    existing = dedup.get(code)
                    if not existing:
                        dedup[code] = {
                            **stock,
                            "boardId": group["boardId"],
                            "board": group["name"],
                            "_boards": [group["name"]],
                        }
                    else:
                        if group["name"] not in existing["_boards"]:
                            existing["_boards"].append(group["name"])
                        if role_priority.get(stock.get("role"), 9) < role_priority.get(existing.get("role"), 9):
                            boards = existing["_boards"]
                            dedup[code] = {
                                **stock,
                                "boardId": group["boardId"],
                                "_boards": boards,
                            }
            rows = []
            for item in dedup.values():
                item["board"] = " / ".join(item.pop("_boards"))
                rows.append(item)
            rows.sort(key=lambda r: (role_priority.get(r.get("role"), 9), -(r.get("changePct") or 0), r["code"]))
            rows = rows[:36]
            sessions = await self._calendar() or await self._days()
            dates = sorted((value for value in sessions if value <= day), reverse=True)[:11]
            daily_map = await store.stock_closes(sorted({row["code"] for row in rows}),
                                                  dates[-1] if dates else day, day)
            is_today = day == market_now().date()
            missing_tail_codes = [
                row["code"] for row in rows
                if is_today and (not final or not daily_map.get(row["code"], {}).get(day, {}).get("close"))
            ]
            quotes = await tencent_quotes(missing_tail_codes, day) if missing_tail_codes else {}
            for row in rows:
                series = daily_map.get(row["code"], {})
                day_bar = series.get(day, {})
                quote = quotes.get(row["code"])
                price = quote["price"] if quote else day_bar.get("close")
                row["price"] = price if price is not None else row.get("price")
                if quote:
                    row.update(changePct=quote["changePct"], turnoverRate=quote.get("observedTurnover"),
                               asOf=quote["quoteTime"], quoteSource="腾讯行情")
                    prev_bar = series.get(dates[1], {}) if len(dates) > 1 else {}
                    if len(dates) > 1 and abs((prev_bar.get("close") or 0) - quote["preClose"]) > 0.011:
                        price = None  # Current quote and local anchor may have different adjustment bases.
                else:
                    if row.get("changePct") is None:
                        row["changePct"] = day_bar.get("changePct")
                    if row.get("turnoverRate") is None:
                        row["turnoverRate"] = day_bar.get("turnover")
                for period in (5, 10):
                    base_bar = series.get(dates[period], {}) if len(dates) > period and dates[0] == day else {}
                    base = base_bar.get("close")
                    row[f"pct{period}"] = (round((price / base - 1) * 100, 2) if base and price else None)
                if row.get("role") == "中军" and len(dates) >= 10 and dates[0] == day and price:
                    recent = [series.get(value, {}).get("close") for value in dates[1:10]]
                    if all(recent):
                        average5 = (price + sum(recent[:4])) / 5
                        average10 = (price + sum(recent)) / 10
                        row["trend"] = ("5 日均线在 10 日均线上方" if price >= average5 >= average10 else
                                        "5 日均线在 10 日均线下方" if price <= average5 <= average10 else "均线交错")
            res = {
                **_metadata(day, day if rows else None, as_of if rows else None, source_label, final),
                "rows": rows,
            }
            if board_id:
                res["group"] = self._shape_group(selected_group, rows) if selected_group else None
                res["boardHint"] = board_hint
            return res

        return await self.cached(f"stocks:{day}:{category}:{board_id or 'all'}", load)


leader_analysis_service = LeaderAnalysisService()
