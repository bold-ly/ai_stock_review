"""
多题材连板晋级分析看板 — 题材强度排名、区间趋势、当前题材摘要、分布/封板时间图数据
"""
import asyncio
import logging
import sys
import os
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional, Tuple

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from core.concept_display_filter import (
    FALLBACK_UNCLASSIFIED,
    PROMOTION_BOARD_FIXED_THEMES,
    filter_theme_echelon_concepts,
    is_displayable_theme_concept,
)
from services.theme_echelon_service import ThemeEchelonService, _format_time, _safe_float, _safe_int

logger = logging.getLogger(__name__)

METRIC_LABELS = ["涨停家数", "板块涨幅", "龙头连板", "热度天数"]


class ThemePromotionBoardService:
    def __init__(self):
        self._echelon = ThemeEchelonService()

    @property
    def db(self):
        from stock_ai_system.db_manager_async import get_async_db
        return get_async_db()

    async def get_dashboard(self, trade_date: str, days: int = 10) -> Dict[str, Any]:
        days = max(1, min(int(days or 10), 60))
        date_list = await self._resolve_trade_dates(days, trade_date)
        if not date_list:
            date_list = [trade_date]

        # 并发获取所有日期的排名数据（取代原来的串行循环）
        async def _fetch_one(dt: str):
            return dt, await self._build_rankings_for_date(dt)

        results = await asyncio.gather(
            *[_fetch_one(dt) for dt in date_list],
            return_exceptions=True,
        )
        daily_rankings: Dict[str, List[Dict[str, Any]]] = {}
        for r in results:
            if isinstance(r, Exception):
                logger.warning(f"并发获取排名数据失败: {r}")
                continue
            dt, rankings_for_dt = r
            daily_rankings[dt] = rankings_for_dt

        end_date = date_list[-1]
        rankings = daily_rankings.get(end_date, [])
        trend = self._build_trend(date_list, daily_rankings)
        rank_map = {r["themeName"]: r for r in rankings}
        bubble_data = [
            {
                "name": r["themeName"],
                "x": r["limitUpCount"],
                "y": r["leaderBoards"],
                "size": max(r["intensityScore"], 8),
                "score": r["intensityScore"],
            }
            for r in rankings
        ]

        daily_rankings_slim = self._slim_daily_rankings(daily_rankings)

        # ── 新增：前端完整数据接口 ──
        top_ranking = rankings[0] if rankings else None
        market_sentiment = await self._build_market_sentiment(end_date)
        today_hot = await self._build_today_hot(end_date, rankings)
        theme_ranking_list = [
            {"rank": r["rank"], "name": r["themeName"], "score": r["intensityScore"], "details": r["summary"]}
            for r in rankings
        ]

        # 拉取资金流向数据（涨停池中所有个股）
        all_codes = []
        if top_ranking:
            all_codes = [s.get("code", "") for s in top_ranking.get("stocks", [])]
        fund_flow_map = await self._get_fund_flow_map(all_codes) if all_codes else {}

        current_theme = self._build_current_theme(top_ranking, fund_flow_map) if top_ranking else None
        echelon_data = self._build_echelon(top_ranking, fund_flow_map, market_sentiment) if top_ranking else []

        # 盘口关键指标（取龙头股 + 资金流向）
        leader_stock = (top_ranking.get("stocks", []) or [None])[0] if top_ranking else None
        leader_fund = fund_flow_map.get(leader_stock.get("code", "")) if leader_stock else None
        metrics = self._build_metrics(leader_stock, leader_fund) if leader_stock else []

        # Phase C: 评分体系
        promotion_score = self._calc_promotion_score(leader_stock, market_sentiment, top_ranking, leader_fund) if leader_stock else None
        radar = self._build_radar(promotion_score)
        comparison = self._build_comparison(
            top_ranking.get("stocks", []), market_sentiment, top_ranking, fund_flow_map
        ) if top_ranking else []
        suggestion = self._build_suggestion(promotion_score, leader_stock) if leader_stock else None

        # 给 rankingsRaw 中的 stocks 附加 score/metrics/radarData（供前端主题切换）
        for r in rankings:
            for s in r.get("stocks", []):
                ff = fund_flow_map.get(s.get("code", ""), {})
                s["_score"] = self._calc_promotion_score(s, market_sentiment, r, ff)
                s["_metrics"] = self._build_metrics(s, ff)
                s_radar = self._build_radar(s["_score"])
                s["_radarData"] = s_radar["data"] if s_radar else []

        return {
            # 原有字段
            "tradeDate": end_date,
            "days": days,
            "dateRange": {"start": date_list[0], "end": end_date},
            "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "fixedThemes": list(PROMOTION_BOARD_FIXED_THEMES),
            "rankings": rankings,
            "stackedRanking": self._build_stacked_ranking_fixed(rank_map),
            "metricHeatmap": self._build_metric_heatmap_fixed(rank_map),
            "bubbleData": bubble_data,
            "trend": trend,
            "dailyRankings": daily_rankings_slim,
            "totalThemes": len(rankings),
            # 新增：前端完整数据块
            "marketSentiment": market_sentiment,
            "todayHot": today_hot,
            "themeRanking": theme_ranking_list,
            "currentTheme": current_theme,
            "distribution": bubble_data,
            "timeline": top_ranking["sealTimeline"] if top_ranking else [],
            "echelon": echelon_data,
            "radar": radar,           # Phase C: 雷达图
            "metrics": metrics,      # Phase B: 盘口关键指标
            "score": promotion_score,  # Phase C: 个股晋级评分
            "comparison": comparison,  # Phase C: 同题材对比
            "suggestion": suggestion,  # Phase C: 操作建议
            "rankingsRaw": rankings,    # 原始 rankings（含 stocks/roles/sealTimeline，供前端主题切换）
        }

    # ── 新增构建方法 ───────────────────────────────────────────

    async def _build_market_sentiment(self, trade_date: str) -> dict:
        """从涨停/跌停/炸板池计算全市场情绪（仅读本地 DB，不发起外部请求）"""
        try:
            # 涨停池（已有 zt_pool 表）
            zt_rows = await self._echelon._get_zt_pool_from_db(trade_date)
            limit_up = len(zt_rows) if zt_rows else 0

            # 跌停池 — 读 dt_pool 表（由 scheduler _job_dt_pool_refresh 维护）
            limit_down = 0
            try:
                from services.sh_index_service import sh_index_service
                dt_rows = await sh_index_service._get_dt_pool_from_db(trade_date)
                limit_down = len(dt_rows) if dt_rows else 0
            except Exception:
                pass

            # 炸板池 — 读 zb_pool 表（由 scheduler _job_zb_pool_refresh 维护）
            bomb_count = 0
            try:
                from services.sh_index_service import sh_index_service
                zb_rows = await sh_index_service._get_zb_pool_from_db(trade_date)
                bomb_count = len(zb_rows) if zb_rows else 0
            except Exception:
                pass

            total_attempts = limit_up + bomb_count
            bomb_rate = f"{round(bomb_count / total_attempts * 100)}%" if total_attempts > 0 else "0%"

            max_board = max(
                (int(r.get("boardCount", 0) or r.get("连板数", 0) or r.get("board_count", 0) or 0) for r in (zt_rows or [])),
                default=0,
            )
            height = f"{max_board}板" if max_board > 0 else "—"

            # 情绪指数(0-100)
            up_part = (limit_up / max(limit_up, 1)) * 50
            bomb_part = (1 - bomb_count / max(total_attempts, 1)) * 30
            board_part = (max_board / max(max_board, 1)) * 20
            value = round(min(100, up_part + bomb_part + board_part), 2)
            text = "偏热" if value > 60 else ("适中" if value > 40 else "偏冷")

            return {
                "value": value, "text": text, "limitUpCount": limit_up,
                "limitDownCount": limit_down, "brokenRate": bomb_rate, "height": height,
            }
        except Exception as e:
            logger.warning(f"计算市场情绪失败: {e}")
            return {"value": 0, "text": "—", "limitUpCount": 0, "limitDownCount": 0, "brokenRate": "0%", "height": "—"}

    async def _build_today_hot(self, trade_date: str, rankings: list) -> list:
        """从当天的题材排名中获取强势题材 (全部或前15) 供前端滚动展示"""
        try:
            result = []
            for r in (rankings or [])[:15]:  # 放宽到 15 条
                name = r.get("themeName", "")
                desc = r.get("summary", "")
                if desc and len(desc) > 50:
                    desc = desc[:47] + "..."
                result.append({"title": name, "desc": desc})
            return result
        except Exception as e:
            logger.warning(f"获取今日热点失败: {e}")
            return []

    def _build_current_theme(self, ranking: dict, fund_flow_map: dict = None) -> dict:
        """将排名数据格式化为前端 currentTheme，注入资金流向数据"""
        if fund_flow_map is None:
            fund_flow_map = {}
        roles = ranking.get("roles", [])
        leader = next((r for r in roles if r["role"] == "龙头"), roles[0] if roles else None)
        main_force = next((r for r in roles if r["role"] == "中军"), None)
        core = next((r for r in roles if r["role"] == "核心"), None)

        def _card(r, role_type):
            if not r:
                return None
            ff = fund_flow_map.get(r.get("code", ""), {})
            card = {
                "name": r["name"], "role": role_type,
                "height": r.get("boardLabel", "—"), "time": r.get("firstSealTime", "—"),
                "seal": f'{r.get("sealAmountYi", 0):.2f}亿' if r.get("sealAmountYi") else "—",
                "turnover": f'{r.get("turnoverRate", 0):.1f}%',
            }
            if role_type == "龙头":
                sl_inflow = ff.get("superLargeNetInflow", 0)
                card["bigOrder"] = f"{sl_inflow / 1e4:+.0f}万" if sl_inflow and sl_inflow != 0 else "—"
            elif role_type == "中军":
                card["change"] = f'{r.get("changePct", 0):+.1f}%'
                mn_inflow = ff.get("mainNetInflow", 0)
                card["flow"] = f"{mn_inflow / 1e4:+.0f}万" if mn_inflow and mn_inflow != 0 else "—"
            elif role_type == "核心":
                card["d5"] = "—"; card["d10"] = "—"; card["d20"] = "—"  # Phase C
                card["limitUpStr"] = r.get("ztStat", "—")
            return card

        return {
            "name": ranking["themeName"],
            "limitUpCount": ranking["limitUpCount"],
            "leaderHeight": f'{ranking["leaderBoards"]}板',
            "leaderSeal": f'{ranking.get("leaderSealAmountYi", 0):.2f}亿' if ranking.get("leaderSealAmountYi") else "—",
            "sectorChange": f'{ranking["sectorChangePct"]:+.1f}%',
            "leaderInfo": _card(leader, "龙头") if leader else None,
            "mainInfo": _card(main_force, "中军") if main_force else None,
            "coreInfo": _card(core, "核心") if core else None,
        }

    def _build_echelon(self, ranking: dict, fund_flow_map: dict = None,
                       market_sentiment: dict = None) -> list:
        """构建涨停梯队明细，每只股票预计算 score/metrics/radarData 供前端点击切换"""
        if fund_flow_map is None:
            fund_flow_map = {}
        stocks = ranking.get("stocks", [])
        if not stocks:
            return []
        result = []
        for s in stocks:
            code = s.get("code", "")
            ff = fund_flow_map.get(code, {})
            sl_inflow = ff.get("superLargeNetInflow", 0) if ff else 0
            big_order = f"{sl_inflow / 1e4:+.0f}万" if sl_inflow and sl_inflow != 0 else "—"
            # 预计算个股评分/指标/雷达
            stock_score = self._calc_promotion_score(s, market_sentiment, ranking, ff)
            stock_metrics = self._build_metrics(s, ff)
            stock_radar = self._build_radar(stock_score)
            result.append({
                "code": code,
                "name": s.get("name", ""),
                "height": f'{s.get("boardCount", 0)}板',
                "time": s.get("firstSealTime", "—"),
                "breakCount": str(s.get("boardCount", "—")),
                "role": s.get("role", "后排"),
                "seal": f'{s.get("sealAmount", 0) / 1e8:.2f}亿' if s.get("sealAmount") else "—",
                "turnover": f'{s.get("turnoverRate", 0):.1f}%',
                "bigOrder": big_order,
                "auc": (f"{s.get('volumeRatio', 0):.1f}" if s.get("volumeRatio") is not None and s.get("volumeRatio") > 0
                        else (str(s.get("量比", "")) if s.get("量比") else "—")),
                "score": stock_score,
                "metrics": stock_metrics,
                "radarData": stock_radar["data"] if stock_radar else [],
            })
        return result

    def _build_metrics(self, stock: dict, fund_flow: dict = None) -> list:
        """计算龙头个股的盘口关键指标"""
        seal_amount = _safe_float(stock.get("sealAmount") or stock.get("封单金额") or 0)
        float_cap = _safe_float(stock.get("floatMarketCap") or stock.get("流通市值") or 0)
        turnover = _safe_float(stock.get("turnoverRate") or stock.get("换手率") or 0)
        volume_ratio = _safe_float(stock.get("volumeRatio") or stock.get("量比") or 0)
        board_count = _safe_int(stock.get("boardCount") or stock.get("连板数") or 0)

        seal_ratio = f"{(seal_amount / float_cap * 100):.2f}%" if seal_amount > 0 and float_cap > 0 else "—"
        big_order_val = fund_flow.get("superLargeNetInflow", 0) if fund_flow else 0
        big_order = f"{big_order_val / 1e4:+.0f}万" if big_order_val and big_order_val != 0 else "—"

        return [
            {"label": "集合竞价量比", "value": f"{volume_ratio:.2f}" if volume_ratio and volume_ratio > 0 else "—", "type": "normal"},
            {"label": "封单/流通市值", "value": seal_ratio, "type": "normal" if seal_amount > 0 else "warning"},
            {"label": "实际换手率", "value": f"{turnover:.1f}%", "type": "normal"},
            {"label": "特大单净流入", "value": big_order, "type": "danger" if big_order_val > 0 else ("normal" if big_order_val == 0 else "error")},
            {"label": "连板数", "value": f"{board_count}板" if board_count > 0 else "—", "type": "normal"},
            {"label": "封单留存", "value": "—", "type": "normal"},       # Phase C
            {"label": "均线排列", "value": "—", "type": "normal"},       # Phase C
            {"label": "成交量阶梯放大", "value": "—", "type": "normal"},  # Phase C
        ]

    async def _get_fund_flow_map(self, codes: list) -> dict:
        """获取指定股票代码列表的资金流向数据（优先内存缓存 → 回退外部接口）"""
        if not codes:
            return {}
        try:
            from core.cache_utils import dashboard_cache
            from datetime import datetime
            today = datetime.now().strftime("%Y-%m-%d")
            cached = dashboard_cache.get(f"fund_flow_map_{today}")
            if cached:
                # 从缓存中过滤出请求的 codes
                code_set = {str(c).strip() for c in codes}
                result = {k: v for k, v in cached.items() if k in code_set}
                if result:
                    logger.debug(f"资金流向命中缓存: {len(result)}/{len(code_set)} 只")
                    return result
            # 缓存未命中，回退到外部接口（并回写缓存）
            from stock_ai_system.get_fund_flow import get_fund_flow_for_codes
            fund_data = get_fund_flow_for_codes(codes)
            if fund_data:
                # 合并到缓存中
                merged = cached if cached else {}
                merged.update(fund_data)
                dashboard_cache.set(f"fund_flow_map_{today}", merged, ttl_seconds=600)
            return fund_data or {}
        except Exception as e:
            logger.warning(f"获取资金流向失败: {e}")
            return {}

    # ── Phase C: 评分体系 ─────────────────────────────────────

    def _calc_promotion_score(self, stock: dict, market_sentiment: dict,
                              theme_ranking: dict, fund_flow: dict = None) -> dict:
        """
        6 维度晋级评分引擎 (总分 100):
          - 情绪环境 (25分): 全市场情绪映射
          - 题材强度 (25分): 题材强度评分归一化
          - 个股强度 (30分): 连板数×15 + 封单得分×10 + 封板时间×5
          - 技术位置 (20分): 暂用默认中值 10
          - 竞价质量 (15分): 量比 + 换手率
          - 封单健康度 (15分): 封单/流通市值
        """
        if fund_flow is None:
            fund_flow = {}

        board_count = _safe_int(stock.get("boardCount") or stock.get("连板数") or 0)
        seal_amount = _safe_float(stock.get("sealAmount") or stock.get("封单金额") or 0)
        turnover = _safe_float(stock.get("turnoverRate") or stock.get("换手率") or 0)
        volume_ratio = _safe_float(stock.get("volumeRatio") or stock.get("量比") or 0)
        float_cap = _safe_float(stock.get("floatMarketCap") or stock.get("流通市值") or 0)
        first_time = stock.get("firstSealTime", "99:99")

        # 1. 情绪环境 (0-25)
        env_raw = market_sentiment.get("value", 0) if market_sentiment else 0
        env_score = round(min(env_raw / 100, 1) * 25, 2)

        # 2. 题材强度 (0-25)
        theme_raw = theme_ranking.get("intensityScore", 0) if theme_ranking else 0
        theme_score = round(min(theme_raw / 100, 1) * 25, 2)

        # 3. 个股强度 (0-30)
        board_score = min(board_count / 5, 1) * 15
        seal_yi = seal_amount / 1e8  # → 亿元
        seal_score = min(seal_yi / 5, 1) * 10 if seal_yi > 0 else 0
        # 封板时间得分: 早盘封板>午前封板>午后封板
        if first_time < "10:00":
            time_score = 5
        elif first_time < "11:30":
            time_score = 3
        elif first_time < "14:00":
            time_score = 1
        else:
            time_score = 0
        stock_score = round(board_score + seal_score + time_score, 2)

        # 4. 技术位置 (0-20) — Phase C 简化为默认中值，后续可用 K 线数据增强
        tech_score = 10.0

        # 5. 竞价质量 (0-15)
        auc_ratio_score = min(volume_ratio / 5, 1) * 8
        auc_turnover_score = min(turnover / 3, 1) * 7
        auction_score = round(auc_ratio_score + auc_turnover_score, 2)

        # 6. 封单健康度 (0-15)
        seal_health = (seal_amount / float_cap * 100) * 15 if float_cap > 0 and seal_amount > 0 else 0
        seal_health = round(min(seal_health, 15), 2)

        total = round(env_score + theme_score + stock_score + tech_score + auction_score + seal_health, 2)
        role_tag = self._assign_role_tag(stock)

        return {
            "stockName": stock.get("name", ""),
            "role": f"{role_tag} · {board_count}板",
            "total": total,
            "environment": {"value": env_score, "max": 25},
            "theme": {"value": theme_score, "max": 25},
            "stock": {"value": stock_score, "max": 30},
            "technical": {"value": tech_score, "max": 20},
            "auction": {"value": auction_score, "max": 15},
            "seal": {"value": seal_health, "max": 15},
            "conclusion": self._generate_conclusion(total, stock, theme_ranking),
        }

    def _assign_role_tag(self, stock: dict) -> str:
        """根据已有角色标签返回中文角色名"""
        role = stock.get("role", "")
        if role in ("龙头", "中军", "核心", "前排", "补涨"):
            return role
        return "后排"

    def _generate_conclusion(self, total: float, stock: dict, theme_ranking: dict) -> str:
        """基于总分生成结论文本（规则模板）"""
        board = _safe_int(stock.get("boardCount") or stock.get("连板数") or 0)
        name = stock.get("name", "")
        theme = theme_ranking.get("themeName", "") if theme_ranking else ""
        if total >= 70:
            return f"高晋级概率 ({total} 分) · {board}板{name} · 题材「{theme}」强度可观"
        elif total >= 45:
            return f"中等晋级概率 ({total} 分) · {board}板{name} · 关注竞价与量能配合"
        else:
            return f"低晋级概率 ({total} 分) · {board}板{name} · 回避为主 · 未突破关键压力"

    def _build_radar(self, score_data: dict) -> dict:
        """构建雷达图数据"""
        if not score_data:
            return None
        return {
            "indicator": [
                {"name": "情绪环境", "max": 25},
                {"name": "题材强度", "max": 25},
                {"name": "个股强度", "max": 30},
                {"name": "技术位置", "max": 20},
                {"name": "竞价质量", "max": 15},
                {"name": "封单健康度", "max": 15},
            ],
            "data": [
                score_data["environment"]["value"],
                score_data["theme"]["value"],
                score_data["stock"]["value"],
                score_data["technical"]["value"],
                score_data["auction"]["value"],
                score_data["seal"]["value"],
            ],
        }

    def _build_comparison(self, stocks: list, market_sentiment: dict, theme_ranking: dict,
                          fund_flow_map: dict = None) -> list:
        """同题材个股评分对比"""
        if fund_flow_map is None:
            fund_flow_map = {}
        if not stocks:
            return []
        results = []
        for s in stocks:
            ff = fund_flow_map.get(s.get("code", ""), {})
            score_data = self._calc_promotion_score(s, market_sentiment, theme_ranking, ff)
            results.append({"name": s.get("name", ""), "score": score_data["total"]})
        return sorted(results, key=lambda x: -x["score"])

    def _build_suggestion(self, score_data: dict, stock: dict) -> dict:
        """基于评分生成操作建议（规则模板）"""
        if not score_data or not stock:
            return {"title": "暂无数据", "lines": ["请确认所选日期为交易日"]}

        total = score_data["total"]
        board = _safe_int(stock.get("boardCount") or stock.get("连板数") or 0)
        name = stock.get("name", "")
        turnover = _safe_float(stock.get("turnoverRate") or stock.get("换手率") or 0)
        first_time = stock.get("firstSealTime", "--")
        env_val = score_data["environment"]["value"]
        env_max = score_data["environment"]["max"]

        if total >= 70:
            title = "高概率，积极关注"
            lines = [
                f"· 题材地位: 「{name}」{board}板，首封 {first_time}",
                f"  - 换手 {turnover:.1f}%，参与度适中",
                f"  - 总分 {total} 分，晋级概率较高",
                "💡 观察竞价强度，择机参与",
            ]
        elif total >= 45:
            title = "中等概率，谨慎参与"
            lines = [
                f"· 题材地位: 「{name}」{board}板，首封 {first_time}",
                f"  - 换手 {turnover:.1f}%",
                f"  - 总分 {total} 分，晋级概率中等",
                "⚠️ 注意控制仓位，关注次日竞价确认",
            ]
        else:
            title = "低概率，回避为主"
            lines = [
                f"· 题材地位: 「{name}」{board}板，首封 {first_time}",
                f"  - 换手 {turnover:.1f}%",
                f"  - 总分 {total} 分",
                f"⚠️ 关注: 全市场情绪 {env_val}/{env_max}",
                "💡 观望等待，不参与后排跟风博弈",
            ]
        return {"title": title, "lines": lines}

    async def maintain_daily_data(self, trade_date: str) -> Dict[str, Any]:
        """
        维护看板依赖的基础数据入库：
        - zt_pool：当日涨停池（东财/AkShare → MySQL）
        - concept_board_daily：由 scheduler 的 concept_board_realtime 任务维护
        并预热看板内存缓存。
        """
        await self._echelon._get_today_zt_pool(trade_date, force_akshare=True)
        data = await self.get_dashboard(trade_date, days=1)
        try:
            from core.cache_utils import dashboard_cache
            dashboard_cache.set(f"v1_theme_promo_board_{trade_date}_1", data, ttl_seconds=600)
        except Exception as e:
            logger.debug(f"看板缓存写入跳过: {e}")
        logger.info(
            f"[题材晋级看板] 数据维护完成 {trade_date}: "
            f"zt_pool已同步, 题材数={data.get('totalThemes', 0)}"
        )
        return data

    async def _get_available_dates(self, limit: int = 60) -> List[str]:
        dates = await self.db.get_concept_board_dates(limit=limit)
        return list(reversed(dates)) if dates else []

    async def _resolve_trade_dates(self, days: int, end_date: Optional[str] = None) -> List[str]:
        available = await self._get_available_dates(limit=max(days + 5, 60))
        if available:
            if end_date:
                filtered = [d for d in available if d <= end_date]
                if filtered:
                    return filtered[-days:]
            return available[-days:]

        base = datetime.strptime(end_date, "%Y-%m-%d").date() if end_date else date.today()
        result: List[str] = []
        cur = base
        guard = 0
        while len(result) < days and guard < 90:
            if cur.weekday() < 5:
                result.append(cur.strftime("%Y-%m-%d"))
            cur -= timedelta(days=1)
            guard += 1
        result.reverse()
        return result

    async def _build_rankings_for_date(self, trade_date: str) -> List[Dict[str, Any]]:
        target = datetime.strptime(trade_date, "%Y-%m-%d").date()
        theme_map = await self._collect_theme_stock_map(trade_date, db_only=True)
        # DB 数据不足时（涨停股 < 10 只），回退 akshare 实时拉取并入库
        all_stocks = {s["code"] for stocks in theme_map.values() for s in stocks}
        if len(all_stocks) < 10:
            logger.info(f"DB 涨停池仅 {len(all_stocks)} 只，回退 akshare 实时拉取...")
            theme_map = await self._collect_theme_stock_map(trade_date, db_only=False)
        theme_names = set(theme_map.keys()) - {FALLBACK_UNCLASSIFIED}
        board_map, heat_map = await self._fetch_board_meta(target, theme_names)
        return self._build_rankings(trade_date, theme_map, board_map, heat_map)

    async def _fetch_board_meta(
        self, target: date, theme_names: set
    ) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, int]]:
        board_map: Dict[str, Dict[str, Any]] = {}
        heat_map: Dict[str, int] = {n: 0 for n in theme_names}
        try:
            items = await self.db.get_concept_board_daily(trade_date=target, limit=500)
            for item in items or []:
                name = str(item.get("sectorName", "") or "").strip()
                if name:
                    board_map[name] = item

            dates = await self.db.get_concept_board_dates(limit=30)
            for dt_str in dates or []:
                try:
                    td = datetime.strptime(dt_str, "%Y-%m-%d").date()
                except ValueError:
                    continue
                if td > target:
                    continue
                day_items = await self.db.get_concept_board_daily(trade_date=td, limit=500)
                for item in day_items or []:
                    name = str(item.get("sectorName", "") or "").strip()
                    if name in heat_map and int(item.get("limitUpCount", 0) or 0) >= 1:
                        heat_map[name] += 1
        except Exception as e:
            logger.warning(f"读取 concept_board_daily 失败: {e}")
        return board_map, heat_map

    async def _collect_theme_stock_map(
        self, trade_date: str, db_only: bool = False
    ) -> Dict[str, List[Dict[str, Any]]]:
        if db_only:
            rows = await self._echelon._get_zt_pool_from_db(trade_date)
            if not rows:
                return {}
            today_df = self._rows_to_dataframe(rows)
        else:
            # force_akshare=True: 跳过 DB 缓存，直接从 akshare 拉取
            today_df = await self._echelon._get_today_zt_pool(trade_date, force_akshare=True)

        if today_df is None or today_df.empty:
            return {}

        concept_map = self._echelon._load_concept_map()
        theme_map: Dict[str, List[Dict[str, Any]]] = {}

        for _, row in today_df.iterrows():
            code = str(row.get("code", "") or row.get("代码", "") or "").strip()
            if not code:
                continue
            stock = {
                "code": code,
                "name": str(row.get("name", "") or row.get("名称", "") or "").strip(),
                "changePct": round(_safe_float(row.get("changePct") or row.get("涨跌幅")), 2),
                "boardCount": _safe_int(row.get("boardCount") or row.get("连板数")),
                "firstSealTime": _format_time(
                    str(row.get("firstSealTime", "") or row.get("首次封板时间", "") or "")
                ),
                "sealAmount": _safe_float(row.get("sealAmount") or row.get("封板资金")),
                "turnoverRate": round(
                    _safe_float(row.get("turnoverRate") or row.get("换手率")), 2
                ),
                "amount": _safe_float(row.get("amount") or row.get("成交额")),
                "ztStat": str(row.get("ztStat", "") or row.get("涨停统计", "") or "").strip(),
                "floatMarketCap": _safe_float(row.get("circulatingValue") or row.get("流通市值") or 0),
                "volumeRatio": _safe_float(row.get("volumeRatio") or row.get("量比") or 0),
            }
            concepts = filter_theme_echelon_concepts(concept_map.get(code, []))
            if not concepts:
                concepts = [FALLBACK_UNCLASSIFIED]
            for concept in concepts:
                theme_map.setdefault(concept, []).append(stock)

        return theme_map

    def _rows_to_dataframe(self, rows: List[Dict[str, Any]]):
        import pandas as pd
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)

    def _calc_intensity_score(
        self,
        limit_up_count: int,
        sector_change_pct: float,
        leader_boards: int,
        heat_days: int,
    ) -> float:
        score = (
            limit_up_count * 3.5
            + max(0.0, sector_change_pct) * 2.0
            + leader_boards * 6.0
            + min(heat_days, 40) * 0.4
        )
        return round(score, 2)

    def _calc_score_components(
        self,
        limit_up_count: int,
        sector_change_pct: float,
        leader_boards: int,
        heat_days: int,
    ) -> Dict[str, float]:
        return {
            "limitUp": round(limit_up_count * 3.5, 2),
            "change": round(max(0.0, sector_change_pct) * 2.0, 2),
            "boards": round(leader_boards * 6.0, 2),
            "heat": round(min(heat_days, 40) * 0.4, 2),
        }

    def _pick_roles(self, stocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not stocks:
            return []
        sorted_stocks = sorted(
            stocks,
            key=lambda s: (-s.get("boardCount", 0), s.get("firstSealTime", "99:99:99")),
        )
        roles: List[Dict[str, Any]] = []
        used_codes = set()

        def _append(stock: Optional[Dict], role: str) -> None:
            if not stock or stock["code"] in used_codes:
                return
            used_codes.add(stock["code"])
            seal_yi = round(stock.get("sealAmount", 0) / 1e8, 2)
            roles.append({
                "role": role,
                "code": stock["code"],
                "name": stock["name"],
                "boardCount": stock.get("boardCount", 0),
                "boardLabel": f"{stock.get('boardCount', 0)}板" if stock.get("boardCount") else "--",
                "changePct": stock.get("changePct", 0),
                "sealAmountYi": seal_yi,
                "turnoverRate": stock.get("turnoverRate", 0),
                "firstSealTime": stock.get("firstSealTime", "--"),
                "ztStat": stock.get("ztStat", ""),
            })

        _append(sorted_stocks[0], "龙头")

        mid_candidates = sorted(
            [s for s in sorted_stocks if s["code"] not in used_codes],
            key=lambda s: (-s.get("amount", 0), -s.get("turnoverRate", 0)),
        )
        _append(mid_candidates[0] if mid_candidates else None, "中军")

        core_candidates = [s for s in sorted_stocks if s["code"] not in used_codes]
        _append(core_candidates[0] if core_candidates else None, "核心")
        return roles

    def _build_summary(
        self,
        limit_up_count: int,
        leader_boards: int,
        heat_days: int,
        leader_name: str,
    ) -> str:
        parts = [f"涨停{limit_up_count}只"]
        if leader_boards > 0:
            parts.append(f"龙头{leader_boards}连板")
        if leader_name:
            parts.append(f"龙头{leader_name}")
        if heat_days > 0:
            parts.append(f"热度{heat_days}天")
        return "，".join(parts)

    def _build_rankings(
        self,
        trade_date: str,
        theme_map: Dict[str, List[Dict[str, Any]]],
        board_map: Dict[str, Dict[str, Any]],
        heat_map: Dict[str, int],
    ) -> List[Dict[str, Any]]:
        rankings: List[Dict[str, Any]] = []

        for theme_name, stocks in theme_map.items():
            if not is_displayable_theme_concept(theme_name) and theme_name != FALLBACK_UNCLASSIFIED:
                continue
            if not stocks:
                continue

            limit_up_count = len({s["code"] for s in stocks})
            sorted_theme_stocks = sorted(
                stocks,
                key=lambda s: (-s.get("boardCount", 0), s.get("firstSealTime", "99:99:99")),
            )
            leader_stock = sorted_theme_stocks[0]
            leader_boards = int(leader_stock.get("boardCount", 0) or 0)
            board_info = board_map.get(theme_name, {})
            sector_change_pct = round(float(board_info.get("changePct", 0) or 0), 2)
            heat_days = int(heat_map.get(theme_name, 0) or 0)
            intensity_score = self._calc_intensity_score(
                limit_up_count, sector_change_pct, leader_boards, heat_days
            )
            components = self._calc_score_components(
                limit_up_count, sector_change_pct, leader_boards, heat_days
            )
            roles = self._pick_roles(stocks)
            leader_role = next((r for r in roles if r["role"] == "龙头"), roles[0] if roles else None)
            # 构建角色映射 code → role
            role_map = {r["code"]: r["role"] for r in roles}
            # 给所有 stocks 打上角色标签
            tagged_stocks = []
            for s in stocks:
                tagged = dict(s)
                tagged["role"] = role_map.get(s["code"], "后排")
                tagged_stocks.append(tagged)

            seal_timeline = sorted(
                [
                    {
                        "name": s["name"],
                        "code": s["code"],
                        "time": s.get("firstSealTime", "--"),
                        "boardCount": s.get("boardCount", 0),
                    }
                    for s in stocks
                ],
                key=lambda x: x.get("time", "99:99:99"),
            )

            rankings.append({
                "themeName": theme_name,
                "intensityScore": intensity_score,
                "limitUpCount": limit_up_count,
                "sectorChangePct": sector_change_pct,
                "leaderBoards": leader_boards,
                "leaderName": leader_role["name"] if leader_role else "",
                "leaderCode": leader_role["code"] if leader_role else "",
                "leaderSealAmountYi": leader_role["sealAmountYi"] if leader_role else 0,
                "heatDays": heat_days,
                "components": components,
                "summary": self._build_summary(
                    limit_up_count, leader_boards, heat_days, leader_role["name"] if leader_role else ""
                ),
                "roles": roles,
                "sealTimeline": seal_timeline,
                "stocks": tagged_stocks,  # 新增：带角色标签的股票列表
            })

        rankings.sort(
            key=lambda x: (
                -x["intensityScore"],
                -x["limitUpCount"],
                -x["sectorChangePct"],
                -x["leaderBoards"],
            )
        )
        for idx, item in enumerate(rankings, start=1):
            item["rank"] = idx
        return rankings

    def _build_stacked_ranking_fixed(
        self, rank_map: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        empty_components = {"limitUp": 0, "change": 0, "boards": 0, "heat": 0}
        for theme_name in PROMOTION_BOARD_FIXED_THEMES:
            r = rank_map.get(theme_name)
            if r:
                items.append({
                    "themeName": r["themeName"],
                    "intensityScore": r["intensityScore"],
                    "components": r.get("components", {}),
                })
            else:
                items.append({
                    "themeName": theme_name,
                    "intensityScore": 0,
                    "components": empty_components,
                })
        return items

    def _build_metric_heatmap_fixed(self, rank_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        items: List[Dict[str, Any]] = []
        for name in PROMOTION_BOARD_FIXED_THEMES:
            r = rank_map.get(name)
            if r:
                items.append(r)
            else:
                items.append({
                    "themeName": name,
                    "limitUpCount": 0,
                    "sectorChangePct": 0,
                    "leaderBoards": 0,
                    "heatDays": 0,
                })

        raw = {
            "limitUpCount": [r["limitUpCount"] for r in items],
            "sectorChangePct": [max(0.0, r["sectorChangePct"]) for r in items],
            "leaderBoards": [r["leaderBoards"] for r in items],
            "heatDays": [r["heatDays"] for r in items],
        }
        max_map = {k: max(v) if max(v) > 0 else 1 for k, v in raw.items()}
        values = []
        keys = ["limitUpCount", "sectorChangePct", "leaderBoards", "heatDays"]
        for idx in range(len(items)):
            row = [round(raw[k][idx] / max_map[k] * 100, 1) for k in keys]
            values.append(row)

        return {
            "themes": [r["themeName"] for r in items],
            "metrics": METRIC_LABELS,
            "values": values,
        }

    def _build_stacked_ranking(self, rankings: List[Dict[str, Any]], limit: int = 15) -> List[Dict[str, Any]]:
        return [
            {
                "themeName": r["themeName"],
                "intensityScore": r["intensityScore"],
                "components": r.get("components", {}),
            }
            for r in rankings[:limit]
        ]

    def _build_metric_heatmap(self, rankings: List[Dict[str, Any]], limit: int = 15) -> Dict[str, Any]:
        items = rankings[:limit]
        if not items:
            return {"themes": [], "metrics": METRIC_LABELS, "values": []}

        raw = {
            "limitUpCount": [r["limitUpCount"] for r in items],
            "sectorChangePct": [max(0.0, r["sectorChangePct"]) for r in items],
            "leaderBoards": [r["leaderBoards"] for r in items],
            "heatDays": [r["heatDays"] for r in items],
        }
        max_map = {k: max(v) if max(v) > 0 else 1 for k, v in raw.items()}
        values = []
        keys = ["limitUpCount", "sectorChangePct", "leaderBoards", "heatDays"]
        for item, idx in zip(items, range(len(items))):
            row = [
                round(raw[k][idx] / max_map[k] * 100, 1)
                for k in keys
            ]
            values.append(row)

        return {
            "themes": [r["themeName"] for r in items],
            "metrics": METRIC_LABELS,
            "values": values,
        }

    def _build_trend(
        self,
        date_list: List[str],
        daily_rankings: Dict[str, List[Dict[str, Any]]],
    ) -> Dict[str, Any]:
        short_dates = [d[5:] for d in date_list]
        end_date = date_list[-1]
        end_rankings = daily_rankings.get(end_date, [])

        top_themes = list(PROMOTION_BOARD_FIXED_THEMES)

        series: List[Dict[str, Any]] = []
        heatmap_values: List[List[Optional[float]]] = []
        for theme in top_themes:
            scores: List[Optional[float]] = []
            ranks: List[Optional[int]] = []
            heat_row: List[Optional[float]] = []
            for dt in date_list:
                day_map = {x["themeName"]: x for x in daily_rankings.get(dt, [])}
                item = day_map.get(theme)
                if item:
                    scores.append(item["intensityScore"])
                    ranks.append(item["rank"])
                    heat_row.append(item["intensityScore"])
                else:
                    scores.append(None)
                    ranks.append(None)
                    heat_row.append(None)
            series.append({"themeName": theme, "scores": scores, "ranks": ranks})
            heatmap_values.append(heat_row)

        benchmark = self._build_benchmark(end_rankings)
        return {
            "dates": date_list,
            "shortDates": short_dates,
            "topThemes": top_themes,
            "fixedThemes": top_themes,
            "series": series,
            "heatmap": {
                "themes": top_themes,
                "dates": short_dates,
                "values": heatmap_values,
            },
            "benchmark": benchmark,
        }

    def _build_benchmark(self, rankings: List[Dict[str, Any]]) -> Dict[str, float]:
        if not rankings:
            return {
                "limitUpCount": 0,
                "sectorChangePct": 0,
                "leaderBoards": 0,
                "leaderSealAmountYi": 0,
                "heatDays": 0,
            }
        top = rankings[0]
        top3 = rankings[:3]
        return {
            "limitUpCount": round(sum(r["limitUpCount"] for r in top3) / len(top3), 2),
            "sectorChangePct": round(sum(r["sectorChangePct"] for r in top3) / len(top3), 2),
            "leaderBoards": round(sum(r["leaderBoards"] for r in top3) / len(top3), 2),
            "leaderSealAmountYi": round(sum(r["leaderSealAmountYi"] for r in top3) / len(top3), 2),
            "heatDays": round(sum(r["heatDays"] for r in top3) / len(top3), 2),
            "top1Score": top["intensityScore"],
        }

    def _slim_daily_rankings(
        self, daily_rankings: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Dict[str, Dict[str, Any]]]:
        """精简逐日排名数据，只保留固定题材的核心字段。缺失题材补零值占位。"""
        slim: Dict[str, Dict[str, Dict[str, Any]]] = {}
        keep_fields = [
            "themeName", "intensityScore", "rank", "limitUpCount",
            "sectorChangePct", "leaderBoards", "leaderName", "leaderCode",
            "leaderSealAmountYi", "heatDays", "components", "roles",
        ]
        empty_entry = {
            "themeName": "",
            "intensityScore": 0,
            "rank": 0,
            "limitUpCount": 0,
            "sectorChangePct": 0,
            "leaderBoards": 0,
            "leaderName": "",
            "leaderCode": "",
            "leaderSealAmountYi": 0,
            "heatDays": 0,
            "components": {"limitUp": 0, "change": 0, "boards": 0, "heat": 0},
            "roles": [],
        }
        for dt, rankings in daily_rankings.items():
            day_map = {}
            for r in rankings:
                name = r.get("themeName", "")
                if name in PROMOTION_BOARD_FIXED_THEMES:
                    day_map[name] = {k: r.get(k) for k in keep_fields if k in r}
            # 补全当日无数据的固定题材，填入零值占位
            for theme_name in PROMOTION_BOARD_FIXED_THEMES:
                if theme_name not in day_map:
                    entry = dict(empty_entry)
                    entry["themeName"] = theme_name
                    day_map[theme_name] = entry
            slim[dt] = day_map
        return slim


theme_promotion_board_service = ThemePromotionBoardService()
