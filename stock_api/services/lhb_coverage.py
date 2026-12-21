"""Shared coverage rules for the daily Eastmoney disclosures."""
from collections import Counter, defaultdict
from datetime import datetime, time
import logging

from core.cache_utils import dashboard_cache, lhb_singleflight
from stock_ai_system.eastmoney_lhb_client import normalize_date_str
from stock_ai_system.lhb_repository import get_dataset_status_range, upsert_dataset_status
from stock_ai_system.trading_utils import get_trading_days_between, shanghai_now

COMPLETE = {"ready", "no_data"}
RETRY_SECONDS = 60
logger = logging.getLogger(__name__)


def _coverage(days, records, metadata, allow_empty):
    states = {}
    for day in days:
        meta = metadata.get(day, {})
        state = meta.get("status")
        count = records[day]
        if state == "ready" and count and count == meta.get("record_count") == meta.get("expected_count"):
            states[day] = "ready"
        elif allow_empty and state == "no_data" and meta.get("expected_count") == 0 and not count:
            states[day] = "no_data"
        else:
            states[day] = state if state in ("failed", "partial", "pending") else "pending"
    return states


def _can_retry(meta, now):
    if meta.get("status") not in ("failed", "partial", "pending"):
        return True
    if meta.get("age_seconds") is not None:
        return meta["age_seconds"] >= RETRY_SECONDS
    updated = meta.get("updated_at")
    return not updated or (now - datetime.fromisoformat(updated)).total_seconds() >= RETRY_SECONDS


def combined_status(*packs):
    """Use the worst status when rendering a composite view."""
    states = {pack["status"] for pack in packs}
    if "error" in states or "degraded" in states:
        return "degraded" if any(pack.get("rows") for pack in packs) else "error"
    if "partial" in states or ("unreleased" in states and "ready" in states):
        return "partial"
    if "unreleased" in states:
        return "unreleased"
    return "ready" if "ready" in states else "no_data"


def department_coverage(days, stored_days):
    failed = {day for day in days if dashboard_cache.get(f"yyb_refresh_failed:{day}")}
    missing = [day for day in days if day in failed or day not in stored_days]
    if failed:
        return ("degraded" if stored_days else "error"), missing
    if missing:
        return ("partial" if stored_days else "unreleased"), missing
    return "ready", []


async def ensure_daily_disclosures(
    dataset, start, end, *, read, fetch, save, force_refresh, allow_empty=False, required_fields=(),
):
    days = get_trading_days_between(start, end)
    if not days:
        return {"status": "no_data", "rows": [], "tradingDays": [], "dayStatus": {}, "error": None}

    rows = await read(start, end)
    metadata = await get_dataset_status_range(dataset, start, end)
    counts = Counter(row["trade_date"] for row in rows)
    states = _coverage(days, counts, metadata, allow_empty)
    now = shanghai_now()
    today = now.date().isoformat()
    wanted = [
        day for day in days
        if (day != today or now.time() >= time(16))
        and (force_refresh or (states[day] not in COMPLETE and _can_retry(metadata.get(day, {}), now)))
    ][-45:]

    async def sync():
        result = await fetch(wanted[0], wanted[-1])
        by_date = defaultdict(list)
        valid = result["status"] == "ok"
        if valid:
            for row in result["data"]:
                day = normalize_date_str(row.get("TRADE_DATE"))
                code = str(row.get("SECURITY_CODE") or "")
                if (not day or day < wanted[0] or day > wanted[-1]
                    or len(code) != 6 or not code.isascii() or not code.isdecimal()
                    or any(field not in row for field in required_fields)):
                    valid = False
                    break
                by_date[day].append(row)
        empty = result["status"] == "empty"
        if valid or empty:
            try:
                changed_rows = [row for day in wanted for row in by_date[day]] if valid else []
                if changed_rows:
                    await save(changed_rows)
            except Exception:
                logger.exception("龙虎榜日归档写入失败 dataset=%s", dataset)
                valid = False
                empty = False
                result = {"status": "error"}
        stored = Counter(row["trade_date"] for row in await read(wanted[0], wanted[-1]))
        for day in wanted:
            count = stored[day]
            incoming = by_date[day] if valid else []
            if incoming and count == len(incoming):
                status = "ready"
            elif incoming:
                status = "partial"
            elif empty and allow_empty and day < today and not count:
                status = "no_data"
            elif valid or empty:
                status = "pending" if not count else "partial"
            else:
                status = "partial" if result["status"] == "partial" else "failed"
            await upsert_dataset_status(
                dataset, day, status, record_count=count,
                unique_stock_count=len({row["SECURITY_CODE"] for row in incoming}),
                expected_count=len(incoming) if incoming or status == "no_data" else None,
            )
        for prefix in ("lhb_tab1_", "lhb_compat_", "lhb_jg_view:", "lhb_analytics_ov:"):
            dashboard_cache.delete_prefix(prefix)

    if wanted:
        await lhb_singleflight.do(f"lhb_disclosures:{dataset}:{','.join(wanted)}", sync)
        rows = await read(start, end)
        metadata = await get_dataset_status_range(dataset, start, end)
        states = _coverage(days, Counter(row["trade_date"] for row in rows), metadata, allow_empty)

    unique_states = set(states.values())
    if "failed" in unique_states:
        status = "degraded" if rows else "error"
    elif unique_states <= COMPLETE:
        status = "ready" if rows else "no_data"
    elif rows or "partial" in unique_states:
        status = "partial"
    else:
        status = "unreleased"
    error = "采集失败，已保留可用归档" if status == "degraded" else (
        "上游数据暂时无法确认" if status == "error" else None
    )
    return {"status": status, "rows": rows, "tradingDays": days, "dayStatus": states, "error": error}
