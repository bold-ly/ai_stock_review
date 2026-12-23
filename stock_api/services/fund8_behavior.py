"""
资金 8 态行为公共计算模块（市场分析 & 游资龙虎榜共享单一数据源）

基于本地 lhb_yyb_detail 连续交易日数据，按「营业部 × 个股」粒度判定 8 态攻防行为：
- 进攻 4 态：addPos(加仓)、newIn(新进)、turnBuy(转买)、cover(回补)
- 撤退 4 态：reducePos(减仓)、turnSell(转卖)、contSell(续卖)、exit(离场)
"""
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import asyncmy

ATTACK_KEYS: Tuple[str, ...] = ("addPos", "newIn", "turnBuy", "cover")
RETREAT_KEYS: Tuple[str, ...] = ("reducePos", "turnSell", "contSell", "exit")
ALL_FUND8_KEYS: Tuple[str, ...] = (*ATTACK_KEYS, *RETREAT_KEYS)

FUND8_LABELS: Dict[str, str] = {
    "addPos": "加仓",
    "newIn": "新进",
    "turnBuy": "转买",
    "cover": "回补",
    "reducePos": "减仓",
    "turnSell": "转卖",
    "contSell": "续卖",
    "exit": "离场",
}


def empty_fund8() -> Dict[str, Dict[str, float]]:
    """生成空 8 态汇总结构。"""
    return {k: {"c": 0, "a": 0.0} for k in ALL_FUND8_KEYS}


def classify_fund8_state(
    curr_net: float,
    prev_net: Optional[float],
    in_hist_sell: bool,
) -> Optional[str]:
    """根据当日净额、前一日净额及近 2~5 日卖出历史判定单一资金行为状态。"""
    if curr_net > 0:
        if prev_net is not None and prev_net > 0:
            return "addPos"
        if prev_net is not None and prev_net < 0:
            return "turnBuy"
        if in_hist_sell:
            return "cover"
        return "newIn"
    if curr_net < 0:
        if prev_net is not None and prev_net < 0:
            return "contSell"
        if prev_net is not None and prev_net > 0:
            return "turnSell"
        return "reducePos"
    return None


def _compute_day_summary(
    curr_map: Dict[Tuple[str, str], float],
    prev_map: Dict[Tuple[str, str], float],
    hist_sell_set: set,
) -> Dict[str, Dict[str, float]]:
    """计算单日「营业部 × 个股」粒度的 8 态汇总（计数与亿元金额）。"""
    states = empty_fund8()
    for key, c_net in curr_map.items():
        st = classify_fund8_state(c_net, prev_map.get(key), key in hist_sell_set)
        if st is None:
            continue
        states[st]["c"] += 1
        states[st]["a"] += c_net / 1e8

    for key, p_net in prev_map.items():
        if p_net > 0 and key not in curr_map:
            states["exit"]["c"] += 1
            states["exit"]["a"] -= p_net / 1e8

    for st in states.values():
        st["a"] = round(st["a"], 2)
    return states


