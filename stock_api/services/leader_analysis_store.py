"""Read and publish independently validated leader-analysis snapshots."""
import json
from contextlib import asynccontextmanager

from asyncmy.cursors import DictCursor

from stock_ai_system.db_manager_async import get_async_db


GENERIC_CONCEPT_NAMES = frozenset({
    "昨日涨停", "昨日涨停_含一字", "昨日连板", "昨日连板_含一字", "昨日首板",
    "昨日打二板以上表现", "昨日触板", "昨日炸板",
    "沪股通", "深股通", "融资融券", "转融券标的", "机构重仓",
    "富时罗素", "标普概念", "MSCI中国", "HS300_", "上证180_", "上证380", "中证500", "深成500", "创业板综",
})


def is_generic_concept(name: str) -> bool:
    text = (name or "").strip()
    if not text:
        return True
    if text in GENERIC_CONCEPT_NAMES:
        return True
    return text.startswith(("昨日", "MSCI", "HS300", "上证", "中证", "深成"))


def _format_seal_label(limit_stat, board_count):
    stat = (limit_stat or "").split("/")
    if len(stat) == 2 and all(value.isdigit() and int(value) > 0 for value in stat):
        return f"{stat[0]}天{stat[1]}板"
    return f"{board_count}连板" if board_count else None


