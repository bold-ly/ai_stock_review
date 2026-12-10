"""
市场分析服务层 (Market Analysis Service)

聚合全量 17 项市场情绪/连板/大盘指标 + 龙虎榜席位资金 8 态行为：
1. 优先复用本地已验证准确的真实数据表（limit_up_stocks / limit_board_statistics /
   market_sentiment / qmt_market_metrics / market_distribution / sh_index_kline / lhb_yyb_detail）
2. 规避已知失真字段（禁用 qmt_market_metrics.limit_down_count，改用 market_sentiment）
3. 对滞后的上证指数尾部交易日使用腾讯 qt.gtimg.cn / 东财接口异步补齐
4. 内置两级旁路缓存（dashboard_cache + market_analysis_daily_cache）与 singleflight 防击穿
"""
import asyncio
import logging
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import asyncmy
import httpx

from core.cache_utils import dashboard_cache
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

ATTACK_KEYS = ("addPos", "newIn", "turnBuy", "cover")
RETREAT_KEYS = ("reducePos", "turnSell", "contSell", "exit")


def _empty_fund8() -> Dict[str, Dict[str, float]]:
    return {k: {"c": 0, "a": 0.0} for k in (*ATTACK_KEYS, *RETREAT_KEYS)}


def _is_trading_session() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    hm = now.hour * 100 + now.minute
    return 925 <= hm <= 1510


