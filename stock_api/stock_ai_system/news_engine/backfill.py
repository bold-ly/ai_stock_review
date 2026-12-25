"""
一次性历史新闻幂等回填脚本（阶段 2）。

按以下顺序流式（keyset pagination）合并回填至 unified_news_item：
1. flash_news_item      -> 保留源内 external_id（wscn 统一加 live- 前缀与线上对齐）
2. hot_tomorrow_news    -> 归入 source='cls'，用真实 reading_num heat/fires/stock_list 补齐既有记录与历史
3. news_list            -> 映射规范 source（东方财富->em、同花顺->ths、财新网->cx、富途快讯->futu、
                           新浪财经->sina、华尔街见闻·快讯->wscn、财联社->cls、其他早期媒体->legacy）
                           并用最新规则重新计算情绪分

用法（在仓库根目录执行）：
    D:\\software\\anaconda\\envs\\stock\\python.exe -m stock_ai_system.news_engine.backfill --dry-run
    D:\\software\\anaconda\\envs\\stock\\python.exe -m stock_ai_system.news_engine.backfill
    D:\\software\\anaconda\\envs\\stock\\python.exe -m stock_ai_system.news_engine.backfill --tables hot,flash --since 2026-11-01
"""
import argparse
import asyncio
import hashlib
import json
import logging
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import asyncmy

_STOCK_API_DIR = Path(__file__).resolve().parents[2]
_STOCK_AI_DIR = _STOCK_API_DIR / "stock_ai_system"
if str(_STOCK_API_DIR) not in sys.path:
    sys.path.insert(0, str(_STOCK_API_DIR))
if str(_STOCK_AI_DIR) not in sys.path:
    sys.path.insert(0, str(_STOCK_AI_DIR))

from core.config import settings
from stock_ai_system.news_engine.models import (
    SOURCE_SPECS,
    default_include_in_stats,
    normalize_stocks,
    normalize_title_hash,
    parse_shanghai_dt,
    strip_html,
)
from stock_ai_system.news_engine.sentiment import classify_sentiment

logger = logging.getLogger("news_backfill")

_WSCN_LIVE_URL_ID_RE = re.compile(r"/lives/(\d+)")
_WSCN_ARTICLE_URL_ID_RE = re.compile(r"/articles/(\d+)")

NEWS_LIST_SOURCE_MAP: Dict[str, Tuple[str, str, str]] = {
    # 原始 source -> (规范 source, channel, content_type)
    "东方财富": ("em", "live", "flash"),
    "同花顺": ("ths", "live", "flash"),
    "财新网": ("cx", "article", "article"),
    "富途快讯": ("futu", "live", "flash"),
    "新浪财经": ("sina", "live", "flash"),
    "华尔街见闻·快讯": ("wscn", "live", "flash"),
    "华尔街见闻·资讯": ("wscn", "article", "article"),
    "财联社": ("cls", "telegraph", "flash"),
}

UPSERT_SQL = """
    INSERT INTO unified_news_item
    (source, channel, content_type, include_in_stats, external_id,
     title, title_hash, content, url, publish_time, trade_date,
     heat, fires, stocks_json, sentiment, sentiment_score, extra_json)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    AS new
    ON DUPLICATE KEY UPDATE
        channel = new.channel,
        content_type = new.content_type,
        include_in_stats = new.include_in_stats,
        title = IF(new.title <> '', new.title, unified_news_item.title),
        title_hash = IF(new.title_hash <> '', new.title_hash, unified_news_item.title_hash),
        content = IF(CHAR_LENGTH(new.content) >= CHAR_LENGTH(COALESCE(unified_news_item.content, '')), new.content, unified_news_item.content),
        url = IF(new.url <> '', new.url, unified_news_item.url),
        publish_time = new.publish_time,
        trade_date = new.trade_date,
        heat = COALESCE(new.heat, unified_news_item.heat),
        fires = COALESCE(new.fires, unified_news_item.fires),
        stocks_json = IF(JSON_LENGTH(new.stocks_json) > 0, new.stocks_json, unified_news_item.stocks_json),
        sentiment = new.sentiment,
        sentiment_score = new.sentiment_score,
        extra_json = IF(JSON_LENGTH(new.extra_json) > 0, new.extra_json, unified_news_item.extra_json)
"""