class LeaderAnalysisStore:
    @asynccontextmanager
    async def collection_lock(self):
        # MySQL session lock serializes collection across workers and job IDs.
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute("SELECT GET_LOCK(CONCAT(DATABASE(), ':leader-analysis'), 0)")
                acquired = (await cursor.fetchone())[0] == 1
                try:
                    yield acquired
                finally:
                    if acquired:
                        try:
                            await cursor.execute("SELECT RELEASE_LOCK(CONCAT(DATABASE(), ':leader-analysis'))")
                            await cursor.fetchone()
                        except BaseException:
                            conn.close()
                            raise

    async def query(self, sql, params=()):
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(sql, params)
                return await cursor.fetchall()

    async def publish(self, day, dataset, as_of, final, payload):
        # A complete dataset is written atomically. Older samples cannot replace newer or final data.
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute("""
                    INSERT INTO leader_analysis_snapshots (trade_date, dataset, as_of, is_final, payload)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                      payload=IF(VALUES(as_of)>=as_of AND VALUES(is_final)>=is_final,VALUES(payload),payload),
                      as_of=IF(VALUES(is_final)>=is_final,GREATEST(as_of,VALUES(as_of)),as_of),
                      is_final=IF(VALUES(as_of)>=as_of,GREATEST(is_final,VALUES(is_final)),is_final)
                """, (day, dataset, as_of, final, json.dumps(payload, ensure_ascii=False, allow_nan=False)))
                await conn.commit()
                return cursor.rowcount > 0

    async def dates(self, end):
        rows = await self.query("""
            SELECT DISTINCT trade_date FROM (
                (SELECT DISTINCT trade_date FROM leader_analysis_snapshots WHERE trade_date<=%s
                 ORDER BY trade_date DESC LIMIT 80)
                UNION ALL
                (SELECT DISTINCT trade_date FROM limit_board_statistics WHERE trade_date<=%s
                 ORDER BY trade_date DESC LIMIT 80)
                UNION ALL
                (SELECT DISTINCT trade_date FROM concept_board_daily WHERE trade_date<=%s
                 ORDER BY trade_date DESC LIMIT 80)
            ) dates ORDER BY trade_date DESC LIMIT 80
        """, (end, end, end))
        return [row["trade_date"] for row in rows]

    async def snapshot(self, day, dataset, allow_previous=False):
        comparison = "<=" if allow_previous else "="
        async with get_async_db().pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(f"""
                    SELECT trade_date, as_of, is_final, CHAR_LENGTH(payload) AS payload_len
                    FROM leader_analysis_snapshots
                    WHERE dataset=%s AND trade_date{comparison}%s
                    ORDER BY trade_date DESC LIMIT 1
                """, (dataset, day))
                rows = await cursor.fetchall()
                if not rows:
                    return None
                row = rows[0]
                total_chars = int(row.pop("payload_len") or 0)
                target_day = row["trade_date"]
                if total_chars <= 32768:
                    await cursor.execute("""
                        SELECT payload FROM leader_analysis_snapshots
                        WHERE dataset=%s AND trade_date=%s LIMIT 1
                    """, (dataset, target_day))
                    one = await cursor.fetchone()
                    raw_payload = one["payload"] if one else None
                else:
                    # Read large JSON in 32k-char chunks to avoid asyncmy Proactor BufferError.
                    chunks = []
                    offset = 1
                    chunk_size = 32768
                    while offset <= total_chars:
                        await cursor.execute("""
                            SELECT SUBSTRING(payload, %s, %s) AS chunk
                            FROM leader_analysis_snapshots
                            WHERE dataset=%s AND trade_date=%s LIMIT 1
                        """, (offset, chunk_size, dataset, target_day))
                        part = await cursor.fetchone()
                        if not part or not part["chunk"]:
                            break
                        chunks.append(part["chunk"])
                        offset += chunk_size
                    raw_payload = "".join(chunks)
        row["payload"] = json.loads(raw_payload) if raw_payload else {}
        return row

    async def latest_market(self, day):
        # Keep the same market scope and reject distant samples when combining the two tables.
        rows = await self.query("""
            SELECT b.trade_time, b.limit_up_count, b.bomb_count, b.max_board_count,
                   s.trade_time AS sentiment_time, s.limit_down_count
            FROM (
                SELECT trade_time, limit_up_count, bomb_count, max_board_count
                FROM limit_board_statistics WHERE trade_date=%s ORDER BY trade_time DESC, id DESC LIMIT 1
            ) b LEFT JOIN (
                SELECT trade_time, limit_down_count
                FROM market_sentiment WHERE trade_date=%s ORDER BY trade_time DESC, id DESC LIMIT 1
            ) s ON ABS(TIMESTAMPDIFF(SECOND,b.trade_time,s.trade_time))<=180
        """, (day, day))
        return rows[0] if rows else None

    async def limit_up_pool(self, day):
        if not day:
            return []
        return await self.query("""
            SELECT code, name, latest_price AS price, change_pct, turnover_rate, amount,
                   circulation_value AS float_cap, first_limit_time, board_count, limit_stat, industry, reason
            FROM limit_up_stocks
            WHERE trade_date=%s
            ORDER BY board_count DESC, first_limit_time ASC, amount DESC, code ASC
        """, (day,))

    async def previous_limit_feedback(self, day, previous_day):
        if not previous_day:
            return {}
        rows = await self.query("""
            SELECT z.code, MAX(p.close_price) AS previous_close, MAX(t.close_price) AS current_close
            FROM limit_up_stocks z
            LEFT JOIN stock_kline_daily p ON p.code=z.code AND p.trade_date=z.trade_date
            LEFT JOIN stock_kline_daily t ON t.code=z.code AND t.trade_date=%s
            WHERE z.trade_date=%s GROUP BY z.code
        """, (day, previous_day))
        return {
            row["code"]: (float((row["current_close"] / row["previous_close"] - 1) * 100)
                          if row["current_close"] and row["previous_close"] else None)
            for row in rows
        }

    async def legacy_concept(self, day, period):
        change, flow = {1: ("c.change_pct", "c.net_money_flow"),
                        5: ("c.five_day_change", "c.five_day_flow"),
                        10: ("c.ten_day_change", "c.ten_day_flow")}[period]
        rows = await self.query(f"""
            SELECT c.sector_code AS boardId, c.sector_name AS name, {change} AS changePct, {flow} AS mainNet,
                   c.up_count AS upCount, c.down_count AS downCount, c.leader_stock AS leaderName,
                   c.leader_code AS leaderCode, s.limit_up_count AS limitUpCount
            FROM concept_board_daily c
            LEFT JOIN sector_limit_up_analysis s
              ON s.trade_date=c.trade_date AND s.sector_code=c.sector_code
            WHERE c.trade_date=%s
            ORDER BY {flow} DESC, c.sector_code
            LIMIT 1000
        """, (day,))
        has_any_flow = any(row["mainNet"] not in (None, 0) for row in rows)
        has_any_change = any(row["changePct"] not in (None, 0) for row in rows)
        for row in rows:
            row["mainNet"] = float(row["mainNet"]) if has_any_flow and row["mainNet"] is not None else None
            if row["changePct"] is not None:
                row["changePct"] = float(row["changePct"]) if (period == 1 or has_any_change) else None
            else:
                row["changePct"] = None
        return rows

    async def breadth(self, category, days):
        if not days:
            return {}
        placeholders = ",".join(["%s"] * len(days))
        rows = await self.query(f"""
            SELECT trade_date, JSON_EXTRACT(payload,'$.breadth') AS points
            FROM leader_analysis_snapshots WHERE dataset=%s AND is_final=1
            AND trade_date IN ({placeholders})
        """, (f"sectors:{category}:1", *days))
        return {row["trade_date"]: (json.loads(row["points"]) or []) if row["points"] else [] for row in rows}

    async def legacy_concept_breadth(self, days):
        if not days:
            return {}
        placeholders = ",".join(["%s"] * len(days))
        rows = await self.query(f"""
            SELECT trade_date, boardId, name, upCount, downCount FROM (
                SELECT trade_date, sector_code AS boardId, sector_name AS name,
                       up_count AS upCount, down_count AS downCount,
                       ROW_NUMBER() OVER(PARTITION BY trade_date ORDER BY change_pct DESC,sector_code) AS rnk
                FROM concept_board_daily WHERE trade_date IN ({placeholders}) AND change_pct IS NOT NULL
                AND up_count IS NOT NULL AND down_count IS NOT NULL
            ) ranked WHERE rnk<=2 ORDER BY trade_date,rnk
        """, tuple(days))
        grouped = {}
        for row in rows:
            grouped.setdefault(row.pop("trade_date"), []).append(row)
        return grouped

    async def stock_closes(self, codes, first, last):
        if not codes:
            return {}
        params = ",".join(["%s"] * len(codes))
        rows = await self.query(f"""
            SELECT code, trade_date, close_price, turnover, change_pct
            FROM stock_kline_daily
            WHERE code IN ({params}) AND trade_date BETWEEN %s AND %s AND close_price>0
        """, (*codes, first, last))
        grouped = {}
        for row in rows:
            code_map = grouped.setdefault(row["code"], {})
            d = row["trade_date"]
            prev = code_map.get(d)
            turnover = float(row["turnover"]) if row["turnover"] is not None else None
            pct = float(row["change_pct"]) if row["change_pct"] is not None else None
            if not prev or ((prev.get("turnover") or 0) <= 0 and (turnover or 0) > 0):
                code_map[d] = {"close": float(row["close_price"]), "turnover": turnover, "changePct": pct}
        return grouped

    async def board_concept_group(self, day, board_id, board_meta=None):
        """Build a single concept board group from local board_leader_stocks + limit_up_stocks."""
        if not board_id:
            return None
        leader_rows = await self.query("""
            SELECT stock_code AS code, stock_name AS stockName, change_pct AS changePct, sort_order
            FROM board_leader_stocks
            WHERE trade_date=%s AND board_code=%s AND stock_type='leader'
            ORDER BY sort_order, stock_code
            LIMIT 8
        """, (day, board_id))
        if not leader_rows:
            return None
        limit_rows = await self.limit_up_pool(day)
        limit_by_code = {row["code"]: row for row in limit_rows}
        board_name = (board_meta or {}).get("name") or board_id
        if board_meta is None:
            meta_rows = await self.query("""
                SELECT c.sector_name AS name, c.change_pct AS changePct,
                       c.up_count AS upCount, c.down_count AS downCount,
                       s.limit_up_count AS limitUpCount
                FROM concept_board_daily c
                LEFT JOIN sector_limit_up_analysis s
                  ON s.trade_date=c.trade_date AND s.sector_code=c.sector_code
                WHERE c.trade_date=%s AND c.sector_code=%s
                LIMIT 1
            """, (day, board_id))
            if meta_rows:
                board_meta = meta_rows[0]
                board_name = board_meta.get("name") or board_id
        else:
            cnt_rows = await self.query("""
                SELECT limit_up_count AS limitUpCount
                FROM sector_limit_up_analysis
                WHERE trade_date=%s AND sector_code=%s
                LIMIT 1
            """, (day, board_id))
            if cnt_rows and cnt_rows[0].get("limitUpCount") is not None:
                board_meta = {**board_meta, "limitUpCount": cnt_rows[0]["limitUpCount"]}

        enriched = [(item, limit_by_code.get(item["code"])) for item in leader_rows[:6]]
        enriched.sort(
            key=lambda pair: (
                -(pair[1]["board_count"] or 0) if pair[1] else 0,
                pair[1]["first_limit_time"] if pair[1] and pair[1]["first_limit_time"] else "999999",
                -(float(pair[0]["changePct"] or 0)),
                pair[0]["code"],
            )
        )
        stocks = []
        assigned_roles = set()
        for idx, (item, lim) in enumerate(enriched):
            if lim:
                if "龙头" not in assigned_roles:
                    role = "龙头"
                elif "先锋" not in assigned_roles and lim.get("first_limit_time"):
                    role = "先锋"
                else:
                    role = "跟风"
            else:
                role = "中军" if idx == 0 and "中军" not in assigned_roles else "跟风"
            assigned_roles.add(role)
            stocks.append({
                "code": item["code"],
                "name": item["stockName"],
                "role": role,
                "label": _format_seal_label(lim.get("limit_stat"), lim.get("board_count")) if lim else None,
                "changePct": float(lim["change_pct"]) if lim and lim.get("change_pct") is not None else (
                    float(item["changePct"]) if item.get("changePct") is not None else None
                ),
                "turnoverRate": float(lim["turnover_rate"]) if lim and lim.get("turnover_rate") is not None else None,
                "price": float(lim["price"]) if lim and lim.get("price") is not None else None,
                "boardCount": lim.get("board_count") if lim else None,
                "firstSealTime": lim.get("first_limit_time") if lim else None,
                "topic": board_name,
                "reason": lim.get("reason") if lim else None,
            })
        if not stocks:
            return None
        meta = board_meta or {}
        up = meta.get("upCount")
        down = meta.get("downCount")
        chg = float(meta["changePct"]) if meta.get("changePct") is not None else None
        rising_share = up / (up + down) if up is not None and down is not None and (up + down) > 0 else None
        strength = None
        if rising_share is not None and chg is not None:
            strength = "强势" if chg >= 2 and rising_share >= 0.65 else ("回落" if chg < 0 and rising_share < 0.5 else "轮动")
        limit_cnt = meta.get("limitUpCount")
        if limit_cnt is None:
            limit_cnt = sum(1 for _, lim in enriched if lim) or None
        return {
            "boardId": board_id,
            "name": board_name,
            "category": "concept",
            "coverage": "concept_sample",
            "strength": strength,
            "limitUpCount": int(limit_cnt) if limit_cnt is not None else None,
            "upCount": up,
            "downCount": down,
            "changePct": chg,
            "stocks": stocks,
        }

    async def legacy_leaders(self, day):
        """Build historical concept & industry echelon groups from local verified tables."""
        limit_rows = await self.limit_up_pool(day)
        limit_by_code = {row["code"]: row for row in limit_rows}

        # 1. Concept groups from sector_limit_up_analysis (with fallback to concept_board_daily) + board_leader_stocks
        raw_boards = await self.query("""
            SELECT sector_code AS boardId, sector_name AS name, change_pct AS changePct,
                   up_count AS upCount, down_count AS downCount, limit_up_count AS limitUpCount
            FROM sector_limit_up_analysis
            WHERE trade_date=%s
            ORDER BY COALESCE(limit_up_count, 0) DESC, COALESCE(change_pct, 0) DESC, sector_code
            LIMIT 40
        """, (day,))
        boards = [b for b in raw_boards if not is_generic_concept(b.get("name"))][:15]
        if not boards:
            raw_boards = await self.query("""
                SELECT sector_code AS boardId, sector_name AS name, change_pct AS changePct,
                       up_count AS upCount, down_count AS downCount, NULL AS limitUpCount
                FROM concept_board_daily
                WHERE trade_date=%s AND COALESCE(leader_code,'')<>''
                ORDER BY change_pct DESC, sector_code
                LIMIT 40
            """, (day,))
            boards = [b for b in raw_boards if not is_generic_concept(b.get("name"))][:15]

        groups = []
        if boards:
            board_ids = [b["boardId"] for b in boards]
            placeholders = ",".join(["%s"] * len(board_ids))
            leader_rows = await self.query(f"""
                SELECT board_code AS boardId, stock_code AS code, stock_name AS stockName, change_pct AS changePct
                FROM board_leader_stocks
                WHERE trade_date=%s AND stock_type='leader' AND board_code IN ({placeholders})
                ORDER BY board_code, sort_order, stock_code
            """, (day, *board_ids))
            by_board = {}
            for row in leader_rows:
                by_board.setdefault(row["boardId"], []).append(row)

            for board in boards:
                bid = board["boardId"]
                raw_stocks = by_board.get(bid, [])[:6]
                stocks = []
                assigned_roles = set()
                # Sort by limit-up board count first so real dragons get top roles
                enriched = []
                for item in raw_stocks:
                    lim = limit_by_code.get(item["code"])
                    enriched.append((item, lim))
                enriched.sort(
                    key=lambda pair: (
                        -(pair[1]["board_count"] or 0) if pair[1] else -0,
                        pair[1]["first_limit_time"] if pair[1] and pair[1]["first_limit_time"] else "999999",
                        -(float(pair[0]["changePct"] or 0)),
                    )
                )
                for idx, (item, lim) in enumerate(enriched):
                    if lim:
                        if "龙头" not in assigned_roles:
                            role = "龙头"
                        elif "先锋" not in assigned_roles and lim.get("first_limit_time"):
                            role = "先锋"
                        else:
                            role = "跟风"
                    else:
                        role = "中军" if idx == 0 and "中军" not in assigned_roles else "跟风"
                    assigned_roles.add(role)
                    stocks.append({
                        "code": item["code"],
                        "name": item["stockName"],
                        "role": role,
                        "label": _format_seal_label(lim.get("limit_stat"), lim.get("board_count")) if lim else None,
                        "changePct": float(lim["change_pct"]) if lim and lim.get("change_pct") is not None else (
                            float(item["changePct"]) if item.get("changePct") is not None else None
                        ),
                        "turnoverRate": float(lim["turnover_rate"]) if lim and lim.get("turnover_rate") is not None else None,
                        "price": float(lim["price"]) if lim and lim.get("price") is not None else None,
                        "topic": board["name"],
                        "reason": lim.get("reason") if lim else None,
                    })
                if not stocks:
                    continue
                up = board.get("upCount")
                down = board.get("downCount")
                chg = float(board["changePct"]) if board.get("changePct") is not None else None
                rising_share = up / (up + down) if up is not None and down is not None and (up + down) > 0 else None
                strength = None
                if rising_share is not None and chg is not None:
                    strength = "强势" if chg >= 2 and rising_share >= 0.65 else ("回落" if chg < 0 and rising_share < 0.5 else "轮动")
                groups.append({
                    "boardId": bid,
                    "name": board["name"],
                    "category": "concept",
                    "coverage": "sample",
                    "strength": strength,
                    "limitUpCount": int(board["limitUpCount"]) if board.get("limitUpCount") is not None else None,
                    "upCount": up,
                    "downCount": down,
                    "changePct": chg,
                    "stocks": stocks,
                })

        # 2. Industry groups directly aggregated from limit_up_stocks.industry (100% real historical data)
        by_industry = {}
        for row in limit_rows:
            ind = (row.get("industry") or "").strip()
            if ind:
                by_industry.setdefault(ind, []).append(row)
        top_industries = sorted(by_industry.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:15]
        for ind, ind_rows in top_industries:
            ind_sorted = sorted(
                ind_rows,
                key=lambda r: (-(r.get("board_count") or 0), r.get("first_limit_time") or "999999", -(float(r.get("amount") or 0)), r["code"]),
            )
            stocks = []
            for idx, r in enumerate(ind_sorted[:6]):
                role = "龙头" if idx == 0 else ("先锋" if idx == 1 and r.get("first_limit_time") else "跟风")
                stocks.append({
                    "code": r["code"],
                    "name": r["name"],
                    "role": role,
                    "label": _format_seal_label(r.get("limit_stat"), r.get("board_count")),
                    "changePct": float(r["change_pct"]) if r.get("change_pct") is not None else None,
                    "turnoverRate": float(r["turnover_rate"]) if r.get("turnover_rate") is not None else None,
                    "price": float(r["price"]) if r.get("price") is not None else None,
                    "topic": ind,
                    "reason": r.get("reason") or None,
                })
            groups.append({
                "boardId": f"IND:{ind}",
                "name": ind,
                "category": "industry",
                "coverage": "sample",
                "strength": "强势" if len(ind_rows) >= 3 else "轮动",
                "limitUpCount": len(ind_rows),
                "stocks": stocks,
            })

        return groups
