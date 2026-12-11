"""Collect validated board rankings through Eastmoney's native background path."""
import asyncio
import logging
import time as clock
from datetime import date, time
from math import ceil

import httpx

from services.leader_analysis_service import leader_analysis_service, market_now, store, tencent_quotes
from services.leader_analysis_store import is_generic_concept
from services.watchlist_service import _to_tx_symbol
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.eastmoney_api import (
    BOARD_FLOW_CATEGORIES, BOARD_FLOW_METRICS, UA, fetch_board_fund_ranking, fetch_leader_board_members,
)

logger = logging.getLogger(__name__)
CALENDAR_URL = "https://finance.sina.com.cn/realstock/company/klc_td_sh.txt"
_refresh_lock = asyncio.Lock()
_calendar: frozenset[date] = frozenset()
_calendar_task = None
_calendar_refresh_at = 0.0
_source_retry_at = 0.0


def loaded_trading_days():
    return _calendar


def _decode_calendar(text):
    from akshare.calendar.calendar_trade_date_hist import hk_js_decode, py_mini_racer

    script = py_mini_racer.MiniRacer()
    script.eval(hk_js_decode)
    encoded = text.split("=", 1)[1].split(";", 1)[0].strip().strip('"')
    return frozenset(date.fromisoformat(str(value)[:10]) for value in script.call("d", encoded))


async def _refresh_calendar(client):
    global _calendar, _calendar_task, _calendar_refresh_at
    if clock.monotonic() < _calendar_refresh_at:
        return
    try:
        if _calendar_task is None:
            response = await asyncio.wait_for(client.get(CALENDAR_URL), 2.5)
            response.raise_for_status()
            _calendar_task = asyncio.create_task(asyncio.to_thread(_decode_calendar, response.text))
        decoded = await asyncio.wait_for(asyncio.shield(_calendar_task), 2.0)
        if len(decoded) < 500 or max(decoded) < market_now().date():
            raise ValueError("交易日历缺少当前日期附近的覆盖")
        _calendar = decoded
        _calendar_refresh_at = clock.monotonic() + 21600
        now = market_now()
        covered = [value.isoformat() for value in sorted(decoded) if value.year >= now.year - 3]
        await store.publish(now.date(), "calendar", now.replace(tzinfo=None), False, {"days": covered})
        leader_analysis_service.invalidate()
    except Exception:
        _calendar_refresh_at = clock.monotonic() + 120
        logger.warning("领涨股分析交易日历刷新失败", exc_info=True)
        if not _calendar:
            saved = await store.snapshot(market_now().date(), "calendar", allow_previous=True)
            if saved and (market_now().date() - saved["trade_date"]).days <= 7:
                _calendar = frozenset(date.fromisoformat(day) for day in saved["payload"]["days"])
    finally:
        if _calendar_task and _calendar_task.done():
            _calendar_task = None


def _breadth_leaders(rows):
    return [
        {key: row[key] for key in ("boardId", "name", "upCount", "downCount")}
        for row in sorted((row for row in rows if row["upCount"] is not None and row["downCount"] is not None),
                          key=lambda row: (-row["changePct"], row["boardId"]))[:2]
    ]


def _prepare_ranking(result, period):
    rows = result["items"]
    for row in rows:
        # Preserve Eastmoney f106 flat-stock count on live/archived snapshots.
        row["flatCount"] = row.pop("flatCountCandidate", None)
        row["maxInflowName"] = row.pop("maxInflowNameCandidate") or None
        row["maxInflowCode"] = row.pop("maxInflowCodeCandidate") or None
    return {**result, "breadth": _breadth_leaders(rows) if period == 1 else [],
            "fullFlow": all(row[key] is not None for row in rows for key in BOARD_FLOW_METRICS)}


def _seal_label(sealed):
    stat = (sealed.get("limit_stat") or "").split("/")
    if len(stat) == 2 and all(value.isdigit() and int(value) > 0 for value in stat):
        return f"{stat[0]}天{stat[1]}板"
    count = sealed.get("board_count")
    return f"{count}连板" if count else None