def _safe_json_loads(raw: Any, fallback: Any) -> Any:
    if raw is None:
        return fallback
    if isinstance(raw, (list, dict)):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return fallback
    return fallback


def _deterministic_id(source: str, url: str, title: str, publish_date_str: str = "") -> str:
    basis = url.strip() or f"{normalize_title_hash(title)}:{publish_date_str[:10]}"
    return f"{source}-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:24]}"


def _to_row_tuple(
    *,
    source: str,
    channel: str,
    content_type: str,
    include_in_stats: bool,
    external_id: str,
    title: str,
    content: str,
    url: str,
    publish_time: datetime,
    trade_date: date,
    heat: Optional[float],
    fires: Optional[int],
    stocks: List[Dict[str, str]],
    extra: Dict[str, Any],
) -> Optional[Tuple[Any, ...]]:
    clean_title = strip_html(title)[:512]
    clean_content = strip_html(content)
    if not clean_title and not clean_content:
        return None
    if not clean_title:
        clean_title = clean_content[:80]
    if not external_id or not source:
        return None
    title_hash = normalize_title_hash(clean_title, clean_content)
    sent = classify_sentiment(f"{clean_title} {clean_content}")
    return (
        source[:32],
        channel[:32],
        content_type[:16],
        1 if include_in_stats else 0,
        external_id[:128],
        clean_title,
        title_hash,
        clean_content,
        (url or "").strip()[:1024],
        publish_time,
        trade_date,
        float(heat) if heat is not None else None,
        int(fires) if fires is not None else None,
        json.dumps(stocks, ensure_ascii=False),
        sent["sentiment"],
        float(sent["score"]),
        json.dumps(extra, ensure_ascii=False),
    )


def map_flash_news_row(row: Dict[str, Any]) -> Optional[Tuple[Any, ...]]:
    source = str(row.get("source") or "").strip()
    eid = str(row.get("external_id") or "").strip()
    if not source or not eid:
        return None

    spec = SOURCE_SPECS.get(source, {})
    content_type = spec.get("default_type") or "flash"
    channel = "hot_rank" if source == "kr36" else ("ugc" if source == "xueqiu" else ("telegraph" if source == "cls" else "live"))
    if source == "wscn" and not eid.startswith(("live-", "article-")):
        eid = f"live-{eid}"

    dt = parse_shanghai_dt(row.get("publish_time"))
    if dt is None:
        return None
    stocks = normalize_stocks(_safe_json_loads(row.get("stocks_json"), []))
    extra = _safe_json_loads(row.get("extra_json"), {})
    if not isinstance(extra, dict):
        extra = {}
    extra.setdefault("backfill_from", "flash_news_item")
    return _to_row_tuple(
        source=source,
        channel=channel,
        content_type=content_type,
        include_in_stats=default_include_in_stats(source, content_type),
        external_id=eid,
        title=str(row.get("title") or ""),
        content=str(row.get("content") or ""),
        url=str(row.get("url") or ""),
        publish_time=dt,
        trade_date=dt.date(),
        heat=None,
        fires=None,
        stocks=stocks,
        extra=extra,
    )


