"""
龙虎榜营业部 (LHB YYB) 服务
"""
import os
import sys
import math
import re
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Set

import akshare as ak
import pandas as pd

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

    def __init__(self):
        try:
            from stock_ai_system.db_manager import DatabaseManager
            self.db_manager = DatabaseManager()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用，板块映射将不可用")

    # ── 营业部列表 ──────────────────────────────────────────

    async def get_hot_money_list(self, date: str, keyword: Optional[str] = None, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取龙虎榜热门营业部列表"""
        ak_date = date.replace("-", "")
        logger.info("date: %s, keyword: %s", ak_date, keyword)

        from stock_ai_system.get_lhb_yyb import get_yyb_list_from_db_async, save_yyb_list_to_db_async
        import asyncio

        raw_records = []
        if not force_refresh:
            db_records = await get_yyb_list_from_db_async(date, keyword)
            if db_records:
                return self._format_list(db_records)

        try:
            df = await asyncio.to_thread(ak.stock_lhb_hyyyb_em, start_date=ak_date, end_date=ak_date)
        except Exception as e:
            if isinstance(e, TypeError) and "'NoneType' object is not subscriptable" in str(e):
                logger.info(f"AkShare 未找到 {date} 的营业部数据 (非交易日或暂无数据)")
            else:
                logger.error(f"AkShare stock_lhb_hyyyb_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回 {date} 的营业部数据")
            return []

        raw_records = df.to_dict(orient="records")
        for r in raw_records:
            r["trade_date"] = date
            
        await save_yyb_list_to_db_async(raw_records)

        # 关键词过滤（AkShare 返回后本地过滤，替代 DB 层 WHERE LIKE）
        if keyword:
            filtered = []
            for item in raw_records:
                name = str(item.get("营业部名称", "") or "")
                if keyword in name:
                    filtered.append(item)
            raw_records = filtered

        return self._format_list(raw_records)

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

    async def get_hot_money_detail(
        self, date: str, yyb_code: str, page: int = 1, page_size: int = 10, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """获取指定营业部买卖明细"""
        logger.info(f"获取营业部明细: date={date}, yyb_code={yyb_code}")

        from stock_ai_system.get_lhb_yyb import get_yyb_detail_from_db_async, save_yyb_detail_to_db_async
        import asyncio

        raw_records = []
        if not force_refresh:
            db_records = await get_yyb_detail_from_db_async(date, yyb_code)
            if db_records:
                raw_records = db_records

        if not raw_records:
            # 1. 从 AkShare 获取明细数据
            try:
                df = await asyncio.to_thread(ak.stock_lhb_yyb_detail_em, symbol=yyb_code)
            except Exception as e:
                if isinstance(e, TypeError) and "'NoneType' object is not subscriptable" in str(e):
                    logger.info(f"AkShare 未找到营业部 [{yyb_code}] 的明细数据")
                else:
                    logger.error(f"AkShare stock_lhb_yyb_detail_em 调用失败: {e}")
                df = None

            if df is not None and not df.empty:
                raw_records = df.to_dict(orient="records")
                for r in raw_records:
                    # 保留原有的交易日期，只补充营业部代码
                    r["yyb_code"] = yyb_code
                
                await save_yyb_detail_to_db_async(raw_records)

        # 这里我们需要只过滤出选中日期（date）当天的明细返回给前端
        # 因为无论从 DB 还是 AKShare 获取，都可能含有该营业部的其它历史交易（如果全量返回了的话）
        # 从 DB 获取时已经是精确 WHERE trade_date = %s，但过滤一下更安全
        filtered_records = []
        target_date_str = date.replace("-", "")
        for r in raw_records:
            r_date = str(r.get("trade_date") or r.get("交易日期") or "").replace("-", "")
            if r_date == target_date_str:
                filtered_records.append(r)
        
        raw_records = filtered_records

        if not raw_records:
            logger.warning(f"营业部 [{yyb_code}] 在 {date} 无明细数据")
            return {
                "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                "list": [],
                "total": 0,
            }

        # 2. 构建明细行（买入/卖出拆分）
        detail_rows = []
        total_buy = 0.0
        total_sell = 0.0

        for record in raw_records:
            buy_amount = _safe_float(record.get("买入金额") or record.get("buy_amount"))
            sell_amount = _safe_float(record.get("卖出金额") or record.get("sell_amount"))
            stock_code = str(record.get("股票代码") or record.get("stock_code") or "")
            stock_name = str(record.get("股票名称") or record.get("stock_name") or "")
            reason = str(record.get("上榜原因") or record.get("reason") or "")
            yyb_short = str(record.get("营业部简称") or record.get("yyb_short_name") or "")
            change_pct = _safe_float(record.get("涨跌幅") or record.get("change_pct"))

            total_buy += buy_amount
            total_sell += sell_amount

            base = {
                "stockCode": stock_code,
                "stockName": stock_name,
                "limitInfo": reason,
                "department": yyb_short,
                "price": "",
                "change": f"{change_pct:.2f}%",
            }

            if buy_amount > 0:
                detail_rows.append({
                    **base,
                    "type": "买入",
                    "amount": f"{buy_amount / YUAN_TO_QIANWAN:.2f}",
                })
            if sell_amount > 0:
                detail_rows.append({
                    **base,
                    "type": "卖出",
                    "amount": f"{sell_amount / YUAN_TO_QIANWAN:.2f}",
                })

        # 分配 ID
        for i, row in enumerate(detail_rows):
            row["id"] = i + 1

        # 3. 汇总 & 分页
        total_net = total_buy - total_sell
        total = len(detail_rows)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = detail_rows[start:end]

        return {
            "summary": {
                "buy": f"{total_buy / YUAN_TO_QIANWAN:.2f}千万",
                "sell": f"{total_sell / YUAN_TO_QIANWAN:.2f}千万",
                "net": f"+{total_net / YUAN_TO_QIANWAN:.2f}千万" if total_net >= 0 else f"{total_net / YUAN_TO_QIANWAN:.2f}千万",
            },
            "list": paginated,
            "total": total,
        }

    # ── 游资统计 ────────────────────────────────────────────

    async def get_hot_money_stat_list(self, date: str, days: int = 1) -> List[Dict[str, Any]]:
        """获取游资统计-营业部列表（按日期范围聚合）"""
        start_date, end_date = self._calc_date_range(date, days)
        logger.info(f"游资统计列表: {start_date} ~ {end_date}")

        import asyncio
        try:
            df = await asyncio.to_thread(ak.stock_lhb_hyyyb_em, start_date=start_date, end_date=end_date)
        except Exception as e:
            if isinstance(e, TypeError) and "'NoneType' object is not subscriptable" in str(e):
                logger.info(f"AkShare 未找到 {start_date}~{end_date} 的龙虎榜营业部数据")
            else:
                logger.error(f"AkShare stock_lhb_hyyyb_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"{start_date}~{end_date} 无龙虎榜营业部数据")
            return []

        raw_records = df.to_dict(orient="records")

        # 按营业部名称聚合（多天累加）
        agg: Dict[str, Dict[str, Any]] = {}
        for row in raw_records:
            name = str(row.get("营业部名称", "") or "").strip()
            if not name:
                continue
            yyb_code = str(row.get("营业部代码", "") or "").strip()
            buy = _safe_float(row.get("买入总金额"))
            sell = _safe_float(row.get("卖出总金额"))
            net = _safe_float(row.get("总买卖净额"))
            buy_stocks_raw = str(row.get("买入股票", "") or "")

            if name not in agg:
                agg[name] = {
                    "yybCode": yyb_code,
                    "name": name,
                    "buyAmount": 0.0,
                    "sellAmount": 0.0,
                    "netAmount": 0.0,
                    "stockCodes": set(),
                }
            agg[name]["buyAmount"] += buy
            agg[name]["sellAmount"] += sell
            agg[name]["netAmount"] += net
            codes = self._extract_codes_from_buy_stocks(buy_stocks_raw)
            agg[name]["stockCodes"].update(codes)

        # 排序：按净额绝对值降序
        sorted_items = sorted(agg.items(), key=lambda x: abs(x[1]["netAmount"]), reverse=True)

        result = []
        for idx, (name, data) in enumerate(sorted_items, start=1):
            net_yi = data["netAmount"] / YUAN_TO_YI
            result.append({
                "id": idx,
                "yybCode": data["yybCode"],
                "name": name,
                "netAmount": f"+{net_yi:.2f}" if net_yi >= 0 else f"{net_yi:.2f}",
                "buyAmount": f"{data['buyAmount'] / YUAN_TO_YI:.2f}",
                "sellAmount": f"{data['sellAmount'] / YUAN_TO_YI:.2f}",
                "stockCount": len(data["stockCodes"]),
            })

        logger.info(f"游资统计列表生成完成，共 {len(result)} 家营业部")
        return result

    async def get_hot_money_stat_stats(self, date: str, days: int, yyb_code: str) -> List[Dict[str, Any]]:
        """获取游资统计-卡片数据"""
        start_date, end_date = self._calc_date_range(date, days)
        logger.info(f"游资统计卡片: {start_date} ~ {end_date}, yyb_code={yyb_code}")

        import asyncio
        try:
            df = await asyncio.to_thread(ak.stock_lhb_hyyyb_em, start_date=start_date, end_date=end_date)
        except Exception as e:
            logger.error(f"AkShare 调用失败: {e}")
            return self._empty_stats()

        if df is None or df.empty:
            return self._empty_stats()

        # 筛选该营业部的记录
        total_buy = 0.0
        total_sell = 0.0
        all_codes: Set[str] = set()

        for _, row in df.iterrows():
            code = str(row.get("营业部代码", "") or "").strip()
            if code != yyb_code:
                continue
            total_buy += _safe_float(row.get("买入总金额"))
            total_sell += _safe_float(row.get("卖出总金额"))
            buy_stocks_raw = str(row.get("买入股票", "") or "")
            codes = self._extract_codes_from_buy_stocks(buy_stocks_raw)
            all_codes.update(codes)

        net = total_buy - total_sell
        buy_yi = total_buy / YUAN_TO_YI
        sell_yi = total_sell / YUAN_TO_YI
        net_yi = net / YUAN_TO_YI

        return [
            {"title": "总买入", "value": f"{buy_yi:.2f}亿", "color": "var(--el-color-danger)"},
            {"title": "总卖出", "value": f"{sell_yi:.2f}亿", "color": "var(--el-color-success)"},
            {"title": "净额", "value": f"+{net_yi:.2f}亿" if net >= 0 else f"{net_yi:.2f}亿", "color": "var(--el-color-danger)"},
            {"title": "操作股票数", "value": str(len(all_codes)), "color": "var(--el-text-color-primary)"},
        ]

    async def get_hot_money_stat_detail(self, date: str, days: int, yyb_code: str) -> List[Dict[str, Any]]:
        """获取游资统计-板块明细（买入/卖出按板块分组）"""
        start_date, end_date = self._calc_date_range(date, days)
        logger.info(f"游资统计明细: {start_date} ~ {end_date}, yyb_code={yyb_code}")

        # 1. 从 stock_lhb_yyb_detail_em 获取该营业部的买卖明细
        import asyncio
        try:
            df = await asyncio.to_thread(ak.stock_lhb_yyb_detail_em, symbol=yyb_code)
        except Exception as e:
            logger.error(f"AkShare stock_lhb_yyb_detail_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"营业部 [{yyb_code}] 无明细数据")
            return []

        # 2. 加载板块映射
        concept_map = self._load_concept_map()

        # 3. 获取统计周期内该营业部涉及的股票集合（用于过滤历史数据）
        period_stocks = await self._get_period_stock_codes(start_date, end_date, yyb_code)

        # 4. 按 (stock_code, stock_name) 聚合买卖金额
        stock_agg: Dict[str, Dict[str, Any]] = {}
        for _, row in df.iterrows():
            stock_code = str(row.get("股票代码", "") or "").strip()
            stock_name = str(row.get("股票名称", "") or "").strip()
            if not stock_code:
                continue
            # 如果统计周期股票集合不为空，只保留周期内的股票
            if period_stocks and stock_code not in period_stocks:
                continue

            buy_amount = _safe_float(row.get("买入金额"))
            sell_amount = _safe_float(row.get("卖出金额"))

            key = stock_code
            if key not in stock_agg:
                stock_agg[key] = {
                    "code": stock_code,
                    "name": stock_name,
                    "buyAmount": 0.0,
                    "sellAmount": 0.0,
                }
            stock_agg[key]["buyAmount"] += buy_amount
            stock_agg[key]["sellAmount"] += sell_amount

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
    def _calc_date_range(base_date: str, days: int):
        """根据基准日和天数计算 start_date / end_date (YYYYMMDD)"""
        end_dt = datetime.strptime(base_date, "%Y-%m-%d")
        start_dt = end_dt - timedelta(days=days - 1)
        return start_dt.strftime("%Y%m%d"), end_dt.strftime("%Y%m%d")

    @staticmethod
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

    async def _get_period_stock_codes(self, start_date: str, end_date: str, yyb_code: str) -> Set[str]:
        """获取统计周期内该营业部涉及的股票代码集合（用于过滤历史明细）"""
        codes: Set[str] = set()
        import asyncio
        try:
            df = await asyncio.to_thread(ak.stock_lhb_hyyyb_em, start_date=start_date, end_date=end_date)
            if df is None or df.empty:
                return codes
            for _, row in df.iterrows():
                code = str(row.get("营业部代码", "") or "").strip()
                if code != yyb_code:
                    continue
                buy_stocks_raw = str(row.get("买入股票", "") or "")
                codes.update(self._extract_codes_from_buy_stocks(buy_stocks_raw))
        except Exception as e:
            logger.error(f"获取周期股票失败: {e}")
        return codes