class MarketAnalysisService:
    """市场分析全景数据服务"""

    def __init__(self) -> None:
        self._inflight: Dict[int, asyncio.Task] = {}

    @property
    def db_manager(self):
        return get_async_db()

    async def get_overview(self, days: int = 30, force_refresh: bool = False) -> Dict[str, Any]:
        """获取市场分析全景概览（支持两级缓存 + singleflight 防击穿）"""
        days = max(5, min(60, int(days)))
        cache_key = f"market_analysis:overview:{days}"

        if not force_refresh:
            mem = dashboard_cache.get(cache_key)
            if mem is not None:
                return mem

            db_rows = await self.db_manager.get_market_analysis_cache(days=days)
            if len(db_rows) >= min(days, 10):
                today_str = datetime.now().strftime("%Y-%m-%d")
                latest_dt = db_rows[0].get("date", "")
                # 非交易时段或已包含今日最新数据时直接命中 DB 缓存
                if not _is_trading_session() or latest_dt == today_str:
                    payload = self._build_payload(db_rows[:days])
                    ttl = 60 if _is_trading_session() else 1800
                    dashboard_cache.set(cache_key, payload, ttl_seconds=ttl)
                    return payload

        task = self._inflight.get(days)
        if task is None or task.done():
            task = asyncio.create_task(self._compute_and_cache(days))
            self._inflight[days] = task

        try:
            return await task
        finally:
            if self._inflight.get(days) is task and task.done():
                self._inflight.pop(days, None)

    async def _compute_and_cache(self, days: int) -> Dict[str, Any]:
        """并发聚合各真实数据源，保留已校准的历史终版记录，仅更新今日或未入库/缺8态日期"""
        rows = await self._aggregate_market_rows(days)
        if rows:
            existing_rows = await self.db_manager.get_market_analysis_cache(days=days + 5)
            existing_map = {r["date"]: r for r in existing_rows}
            today_str = datetime.now().strftime("%Y-%m-%d")

            merged_rows: List[Dict[str, Any]] = []
            for row in rows:
                dt = row["date"]
                old = existing_map.get(dt)
                # 已收盘历史日若已有缓存且已校准：保留其情绪终版字段，仅补充尚未入库的资金8态
                if dt < today_str and old:
                    merged = dict(old)
                    if not old.get("hasFund8") and row.get("hasFund8"):
                        for k in (*ATTACK_KEYS, *RETREAT_KEYS):
                            merged[k] = row[k]
                        merged["hasFund8"] = True
                    merged_rows.append(merged)
                else:
                    merged_rows.append(row)

            await self.db_manager.save_market_analysis_cache(merged_rows)
            dashboard_cache.delete_prefix("market_analysis:")
            rows = merged_rows

        payload = self._build_payload(rows[:days])
        ttl = 60 if _is_trading_session() else 1800
        dashboard_cache.set(f"market_analysis:overview:{days}", payload, ttl_seconds=ttl)
        return payload

    def _build_payload(self, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        fund8_date = next((r["date"] for r in rows if r.get("hasFund8")), "")
        return {
            "isMock": False,
            "fund8Date": fund8_date,
            "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "rows": rows,
        }

    async def _aggregate_market_rows(self, days: int) -> List[Dict[str, Any]]:
        """从本地真实表与轻量外部指数补缺聚合最近 N 个交易日数据"""
        db = self.db_manager
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """SELECT DISTINCT trade_date
                       FROM limit_up_stocks
                       WHERE DAYOFWEEK(trade_date) NOT IN (1, 7)
                       ORDER BY trade_date DESC
                       LIMIT %s""",
                    (days + 2,),
                )
                date_rows = await cursor.fetchall() or []

        if not date_rows:
            return []

        all_dates = [str(r["trade_date"]) for r in date_rows]
        target_dates = all_dates[:days]
        min_date = all_dates[-1]

        # 并发查询各张真实表（全部走异步连接池，绝不阻塞事件循环）
        (
            zt_map,
            board_stat_map,
            sentiment_map,
            qmt_map,
            dist_map,
            sh_change_map,
            fund8_map,
        ) = await asyncio.gather(
            self._fetch_limit_up_stocks_map(min_date),
            self._fetch_latest_daily_map(
                "limit_board_statistics",
                "bomb_count, bomb_rate, limit_up_count, max_board_count",
                min_date,
            ),
            self._fetch_latest_daily_map(
                "market_sentiment",
                "limit_down_count, bomb_rate",
                min_date,
            ),
            self._fetch_latest_daily_map(
                "qmt_market_metrics",
                "total_amount, up_count, down_count",
                min_date,
            ),
            self._fetch_latest_daily_map(
                "market_distribution",
                "total_up, total_down",
                min_date,
            ),
            self._fetch_sh_index_change_map(min_date, target_dates),
            self._compute_fund8_map(target_dates),
        )

        # 若最新交易日（含盘中）缺少实时市场成交额/涨跌家数，用腾讯指数行情做轻量补缺
        if target_dates:
            latest_dt = target_dates[0]
            if latest_dt not in qmt_map and latest_dt not in dist_map:
                rt_amt = await self._fetch_tencent_market_amount()
                if rt_amt > 0:
                    qmt_map[latest_dt] = {"total_amount": rt_amt, "up_count": 0, "down_count": 0}

        result: List[Dict[str, Any]] = []
        for idx, dt in enumerate(target_dates):
            zt_info = zt_map.get(dt, {})
            prev_dt = all_dates[idx + 1] if idx + 1 < len(all_dates) else None
            prev_zt_count = zt_map.get(prev_dt, {}).get("limitUp", 0) if prev_dt else 0

            b_stat = board_stat_map.get(dt, {})
            s_stat = sentiment_map.get(dt, {})
            q_stat = qmt_map.get(dt, {})
            d_stat = dist_map.get(dt, {})

            limit_up = int(zt_info.get("limitUp") or b_stat.get("limit_up_count") or 0)
            consecutive = int(zt_info.get("consecutive") or 0)
            max_board = int(zt_info.get("maxBoard") or b_stat.get("max_board_count") or 0)
            broken = int(b_stat.get("bomb_count") or 0)
            limit_down = int(s_stat.get("limit_down_count") or 0)

            broken_rate = float(b_stat.get("bomb_rate") or 0)
            if broken_rate == 0 and (limit_up + broken) > 0:
                broken_rate = round(broken / (limit_up + broken) * 100, 1)

            consec_rate = round(consecutive / prev_zt_count * 100, 1) if prev_zt_count > 0 else 0.0

            rise_count = int(q_stat.get("up_count") or d_stat.get("total_up") or 0)
            # 优先取 market_distribution.total_down 规避旧数据含停牌股虚高问题
            fall_count = int(d_stat.get("total_down") or q_stat.get("down_count") or 0)
            market_amount = int(round(float(q_stat.get("total_amount") or 0)))

            f8_entry = fund8_map.get(dt)
            has_fund8 = f8_entry is not None
            f8_states = f8_entry if f8_entry is not None else _empty_fund8()

            top_stocks = zt_info.get("topStocks") or []
            row = {
                "date": dt,
                "limitUp": limit_up,
                "limitDown": limit_down,
                "consecutive": consecutive,
                "maxBoard": max_board,
                "broken": broken,
                "yizi": int(zt_info.get("yizi") or 0),
                "promotion": consecutive,
                "consecutiveRate": consec_rate,
                "brokenRate": round(broken_rate, 1),
                "cm20Count": int(zt_info.get("cm20Count") or 0),
                "cm20Board": int(zt_info.get("cm20Board") or 0),
                "marketChange": round(float(sh_change_map.get(dt, 0.0)), 2),
                "riseCount": rise_count,
                "fallCount": fall_count,
                "marketAmount": market_amount,
                "topStocks": top_stocks,
                "topStock": "、".join(s["name"] for s in top_stocks),
                "hasFund8": has_fund8,
                **f8_states,
            }
            result.append(row)

        return result

    async def _fetch_limit_up_stocks_map(self, min_date: str) -> Dict[str, Dict[str, Any]]:
        """批量读取 limit_up_stocks 并按日聚合涨停/连板/一字/20CM/最高标"""
        async with self.db_manager.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """SELECT trade_date, code, name, first_limit_time, last_limit_time, open_times, board_count
                       FROM limit_up_stocks
                       WHERE trade_date >= %s
                       ORDER BY trade_date DESC, board_count DESC, first_limit_time ASC""",
                    (min_date,),
                )
                rows = await cursor.fetchall() or []

        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in rows:
            grouped[str(r["trade_date"])].append(r)

        out: Dict[str, Dict[str, Any]] = {}
        for dt, items in grouped.items():
            max_b = max((int(it.get("board_count") or 1) for it in items), default=0)
            consec = 0
            yizi = 0
            cm20_cnt = 0
            cm20_board = 0
            top_stocks: List[Dict[str, str]] = []

            for it in items:
                code = str(it.get("code") or "")
                name = str(it.get("name") or "")
                b_cnt = int(it.get("board_count") or 1)
                open_times = int(it.get("open_times") or 0)
                t_first = str(it.get("first_limit_time") or "")
                t_last = str(it.get("last_limit_time") or "")

                if b_cnt >= 2:
                    consec += 1
                if open_times == 0 and t_first and t_first == t_last and t_first <= "093000":
                    yizi += 1
                if code.startswith(("30", "68")):
                    cm20_cnt += 1
                    if b_cnt >= 2:
                        cm20_board += 1
                if b_cnt == max_b and len(top_stocks) < 4 and name:
                    top_stocks.append({"code": code, "name": name})

            out[dt] = {
                "limitUp": len(items),
                "consecutive": consec,
                "maxBoard": max_b,
                "yizi": yizi,
                "cm20Count": cm20_cnt,
                "cm20Board": cm20_board,
                "topStocks": top_stocks,
            }
        return out

    async def _fetch_latest_daily_map(
        self, table: str, cols: str, min_date: str
    ) -> Dict[str, Dict[str, Any]]:
        """获取指定快照表每日最新一条记录"""
        sql = f"""
        SELECT t.trade_date, {cols}
        FROM `{table}` t
        INNER JOIN (
            SELECT trade_date, MAX(id) AS max_id
            FROM `{table}`
            WHERE trade_date >= %s
            GROUP BY trade_date
        ) m ON t.id = m.max_id
        """
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, (min_date,))
                    rows = await cursor.fetchall() or []
            return {str(r["trade_date"]): r for r in rows}
        except Exception as e:
            logger.warning(f"查询 {table} 每日快照失败: {e}")
            return {}

    async def _fetch_sh_index_change_map(
        self, min_date: str, target_dates: List[str]
    ) -> Dict[str, float]:
        """计算上证指数真实日涨跌幅，若尾部缺失则异步拉取东财/腾讯补齐"""
        close_map = await self.db_manager.get_sh_index_close_map()
        need_patch = any(dt not in close_map for dt in target_dates[:3])
        if need_patch:
            patched = await self._fetch_sh_index_recent_kline(limit=80)
            if patched:
                await self.db_manager.save_sh_index_kline_batch(patched)
                for it in patched:
                    close_map[it["trade_date"]] = float(it["close_price"])

        # 若今日盘中尚无日线记录，尝试腾讯实时行情补齐
        today_str = datetime.now().strftime("%Y-%m-%d")
        if target_dates and target_dates[0] == today_str and today_str not in close_map:
            rt_pct = await self._fetch_tencent_sh_change()
            if rt_pct is not None:
                sorted_dts = sorted(close_map.keys())
                change_map = self._calc_pct_from_close_map(close_map, sorted_dts, min_date)
                change_map[today_str] = rt_pct
                return change_map

        sorted_dts = sorted(close_map.keys())
        return self._calc_pct_from_close_map(close_map, sorted_dts, min_date)

    @staticmethod
    def _calc_pct_from_close_map(
        close_map: Dict[str, float], sorted_dts: List[str], min_date: str
    ) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for i in range(1, len(sorted_dts)):
            dt = sorted_dts[i]
            if dt < min_date:
                continue
            prev_c = close_map.get(sorted_dts[i - 1], 0.0)
            curr_c = close_map.get(dt, 0.0)
            if prev_c > 0 and curr_c > 0:
                out[dt] = round((curr_c - prev_c) / prev_c * 100, 2)
        return out

    async def _fetch_sh_index_recent_kline(self, limit: int = 40) -> List[Dict[str, Any]]:
        """异步拉取上证指数最近日 K 线（腾讯财经日K接口，稳定无拦截）"""
        url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
        params = {"param": f"sh000001,day,,,{limit},qfq"}
        try:
            async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
            klines = data.get("data", {}).get("sh000001", {}).get("day", [])
            items = []
            for row in klines:
                if len(row) >= 6:
                    items.append({
                        "trade_date": str(row[0]),
                        "open_price": float(row[1]),
                        "close_price": float(row[2]),
                        "high_price": float(row[3]),
                        "low_price": float(row[4]),
                        "volume": int(float(row[5])) * 100,  # 腾讯返回单位为手，对齐 sh_index_kline 历史「股」单位
                    })
            return items
        except Exception as e:
            logger.warning(f"拉取上证指数日K补缺失败: {e}")
            return []

    async def _fetch_tencent_sh_change(self) -> Optional[float]:
        """获取腾讯上证指数实时涨跌幅"""
        try:
            async with httpx.AsyncClient(timeout=2.0, trust_env=False) as client:
                resp = await client.get("https://qt.gtimg.cn/q=sh000001")
                parts = resp.text.split("~")
                if len(parts) > 32:
                    return round(float(parts[32]), 2)
        except Exception as e:
            logger.warning(f"腾讯上证指数实时涨跌幅获取失败: {e}")
        return None

    async def _fetch_tencent_market_amount(self) -> float:
        """获取腾讯沪深两市实时成交额合计（亿元）"""
        try:
            async with httpx.AsyncClient(timeout=2.0, trust_env=False) as client:
                resp = await client.get("https://qt.gtimg.cn/q=sh000001,sz399001")
                total_wan = 0.0
                for line in resp.text.strip().splitlines():
                    parts = line.split("~")
                    if len(parts) > 37:
                        total_wan += float(parts[37] or 0)
                return round(total_wan / 10000.0, 2)
        except Exception as e:
            logger.warning(f"腾讯两市成交额获取失败: {e}")
            return 0.0

    async def _compute_fund8_map(self, target_dates: List[str]) -> Dict[str, Dict[str, Dict[str, float]]]:
        """基于本地 lhb_yyb_detail 计算连续交易日营业部×个股资金 8 态"""
        if not target_dates:
            return {}
        min_target = min(target_dates)

        async with self.db_manager.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """SELECT DISTINCT trade_date
                       FROM lhb_yyb_detail
                       WHERE trade_date <= %s
                       ORDER BY trade_date DESC
                       LIMIT %s""",
                    (max(target_dates), len(target_dates) + 7),
                )
                lhb_dates = [str(r["trade_date"]) for r in (await cursor.fetchall() or [])]
                if not lhb_dates:
                    return {}

                oldest_lhb = lhb_dates[-1]
                await cursor.execute(
                    """SELECT trade_date, yyb_code, stock_code, SUM(net_amount) AS net_amt
                       FROM lhb_yyb_detail
                       WHERE trade_date >= %s
                       GROUP BY trade_date, yyb_code, stock_code""",
                    (oldest_lhb,),
                )
                raw_rows = await cursor.fetchall() or []

        daily_pos: Dict[str, Dict[Tuple[str, str], float]] = defaultdict(dict)
        for r in raw_rows:
            dt = str(r["trade_date"])
            key = (str(r["yyb_code"] or ""), str(r["stock_code"] or ""))
            daily_pos[dt][key] = float(r["net_amt"] or 0.0)

        # lhb_dates 按降序排列，逐日对比前一日与前 5 日卖出历史
        out: Dict[str, Dict[str, Dict[str, float]]] = {}
        for i, dt in enumerate(lhb_dates):
            if dt < min_target or dt not in target_dates:
                continue
            curr_map = daily_pos.get(dt, {})
            if not curr_map:
                continue
            prev_dt = lhb_dates[i + 1] if i + 1 < len(lhb_dates) else None
            prev_map = daily_pos.get(prev_dt, {}) if prev_dt else {}

            hist_sell_set = set()
            for h_dt in lhb_dates[i + 2 : i + 6]:
                for k, v in daily_pos.get(h_dt, {}).items():
                    if v < 0:
                        hist_sell_set.add(k)

            states = _empty_fund8()
            for key, c_net in curr_map.items():
                p_net = prev_map.get(key)
                amt_yi = c_net / 1e8
                if c_net > 0:
                    if p_net is not None and p_net > 0:
                        st = "addPos"
                    elif p_net is not None and p_net < 0:
                        st = "turnBuy"
                    elif key in hist_sell_set:
                        st = "cover"
                    else:
                        st = "newIn"
                    states[st]["c"] += 1
                    states[st]["a"] += amt_yi
                elif c_net < 0:
                    if p_net is not None and p_net < 0:
                        st = "contSell"
                    elif p_net is not None and p_net > 0:
                        st = "turnSell"
                    else:
                        st = "reducePos"
                    states[st]["c"] += 1
                    states[st]["a"] += amt_yi

            for key, p_net in prev_map.items():
                if p_net > 0 and key not in curr_map:
                    states["exit"]["c"] += 1
                    states["exit"]["a"] -= p_net / 1e8

            for st in states.values():
                st["a"] = round(st["a"], 2)
            out[dt] = states

        return out


market_analysis_service = MarketAnalysisService()