def map_hot_tomorrow_row(row: Dict[str, Any]) -> Optional[Tuple[Any, ...]]:
    eid = str(row.get("news_id") or "").strip()
    if not eid:
        return None
    dt = parse_shanghai_dt(row.get("time"))
    extra = {"backfill_from": "hot_tomorrow_news"}
    if dt is None:
        dt = parse_shanghai_dt(row.get("date"))
        if dt is None:
            return None
        extra["publish_time_precision"] = "date"
    raw_heat = row.get("heat")
    heat = float(raw_heat) if raw_heat is not None else None
    raw_fires = row.get("fires")
    fires = int(raw_fires) if raw_fires is not None else None
    stocks = normalize_stocks(_safe_json_loads(row.get("stock_list"), []))
    return _to_row_tuple(
        source="cls",
        channel="telegraph",
        content_type="flash",
        include_in_stats=True,
        external_id=eid,
        title=str(row.get("title") or ""),
        content=str(row.get("content") or ""),
        url=f"https://www.cls.cn/detail/{eid}",
        publish_time=dt,
        trade_date=dt.date(),
        heat=heat,
        fires=fires,
        stocks=stocks,
        extra=extra,
    )


def map_news_list_row(row: Dict[str, Any]) -> Optional[Tuple[Any, ...]]:
    raw_source = str(row.get("source") or "").strip()
    url = str(row.get("url") or "").strip()
    title = str(row.get("title") or "")
    content = str(row.get("content") or "")
    raw_trade_date = row.get("trade_date")
    dt = parse_shanghai_dt(row.get("publish_time"))
    extra: Dict[str, Any] = {"backfill_from": "news_list"}
    if dt is None:
        dt = parse_shanghai_dt(raw_trade_date)
        if dt is None:
            return None
        extra["publish_time_precision"] = "date"
    t_date = dt.date()
    if raw_source in NEWS_LIST_SOURCE_MAP:
        source, channel, content_type = NEWS_LIST_SOURCE_MAP[raw_source]
    else:
        source, channel, content_type = "legacy", "legacy", "article"
        if raw_source:
            extra["original_source"] = raw_source

    eid = ""
    if source == "wscn" and url:
        m_live = _WSCN_LIVE_URL_ID_RE.search(url)
        m_art = _WSCN_ARTICLE_URL_ID_RE.search(url)
        if m_live:
            eid = f"live-{m_live.group(1)}"
        elif m_art:
            eid = f"article-{m_art.group(1)}"
            channel = "article"
            content_type = "article"
    if not eid:
        eid = _deterministic_id(source, url, title, str(t_date))

    return _to_row_tuple(
        source=source,
        channel=channel,
        content_type=content_type,
        include_in_stats=default_include_in_stats(source, content_type),
        external_id=eid,
        title=title,
        content=content,
        url=url,
        publish_time=dt,
        trade_date=t_date,
        heat=None,
        fires=None,
        stocks=[],
        extra=extra,
    )


async def _backfill_table(
    conn,
    *,
    label: str,
    select_sql: str,
    count_sql: str,
    mapper,
    where_params: Tuple[Any, ...],
    batch_size: int,
    dry_run: bool,
) -> Dict[str, Any]:
    started = time.perf_counter()
    last_id = 0
    scanned = 0
    mapped = 0
    affected_total = 0

    async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
        await cur.execute(count_sql, where_params)
        total_row = await cur.fetchone()
        total_expected = int((total_row or {}).get("cnt") or 0)
    logger.info(f"[回填:{label}] 待扫描 {total_expected} 行 (batch={batch_size}, dry_run={dry_run})")

    while True:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
            await cur.execute(select_sql, (last_id, *where_params, batch_size))
            rows = await cur.fetchall() or []
        if not rows:
            break

        last_id = int(rows[-1]["id"])
        scanned += len(rows)
        batch_values = []
        for r in rows:
            tup = mapper(r)
            if tup is not None:
                batch_values.append(tup)
        mapped += len(batch_values)

        if not dry_run and batch_values:
            # 跨进程互斥：与运行期统一新闻写入共用同一 MySQL 建议锁，按批释放以便实时任务穿插
            async with conn.cursor() as cur:
                await cur.execute("SELECT GET_LOCK('unified_news_writer', 30)")
                locked = (await cur.fetchone() or (0,))[0]
                if locked != 1:
                    raise RuntimeError("未能获取 unified_news_writer 跨进程写锁，请确认是否有其他回填任务正在运行")
                try:
                    await cur.executemany(UPSERT_SQL, batch_values)
                    affected_total += int(cur.rowcount or 0)
                    await conn.commit()
                finally:
                    await cur.execute("SELECT RELEASE_LOCK('unified_news_writer')")

        if scanned % (batch_size * 10) == 0 or scanned == total_expected:
            elapsed = time.perf_counter() - started
            logger.info(
                f"[回填:{label}] 进度 {scanned}/{total_expected} mapped={mapped} affected={affected_total} ({elapsed:.1f}s)"
            )

    elapsed = time.perf_counter() - started
    return {
        "table": label,
        "expected": total_expected,
        "scanned": scanned,
        "mapped": mapped,
        "affected": affected_total,
        "elapsed_sec": round(elapsed, 2),
    }


