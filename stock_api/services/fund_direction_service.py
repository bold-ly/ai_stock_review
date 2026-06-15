"""
游资板块方向 (Fund Direction) 服务层
核心逻辑：AkShare 龙虎榜数据 + 本地 stock_concept_map 联查 → 板块聚合
"""
import sys
import os
import math
import re
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Set

import akshare as ak
import pandas as pd

# 数据库访问路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager import DatabaseManager
from stock_ai_system.db_manager_async import get_async_db
import asyncmy

logger = logging.getLogger(__name__)

YUAN_TO_WAN = 10_000.0          # 元 → 万元
WAN_TO_YI = 10_000.0            # 万元 → 亿元


def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为浮点数，处理 NaN/None/空值"""
    if val is None:
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


class FundDirectionService:
    """游资板块方向服务"""

    def __init__(self):
        try:
            self.db_manager = DatabaseManager()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用，概念映射将为空")
        self._stock_name_to_code: Optional[Dict[str, str]] = None

    def _load_stock_name_map(self) -> Dict[str, str]:
        """加载 A 股全量 股票名称→代码 映射（缓存，只加载一次）"""
        if self._stock_name_to_code is not None:
            return self._stock_name_to_code
        try:
            df = ak.stock_info_a_code_name()
            if df is not None and not df.empty:
                self._stock_name_to_code = {}
                for _, row in df.iterrows():
                    code = str(row.get("code", "") or "").strip()
                    name = str(row.get("name", "") or "").strip()
                    if code and name:
                        self._stock_name_to_code[name] = code
                logger.info(f"股票名称→代码映射加载完成，共 {len(self._stock_name_to_code)} 支")
            else:
                self._stock_name_to_code = {}
        except Exception as e:
            logger.error(f"加载股票名称映射失败: {e}")
            self._stock_name_to_code = {}
        return self._stock_name_to_code

    # ── 白名单 ──────────────────────────────────────────────

    def _get_trader_whitelist(self) -> Set[str]:
        """
        获取近一月活跃游资白名单（排除"机构专用"）
        返回：营业部名称集合
        """
        try:
            df = ak.stock_lhb_traderstatistic_em(symbol="近一月")
        except Exception as e:
            logger.error(f"AkShare stock_lhb_traderstatistic_em 调用失败: {e}")
            return set()

        if df is None or df.empty:
            logger.warning("营业部统计接口返回空数据")
            return set()

        names = set()
        for _, row in df.iterrows():
            name = str(row.get("营业部名称", "") or "").strip()
            if not name or "机构专用" in name:
                continue
            names.add(name)
        logger.info(f"游资白名单构建完成，共 {len(names)} 家（已排除机构专用）")
        return names

    # ── 概念映射 ────────────────────────────────────────────

    def _load_concept_map(self) -> Dict[str, List[str]]:
        """
        从文件缓存加载股票代码 → 概念板块名称列表 的映射
        返回：{code: [concept_name, ...]}
        """
        concept_map: Dict[str, List[str]] = {}
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            raw = load_concept_map()
            for code, concepts in raw.items():
                code = str(code).strip()
                if not code or not concepts:
                    continue
                concept_map[code] = list(concepts)

            logger.info(f"概念映射加载完成，共 {len(concept_map)} 支股票有板块标签")
        except Exception as e:
            logger.error(f"加载概念映射失败: {e}")

        return concept_map

    # ── 股票代码提取 ────────────────────────────────────────

    def _extract_codes_from_buy_stocks(self, buy_stocks: str) -> List[str]:
        """
        从「买入股票」字段中提取股票代码列表
        支持两种格式：
          格式A: "000001(平安银行),600000(浦发银行)" — 含 6 位代码
          格式B: "莲花控股 万通发展 金开新能" — 纯中文名称，空格分隔
        返回代码列表，如 ["000001", "600000"]
        """
        if not buy_stocks or not isinstance(buy_stocks, str):
            return []

        # 策略1：提取 6 位数字代码
        code_pattern = re.compile(r"\b(\d{6})\b")
        matches = code_pattern.findall(buy_stocks)
        if matches:
            return matches

        # 策略2：纯中文名称 → 从名称反查代码
        name_map = self._load_stock_name_map()
        # 按空格或逗号分隔
        tokens = re.split(r"[\s,，]+", buy_stocks)
        codes = []
        for token in tokens:
            token = token.strip()
            if not token:
                continue
            code = name_map.get(token)
            if code:
                codes.append(code)
        return codes

    # ── 原始数据获取 ────────────────────────────────────────

    async def _fetch_trader_records(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        从本地 MySQL lhb_yyb_list 中查询指定日期范围的营业部记录
        返回 DataFrame，预期列：
          营业部名称, 上榜日, 买入个股数, 卖出个股数,
          买入总金额, 卖出总金额, 总买卖净额, 买入股票
        """
        logger.info(f"从本地数据库读取游资记录: {start_date} ~ {end_date}")
        query = '''
            SELECT 
                yyb_name AS `营业部名称`,
                trade_date AS `上榜日`,
                buy_stock_count AS `买入个股数`,
                sell_stock_count AS `卖出个股数`,
                buy_amount AS `买入总金额`,
                sell_amount AS `卖出总金额`,
                net_amount AS `总买卖净额`,
                buy_stocks AS `买入股票`
            FROM lhb_yyb_list
            WHERE trade_date >= %s AND trade_date <= %s
        '''
        try:
            db = get_async_db()
            async with db.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                    await cur.execute(query, (start_date, end_date))
                    rows = await cur.fetchall()
            
            if not rows:
                logger.warning(f"{start_date}~{end_date} 数据库无龙虎榜营业部数据")
                return pd.DataFrame()
                
            df = pd.DataFrame(rows)
            # 处理 trade_date 成 yyyy-mm-dd 字符串
            df['上榜日'] = df['上榜日'].astype(str)
            logger.info(f"获取到 {len(df)} 条营业部交易记录")
            return df
        except Exception as e:
            logger.error(f"读取数据库游资记录失败: {e}")
            return pd.DataFrame()

    # ── 区块聚合（展开到板块维度） ──────────────────────────

    def _expand_records_to_sectors(
        self,
        records_df: pd.DataFrame,
        concept_map: Dict[str, List[str]],
        whitelist: Set[str],
    ) -> pd.DataFrame:
        """
        将营业部交易记录展开到板块维度：
        - 从「买入股票」提取股票代码
        - 通过 concept_map 映射到板块
        - 一对多展开：一个营业部涉及多支股票时展开到多个板块
        - 按 (concept_name, 营业部名称, 上榜日) 聚合后将金额累加
        """
        if records_df.empty or not concept_map:
            return pd.DataFrame()

        # 诊断：打印 DataFrame 列名和前3条买入股票样本
        logger.info(f"[诊断] DataFrame 列名: {list(records_df.columns)}")
        sample_buy_stocks = records_df.head(3).get("买入股票", pd.Series(dtype=object))
        logger.info(f"[诊断] 买入股票 前3条样本: {list(sample_buy_stocks)}")
        logger.info(f"[诊断] 白名单大小: {len(whitelist)}")

        total_rows = 0
        whitelist_pass = 0
        code_extracted = 0
        concept_matched = 0

        expanded_rows = []
        for _, row in records_df.iterrows():
            total_rows += 1
            yyb_name = str(row.get("营业部名称", "") or "").strip()
            if not yyb_name:
                continue
            if whitelist and yyb_name not in whitelist:
                continue
            whitelist_pass += 1

            buy_stocks_raw = str(row.get("买入股票", "") or "")
            buy_amount = _safe_float(row.get("买入总金额"))
            sell_amount = _safe_float(row.get("卖出总金额"))
            net_amount = _safe_float(row.get("总买卖净额"))

            codes = self._extract_codes_from_buy_stocks(buy_stocks_raw)
            code_extracted += len(codes)

            for code in codes:
                concepts = concept_map.get(code, [])
                if not concepts:
                    continue
                concept_matched += 1
                for concept in concepts:
                    expanded_rows.append({
                        "营业部名称": yyb_name,
                        "concept_name": concept,
                        "buy_amount": buy_amount,
                        "sell_amount": sell_amount,
                        "net_amount": net_amount,
                    })

        logger.info(
            f"[诊断] 总行数: {total_rows}, 白名单通过: {whitelist_pass}, "
            f"提取代码总数: {code_extracted}, 匹配到板块的次数: {concept_matched}"
        )

        if not expanded_rows:
            logger.warning("展开后无匹配板块的记录")
            return pd.DataFrame()

        expanded_df = pd.DataFrame(expanded_rows)

        # 按 (concept_name, 营业部名称) 聚合：同一营业部在同一板块下合并金额
        agg_df = expanded_df.groupby(["concept_name", "营业部名称"], as_index=False).agg({
            "buy_amount": "sum",
            "sell_amount": "sum",
            "net_amount": "sum",
        })

        logger.info(
            f"展开后共 {len(agg_df)} 条记录，"
            f"涉及 {agg_df['concept_name'].nunique()} 个板块，"
            f"{agg_df['营业部名称'].nunique()} 家营业部"
        )
        return agg_df

    # ── 公开方法一：顶部卡片统计 ────────────────────────────

    async def get_stats(self, base_date: str, days: int) -> List[Dict[str, Any]]:
        """
        获取顶部四卡片数据
        返回：4 个元素列表，分别对应 统计天数 / 涉及模块 / 参与游资 / 总净额
        """
        start_date, end_date = self._calc_date_range(base_date, days)

        records_df = await self._fetch_trader_records(start_date, end_date)
        concept_map = self._load_concept_map()
        whitelist = self._get_trader_whitelist()

        expanded_df = self._expand_records_to_sectors(records_df, concept_map, whitelist)

        if expanded_df.empty:
            return [
                {"title": "统计天数", "value": f"{days} 天", "desc": f"{start_date} ~ {end_date}"},
                {"title": "涉及模块", "value": "0 个", "desc": "暂无数据"},
                {"title": "参与游资", "value": "0 家", "desc": "暂无数据"},
                {"title": "总净额", "value": "0 亿", "desc": "暂无数据"},
            ]

        sector_count = expanded_df["concept_name"].nunique()
        trader_count = expanded_df["营业部名称"].nunique()
        total_net_yi = expanded_df["net_amount"].sum() / YUAN_TO_WAN / WAN_TO_YI

        net_str = f"+{total_net_yi:.2f} 亿" if total_net_yi >= 0 else f"{total_net_yi:.2f} 亿"

        return [
            {"title": "统计天数", "value": f"{days} 天", "desc": f"{start_date} ~ {end_date}"},
            {"title": "涉及模块", "value": f"{sector_count} 个", "desc": f"统计周期内活跃板块"},
            {"title": "参与游资", "value": f"{trader_count} 家", "desc": f"近{days}日活跃游资"},
            {"title": "总净额", "value": net_str, "desc": "游资净买卖合计(亿)"},
        ]

    # ── 公开方法二：板块列表 ────────────────────────────────

    async def get_sectors(self, base_date: str, days: int) -> List[Dict[str, Any]]:
        """
        获取左侧板块统计列表
        按板块聚合：买卖营业部去重计数、净买入游资数、净流入占比、净额
        """
        start_date, end_date = self._calc_date_range(base_date, days)

        records_df = await self._fetch_trader_records(start_date, end_date)
        concept_map = self._load_concept_map()
        whitelist = self._get_trader_whitelist()

        expanded_df = self._expand_records_to_sectors(records_df, concept_map, whitelist)

        if expanded_df.empty:
            return []

        sector_groups = expanded_df.groupby("concept_name")

        results = []
        for name, group in sector_groups:
            buy_traders = group[group["buy_amount"] > 0]["营业部名称"].nunique()
            sell_traders = group[group["sell_amount"] > 0]["营业部名称"].nunique()
            total_traders = group["营业部名称"].nunique()

            # 净买入游资家数 = 净额>0的营业部 - 净额<0的营业部
            net_buy_count = int((group["net_amount"] > 0).sum()) - int((group["net_amount"] < 0).sum())

            total_net = group["net_amount"].sum()
            net_wan = total_net / YUAN_TO_WAN

            # 净流入占比 = 净买入游资数 / 总营业部数
            ratio = (net_buy_count / total_traders * 100) if total_traders > 0 else 0.0

            results.append({
                "sectorName": name,
                "buyCount": int(buy_traders),
                "sellCount": int(sell_traders),
                "totalCount": int(total_traders),
                "netBuyCount": net_buy_count,
                "netFlowRatio": f"{ratio:.1f}%",
                "netAmount": round(net_wan, 2),
            })

        # 按净额绝对值降序
        results.sort(key=lambda x: abs(x["netAmount"]), reverse=True)
        logger.info(f"板块列表生成完成，共 {len(results)} 个板块")
        return results

    # ── 公开方法三：板块详情 ────────────────────────────────

    async def get_sector_detail(self, base_date: str, days: int, sector: str) -> Dict[str, Any]:
        """
        获取某个板块的右侧详情信息：
        - 包含：统计汇总(该板块涉及多少次买卖、净额等)
        - 相关游资列表(按净额降序)
        """
        start_date, end_date = self._calc_date_range(base_date, days)

        records_df = await self._fetch_trader_records(start_date, end_date)
        concept_map = self._load_concept_map()
        whitelist = self._get_trader_whitelist()

        expanded_df = self._expand_records_to_sectors(records_df, concept_map, whitelist)

        empty_result = {
            "summary": {
                "hotMoneyCount": 0,
                "stockCount": 0,
                "totalBuy": 0.0,
                "totalSell": 0.0,
                "netAmount": 0.0,
                "buyRatio": "0.0%",
                "sellRatio": "0.0%",
            },
            "list": [],
        }

        if expanded_df.empty:
            return empty_result

        sector_df = expanded_df[expanded_df["concept_name"] == sector]
        if sector_df.empty:
            logger.warning(f"未找到板块 '{sector}' 的交易记录")
            return empty_result

        # 汇总计算
        total_buy = sector_df["buy_amount"].sum()
        total_sell = sector_df["sell_amount"].sum()
        total_net = sector_df["net_amount"].sum()
        total_all = total_buy + total_sell

        buy_ratio = (total_buy / total_all * 100) if total_all > 0 else 0.0
        sell_ratio = (total_sell / total_all * 100) if total_all > 0 else 0.0

        summary = {
            "hotMoneyCount": int(sector_df["营业部名称"].nunique()),
            "stockCount": 0,  # 需要回溯原始记录计算股票数
            "totalBuy": round(total_buy / YUAN_TO_WAN, 2),
            "totalSell": round(total_sell / YUAN_TO_WAN, 2),
            "netAmount": round(total_net / YUAN_TO_WAN, 2),
            "buyRatio": f"{buy_ratio:.1f}%",
            "sellRatio": f"{sell_ratio:.1f}%",
        }

        # 计算涉及股票数：回溯 original records_df，找出该板块下营业部的买入股票
        stock_count = self._count_stocks_for_sector(records_df, concept_map, whitelist, sector)
        summary["stockCount"] = stock_count

        # 按营业部聚合：游资明细列表
        trader_df = sector_df.groupby("营业部名称", as_index=False).agg({
            "buy_amount": "sum",
            "sell_amount": "sum",
            "net_amount": "sum",
        })

        detail_list = []
        for _, row in trader_df.iterrows():
            detail_list.append({
                "hotMoneyName": str(row["营业部名称"]),
                "buyAmount": round(_safe_float(row["buy_amount"]) / YUAN_TO_WAN, 2),
                "sellAmount": round(_safe_float(row["sell_amount"]) / YUAN_TO_WAN, 2),
                "netAmount": round(_safe_float(row["net_amount"]) / YUAN_TO_WAN, 2),
                "stockCount": 0,  # 下面补充
            })

        # 补充各游资操作股票数
        self._fill_stock_counts(detail_list, records_df, concept_map, whitelist, sector)

        # 按净额绝对值降序
        detail_list.sort(key=lambda x: abs(x["netAmount"]), reverse=True)

        return {"summary": summary, "list": detail_list}

    # ── 辅助方法 ─────────────────────────────────────────────

    @staticmethod
    def _calc_date_range(base_date: str, days: int):
        """根据基准日和天数计算 start_date / end_date (YYYYMMDD)"""
        end_dt = datetime.strptime(base_date, "%Y-%m-%d")
        start_dt = end_dt - timedelta(days=days - 1)
        return start_dt.strftime("%Y%m%d"), end_dt.strftime("%Y%m%d")

    def _count_stocks_for_sector(
        self,
        records_df: pd.DataFrame,
        concept_map: Dict[str, List[str]],
        whitelist: Set[str],
        sector: str,
    ) -> int:
        """统计指定板块下涉及的股票数量"""
        stocks = set()
        for _, row in records_df.iterrows():
            yyb_name = str(row.get("营业部名称", "") or "").strip()
            if whitelist and yyb_name not in whitelist:
                continue
            buy_stocks_raw = str(row.get("买入股票", "") or "")
            codes = self._extract_codes_from_buy_stocks(buy_stocks_raw)
            for code in codes:
                concepts = concept_map.get(code, [])
                if sector in concepts:
                    stocks.add(code)
        return len(stocks)

    def _fill_stock_counts(
        self,
        detail_list: List[Dict[str, Any]],
        records_df: pd.DataFrame,
        concept_map: Dict[str, List[str]],
        whitelist: Set[str],
        sector: str,
    ):
        """为每个游资补充操作股票数"""
        trader_stocks: Dict[str, Set[str]] = {}
        for item in detail_list:
            trader_stocks[item["hotMoneyName"]] = set()

        for _, row in records_df.iterrows():
            yyb_name = str(row.get("营业部名称", "") or "").strip()
            if whitelist and yyb_name not in whitelist:
                continue
            if yyb_name not in trader_stocks:
                continue
            buy_stocks_raw = str(row.get("买入股票", "") or "")
            codes = self._extract_codes_from_buy_stocks(buy_stocks_raw)
            for code in codes:
                concepts = concept_map.get(code, [])
                if sector in concepts:
                    trader_stocks[yyb_name].add(code)

        for item in detail_list:
            item["stockCount"] = len(trader_stocks.get(item["hotMoneyName"], set()))