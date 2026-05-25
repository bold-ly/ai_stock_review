"""
龙虎榜营业部 (LHB YYB) 服务
"""
import os
import sys
import logging
from typing import Optional, List, Dict, Any

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from get_lhb_yyb import (
    save_yyb_list_to_db,
    get_yyb_list_from_db,
    get_yyb_code_by_name,
    save_yyb_detail_to_db,
    get_yyb_detail_from_db,
    get_close_price_from_lhb,
)

import akshare as ak

logger = logging.getLogger(__name__)

YUAN_TO_QIANWAN = 10_000_000  # 1千万 = 10,000,000 元


class LhbYybService:
    """龙虎榜营业部服务"""

    def __init__(self):
        try:
            from db_manager import DatabaseManager
            self.db_manager = DatabaseManager()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用")

    # ── 营业部列表 ──────────────────────────────────────────

    def get_hot_money_list(self, date: str, keyword: Optional[str] = None) -> List[Dict[str, Any]]:


        """获取龙虎榜热门营业部列表"""
        ak_date = date.replace("-", "")
        logging.info("date: %s,keyword: %s", ak_date, keyword)

        # 1. 先查数据库
        records = get_yyb_list_from_db(date, keyword)
        if records:
            return self._format_list(records)

        # 2. 数据库为空，从 AkShare 获取
        logger.info(f"数据库无 {date} 的营业部数据，从 AkShare 拉取")
        try:
            df = ak.stock_lhb_hyyyb_em(start_date=ak_date, end_date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_lhb_hyyyb_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回 {date} 的营业部数据")
            return []

        raw_records = df.to_dict(orient="records")
        save_yyb_list_to_db(raw_records)

        # 3. 重新查数据库
        records = get_yyb_list_from_db(date, keyword)
        if records:
            return self._format_list(records)

        logger.warning(f"营业部列表数据库回查为空，直接返回 AkShare 源数据: date={date}")
        return self._format_list(raw_records)

    def _format_list(self, records: List[Dict]) -> List[Dict[str, Any]]:
        """将数据库记录格式化为前端列表格式"""
        result = []
        for index, row in enumerate(records, start=1):
            net = float(row.get("net_amount") or row.get("总买卖净额") or row.get("净额") or 0)
            buy = float(row.get("buy_amount") or row.get("买入总金额") or 0)
            sell = float(row.get("sell_amount") or row.get("卖出总金额") or 0)
            result.append({
                "id": row.get("id") or index,
                "name": row.get("yyb_name") or row.get("营业部名称") or "",
                "netBuy": f"+{net / YUAN_TO_QIANWAN:.2f}" if net >= 0 else f"{net / YUAN_TO_QIANWAN:.2f}",
                "buyAmount": f"{buy / YUAN_TO_QIANWAN:.2f}",
                "sellAmount": f"{sell / YUAN_TO_QIANWAN:.2f}",
            })
        return result

    # ── 营业部明细 ──────────────────────────────────────────

    def get_hot_money_detail(
        self, date: str, name: str, page: int = 1, page_size: int = 10
    ) -> Dict[str, Any]:
        """获取指定营业部当日买卖明细"""
        ak_date = date.replace("-", "")

        # 1. 解析营业部名称 → 代码
        yyb_code = get_yyb_code_by_name(date, name)
        if not yyb_code:
            logger.info(f"数据库中未找到营业部 [{name}]，尝试从 AkShare 拉取列表")
            try:
                df = ak.stock_lhb_hyyyb_em(start_date=ak_date, end_date=ak_date)
                if df is not None and not df.empty:
                    save_yyb_list_to_db(df.to_dict(orient="records"))
                    yyb_code = get_yyb_code_by_name(date, name)
            except Exception as e:
                logger.error(f"AkShare stock_lhb_hyyyb_em 调用失败: {e}")

        if not yyb_code:
            logger.warning(f"未找到营业部代码，返回空明细: date={date}, name={name}")
            return {
                "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                "list": [],
                "total": 0,
            }

        # 2. 获取明细数据
        records = get_yyb_detail_from_db(date, yyb_code)
        if not records:
            logger.info(f"数据库无营业部 [{name}] 的明细，从 AkShare 拉取")
            try:
                df = ak.stock_lhb_yyb_detail_em(symbol=yyb_code)
                if df is not None and not df.empty:
                    save_yyb_detail_to_db(df.to_dict(orient="records"))
                    records = get_yyb_detail_from_db(date, yyb_code)
                else:
                    records = []
            except Exception as e:
                logger.error(f"AkShare stock_lhb_yyb_detail_em 调用失败: {e}")
                records = []

        if not records:
            return {
                "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                "list": [],
                "total": 0,
            }

        # 3. 构建明细行（买入/卖出拆分）
        detail_rows = []
        total_buy = 0.0
        total_sell = 0.0

        for record in records:
            buy_amount = float(record.get("buy_amount") or 0)
            sell_amount = float(record.get("sell_amount") or 0)
            stock_code = str(record.get("stock_code", ""))

            total_buy += buy_amount
            total_sell += sell_amount

            close_price = get_close_price_from_lhb(date, stock_code)
            change_pct = float(record.get("change_pct") or 0)

            base = {
                "stockCode": stock_code,
                "stockName": str(record.get("stock_name", "")),
                "limitInfo": str(record.get("reason") or ""),
                "department": str(record.get("yyb_short_name") or record.get("yyb_name") or ""),
                "price": close_price,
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

        # 按净额排序（买入优先，卖出在后）
        # 买入行天然在前，保持 AkShare 原始顺序即可

        # 分配 ID
        for i, row in enumerate(detail_rows):
            row["id"] = i + 1

        # 4. 汇总 & 分页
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