async def run_backfill(
    *,
    tables: Sequence[str] = ("flash", "hot", "news_list"),
    batch_size: int = 2000,
    since: Optional[str] = None,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    conn = await asyncmy.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        db=settings.DB_NAME,
    )
    results: List[Dict[str, Any]] = []
    try:
        if "flash" in tables:
            where = "AND publish_time >= %s" if since else ""
            params: Tuple[Any, ...] = (f"{since} 00:00:00",) if since else ()
            results.append(
                await _backfill_table(
                    conn,
                    label="flash_news_item",
                    select_sql=f"""
                        SELECT id, source, external_id, title, content, url, publish_time,
                               stocks_json, extra_json, fetched_at
                        FROM flash_news_item
                        WHERE id > %s {where}
                        ORDER BY id ASC
                        LIMIT %s
                    """,
                    count_sql=f"SELECT COUNT(*) AS cnt FROM flash_news_item WHERE 1=1 {where}",
                    mapper=map_flash_news_row,
                    where_params=params,
                    batch_size=batch_size,
                    dry_run=dry_run,
                )
            )
        if "hot" in tables:
            where = "AND date >= %s" if since else ""
            params = (since,) if since else ()
            results.append(
                await _backfill_table(
                    conn,
                    label="hot_tomorrow_news",
                    select_sql=f"""
                        SELECT id, news_id, date, time, title, content, heat, fires, source, stock_list
                        FROM hot_tomorrow_news
                        WHERE id > %s {where}
                        ORDER BY id ASC
                        LIMIT %s
                    """,
                    count_sql=f"SELECT COUNT(*) AS cnt FROM hot_tomorrow_news WHERE 1=1 {where}",
                    mapper=map_hot_tomorrow_row,
                    where_params=params,
                    batch_size=batch_size,
                    dry_run=dry_run,
                )
            )
        if "news_list" in tables:
            where = "AND trade_date >= %s" if since else ""
            params = (since,) if since else ()
            results.append(
                await _backfill_table(
                    conn,
                    label="news_list",
                    select_sql=f"""
                        SELECT id, trade_date, title, content, source, publish_time, url, sentiment, sentiment_score
                        FROM news_list
                        WHERE id > %s {where}
                        ORDER BY id ASC
                        LIMIT %s
                    """,
                    count_sql=f"SELECT COUNT(*) AS cnt FROM news_list WHERE 1=1 {where}",
                    mapper=map_news_list_row,
                    where_params=params,
                    batch_size=batch_size,
                    dry_run=dry_run,
                )
            )
    finally:
        conn.close()
    return results


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="历史新闻数据幂等回填至 unified_news_item")
    parser.add_argument("--tables", default="flash,hot,news_list", help="逗号分隔: flash,hot,news_list")
    parser.add_argument("--batch-size", type=int, default=2000, help="每批扫描写入条数")
    parser.add_argument("--since", default=None, help="可选起始日期 YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="仅统计与映射校验，不写库")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = _parse_args()
    tables = [t.strip() for t in args.tables.split(",") if t.strip()]
    results = asyncio.run(
        run_backfill(
            tables=tables,
            batch_size=max(100, min(args.batch_size, 5000)),
            since=args.since,
            dry_run=args.dry_run,
        )
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