def build_group(board, category, items, limit, prior_sealed):
    eligible = [row for row in items if row["code"].isdigit() and len(row["code"]) == 6
                and row["price"] and row["price"] > 0 and row["changePct"] is not None]
    sealed = sorted(
        (limit[row["code"]] for row in eligible if row["code"] in limit),
        key=lambda row: (-(row.get("board_count") or 0), row.get("first_limit_time") or "999999",
                         -(row.get("amount") or 0), row["code"]),
    )
    by_code = {row["code"]: row for row in eligible}
    roles = {}
    if sealed:
        roles[sealed[0]["code"]] = "龙头"
        early = [row for row in sealed[1:] if row.get("first_limit_time")]
        if early:
            first = min(early, key=lambda row: (row["first_limit_time"], -(row.get("amount") or 0), row["code"]))
            roles[first["code"]] = "先锋"
    capital = sorted((row for row in eligible if row["floatCap"] and row["floatCap"] > 0),
                     key=lambda row: (-row["floatCap"], row["code"]))
    core = [row for row in capital[:ceil(len(capital) * 0.3)]
            if row["code"] not in roles and row["changePct"] > 0 and row["amount"] and row["amount"] > 0]
    if core:
        middle = min(core, key=lambda row: (-row["amount"], row["code"]))
        roles[middle["code"]] = "中军"
    positive = sorted((row for row in eligible if row["changePct"] > 0 and row["code"] not in roles),
                      key=lambda row: (-row["changePct"], -(row["amount"] or 0), row["code"]))
    roles.update((row["code"], "跟风") for row in positive[:3])
    stocks = []
    for code, role in roles.items():
        quote = by_code[code]
        limit_row = limit.get(code, {})
        stocks.append({
            **quote, "role": role, "label": _seal_label(limit_row), "reason": limit_row.get("reason") or None,
            "boardCount": limit_row.get("board_count"), "firstSealTime": limit_row.get("first_limit_time"),
            "topic": board["name"],
        })
    feedback = [by_code[code]["changePct"] for code in prior_sealed if code in by_code]
    up, down = board.get("upCount"), board.get("downCount")
    rising_share = up / (up + down) if up is not None and down is not None and up + down else None
    strength = None
    if rising_share is not None:
        strength = ("强势" if board["changePct"] >= 2 and rising_share >= 0.65 else
                    "回落" if board["changePct"] < 0 and rising_share < 0.5 else "轮动")
    return {
        "boardId": board["boardId"], "name": board["name"], "category": category,
        "strength": strength, "upCount": up, "downCount": down,
        "changePct": board["changePct"], "limitUpCount": len(sealed) if limit else None,
        "sealedCodes": [row["code"] for row in sealed], "coverage": "members",
        "memberCount": len(items), "quotedCount": len(eligible),
        "previousLimitAvg": round(sum(feedback) / len(feedback), 2) if feedback else None,
        "previousLimitCovered": len(feedback), "previousLimitTotal": len(prior_sealed),
        "previousLimitRepeat": sum(code in limit for code in prior_sealed if code in by_code) if feedback and limit else None,
        "stocks": stocks,
    }


_SUB_INDUSTRY_SUFFIXES = ("Ⅱ", "Ⅲ", "II", "III")


def _select_candidate_boards(category, items, limit_rows, limit_n=15):
    if category == "industry":
        ind_counts = {}
        for r in limit_rows:
            ind = (r.get("industry") or "").strip()
            if ind:
                ind_counts[ind] = ind_counts.get(ind, 0) + 1
        filtered = [row for row in items if not str(row.get("name") or "").endswith(_SUB_INDUSTRY_SUFFIXES)]
        pool = filtered or items

        def _matched_limits(board_name):
            if board_name in ind_counts:
                return ind_counts[board_name]
            return max((cnt for ind, cnt in ind_counts.items() if board_name.startswith(ind) or ind.startswith(board_name)), default=0)

        return sorted(
            pool,
            key=lambda row: (
                -_matched_limits(str(row.get("name") or "")),
                -(row.get("changePct") or 0),
                -(row.get("mainNet") or 0),
                row["boardId"],
            ),
        )[:limit_n]

    if category == "concept":
        filtered = [row for row in items if not is_generic_concept(row.get("name"))]
        pool = filtered or items
        return sorted(pool, key=lambda row: (-(row.get("changePct") or 0), -(row.get("mainNet") or 0), row["boardId"]))[:limit_n]

    return sorted(items, key=lambda row: (-(row.get("changePct") or 0), -(row.get("mainNet") or 0), row["boardId"]))[:limit_n]