async def compute_fund8_summary_for_dates(
    db_manager,
    target_dates: List[str],
) -> Dict[str, Dict[str, Dict[str, float]]]:
    """供市场分析使用：批量计算多个交易日的 8 态汇总。"""
    if not target_dates:
        return {}
    min_target = min(target_dates)
    target_set = set(target_dates)

    async with db_manager.pool.acquire() as conn:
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
                   WHERE trade_date >= %s AND trade_date <= %s
                   GROUP BY trade_date, yyb_code, stock_code""",
                (oldest_lhb, max(target_dates)),
            )
            raw_rows = await cursor.fetchall() or []

    daily_pos: Dict[str, Dict[Tuple[str, str], float]] = defaultdict(dict)
    for r in raw_rows:
        dt = str(r["trade_date"])
        key = (str(r["yyb_code"] or ""), str(r["stock_code"] or ""))
        daily_pos[dt][key] = float(r["net_amt"] or 0.0)

    out: Dict[str, Dict[str, Dict[str, float]]] = {}
    for i, dt in enumerate(lhb_dates):
        if dt < min_target or dt not in target_set:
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

        out[dt] = _compute_day_summary(curr_map, prev_map, hist_sell_set)

    return out


async def compute_fund8_detail_for_date(
    db_manager,
    target_date: str,
) -> Dict[str, Any]:
    """
    供游资龙虎榜使用：返回指定交易日的 8 态汇总 + 席位级行为/较前日 + 个股级行为明细（含离场）。
    严格复用与市场分析一致的连续交易日窗口与分类函数。
    """
    empty_payload: Dict[str, Any] = {
        "date": target_date,
        "prevDate": "",
        "hasData": False,
        "summary": empty_fund8(),
        "seats": {},
    }
    if not target_date:
        return empty_payload

    async with db_manager.pool.acquire() as conn:
        async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
            await cursor.execute(
                """SELECT DISTINCT trade_date
                   FROM lhb_yyb_detail
                   WHERE trade_date <= %s
                   ORDER BY trade_date DESC
                   LIMIT 7""",
                (target_date,),
            )
            lhb_dates = [str(r["trade_date"]) for r in (await cursor.fetchall() or [])]
            if not lhb_dates or lhb_dates[0] != target_date:
                return empty_payload

            oldest_lhb = lhb_dates[-1]
            await cursor.execute(
                """SELECT trade_date, yyb_code, stock_code,
                          MAX(COALESCE(NULLIF(yyb_name, ''), yyb_short_name)) AS yyb_name,
                          MAX(stock_name) AS stock_name,
                          SUM(net_amount) AS net_amt
                   FROM lhb_yyb_detail
                   WHERE trade_date >= %s AND trade_date <= %s
                   GROUP BY trade_date, yyb_code, stock_code""",
                (oldest_lhb, target_date),
            )
            raw_rows = await cursor.fetchall() or []

    daily_pos: Dict[str, Dict[Tuple[str, str], float]] = defaultdict(dict)
    yyb_names: Dict[str, str] = {}
    stock_names: Dict[str, str] = {}

    for r in raw_rows:
        dt = str(r["trade_date"])
        yyb_code = str(r["yyb_code"] or "").strip()
        stock_code = str(r["stock_code"] or "").strip()
        if not yyb_code or not stock_code:
            continue
        daily_pos[dt][(yyb_code, stock_code)] = float(r["net_amt"] or 0.0)
        if r.get("yyb_name") and (yyb_code not in yyb_names or dt == target_date):
            yyb_names[yyb_code] = str(r["yyb_name"]).strip()
        if r.get("stock_name") and (stock_code not in stock_names or dt == target_date):
            stock_names[stock_code] = str(r["stock_name"]).strip()

    curr_map = daily_pos.get(target_date, {})
    if not curr_map:
        return empty_payload

    prev_dt = lhb_dates[1] if len(lhb_dates) > 1 else ""
    prev_map = daily_pos.get(prev_dt, {}) if prev_dt else {}

    hist_sell_set = set()
    hist_sell_yybs = set()
    for h_dt in lhb_dates[2:6]:
        yyb_hist_net: Dict[str, float] = defaultdict(float)
        for (yc, sc), v in daily_pos.get(h_dt, {}).items():
            if v < 0:
                hist_sell_set.add((yc, sc))
            yyb_hist_net[yc] += v
        for yc, total_v in yyb_hist_net.items():
            if total_v < 0:
                hist_sell_yybs.add(yc)

    summary = _compute_day_summary(curr_map, prev_map, hist_sell_set)

    # 聚合席位当日/前日总净额（用于左侧席位徽标与较前日差值）
    seat_curr_net: Dict[str, float] = defaultdict(float)
    seat_prev_net: Dict[str, float] = defaultdict(float)
    seat_curr_seen: set = set()
    seat_prev_seen: set = set()
    for (yc, _), v in curr_map.items():
        seat_curr_net[yc] += v
        seat_curr_seen.add(yc)
    for (yc, _), v in prev_map.items():
        seat_prev_net[yc] += v
        seat_prev_seen.add(yc)

    seats: Dict[str, Dict[str, Any]] = {}

    def _ensure_seat(yc: str) -> Dict[str, Any]:
        entry = seats.get(yc)
        if entry is None:
            entry = {
                "yybCode": yc,
                "yybName": yyb_names.get(yc, yc),
                "currNet": 0.0,
                "prevNet": None,
                "delta": None,
                "seatState": None,
                "seatStateLabel": "",
                "onlyExit": False,
                "stateCounts": {},
                "stocks": {},
                "exitedStocks": [],
            }
            seats[yc] = entry
        return entry

    # 当日营业部×个股行为
    for key, c_net in curr_map.items():
        yc, sc = key
        p_net = prev_map.get(key)
        st = classify_fund8_state(c_net, p_net, key in hist_sell_set)
        entry = _ensure_seat(yc)
        if st:
            entry["stateCounts"][st] = entry["stateCounts"].get(st, 0) + 1
        delta = (c_net - p_net) if p_net is not None else c_net
        entry["stocks"][sc] = {
            "stockCode": sc,
            "stockName": stock_names.get(sc, sc),
            "state": st,
            "stateLabel": FUND8_LABELS.get(st, "") if st else "",
            "currNet": round(c_net, 2),
            "prevNet": round(p_net, 2) if p_net is not None else None,
            "delta": round(delta, 2),
        }

    # 离场：前日净买入 > 0 且今日无记录
    for key, p_net in prev_map.items():
        if p_net <= 0 or key in curr_map:
            continue
        yc, sc = key
        entry = _ensure_seat(yc)
        entry["stateCounts"]["exit"] = entry["stateCounts"].get("exit", 0) + 1
        entry["exitedStocks"].append({
            "stockCode": sc,
            "stockName": stock_names.get(sc, sc),
            "state": "exit",
            "stateLabel": FUND8_LABELS["exit"],
            "currNet": 0.0,
            "prevNet": round(p_net, 2),
            "delta": round(-p_net, 2),
        })

    # 填充席位级主状态与较前日差值
    for yc, entry in seats.items():
        in_curr = yc in seat_curr_seen
        in_prev = yc in seat_prev_seen
        c_total = round(seat_curr_net.get(yc, 0.0), 2)
        p_total = round(seat_prev_net[yc], 2) if in_prev else None
        entry["currNet"] = c_total
        entry["prevNet"] = p_total

        if in_curr:
            seat_st = classify_fund8_state(c_total, p_total, yc in hist_sell_yybs)
            if seat_st is None and p_total is not None and p_total > 0 and c_total == 0:
                seat_st = "exit"
            entry["seatState"] = seat_st
            entry["seatStateLabel"] = FUND8_LABELS.get(seat_st, "") if seat_st else ""
            entry["delta"] = round(c_total - p_total, 2) if p_total is not None else round(c_total, 2)
            entry["onlyExit"] = False
        else:
            # 昨日在榜且至少有一只离场股票，今日无任何记录
            entry["seatState"] = "exit"
            entry["seatStateLabel"] = FUND8_LABELS["exit"]
            entry["delta"] = round(-p_total, 2) if p_total is not None else 0.0
            entry["onlyExit"] = True

        # 离场个股按前日净买入降序排列
        entry["exitedStocks"].sort(key=lambda item: float(item.get("prevNet") or 0.0), reverse=True)

    return {
        "date": target_date,
        "prevDate": prev_dt,
        "hasData": True,
        "summary": summary,
        "seats": seats,
    }
