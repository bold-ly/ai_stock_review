"""
龙虎榜营业部 (LHB YYB) 服务
"""
import os
import sys
import math
import logging
from typing import Optional, List, Dict, Any

import akshare as ak

logger = logging.getLogger(__name__)

YUAN_TO_QIANWAN = 10_000_000  # 1千万 = 10,000,000 元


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

    # ── 营业部列表 ──────────────────────────────────────────

    def get_hot_money_list(self, date: str, keyword: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取龙虎榜热门营业部列表（直接调 AkShare，不经过数据库）"""
        ak_date = date.replace("-", "")
        logger.info("date: %s, keyword: %s", ak_date, keyword)

        try:
            df = ak.stock_lhb_hyyyb_em(start_date=ak_date, end_date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_lhb_hyyyb_em 调用失败: {e}")
            return []

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回 {date} 的营业部数据")
            return []

        raw_records = df.to_dict(orient="records")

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

    def get_hot_money_detail(
        self, date: str, yyb_code: str, page: int = 1, page_size: int = 10
    ) -> Dict[str, Any]:
        """获取指定营业部当日买卖明细（直接调 AkShare，不经过数据库）"""
        logger.info(f"获取营业部明细: date={date}, yyb_code={yyb_code}")

        # 1. 从 AkShare 获取明细数据
        try:
            df = ak.stock_lhb_yyb_detail_em(symbol=yyb_code)
        except Exception as e:
            logger.error(f"AkShare stock_lhb_yyb_detail_em 调用失败: {e}")
            return {
                "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                "list": [],
                "total": 0,
            }

        if df is None or df.empty:
            logger.warning(f"AkShare 未返回营业部 [{yyb_code}] 的明细数据")
            return {
                "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                "list": [],
                "total": 0,
            }

        raw_records = df.to_dict(orient="records")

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