async def _build_leaders(client, day, rankings, final):
    previous_days = [value for value in _calendar if value < day]
    previous_day = max(previous_days) if previous_days else None
    previous = await store.snapshot(previous_day, "leaders") if previous_day else None
    if previous and not previous["is_final"]:
        previous = None
    prior = {(group["category"], group["boardId"]): group["sealedCodes"]
             for group in previous["payload"]["groups"]} if previous else {}
    limit_rows = await get_async_db().get_limit_up_stocks(day)
    limit = {row["code"]: row for row in limit_rows}
    previous_data = await store.snapshot(day, "leaders")
    groups = {(group["category"], group["boardId"]): group
              for group in previous_data["payload"]["groups"]} if previous_data and not final else {}
    current_ids = set()
    for category, result in rankings.items():
        candidates = _select_candidate_boards(category, result["items"], limit_rows, limit_n=15)
        for board in candidates:
            key = (category, board["boardId"])
            current_ids.add(key)
            try:
                members = await fetch_leader_board_members(client, board["boardId"])
                group = build_group(board, category, members["items"], limit, prior.get(key, []))
                groups[key] = group
            except (ValueError, httpx.HTTPError, asyncio.TimeoutError) as exc:
                logger.warning("领涨股板块成员获取跳过 board=%s err=%s", board["boardId"], exc)
            await asyncio.sleep(0.15)
    selected = [group for key, group in groups.items() if key in current_ids or key[0] not in rankings]
    refreshed = all(key in groups for key in current_ids)
    if selected and (not final or refreshed):
        result = {"groups": selected}
        if previous_day and not final:
            previous_pool = await get_async_db().get_limit_up_stocks(previous_day)
            codes = list(dict.fromkeys(row["code"] for row in previous_pool))
            tasks = [tencent_quotes(codes[offset:offset + 20], day)
                     for offset in range(0, min(140, len(codes)), 20)]
            quotes = await asyncio.gather(*tasks)
            observed = {code: row["changePct"] for batch in quotes for code, row in batch.items()}
            result["marketFeedback"] = {code: observed.get(code) for code in codes}
        return result
    return None


async def _fill_close_tail(client, day, groups):
    """After close, fill only today's missing rows for the bounded core stock sample."""
    previous = max(value for value in _calendar if value < day)
    codes = list(dict.fromkeys(stock["code"] for group in groups for stock in group["stocks"]))[:20]
    closes = await store.stock_closes(codes, previous, day)
    missing = [code for code in codes if previous in closes.get(code, {}) and day not in closes[code]]
    quotes = await tencent_quotes(missing, day)
    for code in missing:
        quote = quotes.get(code)
        if (not quote or quote["quoteTime"][8:12] < "1500"
                or quote["amountWan"] <= 0 or quote.get("observedTurnover") is None):
            continue
        symbol = _to_tx_symbol(code)
        try:
            response = await asyncio.wait_for(client.get(
                "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
                params={"param": f"{symbol},day,{previous},{day},3,qfq"},
            ), timeout=1.8)
            response.raise_for_status()
            data = (response.json().get("data") or {}).get(symbol, {})
            bars = data.get("qfqday") or []
            prices = {bar[0]: bar for bar in bars if len(bar) >= 6}
            base = prices.get(previous.isoformat())
            end = prices.get(day.isoformat())
            if not base or not end:
                continue
            pre_close = float(base[2])
            open_price, close, high, low, volume = map(float, end[1:6])
            if (min(pre_close, open_price, close, high, low, volume) <= 0 or
                    abs(pre_close - closes[code][previous]["close"]) > 0.011 or abs(close - quote["price"]) > 0.011):
                # Do not join histories with different adjustment bases.
                continue
            await get_async_db().save_stock_kline_daily_batch(code, [{
                "date": day.isoformat(), "open": open_price, "close": close, "high": high, "low": low,
                "volume": int(volume), "amount": quote["amountWan"] * 10000,
                "amplitude": (high - low) / pre_close * 100,
                "changePct": (close / pre_close - 1) * 100, "changeVal": close - pre_close,
                "turnover": quote["observedTurnover"],
            }])
        except (httpx.HTTPError, asyncio.TimeoutError):
            logger.warning("领涨股日线尾部补拉暂不可用 date=%s code=%s", day, code)
            break
        except (TypeError, ValueError, IndexError):
            logger.warning("领涨股日线尾部响应无效 date=%s code=%s", day, code)


