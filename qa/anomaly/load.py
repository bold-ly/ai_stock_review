"""Open-loop load against a staging API backed by replayed upstream responses."""

import argparse
import asyncio
import json
import math
import os
import re
from collections import Counter
from time import monotonic
from urllib.parse import urlsplit

import httpx


PREFIX = "/api/v1/anomaly/workbench"
SLOS = {
    "warm": {"overview": 0.8, "detail": 2.5, "health": 0.2},
    "cold": {"overview": 2.0, "detail": 4.0, "health": 0.2},
    "fault": {"overview": 2.5, "detail": 5.0, "health": 0.25},
}
FILTERS = ("all", "all", "all", "pct_gte_5", "pct_lte_neg5", "amount_gte_10y", "limit_up", "vol_ratio_3")
TABLES = ("similar", "similar", "similar", "stock", "sector")


def request_spec(name, sequence, codes):
    if name == "overview":
        return f"{PREFIX}/overview", {
            "page": (1, 1, 1, 2, 3)[sequence % 5], "page_size": 50,
            "quick_filter": FILTERS[(sequence // 3) % len(FILTERS)],
            "market": ("A", "A", "A", "SH", "SZ", "BJ")[(sequence // 7) % 6],
        }
    if name == "detail":
        return f"{PREFIX}/detail", {"history_tab": TABLES[(sequence // 3) % len(TABLES)],
                                    "code": codes[sequence % len(codes)]}
    return "/health", {}


def classify(name, response):
    if response.status_code != 200:
        return f"http_{response.status_code}", False
    try:
        body = response.json()
    except ValueError:
        return "invalid_json", False
    if not isinstance(body, dict):
        return "invalid_body", False
    if name == "health":
        health = body.get("data")
        healthy = body.get("success") and isinstance(health, dict) and health.get("status") == "healthy"
        return ("ok" if healthy else "not_healthy"), False
    data = body.get("data")
    if not body.get("success") or not isinstance(data, dict) or data.get("isPlaceholder"):
        return "business_failure", False
    if name == "overview" and (not isinstance(data.get("events"), list) or not isinstance(data.get("totalCount"), int)):
        return "invalid_overview", False
    if name == "detail" and not {"stock", "intraday", "classification", "reasonAnalysis", "sectorLinkage",
                                "historyTracking", "aiReview"}.issubset(data):
        return "invalid_detail", False
    degraded = data.get("dataStatus") in {"stale", "degraded", "partial"} or data.get("isStale") is True
    return "ok", degraded


async def collect(client, config):
    results = {name: Counter() for name in SLOS[config.profile]}
    elapsed = {name: [] for name in results}
    pending = set()
    start = monotonic() + 0.05

    async def request(name, sequence):
        path, params = request_spec(name, sequence, config.codes)
        began = monotonic()
        try:
            response = await client.get(path, params=params)
            state, degraded = classify(name, response)
            if degraded:
                results[name]["marked_degraded"] += 1
        except httpx.HTTPError as exc:
            state = type(exc).__name__
        elapsed[name].append(monotonic() - began)
        results[name][state] += 1

    async def submit(name, sequence, at):
        wait = at - monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        if len(pending) >= config.max_inflight or monotonic() - at > 0.25:
            results[name]["generator_dropped"] += 1
            return
        task = asyncio.create_task(request(name, sequence))
        pending.add(task)
        task.add_done_callback(pending.discard)

    async def schedule(name, rate):
        burst = config.burst_overview if name == "overview" else config.burst_detail if name == "detail" else 0
        for i in range(burst):
            await submit(name, i, start)
        for i in range(int(config.seconds * rate)):
            await submit(name, burst + i, start + i / rate)

    await asyncio.gather(schedule("overview", config.overview_rps), schedule("detail", config.detail_rps),
                         schedule("health", config.health_rps))
    await asyncio.gather(*pending)
    return results, elapsed


def summarize(config, results, elapsed):
    summary = {"profile": config.profile, "duration_setting_s": config.seconds, "series": {}, "passed": True}
    threshold_error = 0.01 if config.profile == "fault" else 0.005
    for name, counts in results.items():
        codes = dict(counts)
        marked = codes.pop("marked_degraded", 0)
        offered = sum(codes.values())
        if not offered:
            continue
        samples = sorted(elapsed[name])
        p95 = samples[math.ceil(len(samples) * 0.95) - 1] if samples else None
        error = 1 - counts["ok"] / offered
        limit = 0 if name == "health" else threshold_error
        passes = p95 is not None and p95 <= SLOS[config.profile][name] and error <= limit and counts["generator_dropped"] == 0
        summary["series"][name] = {"offered": offered, "observed": len(samples), "p95_ms": round(p95 * 1000) if p95 is not None else None,
                                   "target_p95_ms": SLOS[config.profile][name] * 1000, "error_rate": round(error, 6),
                                   "error_limit": limit, "marked_degraded": marked, "status_counts": codes, "passed": passes}
        summary["passed"] &= passes
    return summary


async def run(config, token):
    timeout = httpx.Timeout(config.timeout)
    limits = httpx.Limits(max_connections=config.max_inflight, max_keepalive_connections=min(config.max_inflight, 30))
    async with httpx.AsyncClient(base_url=config.base_url, headers={"Authorization": f"Bearer {token}"},
                                 timeout=timeout, limits=limits, trust_env=False) as client:
        results, elapsed = await collect(client, config)
    summary = summarize(config, results, elapsed)
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--isolated-upstreams", action="store_true", required=True,
                        help="Confirm the target is an isolated staging instance with upstream replay enabled")
    parser.add_argument("--profile", choices=SLOS, default="warm")
    parser.add_argument("--seconds", type=float, default=900)
    parser.add_argument("--overview-rps", type=float, default=30)
    parser.add_argument("--detail-rps", type=float, default=10)
    parser.add_argument("--health-rps", type=float, default=2)
    parser.add_argument("--burst-overview", type=int, default=0)
    parser.add_argument("--burst-detail", type=int, default=0)
    parser.add_argument("--max-inflight", type=int, default=180)
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--codes", type=lambda value: value.split(","), default=["600519", "000001", "920113", "688256", "300750"])
    config = parser.parse_args()
    token = os.getenv("ANOMALY_LOAD_TOKEN")
    url = urlsplit(config.base_url)
    if not token:
        parser.error("set ANOMALY_LOAD_TOKEN to the staging account access token")
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.path not in {"", "/"} or url.query or url.fragment:
        parser.error("--base-url must be an HTTP(S) origin without credentials or a path")
    rates = (config.overview_rps, config.detail_rps, config.health_rps)
    if (not all(math.isfinite(value) and value >= 0 for value in (*rates, config.seconds, config.timeout))
            or not (0 < config.max_inflight <= 1000 and config.timeout > 0)
            or min(config.burst_overview, config.burst_detail) < 0
            or not all(re.fullmatch(r"[0-9]{6}", code) for code in config.codes)
            or sum(int(rate * config.seconds) for rate in rates) + config.burst_overview + config.burst_detail == 0):
        parser.error("invalid rates, duration, limits, or stock codes")
    return asyncio.run(run(config, token))


if __name__ == "__main__":
    raise SystemExit(main())
