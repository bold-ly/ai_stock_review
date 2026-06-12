"""
题材搜索服务
提供关键词搜索相关股票、概念板块补全等功能
"""
import sys
import os
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class ThemeSearchService:
    """题材搜索服务"""

    # 概念板块列表内存缓存 (当日有效)
    _concept_boards_cache: Optional[List[Dict]] = None
    _concept_cache_date: Optional[date] = None
    _concept_fetch_task = None

    @property
    def db_manager(self):
        return get_async_db()

    # ── 概念板块列表缓存 ──────────────────────────────────────

    async def _get_concept_boards(self) -> List[Dict]:
        """获取全部概念板块列表（内存缓存，当日有效）"""
        today = date.today()
        if (self._concept_boards_cache is not None
                and self._concept_cache_date == today):
            return self._concept_boards_cache

        import asyncio
        if self._concept_fetch_task is not None and not self._concept_fetch_task.done():
            logger.info("等待共享获取概念板块列表任务...")
            return await self._concept_fetch_task

        async def _do_fetch():
            from stock_ai_system.eastmoney_api import fetch_concept_board_snapshot
            result = await fetch_concept_board_snapshot(sort_field="f3", page_size=500)
            self._concept_boards_cache = result.get("items", [])
            self._concept_cache_date = today
            logger.info(f"概念板块列表已缓存: {len(self._concept_boards_cache)} 个")
            return self._concept_boards_cache

        self._concept_fetch_task = asyncio.create_task(_do_fetch())
        return await self._concept_fetch_task

    # ── 关键词匹配 ────────────────────────────────────────────

    def _match_boards(self, keyword: str, boards: List[Dict]) -> List[Dict]:
        """模糊匹配关键词到概念板块，返回匹配的板块列表"""
        kw = keyword.strip().lower()
        if not kw:
            return []
        matched = []
        for b in boards:
            name = b.get("sectorName", "").strip().lower()
            if not name:
                continue
            # 互相包含匹配
            if kw in name or name in kw:
                matched.append(b)
        return matched

    def _match_multi_keywords(self, keyword_str: str, boards: List[Dict]) -> List[Dict]:
        """支持逗号分隔多关键词，取并集去重"""
        keywords = [k.strip() for k in keyword_str.split(",") if k.strip()]
        if not keywords:
            return []
        seen = set()
        result = []
        for kw in keywords:
            for b in self._match_boards(kw, boards):
                code = b.get("sectorCode", "")
                if code not in seen:
                    seen.add(code)
                    result.append(b)
        return result

    # ── 核心搜索 ──────────────────────────────────────────────

    async def search_theme_stocks(
        self,
        keyword: str,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        """
        根据关键词搜索题材相关股票

        参数:
            keyword: 搜索关键词，支持逗号分隔多关键词
            page: 页码
            page_size: 每页条数

        返回:
            {items: [...], total: int, keyword: str, cachedAt: str}
        """
        if not keyword or not keyword.strip():
            return {"items": [], "total": 0, "keyword": keyword, "cachedAt": ""}

        today = date.today()
        keyword = keyword.strip()

        # 0. 查缓存
        if self.db_manager:
            try:
                cached = await self.db_manager.get_theme_search_cache(keyword, today)
                if cached:
                    items = cached
                    total = len(items)
                    paged = self._paginate(items, page, page_size)
                    logger.info(f"题材搜索命中缓存: {keyword} ({total}条)")
                    return {
                        "items": paged, "total": total,
                        "keyword": keyword,
                        "cachedAt": "", "fromCache": True,
                    }
            except Exception as e:
                logger.warning(f"读搜索缓存失败: {e}")

        # 1. 匹配概念板块
        boards = await self._get_concept_boards()
        matched_boards = self._match_multi_keywords(keyword, boards)
        if not matched_boards:
            return {"items": [], "total": 0, "keyword": keyword, "cachedAt": ""}

        logger.info(f"关键词'{keyword}'匹配到 {len(matched_boards)} 个概念板块")

        # 2. 并发获取成分股并合并去重
        from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks

        board_codes = [b["sectorCode"] for b in matched_boards]
        board_name_map = {b["sectorCode"]: b["sectorName"] for b in matched_boards}
        board_change_map = {b["sectorCode"]: b.get("changePct", 0) for b in matched_boards}

        # 并发获取每个板块的成分股
        import asyncio
        sem = asyncio.Semaphore(5)

        async def _fetch_board_stocks(bc: str):
            async with sem:
                return bc, await fetch_board_constituent_stocks(bc)

        tasks = [_fetch_board_stocks(bc) for bc in board_codes]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 合并去重 (按code去重，保留首次出现)
        stock_map: Dict[str, Dict] = {}
        stock_board_map: Dict[str, List[str]] = defaultdict(list)  # code → [board_name]

        for item in results:
            if isinstance(item, Exception):
                continue
            bc, data = item
            board_name = board_name_map.get(bc, "")
            for s in data.get("items", []):
                code = s.get("code", "")
                if not code:
                    continue
                if code not in stock_map:
                    stock_map[code] = {
                        "stockCode": code,
                        "stockName": s.get("name", ""),
                        "industry": s.get("industry", ""),
                        "turnoverRate": s.get("turnoverRate", 0),
                    }
                stock_board_map[code].append(board_name)

        stock_codes = list(stock_map.keys())
        logger.info(f"合并去重后 {len(stock_codes)} 只股票")

        if not stock_codes:
            return {"items": [], "total": 0, "keyword": keyword, "cachedAt": ""}

        # 3. 批量查询涨停记录 (近20交易日)
        limit_info_map = {}
        if self.db_manager:
            try:
                start_dt = today - timedelta(days=20)
                limit_info_map = await self._batch_get_limit_info(
                    stock_codes, start_dt, today)
            except Exception as e:
                logger.warning(f"批量查涨停记录失败: {e}")

        # 4. 批量查询概念映射
        concept_map = {}
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            concept_map = load_concept_map()
        except Exception:
            pass
        if not concept_map and self.db_manager:
            try:
                concept_map = await self.db_manager.get_stock_concept_map()
            except Exception:
                pass

        # 5. 批量获取主营业务 (F10)
        from stock_ai_system.eastmoney_api import fetch_stock_profile_batch
        f10_map = await fetch_stock_profile_batch(stock_codes[:80], max_workers=8)

        # 6. 组装结果
        items = []
        for code in stock_codes:
            stock = stock_map[code]
            # 涨停信息
            lim = limit_info_map.get(code, {})
            # 概念
            concepts = concept_map.get(code, [])
            theme_str = ",".join(concepts[:6]) if concepts else stock.get("industry", "--")
            # 主营业务
            f10 = f10_map.get(code, {})
            main_biz = f10.get("mainBusiness", "") or stock.get("industry", "--")
            # 涨停统计
            limit_stat = lim.get("limit_stat", "")
            board_count = int(lim.get("board_count", 0) or 0)
            limit_info = self._format_limit_info(limit_stat, board_count)
            # 涨停原因 = 行业
            industry = stock.get("industry", "--")
            limit_reason = industry if industry else "--"
            # 涨停解读
            limit_explanation = self._build_limit_explanation(
                limit_info, industry, concepts)
            # 板块原因: 该股所属概念中涨幅最大前2
            stock_boards = stock_board_map.get(code, [])
            sector_reason = self._build_sector_reason(stock_boards, board_change_map)
            # 涨停分析
            seal_amount = lim.get("seal_amount", 0) or 0
            turnover = stock.get("turnoverRate", 0) or 0
            limit_analysis = self._build_limit_analysis(
                board_count, seal_amount, turnover, limit_info)
            # 最后涨停时间（统一格式化为 HH:MM:SS）
            raw_time = str(lim.get("last_limit_time", "") or "").strip()
            last_limit_time = self._format_limit_time(raw_time)

            items.append({
                "lastLimitTime": last_limit_time if last_limit_time else "近一年未涨停",
                "stockCode": code,
                "stockName": stock.get("stockName", ""),
                "mainBusiness": main_biz[:200] if main_biz else "--",
                "theme": theme_str if theme_str else "--",
                "limitInfo": limit_info,
                "limitReason": limit_reason,
                "limitExplanation": limit_explanation,
                "sectorReason": sector_reason if sector_reason else "--",
                "limitAnalysis": limit_analysis,
            })

        # 按最后涨停时间降序（有涨停的排前面）
        items.sort(key=lambda x: (
            0 if x["lastLimitTime"] and x["lastLimitTime"] != "近一年未涨停" else 1,
            x["lastLimitTime"] if x["lastLimitTime"] != "近一年未涨停" else ""
        ), reverse=False)

        total = len(items)
        paged = self._paginate(items, page, page_size)

        # 7. 写入搜索缓存
        if self.db_manager:
            try:
                await self.db_manager.save_theme_search_cache(
                    keyword, today, items, total)
            except Exception as e:
                logger.warning(f"写搜索缓存失败: {e}")

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return {
            "items": paged, "total": total,
            "keyword": keyword, "cachedAt": now_str, "fromCache": False,
        }

    # ── 批量查询涨停记录 ──────────────────────────────────────

    async def _batch_get_limit_info(
        self, codes: List[str], start_date: date, end_date: date
    ) -> Dict[str, Dict]:
        """批量查询多只股票在日期范围内的最近涨停记录"""
        if not self.db_manager or not codes:
            return {}
        try:
            import asyncmy
            placeholders = ",".join(["%s"] * len(codes))
            sql = (
                f"SELECT code, first_limit_time AS last_limit_time, board_count, "
                f"limit_stat, seal_amount "
                f"FROM limit_up_stocks "
                f"WHERE code IN ({placeholders}) "
                f"AND trade_date >= %s AND trade_date <= %s "
                f"ORDER BY trade_date DESC"
            )
            params = list(codes) + [start_date, end_date]
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, params)
                    rows = await cursor.fetchall()
            result = {}
            for row in rows:
                code = row.get("code", "")
                if code and code not in result:
                    result[code] = {
                        "last_limit_time": str(row.get("last_limit_time", "") or ""),
                        "board_count": int(row.get("board_count", 0) or 0),
                        "limit_stat": str(row.get("limit_stat", "") or ""),
                        "seal_amount": float(row.get("seal_amount", 0) or 0),
                    }
            return result
        except Exception as e:
            logger.warning(f"批量查涨停记录失败: {e}")
            return {}

    # ── 文本组合生成 ──────────────────────────────────────────

    @staticmethod
    def _format_limit_time(time_str: str) -> str:
        """统一格式化涨停时间：092500 / 92503 / 09:25:00 → 09:25:00"""
        if not time_str or time_str in ("-", "--", ""):
            return ""
        t = time_str.strip().replace(":", "")
        if len(t) == 5:
            t = "0" + t
        if len(t) == 6 and t.isdigit():
            return f"{t[:2]}:{t[2:4]}:{t[4:]}"
        return time_str

    @staticmethod
    def _format_limit_info(limit_stat: str, board_count: int) -> str:
        """涨停信息格式化"""
        if board_count > 1:
            return f"{board_count}连板"
        if limit_stat and limit_stat != "-":
            import re
            m = re.match(r'(\d+)月(\d+)日', limit_stat)
            if m:
                return f"{m.group(2)}天{m.group(1)}板"
            return limit_stat
        if board_count == 1:
            return "首板"
        return "-"

    @staticmethod
    def _build_limit_explanation(limit_info: str, industry: str, concepts: List[str]) -> str:
        """涨停解读"""
        parts = []
        if limit_info and limit_info != "-":
            parts.append(limit_info)
        if industry and industry != "--":
            parts.append(f"所属{industry}板块")
        if concepts:
            top = concepts[:3]
            parts.append(f"涉及{'、'.join(top)}概念")
        return "，".join(parts) if parts else "--"

    @staticmethod
    def _build_sector_reason(stock_boards: List[str],
                             board_change_map: Dict[str, float]) -> str:
        """板块原因：涨幅最大前2板块"""
        if not stock_boards:
            return "--"
        scored = [(b, board_change_map.get(b, 0)) for b in stock_boards]
        scored.sort(key=lambda x: -x[1])
        top = scored[:2]
        parts = []
        for name, chg in top:
            sign = "+" if chg >= 0 else ""
            parts.append(f"{name}({sign}{chg:.1f}%)")
        return ", ".join(parts) if parts else "--"

    @staticmethod
    def _build_limit_analysis(board_count: int, seal_amount: float,
                              turnover_rate: float, limit_info: str) -> str:
        """涨停分析"""
        parts = []
        if board_count > 0:
            parts.append(f"连板{board_count}天")
        if seal_amount and seal_amount > 0:
            yi = seal_amount / 1e8
            parts.append(f"封板资金{yi:.1f}亿")
        if turnover_rate and turnover_rate > 0:
            parts.append(f"换手率{turnover_rate:.1f}%")
        if limit_info and limit_info != "-":
            parts.append(limit_info)
        return "，".join(parts) if parts else "--"

    # ── 分页 ─────────────────────────────────────────────────

    @staticmethod
    def _paginate(items: List[Dict], page: int, page_size: int) -> List[Dict]:
        start = (page - 1) * page_size
        return items[start:start + page_size]

    # ── 概念补全 ──────────────────────────────────────────────

    async def get_concept_suggest(self, keyword: str, limit: int = 10) -> List[str]:
        """根据输入片段返回匹配的概念板块名称列表"""
        if not keyword or not keyword.strip():
            return []
        boards = await self._get_concept_boards()
        kw = keyword.strip().lower()
        matched = []
        for b in boards:
            name = b.get("sectorName", "").strip()
            if kw in name.lower():
                matched.append(name)
            if len(matched) >= limit:
                break
        return matched

    # ── KPL题材库详情 ─────────────────────────────────────────

    async def get_kpl_theme_detail(self, keyword: str) -> Dict[str, Any]:
        """
        获取KPL题材库弹窗详情

        参数:
            keyword: 题材关键词

        返回:
            {title, createTime, updateTime, news, introduction, stockGroups}
        """
        if not keyword or not keyword.strip():
            return {}
        keyword = keyword.strip()

        # 1. 匹配概念板块
        boards = await self._get_concept_boards()
        matched = self._match_boards(keyword, boards)
        if not matched:
            logger.info(f"KPL详情: 关键词'{keyword}'未匹配到概念板块")
            return {}

        # 取第一个匹配的板块
        board = matched[0]
        sector_code = board.get("sectorCode", "")
        sector_name = board.get("sectorName", keyword)
        logger.info(f"KPL详情: '{keyword}' → {sector_name} ({sector_code})")

        # 2. 获取成分股
        from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks
        stocks_result = await fetch_board_constituent_stocks(sector_code)
        stocks = stocks_result.get("items", [])
        if not stocks:
            return {
                "title": sector_name,
                "createTime": "",
                "updateTime": datetime.now().strftime("%y-%m-%d") + "更新",
                "news": [],
                "introduction": "",
                "stockGroups": [],
            }

        # 3. 按行业分组
        groups: Dict[str, List[Dict]] = {}
        for s in stocks:
            industry = s.get("industry", "").strip()
            if not industry or industry == "-":
                industry = "其他"
            if industry not in groups:
                groups[industry] = []
            groups[industry].append(s)

        # 4. 批量获取主营业务 (取前60只主要成分股避免过多F10调用)
        top_stocks = stocks[:60]
        codes = [s["code"] for s in top_stocks]
        from stock_ai_system.eastmoney_api import fetch_stock_profile_batch
        f10_map = await fetch_stock_profile_batch(codes, max_workers=8)

        # 5. 构建 stockGroups
        stock_groups = []
        for industry, group_stocks in groups.items():
            group_items = []
            for s in group_stocks:
                code = s.get("code", "")
                f10 = f10_map.get(code, {})
                reason = f10.get("mainBusiness", "") or s.get("industry", "")
                # 热度 = 换手率 × 流通市值 / 100
                turnover = float(s.get("turnoverRate", 0) or 0)
                cap = float(s.get("circulatingMarketCap", 0) or 0)
                heat = int(turnover * cap / 100) if cap > 0 else 0
                is_hot = "热门" if heat > 5000 else "普通"

                group_items.append({
                    "stockCode": code,
                    "stockName": s.get("name", ""),
                    "reason": reason[:200] if reason else "",
                    "heat": heat,
                    "isHot": is_hot,
                })

            # 组内按热度降序
            group_items.sort(key=lambda x: -x["heat"])

            stock_groups.append({
                "groupName": industry,
                "count": len(group_items),
                "stocks": group_items,
            })

        # 6. 生成题材介绍（基于主营业务聚合）
        introduction_parts = []
        for s in top_stocks[:8]:
            code = s.get("code", "")
            f10 = f10_map.get(code, {})
            biz = f10.get("mainBusiness", "")
            if biz and len(biz) > 20:
                introduction_parts.append(biz[:120])
        introduction = "\n".join(introduction_parts[:5]) if introduction_parts else ""

        # 7. 获取相关新闻
        news_items = await self._get_related_news(keyword, sector_name)

        # 8. 时间信息
        now = datetime.now()
        create_time_str = f"{now.strftime('%y-%m-%d')}创建"
        update_time_str = f"{now.strftime('%y-%m-%d')}更新"

        return {
            "title": sector_name,
            "createTime": create_time_str,
            "updateTime": update_time_str,
            "news": news_items,
            "introduction": introduction,
            "stockGroups": stock_groups,
        }

    async def _get_related_news(self, keyword: str, sector_name: str) -> List[Dict[str, str]]:
        """从数据库获取与关键词相关的新闻"""
        if not self.db_manager:
            return []
        try:
            import asyncmy
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 按关键词搜索新闻标题/内容，取最近5条
                    like_kw = f"%{keyword}%"
                    like_sector = f"%{sector_name}%"
                    await cursor.execute(
                        "SELECT title, content, publish_time FROM news_list "
                        "WHERE title LIKE %s OR title LIKE %s OR content LIKE %s OR content LIKE %s "
                        "ORDER BY publish_time DESC LIMIT 5",
                        (like_kw, like_sector, like_kw, like_sector))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                title = row.get("title", "") or ""
                content = row.get("content", "") or ""
                pub_time = row.get("publish_time")
                date_str = ""
                if pub_time:
                    if isinstance(pub_time, str):
                        date_str = pub_time[:10]
                    else:
                        date_str = pub_time.strftime("%Y年%m月%d日")
                text = f"{title}。{content}" if title else content
                result.append({
                    "date": date_str,
                    "content": text[:300] if text else "",
                })
            return result
        except Exception as e:
            logger.warning(f"获取相关新闻失败: {e}")
            return []
        return matched
