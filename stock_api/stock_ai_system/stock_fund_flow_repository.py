"""Read and publish closing snapshots for the stock fund flow calendar week."""
import asyncmy

from stock_ai_system.db_manager_async import get_async_db


async def daily_main_fund_flow_exists(trade_date):
    async with get_async_db().pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                "SELECT 1 FROM stock_main_fund_flow_daily WHERE trade_date=%s LIMIT 1", (trade_date,),
            )
            return await cursor.fetchone() is not None


async def save_daily_main_fund_flow(trade_date, rows):
    if not rows:
        raise ValueError("主力资金日快照没有有效数据")
    values = [
        (trade_date, r["code"], r["name"], r["market"], r["isSt"], r["price"],
         r["changePct"], r["mainNet"], r["mainRatio"], r["turnoverAmount"])
        for r in rows
    ]
    async with get_async_db().pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor() as cursor:
                await cursor.execute("DELETE FROM stock_main_fund_flow_daily WHERE trade_date=%s", (trade_date,))
                await cursor.executemany(
                    """INSERT INTO stock_main_fund_flow_daily
                    (trade_date, code, name, market, is_st, close_price, change_pct,
                     main_net, main_ratio, turnover_amount)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    values,
                )
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise


async def query_week_main_fund_flow(days, market, exclude_st, keyword=""):
    if not days:
        return [], [], None
    start, end = days[0], days[-1]
    async with get_async_db().pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                await cur.execute(
                    """SELECT CAST(trade_date AS CHAR) AS day, MAX(updated_at) AS updated_at
                       FROM stock_main_fund_flow_daily WHERE trade_date BETWEEN %s AND %s
                       GROUP BY trade_date ORDER BY trade_date""",
                    (start, end),
                )
                available = await cur.fetchall()
                await cur.execute(
                    """WITH weekly AS (
                         SELECT code, SUM(main_net) AS main_net,
                                COUNT(main_net) AS covered_days,
                                SUM(CASE WHEN main_net IS NOT NULL AND turnover_amount IS NULL
                                         THEN 1 ELSE 0 END) AS missing_turnover,
                                SUM(CASE WHEN main_net IS NOT NULL THEN turnover_amount END) AS turnover,
                                MAX(trade_date) AS last_day
                         FROM stock_main_fund_flow_daily WHERE trade_date BETWEEN %s AND %s
                         GROUP BY code
                       )
                       SELECT w.code, s.name, s.market, s.is_st AS isSt, s.close_price AS price,
                              w.main_net AS mainNet, w.covered_days AS coveredDays,
                              CASE WHEN w.missing_turnover=0 AND w.turnover>0
                                   THEN ROUND(w.main_net * 100 / w.turnover, 4) END AS mainRatio
                       FROM weekly w JOIN stock_main_fund_flow_daily s
                         ON s.trade_date=w.last_day AND s.code=w.code
                       WHERE (%s='all' OR s.market=%s) AND (NOT %s OR s.is_st=0)
                         AND (%s='' OR INSTR(s.code,%s)>0 OR INSTR(s.name,%s)>0)
                       ORDER BY w.code""",
                    (start, end, market, market, exclude_st, keyword, keyword, keyword),
                )
                rows = await cur.fetchall()
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise
    for row in rows:
        for key in ("price", "mainNet", "mainRatio"):
            if row[key] is not None:
                row[key] = float(row[key])
        row["isSt"] = bool(row["isSt"])
    updated_at = max((row["updated_at"] for row in available), default=None)
    return rows, [row["day"] for row in available], updated_at