async def collect_leader_analysis(*, final=False, retry_only=False, bootstrap=False):
    global _source_retry_at
    now = market_now()
    sessions = ((time(9, 30), time(11, 30)), (time(13, 0), time(15, 0)))
    in_session = any(start <= now.time() < end for start, end in sessions)
    initial_snapshot_window = bootstrap and time(9, 30) <= now.time() < time(15, 0)
    if (not final and not (in_session or initial_snapshot_window)) or (
            final and now.time() < time(15, 15)):
        return
    if _refresh_lock.locked() or clock.monotonic() < _source_retry_at:
        return

    async with _refresh_lock, store.collection_lock() as claimed, httpx.AsyncClient(
        trust_env=False, timeout=httpx.Timeout(2.5), limits=httpx.Limits(max_connections=4),
        headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
    ) as client:
        if not claimed:
            return
        await _refresh_calendar(client)
        if now.date() not in _calendar:
            return
        day = now.date()
        periods = (1, 5, 10) if final or bootstrap or now.minute % 15 < 5 else (1,)
        rankings = {}
        published = False
        try:
            for category in BOARD_FLOW_CATEGORIES:
                for period in periods:
                    dataset = f"sectors:{category}:{period}"
                    if retry_only:
                        existing = await store.snapshot(day, dataset)
                        if existing and existing["is_final"]:
                            if period == 1:
                                rankings[category] = existing["payload"]
                            continue
                    sampled_at = market_now().replace(tzinfo=None)
                    try:
                        result = _prepare_ranking(await fetch_board_fund_ranking(client, category, period), period)
                    except ValueError:
                        logger.warning("领涨股资金榜未通过覆盖校验 category=%s period=%s", category, period)
                        continue
                    if await store.publish(day, dataset, sampled_at, final, result):
                        published = True
                        logger.info("领涨股资金榜发布 date=%s category=%s period=%s rows=%s final=%s",
                                    day, category, period, result["total"], final)
                    if period == 1:
                        rankings[category] = result
                    await asyncio.sleep(0.2)
            if rankings:
                old = await store.snapshot(day, "leaders") if retry_only else None
                already_final = bool(old and old["is_final"])
                leaders = old["payload"] if already_final else await _build_leaders(client, day, rankings, final)
                if leaders and (not final or len(rankings) == len(BOARD_FLOW_CATEGORIES)):
                    if not already_final:
                        published = await store.publish(
                            day, "leaders", market_now().replace(tzinfo=None), final, leaders) or published
                    if final:
                        await _fill_close_tail(client, day, leaders["groups"])
        except (httpx.HTTPError, asyncio.TimeoutError):
            _source_retry_at = clock.monotonic() + 120
            logger.warning("领涨股原生数据源冷却 date=%s final=%s", day, final, exc_info=True)
        except Exception:
            logger.exception("领涨股快照任务失败 date=%s final=%s", day, final)
        finally:
            if published:
                leader_analysis_service.invalidate()
