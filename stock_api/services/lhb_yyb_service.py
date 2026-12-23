"""
龙虎榜营业部 (LHB YYB) 服务
"""
import os
import sys
import math
import re
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Set
import akshare as ak
import pandas as pd
from core.cache_utils import dashboard_cache, lhb_singleflight
logger = logging.getLogger(__name__)
YUAN_TO_QIANWAN = 10_000_000  # 1千万 = 10,000,000 元
YUAN_TO_YI = 100_000_000       # 1亿 = 100,000,000 元
# 数据库访问路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))
def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为浮点数，处理 NaN/None/空值
    AkShare 返回的 pandas DataFrame 中可能包含 NaN，
    转 dict 后变为 float('nan')，在 Python 中 NaN 是 truthy 值，
    因此 `val or 0` 这种写法无法捕获它。需要用 math.isnan 显式判断。
    """
    if val is None:
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default
class LhbYybService:
    """龙虎榜营业部服务"""
    _snapshot_cache = {}
    _snapshot_time = 0.0
    def __init__(self):
        pass
    async def _get_snapshot_with_cache(self) -> Dict[str, dict]:
        import time
        from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot
        now = time.time()
        if now - self.__class__._snapshot_time > 60:
            try:
                snapshot = await fetch_all_stocks_snapshot()
                if snapshot:
                    self.__class__._snapshot_cache = snapshot
                    self.__class__._snapshot_time = now
            except Exception as e:
                logger.error(f"获取最新价快照失败: {e}")
        return self.__class__._snapshot_cache
    # ── 营业部列表 ──────────────────────────────────────────
    async def get_hot_money_list(self, date: str, keyword: Optional[str] = None, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取龙虎榜热门营业部列表"""
        logger.info("date: %s, keyword: %s", date, keyword)
        from stock_ai_system.get_lhb_yyb import get_yyb_list_from_db_async, save_yyb_list_to_db_async
        from stock_ai_system.eastmoney_lhb_client import fetch_active_yyb

        marker = f"yyb_refresh_failed:{date}"

        async def refresh():
            try:
                async with asyncio.timeout(12.0):
                    res = await fetch_active_yyb(date, date)
            except TimeoutError:
                logger.warning("获取热门营业部列表上游超时: date=%s", date)
                dashboard_cache.set(marker, True, ttl_seconds=60)
                return
            if res["status"] != "ok" or not res["data"]:
                dashboard_cache.set(marker, True, ttl_seconds=60)
                return

            raw_records = []
            for idx, row in enumerate(res["data"], start=1):
                codes_raw = str(row.get("BUY_STOCK") or "").split()
                names_raw = str(row.get("SECURITY_NAME_ABBR") or "").split()
                if codes_raw and len(codes_raw) == len(names_raw):
                    buy_stocks_val = [
                        {"code": c.split(".")[0].zfill(6), "name": n}
                        for c, n in zip(codes_raw, names_raw)
                    ]
                else:
                    buy_stocks_val = row.get("BUY_STOCK") or row.get("SECURITY_NAME_ABBR") or ""
                raw_records.append({
                    "序号": idx,
                    "营业部名称": row.get("OPERATEDEPT_NAME") or "",
                    "上榜日": date,
                    "买入个股数": row.get("BUYER_APPEAR_NUM") or 0,
                    "卖出个股数": row.get("SELLER_APPEAR_NUM") or 0,
                    "买入总金额": row.get("TOTAL_BUYAMT"),
                    "卖出总金额": row.get("TOTAL_SELLAMT"),
                    "总买卖净额": row.get("TOTAL_NETAMT"),
                    "买入股票": buy_stocks_val,
                    "营业部代码": str(row.get("OPERATEDEPT_CODE") or "").strip(),
                    "trade_date": date,
                })
            if not await save_yyb_list_to_db_async(raw_records):
                dashboard_cache.set(marker, True, ttl_seconds=60)
                return

            dashboard_cache.delete(marker)
            for prefix in ("lhb_list_", "lhb_stat_", "lhb_analytics_", "lhb_yyb_m5:"):
                dashboard_cache.delete_prefix(prefix)

        archived = await get_yyb_list_from_db_async(date)
        if force_refresh or (not archived and not dashboard_cache.get(marker)):
            await lhb_singleflight.do(f"yyb_refresh:{date}", refresh)
            archived = await get_yyb_list_from_db_async(date)

        if keyword:
            archived = [row for row in archived if keyword in str(row.get("营业部名称") or row.get("yyb_name") or "")]
        return self._format_list(archived)

    # ── 资金 8 态行为（复用市场分析公共模块） ──────────────────
    async def get_hot_money_fund8_behavior(self, date: str) -> Dict[str, Any]:
        """获取指定交易日的资金 8 态汇总、席位较前日动作与个股级行为明细。"""
        from services.fund8_behavior import compute_fund8_detail_for_date
        from stock_ai_system.db_manager_async import get_async_db

        db = get_async_db()
        return await compute_fund8_detail_for_date(db, date)

    def _format_list(self, records: List[Dict]) -> List[Dict[str, Any]]:
        """将 AkShare 中文列名记录格式化为前端列表格式"""
        result = []
        for index, row in enumerate(records, start=1):
            net = _safe_float(row.get("总买卖净额") or row.get("net_amount") or row.get("净额"))
            buy = _safe_float(row.get("买入总金额") or row.get("buy_amount"))
            sell = _safe_float(row.get("卖出总金额") or row.get("sell_amount"))
            yyb_code = str(row.get("营业部代码") or row.get("yyb_code") or "")
            yyb_name = str(row.get("营业部名称") or row.get("yyb_name") or "")
            result.append({
                "id": row.get("id") or row.get("序号") or index,
                "yybCode": yyb_code,
                "name": yyb_name,
                "netBuy": f"+{net / YUAN_TO_QIANWAN:.2f}" if net >= 0 else f"{net / YUAN_TO_QIANWAN:.2f}",
                "buyAmount": f"{buy / YUAN_TO_QIANWAN:.2f}",
                "sellAmount": f"{sell / YUAN_TO_QIANWAN:.2f}",
            })
        return result
    # ── 营业部明细 ──────────────────────────────────────────
    @staticmethod

    def _parse_period_type(reason: str) -> str:
        if not reason:
            return "单日榜"
        if any(k in reason for k in ("连续三", "3个交易日", "三个交易日", "3日")):
            return "3日榜"
        if "换手率" in reason:
            return "高换手"
        if any(k in reason for k in ("偏离", "涨幅", "跌幅", "振幅", "日涨幅", "日跌幅")):
            return "单日榜"
        return "龙虎榜"
    async def get_hot_money_detail(
        self, date: str, yyb_code: str, page: int = 1, page_size: int = 10, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """获取指定营业部买卖明细"""
        logger.info(f"获取营业部明细: date={date}, yyb_code={yyb_code}")
        from stock_ai_system.get_lhb_yyb import get_yyb_detail_from_db_async, save_yyb_detail_to_db_async
        from stock_ai_system.eastmoney_lhb_client import datacenter_fetch_all_pages

        marker = f"yyb_detail_refresh_failed:{date}:{yyb_code}"

        async def refresh():
            if not yyb_code.isascii() or not yyb_code.isdecimal() or len(yyb_code) > 50:
                dashboard_cache.set(marker, True, ttl_seconds=60)
                return
            try:
                async with asyncio.timeout(18.0):
                    result = await datacenter_fetch_all_pages(
                        "RPT_OPERATEDEPT_TRADE_DETAILSNEW",
                        {
                            "sortColumns": "TRADE_DATE,SECURITY_CODE",
                            "sortTypes": "-1,1",
                            "pageSize": "100",
                            "filter": f'(OPERATEDEPT_CODE="{yyb_code}")(TRADE_DATE=\'{date}\')',
                        },
                        max_pages=5,
                        concurrency=2,
                    )
            except TimeoutError:
                logger.warning("获取营业部明细上游超时: date=%s, yyb_code=%s", date, yyb_code)
                dashboard_cache.set(marker, True, ttl_seconds=60)
                return
            if result["status"] != "ok":
                if result["status"] != "empty" or force_refresh:
                    dashboard_cache.set(marker, True, ttl_seconds=60)
                return
            columns = {
                "OPERATEDEPT_NAME": "营业部名称",
                "SECURITY_CODE": "股票代码",
                "SECURITY_NAME_ABBR": "股票名称",
                "ACT_BUY": "买入金额",
                "ACT_SELL": "卖出金额",
                "NET_AMT": "净额",
                "EXPLANATION": "上榜原因",
                "CHANGE_RATE": "涨跌幅",
            }
            columns.update({f"D{i}_CLOSE_ADJCHRATE": f"{i}日后涨跌幅" for i in (1, 2, 3, 5, 10, 20, 30)})
            rows = [
                {"交易日期": date, "yyb_code": yyb_code, **{v: row.get(k) for k, v in columns.items()}}
                for row in result["data"]
            ]
            if await save_yyb_detail_to_db_async(rows):
                dashboard_cache.delete(marker)
                dashboard_cache.delete_prefix("lhb_detail_")
                dashboard_cache.delete_prefix("lhb_fund8_")
            else:
                dashboard_cache.set(marker, True, ttl_seconds=60)

        raw_records = await get_yyb_detail_from_db_async(date, yyb_code)
        if force_refresh or (not raw_records and not dashboard_cache.get(marker)):
            await lhb_singleflight.do(f"yyb_detail_refresh:{date}:{yyb_code}", refresh)
            raw_records = await get_yyb_detail_from_db_async(date, yyb_code)

        # 2. 获取最新价快照和板块概念映射
        snapshot = await self._get_snapshot_with_cache()
        from stock_ai_system.concept_map_cache import load_concept_map
        concept_map = load_concept_map() or {}
        # 3. 构建明细行与去重汇总
        # 交易所披露规则：同一只股票在同一交易日可能因多个原因多次上榜（如同时达到换手率和涨幅标准），
        # 且可能同时披露"单日榜"与"3日累计榜"。
        # 为避免金额重复累加（如同一笔成交被双倍计入，或3日与1日重叠膨胀）：
        # 表格按交易所客观记录如实展示，并附带类型标签与上榜原因；
        # 顶部卡片汇总时，按股票分组去重，优先采用真实单日成交，仅无单日记录时计入3日榜。
        detail_rows = []
        stock_trades_map = {}  # stock_code -> {"single": dict, "multi": dict}
        for record in raw_records:
            buy_amount = _safe_float(record.get("买入金额") or record.get("buy_amount"))
            sell_amount = _safe_float(record.get("卖出金额") or record.get("sell_amount"))
            net_amount = _safe_float(record.get("净额") or record.get("net_amount") or (buy_amount - sell_amount))
            stock_code = str(record.get("股票代码") or record.get("stock_code") or "")
            stock_name = str(record.get("股票名称") or record.get("stock_name") or "")
            reason = str(record.get("上榜原因") or record.get("reason") or "")
            yyb_short = str(record.get("营业部简称") or record.get("yyb_short_name") or "")
            change_pct = _safe_float(record.get("涨跌幅") or record.get("change_pct"))
            period_type = self._parse_period_type(reason)
            # 汇总分组去重（按金额指纹防重）
            if stock_code not in stock_trades_map:
                stock_trades_map[stock_code] = {"single": {}, "multi": {}}
            trade_key = (round(buy_amount, 2), round(sell_amount, 2))
            target_group = "multi" if period_type == "3日榜" else "single"
            if trade_key not in stock_trades_map[stock_code][target_group]:
                stock_trades_map[stock_code][target_group][trade_key] = {
                    "buy": buy_amount,
                    "sell": sell_amount,
                }
            # 题材概念（读取板块概念映射，无则展示 --）
            concept = concept_map.get(stock_code, "")
            if isinstance(concept, list):
                concept = " ".join(concept)
            elif not concept:
                concept = "--"
            # 最新价
            spot_info = snapshot.get(stock_code, {})
            price = spot_info.get("price", "")
            detail_rows.append({
                "stockCode": stock_code,
                "stockName": stock_name,
                "periodType": period_type,
                "reason": reason or "--",
                "limitInfo": concept,
                "department": yyb_short or "--",
                "price": f"{price:.2f}" if isinstance(price, (int, float)) and price > 0 else "-",
                "change": f"{change_pct:.2f}%",
                "type": "买入" if net_amount >= 0 else "卖出",
                "amount": f"{abs(net_amount) / YUAN_TO_QIANWAN:.2f}",
            })
        # 分配 ID
        for i, row in enumerate(detail_rows):
            row["id"] = i + 1
        # 计算去重后的汇总金额
        total_buy = 0.0
        total_sell = 0.0
        for sc, groups in stock_trades_map.items():
            # 优先采用单日实际成交；若无单日披露记录（仅有3日累计榜），则采用3日榜成交
            chosen_trades = groups["single"] if groups["single"] else groups["multi"]
            # 对同一标的，取各记录的最大买入和最大卖出，防御同日多规则但存在细微金额差异的数据波动
            max_buy = max((t["buy"] for t in chosen_trades.values()), default=0.0)
            max_sell = max((t["sell"] for t in chosen_trades.values()), default=0.0)
            total_buy += max_buy
            total_sell += max_sell
        # 汇总 & 分页
        total_net = total_buy - total_sell
        total = len(detail_rows)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = detail_rows[start:end]
        # 格式化净额：0 值时不带正负号
        net_val_round = round(total_net / YUAN_TO_QIANWAN, 2)
        if net_val_round > 0:
            net_str = f"+{net_val_round:.2f}千万"
        elif net_val_round < 0:
            net_str = f"{net_val_round:.2f}千万"
        else:
            net_str = "0.00千万"
        return {
            "status": ("degraded" if raw_records else "error") if dashboard_cache.get(marker) else ("ready" if raw_records else "no_data"),
            "summary": {
                "buy": f"{total_buy / YUAN_TO_QIANWAN:.2f}千万",
                "sell": f"{total_sell / YUAN_TO_QIANWAN:.2f}千万",
                "net": net_str,
            },
            "list": paginated,
            "total": total,
        }
    # ── 游资统计 ────────────────────────────────────────────
    async def _ensure_days_data(self, base_date: str, days: int, yyb_code: Optional[str] = None) -> List[str]:
        """核心闭环逻辑：按需拉取，确保多日数据入库（带总体时间预算防止冷查询拖死）"""
        dates = self._get_trade_dates_list(base_date, days)
        try:
            async with asyncio.timeout(25.0):
                for d in dates:
                    await self.get_hot_money_list(d, force_refresh=False)
                    if yyb_code:
                        await self.get_hot_money_detail(d, yyb_code, page=1, page_size=10, force_refresh=False)
        except TimeoutError:
            logger.warning("游资统计多日补齐超出总预算(25s)，将仅基于已落库数据聚合: base_date=%s, days=%s", base_date, days)
        return dates
    def _get_trade_dates_list(self, base_date: str, days: int) -> List[str]:
        from stock_ai_system.trading_utils import get_recent_trading_days
        return get_recent_trading_days(base_date, days)

    async def get_hot_money_stat_list(self, date: str, days: int = 1) -> List[Dict[str, Any]]:
        """获取游资统计-营业部列表（按日期范围与稳定营业部代码聚合，全程走库）"""
        dates = await self._ensure_days_data(date, days)
        if not dates:
            return []
        from stock_ai_system.db_manager_async import get_async_db
        import json
        import asyncmy

        db = get_async_db()
        agg: Dict[str, Dict[str, Any]] = {}
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                format_strings = ','.join(['%s'] * len(dates))
                query = f"""
                    SELECT yyb_code, yyb_name, buy_amount, sell_amount, net_amount, buy_stocks
                    FROM lhb_yyb_list WHERE trade_date IN ({format_strings})
                """
                await cursor.execute(query, tuple(dates))
                rows = await cursor.fetchall()

        for row in rows:
            name = str(row.get("yyb_name", "") or "").strip()
            yyb_code = str(row.get("yyb_code", "") or "").strip()
            agg_key = yyb_code or name
            if not agg_key:
                continue
            buy = _safe_float(row.get("buy_amount"))
            sell = _safe_float(row.get("sell_amount"))
            net = _safe_float(row.get("net_amount"))
            buy_stocks_raw = str(row.get("buy_stocks", "") or "")
            if agg_key not in agg:
                agg[agg_key] = {
                    "yybCode": yyb_code,
                    "name": name or yyb_code,
                    "buyAmount": 0.0,
                    "sellAmount": 0.0,
                    "netAmount": 0.0,
                    "stockCodes": set(),
                }
            elif name:
                agg[agg_key]["name"] = name
            agg[agg_key]["buyAmount"] += buy
            agg[agg_key]["sellAmount"] += sell
            agg[agg_key]["netAmount"] += net
            if buy_stocks_raw:
                try:
                    stocks = json.loads(buy_stocks_raw)
                    for s in stocks:
                        if isinstance(s, dict) and "code" in s:
                            agg[agg_key]["stockCodes"].add(s["code"])
                except Exception:
                    for part in buy_stocks_raw.replace(",", " ").split():
                        if part.strip():
                            agg[agg_key]["stockCodes"].add(part.strip())

        sorted_items = sorted(agg.items(), key=lambda x: abs(x[1]["netAmount"]), reverse=True)
        result = []
        for idx, (_k, data) in enumerate(sorted_items, start=1):
            net_yi = data["netAmount"] / YUAN_TO_YI
            result.append({
                "id": idx,
                "yybCode": data["yybCode"],
                "name": data["name"],
                "netAmount": f"+{net_yi:.2f}" if net_yi >= 0 else f"{net_yi:.2f}",
                "buyAmount": f"{data['buyAmount'] / YUAN_TO_YI:.2f}",
                "sellAmount": f"{data['sellAmount'] / YUAN_TO_YI:.2f}",
                "stockCount": len(data["stockCodes"]),
            })
        logger.info(f"游资统计列表生成完成，共 {len(result)} 家营业部")
        return result

    async def get_hot_money_stat_stats(self, date: str, days: int, yyb_code: str) -> List[Dict[str, Any]]:
        """获取游资统计-卡片数据（基于本地库多日聚合）"""
        dates = await self._ensure_days_data(date, days, yyb_code)
        from stock_ai_system.db_manager_async import get_async_db
        import json
        import asyncmy
        db = get_async_db()
        total_buy = 0.0
        total_sell = 0.0
        all_codes: Set[str] = set()
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                format_strings = ','.join(['%s'] * len(dates))
                query = f"""
                    SELECT buy_amount, sell_amount
                    FROM lhb_yyb_list
                    WHERE trade_date IN ({format_strings}) AND yyb_code = %s
                """
                params = list(dates) + [yyb_code]
                await cursor.execute(query, tuple(params))
                rows = await cursor.fetchall()
                query_count = f"""
                    SELECT COUNT(DISTINCT stock_code) as cnt
                    FROM lhb_yyb_detail
                    WHERE trade_date IN ({format_strings}) AND yyb_code = %s
                """
                await cursor.execute(query_count, tuple(params))
                count_row = await cursor.fetchone()
                stock_count = count_row['cnt'] if count_row else 0
        for row in rows:
            total_buy += _safe_float(row.get("buy_amount"))
            total_sell += _safe_float(row.get("sell_amount"))
        if total_buy == 0 and total_sell == 0:
            return self._empty_stats()
        net = total_buy - total_sell
        buy_yi = total_buy / YUAN_TO_YI
        sell_yi = total_sell / YUAN_TO_YI
        net_yi = net / YUAN_TO_YI
        return [
            {"title": "总买入", "value": f"{buy_yi:.2f}亿", "color": "var(--el-color-danger)"},
            {"title": "总卖出", "value": f"{sell_yi:.2f}亿", "color": "var(--el-color-success)"},
            {"title": "净额", "value": f"+{net_yi:.2f}亿" if net >= 0 else f"{net_yi:.2f}亿", "color": "var(--el-color-danger)"},
            {"title": "操作股票数", "value": str(stock_count), "color": "var(--el-text-color-primary)"},
        ]
    async def get_hot_money_stat_detail(self, date: str, days: int, yyb_code: str) -> List[Dict[str, Any]]:
        """获取游资统计-板块明细（基于本地明细库跨日累加）"""
        dates = await self._ensure_days_data(date, days, yyb_code)
        from stock_ai_system.db_manager_async import get_async_db
        import asyncmy
        db = get_async_db()
        async with db.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                format_strings = ','.join(['%s'] * len(dates))
                query = f"""
                    SELECT stock_code, MAX(stock_name) as stock_name,
                           SUM(buy_amount) as buy_amount, SUM(sell_amount) as sell_amount
                    FROM lhb_yyb_detail
                    WHERE trade_date IN ({format_strings}) AND yyb_code = %s
                    GROUP BY stock_code
                """
                params = list(dates) + [yyb_code]
                await cursor.execute(query, tuple(params))
                rows = await cursor.fetchall()
        if not rows:
            return []
        concept_map = self._load_concept_map()
        stock_agg: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            stock_code = str(row.get("stock_code", "") or "").strip()
            stock_name = str(row.get("stock_name", "") or "").strip()
            if not stock_code: continue
            buy_amount = _safe_float(row.get("buy_amount"))
            sell_amount = _safe_float(row.get("sell_amount"))
            if buy_amount == 0 and sell_amount == 0: continue
            stock_agg[stock_code] = {
                "code": stock_code,
                "name": stock_name,
                "buyAmount": buy_amount,
                "sellAmount": sell_amount,
            }
        if not stock_agg:
            return []
        # 5. 按板块分组
        sector_map: Dict[str, Dict[str, Any]] = {}
        for code, stock_data in stock_agg.items():
            sector = concept_map.get(code, "其他板块")
            if sector not in sector_map:
                sector_map[sector] = {
                    "buys": [],
                    "sells": [],
                    "totalBuy": 0.0,
                    "totalSell": 0.0,
                }
            entry = {
                "code": stock_data["code"],
                "name": stock_data["name"],
            }
            if stock_data["buyAmount"] > 0:
                buy_yi = stock_data["buyAmount"] / YUAN_TO_YI
                sector_map[sector]["buys"].append({
                    **entry,
                    "amount": f"+{buy_yi:.3f}",
                })
                sector_map[sector]["totalBuy"] += stock_data["buyAmount"]
            if stock_data["sellAmount"] > 0:
                sell_yi = stock_data["sellAmount"] / YUAN_TO_YI
                sector_map[sector]["sells"].append({
                    **entry,
                    "amount": f"-{sell_yi:.3f}",
                })
                sector_map[sector]["totalSell"] += stock_data["sellAmount"]
        # 6. 转换为列表并按净额排序
        result = []
        for sector, data in sector_map.items():
            net = data["totalBuy"] - data["totalSell"]
            net_yi = net / YUAN_TO_YI
            result.append({
                "id": str(len(result) + 1),
                "sector": sector,
                "netAmount": f"+{net_yi:.2f}亿" if net >= 0 else f"{net_yi:.2f}亿",
                "buys": sorted(data["buys"], key=lambda x: float(x["amount"]), reverse=True),
                "sells": sorted(data["sells"], key=lambda x: float(x["amount"])),
            })
        result.sort(key=lambda x: abs(float(x["netAmount"].replace("+", "").replace("亿", ""))), reverse=True)
        for idx, item in enumerate(result):
            item["id"] = str(idx + 1)
        logger.info(f"游资统计明细生成完成，共 {len(result)} 个板块")
        return result
    # ── 辅助方法 ─────────────────────────────────────────────
    @staticmethod

    @staticmethod
    def _calc_date_range(base_date: str, days: int):
        """根据基准日和天数计算 start_date / end_date (YYYYMMDD) - 按 A 股真实交易日历"""
        from stock_ai_system.trading_utils import get_recent_trading_days
        tdays = get_recent_trading_days(base_date, days)
        if not tdays:
            d = base_date.replace("-", "")
            return d, d
        return tdays[0].replace("-", ""), tdays[-1].replace("-", "")

    def _empty_stats() -> List[Dict[str, Any]]:
        return [
            {"title": "总买入", "value": "0亿", "color": "var(--el-color-danger)"},
            {"title": "总卖出", "value": "0亿", "color": "var(--el-color-success)"},
            {"title": "净额", "value": "0亿", "color": "var(--el-color-danger)"},
            {"title": "操作股票数", "value": "0", "color": "var(--el-text-color-primary)"},
        ]
    def _extract_codes_from_buy_stocks(self, buy_stocks: str) -> List[str]:
        """从「买入股票」字段提取股票代码"""
        if not buy_stocks or not isinstance(buy_stocks, str):
            return []
        pattern = re.compile(r"\b(\d{6})\b")
        return pattern.findall(buy_stocks)
    def _load_concept_map(self) -> Dict[str, str]:
        """从文件缓存加载股票代码 → 第一个板块名的映射"""
        concept_map: Dict[str, str] = {}
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            raw = load_concept_map()
            for code, concepts in raw.items():
                if code and concepts and code not in concept_map:
                    concept_map[code] = concepts[0]
            logger.info(f"板块映射加载完成，共 {len(concept_map)} 支股票")
        except Exception as e:
            logger.error(f"加载板块映射失败: {e}")
        return concept_map
