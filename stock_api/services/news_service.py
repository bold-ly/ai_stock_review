"""
新闻情绪分析服务
获取新闻 → 情绪分类 → 热词提取 → 统计汇总
"""
import sys
import os
import math
import time
import asyncio
import jieba
import logging
import asyncmy
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List
from collections import Counter

from fastapi import HTTPException

from core.cache_utils import SingleflightGroup
from services.ai_guard import consume_ai_quota
from services.ai_token_budget import AITokenBudgetError
from stock_ai_system.trading_utils import shanghai_now

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_news_data import fetch_all_news
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

# ============================================================
# 情绪词典（基于关键词规则，无需额外模型依赖）
# ============================================================
POSITIVE_WORDS = [
    '上涨', '大涨', '暴涨', '飙升', '涨停', '连板', '新高', '突破', '反弹',
    '利好', '增长', '强劲', '繁荣', '乐观', '增持', '回购', '买入', '看多',
    '超额', '盈利', '收益', '分红', '龙头', '领涨', '崛起', '复苏', '回暖',
    '加速', '扩产', '景气', '旺盛', '走强', '拉升', '封板', '抢筹', '加仓',
    '超预期', '业绩增', '净利增', '营收增', '翻倍', '降准', '降息', '刺激',
    '利好', '政策支持', '扶持', '补贴', '减免', '放宽', '松绑',
]

NEGATIVE_WORDS = [
    '下跌', '大跌', '暴跌', '重挫', '跌停', '破位', '新低', '崩盘', '暴跌',
    '利空', '亏损', '衰退', '疲软', '悲观', '减持', '清仓', '卖出', '看空',
    '风险', '危机', '违约', '退市', '警示', '处罚', '立案', '调查', '造假',
    '下滑', '萎缩', '恶化', '缩量', '跳水', '杀跌', '砸盘', '抛售', '出逃',
    '爆雷', '踩雷', '暴雷', '停牌', '退市', 'ST', '戴帽', '亏损', '商誉减值',
    '限售', '解禁', '质押', '强平', '被套', '割肉', '恐慌', '蔓延',
]

NEWS_INTEL_CONCEPT_WORDS = [
    '人工智能', 'AI', '机器人', '人形机器人', '算力', '数据中心', 'CPO', '光通信',
    '芯片', '半导体', '消费电子', '智能穿戴', 'AR', 'VR', 'MR', '苹果',
    '新能源', '新能源汽车', '锂电池', '固态电池', '储能', '光伏', '风电',
    '医药', '创新药', '疫苗', '医疗', '券商', '证券', '创投', '并购重组',
    '国企改革', '低空经济', '军工', '航天', '商业航天', '石油', '天然气',
    '黄金', '有色金属', '稀土', '化工', '农业', '跨境支付', '数字货币',
]

NEWS_INTEL_SENSITIVE_PERSON_WORDS = [
    '习近平', '李强', '赵乐际', '王沪宁', '蔡奇', '丁薛祥', '李希',
    '普京', '特朗普', '拜登', '泽连斯基', '马克龙', '石破茂',
]

# 停用词
STOPWORDS = set([
    '的', '了', '是', '在', '和', '对', '为', '有', '被', '将', '与', '及',
    '等', '也', '都', '而', '及', '其', '或', '一个', '没有', '我们', '他们',
    '这个', '那个', '可以', '已经', '因为', '所以', '但是', '而且', '如果',
    '就是', '只是', '不是', '这样', '那样', '什么', '怎么', '哪些', '如何',
    '关于', '通过', '进行', '可能', '需要', '应该', '目前', '今年', '昨日',
    '今日', '明天', '当日', '其中', '之后', '之前', '以来', '期间', '同时',
    '还是', '之后', '以来', '情况', '方面', '问题', '工作', '公司', '市场',
    'A股', '股', '元', '亿', '万', '点', '只', '家', '次', '个',
])


def classify_sentiment(text: str) -> Dict[str, Any]:
    """
    基于关键词规则进行情绪分类

    参数:
        text: 新闻标题+内容

    返回:
        dict: {"sentiment": "positive/neutral/negative", "score": float}
    """
    if not text or text.strip() == "":
        return {"sentiment": "neutral", "score": 0.0}

    text = text.strip()
    p_count = sum(1 for w in POSITIVE_WORDS if w in text)
    n_count = sum(1 for w in NEGATIVE_WORDS if w in text)

    # 计算情绪得分，范围 -1 到 1
    total = p_count + n_count
    if total == 0:
        return {"sentiment": "neutral", "score": 0.0}

    score = (p_count - n_count) / total

    if score > 0.2:
        return {"sentiment": "positive", "score": round(score, 3)}
    elif score < -0.2:
        return {"sentiment": "negative", "score": round(score, 3)}
    else:
        return {"sentiment": "neutral", "score": round(score, 3)}


def extract_keywords(news_list: List[Dict[str, Any]], top_n: int = 150) -> List[Dict[str, int]]:
    """
    从新闻标题中提取热词

    参数:
        news_list: 新闻列表
        top_n: 返回前N个热词

    返回:
        list: [{"name": "关键词", "value": 词频}, ...]
    """
    # 添加金融领域自定义词典
    finance_words = [
        '涨停', '跌停', '连板', '炸板', '封板', '打板', '龙头', '情绪',
        '利好', '利空', '增持', '减持', '回购', '解禁', '限售', '停牌',
        '复牌', '退市', 'ST', '破发', '破净', '缩量', '放量', '换手率',
        '市盈率', '市净率', '北上资金', '南向资金', '融资融券', '港股通',
        '创业板', '科创板', '主板', '新三板', '注册制', '新股', '次新',
        '白马股', '蓝筹股', '权重股', '题材股', '概念股', '周期股',
        '新能源', '半导体', '人工智能', '机器人', '芯片', '光伏', '风电',
        '储能', '锂电池', '氢能', '碳中和', '数字经济', '信创', '军工',
        '医药', '白酒', '消费', '地产', '银行', '券商', '保险',
    ]
    for word in finance_words:
        jieba.add_word(word)

    import re
    words = []
    for item in news_list:
        title = item.get("title", "")
        if not title:
            continue
        seg = jieba.lcut(title)
        for w in seg:
            w = w.strip()
            if len(w) >= 2 and w not in STOPWORDS and re.search(r'[\w\u4e00-\u9fa5]', w):
                words.append(w)

    counter = Counter(words)
    return [{"name": w, "value": c} for w, c in counter.most_common(top_n)]


class LoopBoundLockProxy:
    """按事件循环严格隔离的自愈锁代理，解决跨线程/跨Loop异步锁污染问题"""
    def __init__(self):
        self._locks: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}

    def _get_lock(self) -> asyncio.Lock:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.get_event_loop()
        lock = self._locks.get(loop)
        if lock is None or (getattr(lock, "_loop", None) is not None and getattr(lock, "_loop", None) is not loop):
            lock = asyncio.Lock()
            self._locks[loop] = lock
        return lock

    def locked(self) -> bool:
        return self._get_lock().locked()

    async def acquire(self):
        return await self._get_lock().acquire()

    def release(self):
        return self._get_lock().release()

    async def __aenter__(self):
        return await self._get_lock().__aenter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return await self._get_lock().__aexit__(exc_type, exc_val, exc_tb)


class NewsService:
    """新闻情绪分析服务类"""

    _ai_generate_lock = LoopBoundLockProxy()
    _ai_keywords_singleflight = SingleflightGroup()
    _last_ai_generated_at: float = 0.0
    _COOLDOWN_SECONDS: int = 600  # 10 分钟全局业务冷却

    @property
    def db_manager(self):
        return get_async_db()

    async def get_news_overview(self, retry_count: int = 3, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取新闻概览数据

        参数:
            retry_count: 重试次数
            trade_date: 指定日期 (YYYY-MM-DD)，不指定则使用今日缓存或实时拉取

        返回:
            dict: 新闻概览数据
        """
        # 指定日期 → 从数据库查询历史数据
        if trade_date:
            return await self._get_overview_by_date(trade_date)

        # 不指定日期 → 优先返回缓存，后台异步刷新
        if self.db_manager:
            try:
                cached = await self.db_manager.get_news_overview()
                if cached:
                    logger.info("返回数据库缓存，后台异步刷新中...")
                    cached["from_cache"] = True
                    return cached
            except Exception as e:
                logger.warning(f"从数据库获取新闻缓存失败: {e}")

        # 无缓存时同步拉取
        return await self._do_news_refresh(retry_count)

    async def _get_overview_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """按指定日期从数据库构建概览数据"""
        if not self.db_manager:
            return None

        try:
            # 解析日期
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
        except ValueError:
            logger.warning(f"无效日期格式: {trade_date}")
            return None

        # 1. 优先从 overview 表获取
        overview = await self.db_manager.get_news_overview(trade_date=target_date)
        if overview:
            overview["from_cache"] = True
            overview["update_time"] = overview.get("update_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            return overview

        # 2. 从 news_list 表实时计算
        day_stats = await self.db_manager.get_daily_sentiment_stats(target_date)
        if not day_stats:
            logger.info(f"{trade_date} 无新闻数据")
            return None

        news_list = await self.db_manager.get_news_list(trade_date=target_date)
        keywords = extract_keywords(news_list) if news_list else []

        # 消极TOP
        negative_list = [n for n in news_list if n.get("sentiment") == "negative"]
        top_negative = sorted(negative_list, key=lambda x: x.get("sentiment_score", 0))[:10]

        # 趋势以选定日期为基准
        trend = await self._get_sentiment_trend(end_date=target_date)

        return {
            "total_count": day_stats["total_count"],
            "positive_count": day_stats["positive_count"],
            "neutral_count": day_stats["neutral_count"],
            "negative_count": day_stats["negative_count"],
            "positive_pct": day_stats["positive_pct"],
            "neutral_pct": day_stats["neutral_pct"],
            "negative_pct": day_stats["negative_pct"],
            "keywords": keywords,
            "top_negative": top_negative,
            "trend": trend,
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "from_cache": False,
        }

    async def _do_news_refresh(self, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """拉取新闻 → 情绪分类 → 增量入库 → 从数据库统计全量概览（供同步/后台调用）"""
        logger.info("开始获取新闻数据...")
        news_list = await fetch_all_news(retry_count)

        if not news_list:
            logger.warning("未获取到任何新闻数据")
            # 即使实时拉取失败，仍尝试从数据库返回已有数据
            if self.db_manager:
                today = date.today()
                db_list = await self.db_manager.get_news_list(trade_date=today)
                if db_list:
                    return await self._build_overview_from_db(today)
            return None

        # 情绪分类
        for item in news_list:
            text = item.get("title", "") + " " + item.get("content", "")
            result = classify_sentiment(text)
            item["sentiment"] = result["sentiment"]
            item["sentiment_score"] = result["score"]

        # 增量入库
        if self.db_manager:
            try:
                await self.db_manager.save_news_list(news_list)
                logger.info(f"增量入库 {len(news_list)} 条新闻")

                # 入库后从数据库读取今日全量数据来构建概览
                today = date.today()
                return await self._build_overview_from_db(today)
            except Exception as e:
                logger.warning(f"保存新闻数据到数据库失败: {e}")

        # 数据库不可用时，降级用实时数据统计
        total = len(news_list)
        positive_count = sum(1 for n in news_list if n["sentiment"] == "positive")
        neutral_count = sum(1 for n in news_list if n["sentiment"] == "neutral")
        negative_count = sum(1 for n in news_list if n["sentiment"] == "negative")

        keywords = extract_keywords(news_list)
        top_negative = sorted(
            [n for n in news_list if n["sentiment"] == "negative"],
            key=lambda x: x["sentiment_score"]
        )[:10]
        trend = await self._get_sentiment_trend()

        return {
            "total_count": total,
            "positive_count": positive_count,
            "neutral_count": neutral_count,
            "negative_count": negative_count,
            "positive_pct": round(positive_count / total * 100, 1) if total > 0 else 0,
            "neutral_pct": round(neutral_count / total * 100, 1) if total > 0 else 0,
            "negative_pct": round(negative_count / total * 100, 1) if total > 0 else 0,
            "keywords": keywords,
            "top_negative": top_negative,
            "trend": trend,
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "from_cache": False,
        }

    async def _build_overview_from_db(self, target_date: date) -> Optional[Dict[str, Any]]:
        """从数据库全量数据构建概览（入库后调用，确保统计准确）"""
        try:
            day_stats = await self.db_manager.get_daily_sentiment_stats(target_date)
            if not day_stats or day_stats.get("total_count", 0) == 0:
                return None

            news_list = await self.db_manager.get_news_list(trade_date=target_date)
            keywords = extract_keywords(news_list) if news_list else []

            negative_list = [n for n in news_list if n.get("sentiment") == "negative"]
            top_negative = sorted(negative_list, key=lambda x: x.get("sentiment_score", 0))[:10]

            trend = await self._get_sentiment_trend(end_date=target_date)

            overview = {
                "total_count": day_stats["total_count"],
                "positive_count": day_stats["positive_count"],
                "neutral_count": day_stats["neutral_count"],
                "negative_count": day_stats["negative_count"],
                "positive_pct": day_stats["positive_pct"],
                "neutral_pct": day_stats["neutral_pct"],
                "negative_pct": day_stats["negative_pct"],
                "keywords": keywords,
                "top_negative": top_negative,
                "trend": trend,
                "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "from_cache": False,
            }

            # 保存概览到数据库
            await self.db_manager.save_news_overview(overview, trade_date=target_date)
            logger.info(f"从数据库构建概览完成，今日共 {day_stats['total_count']} 条新闻")
            return overview
        except Exception as e:
            logger.warning(f"从数据库构建概览失败: {e}")
            return None

    async def get_news_list(self, retry_count: int = 3, sentiment: str = None, trade_date: str = None, keyword: str = None) -> List[Dict[str, Any]]:
        """
        增量获取新闻列表（带情绪标签）

        流程：实时抓取最新新闻 → 情绪分类 → 入库 → 从数据库返回今日全量去重数据

        参数:
            retry_count: 重试次数
            sentiment: 情绪过滤 (positive/neutral/negative)
            trade_date: 指定日期 (YYYY-MM-DD)，传入时只读取数据库历史数据
            keyword: 关键词过滤 (模糊匹配标题或内容)

        返回:
            list: 新闻列表
        """
        if trade_date:
            if not self.db_manager:
                return []
            try:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
                db_list = await self.db_manager.get_news_list(trade_date=target_date, sentiment=sentiment, keyword=keyword)
                logger.info(f"返回 {trade_date} 数据库新闻 {len(db_list)} 条")
                return db_list
            except ValueError:
                logger.warning(f"无效日期格式: {trade_date}")
                return []
            except Exception as e:
                logger.warning(f"从数据库获取 {trade_date} 新闻失败: {e}")
                return []

        # 1. 实时抓取最新新闻
        news_list = await fetch_all_news(retry_count)

        # 2. 情绪分类 + 入库（增量，ON DUPLICATE KEY 自动去重）
        if news_list and self.db_manager:
            for item in news_list:
                text = item.get("title", "") + " " + item.get("content", "")
                result = classify_sentiment(text)
                item["sentiment"] = result["sentiment"]
                item["sentiment_score"] = result["score"]

            try:
                await self.db_manager.save_news_list(news_list)
                logger.info(f"增量入库 {len(news_list)} 条新闻")
            except Exception as e:
                logger.warning(f"增量保存新闻列表失败: {e}")

        # 3. 从数据库返回今日全量数据（已去重）
        if self.db_manager:
            try:
                today = date.today()
                db_list = await self.db_manager.get_news_list(trade_date=today, sentiment=sentiment, keyword=keyword)
                if db_list:
                    logger.info(f"返回今日数据库新闻 {len(db_list)} 条")
                    return db_list
            except Exception as e:
                logger.warning(f"从数据库获取今日新闻失败: {e}")

        # 4. 数据库不可用时降级返回实时数据
        if sentiment and news_list:
            news_list = [n for n in news_list if n.get("sentiment") == sentiment]
        if keyword and news_list:
            news_list = [n for n in news_list if keyword in n.get("title", "") or keyword in n.get("content", "")]
        return news_list or []

    def _parse_optional_trade_date(self, trade_date: str = None) -> date:
        if not trade_date:
            return shanghai_now().date()
        return datetime.strptime(trade_date, "%Y-%m-%d").date()

    def _find_intel_concept_words(self, text: str, limit: int = 3) -> List[str]:
        tags = []
        for word in NEWS_INTEL_CONCEPT_WORDS:
            if word in text and word not in tags:
                tags.append(word)
            if len(tags) >= limit:
                return tags
        return tags

    def _is_generic_news_title(self, title: str) -> bool:
        generic_words = [
            "早报", "早餐", "晨报", "午报", "晚报", "要闻", "快讯", "新闻汇总",
            "资讯", "摘要", "盘前", "盘中", "盘后", "市场消息", "一图看懂",
        ]
        return any(word in title for word in generic_words)

    def _contains_sensitive_person(self, news: Dict[str, Any]) -> bool:
        title = str(news.get("title", ""))
        content_lead = str(news.get("content", ""))[:240]
        text = f"{title} {content_lead}"
        return any(word in text for word in NEWS_INTEL_SENSITIVE_PERSON_WORDS)

    def _extract_intel_tags(self, news: Dict[str, Any], limit: int = 3) -> List[str]:
        title = str(news.get("title", "")).strip()
        content = str(news.get("content", "")).strip()

        title_tags = self._find_intel_concept_words(title, limit=limit)
        if title_tags:
            return title_tags

        # 综合早报/要闻通常包含大量混杂内容，题材标签必须出现在标题里才算强匹配。
        if self._is_generic_news_title(title):
            return []

        lead_tags = self._find_intel_concept_words(content[:240], limit=limit)
        if lead_tags:
            return lead_tags

        return []

    async def _get_popularity_candidates(self, target_date: date) -> List[Dict[str, Any]]:
        if not self.db_manager:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT platform, `rank`, code, name, price, change_pct, concept, reason, board_status
                        FROM popularity_rank
                        WHERE trade_date = %s
                        ORDER BY `rank` ASC
                        LIMIT 80
                        """,
                        (target_date,)
                    )
                    rows = await cursor.fetchall()
                    return [
                        {
                            "code": str(row.get("code", "")),
                            "name": str(row.get("name", "")),
                            "change_pct": float(row.get("change_pct") or 0),
                            "rank": int(row.get("rank") or 999),
                            "concept": str(row.get("concept", "")),
                            "reason": str(row.get("reason", "")),
                            "board_status": str(row.get("board_status", "")),
                            "source": str(row.get("platform", "")),
                        }
                        for row in rows
                    ]
        except Exception as e:
            logger.debug(f"读取人气榜候选失败: {e}")
            return []

    async def _get_stock_candidates(self, target_date: date) -> List[Dict[str, Any]]:
        candidates = []
        seen = set()

        if self.db_manager:
            try:
                core_data = await self.db_manager.get_core_leader(trade_date=target_date) or {}
                for item in core_data.get("leaders", []):
                    code = str(item.get("code", ""))
                    if not code or code in seen:
                        continue
                    seen.add(code)
                    candidates.append({
                        "code": code,
                        "name": str(item.get("name", "")),
                        "change_pct": float(item.get("change_pct") or 0),
                        "rank": int(item.get("rank") or 999),
                        "concept": " ".join([
                            str(item.get("industry", "")),
                            str(item.get("theme", "")),
                            str(item.get("label", "")),
                            str(item.get("leader_type", "")),
                        ]),
                        "reason": str(item.get("title_stats", "")),
                        "source": "core_leader",
                    })
            except Exception as e:
                logger.debug(f"读取核心龙头候选失败: {e}")

        for item in await self._get_popularity_candidates(target_date):
            code = str(item.get("code", ""))
            if not code or code in seen:
                continue
            seen.add(code)
            candidates.append(item)

        if candidates:
            try:
                from stock_ai_system.concept_map_cache import load_concept_map
                concept_map = load_concept_map()
                for item in candidates:
                    concepts = concept_map.get(item["code"], [])
                    if concepts:
                        item["concept"] = f"{item.get('concept', '')} {' '.join(concepts[:8])}".strip()
            except Exception as e:
                logger.debug(f"读取股票概念映射失败: {e}")

        return candidates

    def _match_candidate_stocks(
        self,
        news: Dict[str, Any],
        tags: List[str],
        candidates: List[Dict[str, Any]],
        limit: int,
    ) -> List[Dict[str, Any]]:
        text = f"{news.get('title', '')} {news.get('content', '')}"
        scored = []
        for item in candidates:
            searchable = " ".join([
                str(item.get("name", "")),
                str(item.get("concept", "")),
                str(item.get("reason", "")),
                str(item.get("board_status", "")),
            ])
            score = 0
            for tag in tags:
                if tag and tag in searchable:
                    score += 3
            if item.get("name") and item["name"] in text:
                score += 5
            if score <= 0:
                continue
            score += max(float(item.get("change_pct") or 0), 0) / 10
            score += max(0, 20 - int(item.get("rank") or 999)) / 20
            scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {
                "name": item.get("name", ""),
                "code": item.get("code", ""),
                "change": f"{float(item.get('change_pct') or 0):+.2f}%",
            }
            for _, item in scored[:limit]
        ]

    async def get_potential_news(
        self,
        trade_date: str = None,
        limit: int = 2,
        stocks_per_news: int = 3,
    ) -> List[Dict[str, Any]]:
        """生成新闻情报站顶部“潜伏新闻”卡片数据。"""
        if not self.db_manager:
            return []

        try:
            target_date = self._parse_optional_trade_date(trade_date)
        except ValueError:
            logger.warning(f"无效日期格式: {trade_date}")
            return []

        news_list = await self.db_manager.get_news_list(trade_date=target_date)
        if not news_list:
            return []

        candidates = await self._get_stock_candidates(target_date)
        ranked_news = sorted(
            news_list,
            key=lambda item: (
                float(item.get("sentiment_score") or 0),
                len(str(item.get("content", ""))),
            ),
            reverse=True,
        )

        result = []
        for index, news in enumerate(ranked_news):
            if self._contains_sensitive_person(news):
                continue
            tags = self._extract_intel_tags(news)
            if not tags:
                continue
            stocks = self._match_candidate_stocks(news, tags, candidates, stocks_per_news)
            title = str(news.get("title", "")).strip()
            if not title:
                continue
            result.append({
                "id": f"potential-{target_date}-{index}",
                "date": str(target_date),
                "tag": tags[0] if tags else "新闻",
                "theme": "blue" if index % 2 == 0 else "purple",
                "title": title,
                "source": str(news.get("source", "")),
                "publishTime": str(news.get("publish_time", "")),
                "sentiment": str(news.get("sentiment", "neutral")),
                "sentimentScore": float(news.get("sentiment_score") or 0),
                "stocks": stocks,
            })
            if len(result) >= limit:
                break

        return result

    def _split_concept_text(self, value: str) -> List[str]:
        text = str(value or "").strip()
        if not text:
            return []
        for sep in ["，", "、", ";", "；", "|", "/", " "]:
            text = text.replace(sep, ",")
        return [item.strip() for item in text.split(",") if item.strip()]

    async def _get_hot_sector_names(self, target_date: date, limit: int = 50) -> List[str]:
        if not self.db_manager:
            return []
        try:
            rows = await self.db_manager.get_hot_sectors(trade_date=target_date, limit=limit) or []
            return [str(item.get("sector_name", "")).strip() for item in rows if item.get("sector_name")]
        except Exception as e:
            logger.debug(f"读取热点题材失败: {e}")
            return []

    async def _get_hot_sector_map(self, target_date: date, limit: int = 50) -> Dict[str, Dict[str, float]]:
        """获取热点板块资金数据查找表 {sector_name: {netMoneyFlow, turnover}}"""
        if not self.db_manager:
            return {}
        try:
            rows = await self.db_manager.get_hot_sectors(trade_date=target_date, limit=limit) or []
            if not rows:
                new_rows = await self.db_manager.get_concept_board_daily(trade_date=target_date, limit=limit) or []
                rows = [
                    {
                        "sector_name": item.get("sectorName"),
                        "net_money_flow": item.get("netMoneyFlow"),
                        "turnover": item.get("turnover")
                    } for item in new_rows if item.get("sectorName")
                ]

            result = {}
            for item in rows:
                name = str(item.get("sector_name", "")).strip()
                if name:
                    result[name] = {
                        "netMoneyFlow": float(item.get("net_money_flow", 0) or 0),
                        "turnover": float(item.get("turnover", 0) or 0),
                    }
            return result
        except Exception as e:
            logger.debug(f"读取热点板块资金数据失败: {e}")
            return {}

    async def _get_hot_sector_change_map(self, target_date: date, limit: int = 100) -> Dict[str, float]:
        """获取热点板块涨跌幅查找表 {sector_name: avg_change}"""
        if not self.db_manager:
            return {}
        try:
            rows = await self.db_manager.get_hot_sectors(trade_date=target_date, limit=limit) or []
            return {
                str(item.get("sector_name", "")).strip(): float(item.get("avg_change", 0) or 0)
                for item in rows
                if item.get("sector_name")
            }
        except Exception as e:
            logger.debug(f"读取热点板块涨跌幅失败: {e}")
            return {}

    async def get_expected_hotspots(
        self,
        trade_date: str = None,
        days_ahead: int = 60,
    ) -> List[Dict[str, Any]]:
        """
        从当日新闻中提取含明确未来日期的预期热点事件。

        流程：
        1. 从 DB 读取当日 news_list
        2. 正则匹配 "X月X日" / "XXXX年X月X日" 格式的日期
        3. 筛选出 target_date 之后、days_ahead 天以内的事件
        4. 用 _extract_intel_tags() 提取关联题材
        5. 从 hot_sectors 表查询该题材的涨跌幅附加到关联题材字段
        6. 按事件日期升序返回
        """
        import re

        try:
            target_date_obj = self._parse_optional_trade_date(trade_date)
        except ValueError:
            target_date_obj = date.today()

        # 1. 读取当日新闻
        news_list: List[Dict[str, Any]] = []
        if self.db_manager:
            try:
                news_list = await self.db_manager.get_news_list(trade_date=target_date_obj) or []
            except Exception as e:
                logger.warning(f"读取新闻列表失败: {e}")

        if not news_list:
            return []

        # 2. 板块涨跌幅查找表（允许回退到前几日数据）
        change_map: Dict[str, float] = await self._get_hot_sector_change_map(target_date_obj)
        if not change_map:
            # 回退：往前最多查 7 天
            for delta in range(1, 8):
                fallback_date = target_date_obj - timedelta(days=delta)
                change_map = await self._get_hot_sector_change_map(fallback_date)
                if change_map:
                    break

        # 3. 正则：匹配 "2026年6月23日" 或 "6月23日"
        date_pattern = re.compile(r'(\d{4}年)?(\d{1,2})月(\d{1,2})日')
        current_year = target_date_obj.year

        results: List[Dict[str, Any]] = []
        seen_titles: set = set()

        for news in news_list:
            title = str(news.get("title", "")).strip()
            content = str(news.get("content", "")).strip()
            if not title or title in seen_titles:
                continue

            text = f"{title} {content[:200]}"
            matches = date_pattern.findall(text)
            if not matches:
                continue

            # 取第一个匹配日期
            year_str, month_str, day_str = matches[0]
            try:
                year = int(year_str.replace("年", "")) if year_str else current_year
                event_date = date(year, int(month_str), int(day_str))
            except (ValueError, OverflowError):
                continue

            # 只保留未来事件
            if event_date < target_date_obj:
                continue
            if (event_date - target_date_obj).days > days_ahead:
                continue

            # 4. 提取关联题材
            tags = self._extract_intel_tags({"title": title, "content": content})
            if not tags:
                continue

            theme_name = tags[0]

            # 5. 附加涨跌幅
            change_pct = change_map.get(theme_name)
            if change_pct is not None:
                sign = "+" if change_pct >= 0 else ""
                related_theme = f"{theme_name} ({sign}{change_pct:.2f}%)"
            else:
                related_theme = theme_name

            seen_titles.add(title)
            results.append({
                "summary": title,
                "fullContent": content,
                "eventDate": str(event_date),
                "relatedTheme": related_theme,
            })

        # 6. 按事件日期升序
        results.sort(key=lambda x: x["eventDate"])
        return results

    def _select_limit_stock_group(
        self,
        stock: Dict[str, Any],
        concepts: List[str],
        popularity: Dict[str, Any],
        hot_sector_names: List[str],
    ) -> str:
        candidates = []
        for key in ("theme", "industry", "label", "leader_type"):
            value = str(stock.get(key, "")).strip()
            if value and value not in {"其它", "其他", "未知", "无"}:
                candidates.append(value)

        candidates.extend(concepts)
        candidates.extend(self._split_concept_text(popularity.get("concept", "")) if popularity else [])

        searchable = " ".join(candidates + [
            str(popularity.get("reason", "")) if popularity else "",
            str(popularity.get("board_status", "")) if popularity else "",
        ])
        for sector in hot_sector_names:
            if sector and sector in searchable:
                return sector

        for item in candidates:
            if item and item not in {"总龙头", "题材龙头", "中军", "前排助攻"}:
                return item
        return "涨停个股"

    def _find_related_news(
        self,
        stock: Dict[str, Any],
        concepts: List[str],
        news_list: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        code = str(stock.get("code", "")).strip()
        name = str(stock.get("name", "")).strip()
        keywords = [str(stock.get("theme", "")), str(stock.get("industry", ""))] + concepts

        scored = []
        for news in news_list:
            title = str(news.get("title", ""))
            content = str(news.get("content", ""))
            text = f"{title} {content}"
            score = 0
            if name and name in text:
                score += 8
            if code and code in text:
                score += 5
            for keyword in keywords:
                if keyword and keyword in text:
                    score += 2
            if score > 0:
                scored.append((score, news))

        if not scored:
            return None
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return scored[0][1]

    def _build_limit_stock_logic(
        self,
        stock: Dict[str, Any],
        group_name: str,
        concepts: List[str],
        popularity: Dict[str, Any],
        news_list: List[Dict[str, Any]],
    ) -> str:
        if stock.get("reason"):
            return str(stock.get("reason", "")).strip()

        if popularity and popularity.get("reason"):
            return str(popularity.get("reason", "")).strip()

        related_news = self._find_related_news(stock, concepts, news_list)
        if related_news:
            title = str(related_news.get("title", "")).strip()
            if title:
                return f"受相关新闻「{title}」催化，叠加{group_name}方向活跃"

        label = str(stock.get("label", "")).strip()
        if label:
            return f"{label}，{group_name}方向涨停表现活跃"

        return f"{group_name}方向涨停表现活跃"

    def _is_empty_source_value(self, value: Any) -> bool:
        if value is None:
            return True
        try:
            if value != value:
                return True
        except Exception:
            pass
        text = str(value).strip()
        return text in {"", "-", "--", "None", "nan", "NaN"}

    def _source_value(self, row: Dict[str, Any], *names: str, default: Any = None) -> Any:
        for name in names:
            value = row.get(name)
            if not self._is_empty_source_value(value):
                return value
        return default

    def _safe_source_float(self, value: Any, default: float = 0.0) -> float:
        if self._is_empty_source_value(value):
            return default
        try:
            text = str(value).replace(",", "").replace("%", "").strip()
            return float(text)
        except Exception:
            return default

    def _safe_source_int(self, value: Any, default: int = 0) -> int:
        if self._is_empty_source_value(value):
            return default
        try:
            return int(float(str(value).replace(",", "").strip()))
        except Exception:
            return default

    def _format_limit_time(self, value: Any) -> str:
        if self._is_empty_source_value(value):
            return "--"
        text = str(value).strip()
        if text.isdigit():
            text = text.zfill(6)
            return f"{text[:2]}:{text[2:4]}:{text[4:6]}"
        return text

    def _normalize_limit_up_source_row(self, row: Dict[str, Any], target_date: date) -> Optional[Dict[str, Any]]:
        code = str(self._source_value(row, "代码", "code", default="")).strip()
        name = str(self._source_value(row, "名称", "name", default="")).strip()
        if not code or not name:
            return None

        first_time = self._format_limit_time(
            self._source_value(row, "首次涨停时间", "首次封板时间", "first_limit_time", default="")
        )
        last_time = self._format_limit_time(
            self._source_value(row, "最后涨停时间", "最后封板时间", "last_limit_time", default="")
        )

        reason = str(self._source_value(
            row,
            "涨停原因",
            "涨停原因类别",
            "涨停解析",
            "涨停原因明细",
            default="",
        ) or "").strip()

        return {
            "trade_date": target_date,
            "trade_time": datetime.now(),
            "data_source": "东方财富涨停池",
            "code": code,
            "name": name,
            "latest_price": self._safe_source_float(self._source_value(row, "最新价", "latest_price", default=0)),
            "change_pct": self._safe_source_float(self._source_value(row, "涨跌幅", "change_pct", default=0)),
            "first_limit_time": first_time,
            "last_limit_time": last_time,
            "open_times": self._safe_source_int(self._source_value(row, "炸板次数", "开板次数", "open_times", default=0)),
            "board_count": self._safe_source_int(self._source_value(row, "连板数", "board_count", default=1), default=1) or 1,
            "limit_stat": str(self._source_value(row, "涨停统计", "limit_stat", default="")).strip(),
            "turnover_rate": self._safe_source_float(self._source_value(row, "换手率", "turnover_rate", default=0)),
            "amount": self._safe_source_float(self._source_value(row, "成交额", "amount", default=0)),
            "seal_amount": self._safe_source_float(self._source_value(row, "封单金额", "封板资金", "封单资金", default=0)),
            "circulation_value": self._safe_source_float(self._source_value(row, "流通市值", "circulation_value", default=0)),
            "industry": str(self._source_value(row, "所属行业", "行业", "industry", default="")).strip(),
            "reason": reason,
            "raw": row,
        }

    async def _fetch_limit_up_stocks_from_source(self, target_date: date) -> List[Dict[str, Any]]:
        """从东方财富涨停池获取完整涨停股明细，并缓存到数据库。"""
        try:
            import akshare as ak
        except Exception as e:
            logger.warning(f"AkShare 不可用，无法获取完整涨停池: {e}")
            return []

        try:
            query_date = target_date.strftime("%Y%m%d")
            df = await asyncio.to_thread(ak.stock_zt_pool_em, date=query_date)
            if df is None or df.empty:
                return []

            stocks = []
            for row in df.to_dict("records"):
                normalized = self._normalize_limit_up_source_row(row, target_date)
                if normalized:
                    stocks.append(normalized)

            if stocks and self.db_manager:
                await self.db_manager.save_limit_up_stocks(stocks, trade_date=target_date, replace=True)
            return stocks
        except Exception as e:
            logger.warning(f"获取完整涨停池失败: {e}")
            return []

    async def _get_complete_limit_up_stocks(self, target_date: date, refresh: bool = False) -> List[Dict[str, Any]]:
        if not self.db_manager:
            return []

        if not refresh:
            stocks = await self.db_manager.get_limit_up_stocks(trade_date=target_date)
            if stocks:
                return stocks

        stocks = await self._fetch_limit_up_stocks_from_source(target_date)
        if stocks:
            return stocks

        return await self.db_manager.get_limit_up_stocks(trade_date=target_date)

    async def save_news_limit_stocks_cache(self, target_date: date = None) -> bool:
        """定时任务调用，将涨停股池聚合结果更新到缓存库"""
        if not self.db_manager:
            return False
        if not target_date:
            target_date = datetime.now().date()
        logger.info(f"开始后台聚合封板资金数据 (日期: {target_date})")
        
        # 强制刷新计算（缓存全量题材组，读取时按调用方 group_limit 切片）
        result = await self.get_news_limit_stocks(
            trade_date=str(target_date),
            group_limit=1000,
            stock_limit=150,
            refresh=True
        )
        
        if result and result.get("groups"):
            success = await self.db_manager.save_news_limit_stocks_cache(target_date, {
                "groups": result["groups"],
                "totalCount": result.get("totalCount", 0),
                "sectorCount": result.get("sectorCount", 0),
                "mainNetTotal": result.get("mainNetTotal"),
                "mainNetScope": result.get("mainNetScope", "limit_stocks_dedup"),
            })
            if success:
                logger.info(f"封板资金缓存更新成功 (板块数: {len(result['groups'])})")
                return True
        return False

    async def _get_sector_fund_flow_rank(self) -> List[Dict[str, Any]]:
        """获取概念及行业资金流排名（优先东财原生异步接口，回退至本地 DB）"""
        try:
            from stock_ai_system.eastmoney_api import fetch_all_sector_fund_flows
            flow_map = await fetch_all_sector_fund_flows()
            if flow_map:
                return [{"name": name, "netMoneyFlow": val} for name, val in flow_map.items()]
        except Exception as e:
            logger.warning(f"通过东财原生接口获取板块资金流失败: {e}")

        # 兜底回退：从本地 concept_board_daily 读取
        if self.db_manager:
            try:
                rows = await self.db_manager.get_concept_board_daily(limit=600)
                if rows:
                    return [
                        {
                            "name": str(r.get("sectorName", "")).strip(),
                            "netMoneyFlow": round(float(r.get("netMoneyFlow", 0)) / 1e8, 2),
                        }
                        for r in rows
                        if r.get("sectorName")
                    ]
            except Exception as e:
                logger.warning(f"从本地数据库读取板块资金流兜底失败: {e}")

        return []

    @staticmethod
    def _calc_dedup_stocks_main_net_yi(stocks_iter) -> Optional[float]:
        """按独立股票代码去重汇总主力净流入（元 -> 亿元），无有效资金流数据时返回 None。"""
        seen: Dict[str, float] = {}
        for item in stocks_iter:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code", "")).strip()
            if not code or code in seen:
                continue
            flow = item.get("mainNetInflow")
            if flow is None or flow == "":
                continue
            try:
                val = float(flow)
            except (TypeError, ValueError):
                continue
            if math.isfinite(val):
                seen[code] = val
        if not seen:
            return None
        return round(sum(seen.values()) / 1e8, 2)

    async def get_news_limit_stocks(
        self,
        trade_date: str = None,
        group_limit: int = 5,
        stock_limit: int = 50,
        refresh: bool = False,
    ) -> Dict[str, Any]:
        """聚合新闻情报站右侧“每日新闻涨停个股”数据。全面转向基于东财高可用原生接口与本地DB"""
        if not self.db_manager:
            return {"tradeDate": "", "groups": []}

        try:
            target_date = self._parse_optional_trade_date(trade_date)
        except ValueError:
            return {"tradeDate": trade_date or "", "groups": []}

        # 尝试读缓存 (若缓存中全为 0 污染数据，自动失效重新计算)
        if not refresh:
            try:
                cached_data = await self.db_manager.get_news_limit_stocks_cache(target_date)
                if cached_data is not None:
                    groups_raw = cached_data if isinstance(cached_data, list) else cached_data.get("groups", [])
                    has_valid_flow = any(g.get("netMoneyFlow", 0) != 0 for g in groups_raw) if groups_raw else True
                    if has_valid_flow:
                        if isinstance(cached_data, list):
                            cached_groups = cached_data
                            total_count = sum(len(item.get("stocks", [])) for item in cached_groups[:group_limit])
                            sector_count = len(cached_groups)
                            main_net_total = self._calc_dedup_stocks_main_net_yi(
                                s for item in cached_groups for s in (item.get("stocks") or [])
                            )
                        else:
                            cached_groups = cached_data.get("groups", [])
                            total_count = cached_data.get("totalCount", 0)
                            sector_count = cached_data.get("sectorCount", 0)
                            if cached_data.get("mainNetScope") == "limit_stocks_dedup":
                                main_net_total = cached_data.get("mainNetTotal")
                            else:
                                # 兼容旧版将全市场重叠板块相加的缓存，动态按个股去重重算
                                main_net_total = self._calc_dedup_stocks_main_net_yi(
                                    s for item in cached_groups for s in (item.get("stocks") or [])
                                )

                        limited_groups = []
                        for group in cached_groups[:group_limit]:
                            group_copy = dict(group)
                            group_copy["stocks"] = group.get("stocks", [])[:stock_limit]
                            limited_groups.append(group_copy)
                            
                        return {
                            "tradeDate": str(target_date),
                            "dataSource": "limit_up_stocks_cache",
                            "totalCount": total_count,
                            "sectorCount": sector_count,
                            "mainNetTotal": main_net_total,
                            "mainNetScope": "limit_stocks_dedup",
                            "groups": limited_groups,
                        }
            except Exception as e:
                logger.warning(f"读取封板资金缓存失败: {e}")

        # 实时计算：1. 获取板块资金流排名
        sector_ranks = await self._get_sector_fund_flow_rank()
        sector_funds_map = {item["name"]: item["netMoneyFlow"] for item in sector_ranks}
        sector_count = len(sector_ranks)

        # 2. 获取当日涨停数据
        from stock_ai_system.get_zt_data import get_ztgc_today
        import pandas as pd
        try:
            zt_df = await asyncio.to_thread(get_ztgc_today, date=target_date.strftime("%Y%m%d"))
        except Exception as e:
            logger.error(f"获取涨停池失败: {e}")
            zt_df = None

        if not zt_df: # zt_df is a list
            return {
                "tradeDate": str(target_date),
                "dataSource": "empty",
                "totalCount": 0,
                "sectorCount": sector_count,
                "mainNetTotal": None,
                "mainNetScope": "limit_stocks_dedup",
                "groups": [],
            }

        # 转换为字典列表
        limit_stocks = []
        for row in zt_df: # zt_df is already a list of dicts
            limit_stocks.append({
                "code": str(row.get("代码", "")).strip(),
                "name": str(row.get("名称", "")).strip(),
                "latest_price": float(row.get("最新价", 0) or 0),
                "change_pct": float(row.get("涨跌幅", 0) or 0),
                "amount": float(row.get("成交额", 0) or 0),
                "turnover_rate": float(row.get("换手率", 0) or 0),
                "seal_amount": float(row.get("封板资金", 0) or 0),
                "first_limit_time": str(row.get("首次封板时间", "")),
                "last_limit_time": str(row.get("最后封板时间", "")),
                "open_times": int(row.get("炸板次数", 0) or 0),
                "limit_stat": str(row.get("涨停统计", "")),
                "board_count": int(row.get("连板数", 0) or 0),
                "industry": str(row.get("所属行业", "")),
            })

        total_limit_count = len(limit_stocks) # 所有独立的涨停股数

        # 3. 获取股票映射与全市场个股主力净额快照
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            concept_map = load_concept_map()
        except Exception as e:
            logger.debug(f"读取股票概念映射失败: {e}")
            concept_map = {}

        # 尝试获取全市场个股快照以补充个股真实主力净额
        stock_snapshot_map = {}
        try:
            from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
            stock_snapshot_map = await fetch_all_stocks_snapshot_cached(ttl_seconds=60)
        except Exception as e:
            logger.debug(f"读取全市场个股快照补充资金流失败: {e}")

        # 过滤非实质性、行情统计类宽泛杂质标签，聚焦核心行业与实质性题材
        IGNORED_CONCEPTS = {
            "微利股", "百日新高", "题材股", "东方财富热股", "近期新高", "昨日二板以上表现",
            "高市净率", "昨日高换手", "昨日首板", "破发股", "破净股", "亏损股", "低价股",
            "中价股", "高价股", "昨日振幅", "最近多板", "昨日连板", "昨日连板_含一字",
            "昨日涨停", "昨日涨停_含一字", "标准普尔", "富时罗素", "MSCI中国", "沪股通",
            "深股通", "融资融券", "转融券标的", "央企国企改革", "国企改革", "地方国企改革",
            "机构重仓", "社保重仓", "基金重仓", "QFII重仓", "证金持股", "预盈预增",
            "股权激励", "重组概念", "送转预期", "股权转让", "互联金融", "创投",
            "2026中报预增", "2026三季报预增", "2026中报首亏", "股权集中",
        }

        grouped = {}
        for stock in limit_stocks:
            code = stock["code"]
            # 从快照获取个股主力净额（单位：元），只取一次并挂载用于全量涨停股去重汇总
            snap = stock_snapshot_map.get(code, {})
            main_net_inflow = snap.get("netMoneyFlow")
            stock["mainNetInflow"] = main_net_inflow

            raw_concepts = list(concept_map.get(code, []) or [])
            # 过滤杂质标签
            valid_concepts = [c for c in raw_concepts if c and c not in IGNORED_CONCEPTS and not c.startswith(("昨日", "2024", "2025", "2026"))]
            if not valid_concepts and stock.get("industry"):
                valid_concepts = [stock.get("industry")]
            if not valid_concepts:
                valid_concepts = ["其他题材"]
                
            for concept in valid_concepts:
                if concept not in grouped:
                    grouped[concept] = []
                
                board_count = stock["board_count"]
                record = f"{board_count}板" if board_count > 0 else "--"
                open_times = stock["open_times"]
                turnover_rate = stock["turnover_rate"]
                turnover_text = f"{turnover_rate:.2f}%" if turnover_rate else "--"

                # 生成涨停原因与涨停解读
                # 涨停原因优先展示个股的核心概念（排除宽泛概念），若无则降级所属行业
                reason_text = " + ".join(valid_concepts[:3]) if valid_concepts else stock.get("industry", "--")
                
                # 涨停解读：结合封单资金、首封时间、炸板及连板状态生成专业盘口解读
                seal_yi = (stock["seal_amount"] or 0) / 100000000.0
                first_t = stock["first_limit_time"] or "--"
                logic_parts = []
                if board_count > 1:
                    logic_parts.append(f"{board_count}连板龙头")
                elif board_count == 1:
                    logic_parts.append("首板突破")
                
                if first_t.startswith("0925") or first_t.startswith("09:25"):
                    logic_parts.append("一字集合竞价秒封")
                elif first_t and first_t != "--":
                    logic_parts.append(f"{first_t[:2]}:{first_t[2:4] if len(first_t)>=4 else first_t}早盘封板" if first_t < "1130" else f"{first_t[:2]}:{first_t[2:4] if len(first_t)>=4 else first_t}封板")
                
                if seal_yi >= 1.0:
                    logic_parts.append(f"封单{seal_yi:.2f}亿资金坚决")
                elif seal_yi > 0:
                    logic_parts.append(f"封单{seal_yi * 10000:.0f}万")
                    
                if open_times > 0:
                    logic_parts.append(f"盘中开板{open_times}次换手充分")

                logic_text = "，".join(logic_parts) if logic_parts else f"所属【{stock.get('industry', '题材')}】，首封时间【{first_t}】"

                grouped[concept].append({
                    "date": str(target_date),
                    "name": stock["name"],
                    "code": code,
                    "firstTime": stock["first_limit_time"] or "--",
                    "bombed": open_times > 0,
                    "record": record,
                    "turnover": turnover_text,
                    "turnoverRate": turnover_rate,
                    "latestPrice": stock["latest_price"],
                    "sealAmount": stock["seal_amount"],
                    "amount": stock["amount"], # 单股成交额
                    "mainNetInflow": main_net_inflow, # 单股主力净流入(元)
                    "limitStat": stock["limit_stat"] or record or "--",
                    "reason": reason_text,
                    "industry": stock["industry"],
                    "logic": logic_text,
                    "boardCount": board_count,
                    "changePct": stock["change_pct"],
                    "openTimes": open_times,
                    "lastTime": stock["last_limit_time"] or "--",
                })

        # 4. 按板块内涨停个股数量倒序排列（爆发主力题材排在最前），数量相同时按资金流向倒序
        sorted_concepts = sorted(
            grouped.keys(),
            key=lambda name: (len(grouped[name]), sector_funds_map.get(name, -999999.0)),
            reverse=True
        )

        groups = []
        for name in sorted_concepts:
            stocks = sorted(
                grouped[name],
                key=lambda item: (-int(item.get("boardCount") or 0), item.get("firstTime") or "99:99:99"),
            )
            # 根据板块内所有涨停股的“成交额”之和来替代 turnover
            sector_turnover = sum((float(s.get("amount") or 0) / 100000000.0) for s in stocks)

            groups.append({
                "id": f"{target_date}-{name}",
                "name": name,
                "netMoneyFlow": sector_funds_map.get(name, 0),
                "turnover": sector_turnover,
                "stocks": stocks[:stock_limit],
            })

        main_net_total = self._calc_dedup_stocks_main_net_yi(limit_stocks)

        return {
            "tradeDate": str(target_date),
            "dataSource": "akshare",
            "totalCount": total_limit_count,
            "sectorCount": sector_count,
            "mainNetTotal": main_net_total,
            "mainNetScope": "limit_stocks_dedup",
            "groups": groups[:group_limit],
        }

    async def _get_sentiment_trend(self, days: int = 7, end_date: date = None) -> List[Dict[str, Any]]:
        """
        获取近N天的情绪趋势（始终从 news_list 表实时聚合，确保与当日数据一致）

        参数:
            days: 天数
            end_date: 趋势结束日期，不指定则使用今天

        返回:
            list: 趋势数据
        """
        if not self.db_manager:
            return []

        if end_date is None:
            end_date = datetime.now().date()

        dates = [end_date - timedelta(days=i) for i in range(days - 1, -1, -1)]
        tasks = [self.db_manager.get_daily_sentiment_stats(d) for d in dates]
        stats_results = await asyncio.gather(*tasks, return_exceptions=True)

        trend = []
        for check_date, day_stats in zip(dates, stats_results):
            if isinstance(day_stats, dict) and day_stats.get("total_count", 0) > 0:
                trend.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "positive_count": day_stats.get("positive_count", 0),
                    "neutral_count": day_stats.get("neutral_count", 0),
                    "negative_count": day_stats.get("negative_count", 0),
                    "total_count": day_stats.get("total_count", 0),
                    "avg_sentiment_score": day_stats.get("avg_sentiment_score", 0.0),
                })
            else:
                trend.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "positive_count": 0,
                    "neutral_count": 0,
                    "negative_count": 0,
                    "total_count": 0,
                    "avg_sentiment_score": 0.0,
                })

        return trend

    async def get_ai_overview(self, retry_count: int = 3, trade_date: str = None) -> Dict[str, Any]:
        """
        获取 AI 新闻分析聚合数据

        聚合计算层数据（情绪统计、关键词、趋势）+ 结构化 AI 分析内容。
        返回 6 个板块：marketProfile, sentimentIndex, hotFocus, eventChain,
        cycleSentiment, industryTrends
        """
        analysis_date = self._resolve_analysis_date(trade_date)
        overview = await self.get_news_overview(retry_count=retry_count, trade_date=trade_date)
        is_fallback = False
        fallback_date = ""
        fallback_time = ""

        # 若请求当日数据（未传 trade_date 或传的是今天），但当前概览尚无有效的大模型 AI 分析，
        # 则自动智能回退查找历史最近一次有效的大模型研报，保证页面展示上一次最新分析内容
        today_str = datetime.now().strftime("%Y-%m-%d")
        is_today_query = (not trade_date) or (str(analysis_date) == today_str)

        ai_data = overview.get("ai_analysis_json", {}) if overview else {}
        if is_today_query and (not ai_data or not isinstance(ai_data, dict) or not ai_data.get("market_characteristics")):
            if self.db_manager:
                latest_valid = await self.db_manager.get_latest_news_overview_with_ai()
                if latest_valid and latest_valid.get("ai_analysis_json"):
                    rec_date = str(latest_valid.get("trade_date", ""))
                    if rec_date and rec_date != today_str:
                        is_fallback = True
                        fallback_date = rec_date
                        fallback_time = str(latest_valid.get("update_time", ""))
                    ai_data = latest_valid.get("ai_analysis_json", {})
                    # 若今日概览完全为空或新闻为0，借用该条有效记录兜底，防止组件全空崩溃
                    if not overview or overview.get("total_count", 0) == 0:
                        overview = latest_valid

        if not overview:
            overview = {
                "total_count": 0, "positive_count": 0, "neutral_count": 0,
                "negative_count": 0, "positive_pct": 0, "neutral_pct": 0,
                "negative_pct": 0, "keywords": [], "top_negative": [],
                "trend": [], "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }

        total = overview.get("total_count", 0)
        pos_pct = overview.get("positive_pct", 0)
        neg_pct = overview.get("negative_pct", 0)
        keywords = overview.get("keywords", [])
        trend = overview.get("trend", [])

        # --- 情绪综合指数 (0-100) ---
        sentiment_score = self._calc_sentiment_index(overview, trend)

        # --- 较昨日新闻数量变化 ---
        news_count_change = await self._calc_news_count_change(analysis_date, total, trend)

        # --- 默认调用原生构建逻辑获取基础数据架构 ---
        market_profile = self._analyze_market_profile(
            overview,
            trend,
            analysis_date=analysis_date,
            news_count_change=news_count_change,
        )
        hot_focus = self._build_hot_focus(keywords, overview)
        event_chain = self._build_event_chain(overview)
        cycle_sentiment = self._build_cycle_sentiment(overview, trend)
        industry_trends = self._build_industry_trends(keywords)

        # --- 读取大模型分析结果并深度覆盖 ---
        if ai_data:
            # 1. 覆盖市场特征和风险提示
            ai_char = ai_data.get("market_characteristics", "")
            if ai_char:
                market_profile["conclusion"] = ai_char
                market_profile["features"] = ["基于大语言模型深度提炼", "实时市场情绪解析"]
            
            ai_risk = ai_data.get("risk_warning", "")
            if ai_risk:
                market_profile["riskNote"] = ai_risk

            # 2. 覆盖热点聚焦
            ai_hot = ai_data.get("hot_labels", {})
            if ai_hot:
                # 重新映射行业板块
                if "industry" in ai_hot and isinstance(ai_hot["industry"], list):
                    hot_focus["hotIndustries"] = [{"name": n, "heat": 90 + i} for i, n in enumerate(ai_hot["industry"][:5])]
                # 重新映射概念主题
                if "concept" in ai_hot and isinstance(ai_hot["concept"], list):
                    hot_focus["conceptThemes"] = [{"name": n, "heat": 85 + i, "trend": "up"} for i, n in enumerate(ai_hot["concept"][:5])]
                # 重新映射风格板块
                if "style" in ai_hot and isinstance(ai_hot["style"], list):
                    hot_focus["styleSectors"] = [{"name": n, "performance": round(2.0 - i*0.5, 1)} for i, n in enumerate(ai_hot["style"][:4])]

            # 3. 覆盖事件链与逻辑推演
            ai_events = ai_data.get("core_events", [])
            if ai_events:
                event_chain["events"] = [
                    {
                        "time": datetime.now().strftime("%H:%M"),
                        "title": e.get("title", ""),
                        "level": "high",
                        "impact": "positive" if i % 2 == 0 else "neutral"
                    } for i, e in enumerate(ai_events[:5])
                ]
            
            ai_deduction = ai_data.get("logical_deduction", {})
            if ai_deduction:
                event_chain["deduction"] = {
                    "macro": {"title": "宏观影响", "content": ai_deduction.get("macro", ""), "indicators": event_chain.get("deduction", {}).get("macro", {}).get("indicators", [])},
                    "meso": {"title": "中观影响", "content": ai_deduction.get("mid", ""), "indicators": event_chain.get("deduction", {}).get("meso", {}).get("indicators", [])},
                    "micro": {"title": "微观影响", "content": ai_deduction.get("micro", ""), "indicators": event_chain.get("deduction", {}).get("micro", {}).get("indicators", [])},
                }

            ai_invest = ai_data.get("investment_directions", {})
            if ai_invest:
                pos = ai_invest.get("positive", [])
                neg = ai_invest.get("negative", [])
                event_chain["allocation"] = {
                    "title": "大模型建议配置",
                    "items": [item.get("name", "") for item in pos] if pos else ["无明确建议"]
                }
                event_chain["riskAvoidance"] = {
                    "title": "大模型建议规避",
                    "items": [item.get("name", "") for item in neg] if neg else ["无明确建议"]
                }

            # 4. 覆盖周期定位
            ai_cycle = ai_data.get("cycle_position", {})
            if ai_cycle:
                stage = ai_cycle.get("stage", "")
                if stage:
                    cycle_sentiment["cyclePhase"] = stage
                sentiment = ai_cycle.get("sentiment", "")
                if sentiment:
                    cycle_sentiment["behaviorFeatures"] = [{"label": "大模型感知", "value": sentiment}]

            # 5. 覆盖产业趋势
            ai_industry_trends = ai_data.get("industry_trends", [])
            if ai_industry_trends and isinstance(ai_industry_trends, list):
                color_map = {
                    "growth": "#409EFF",
                    "mature": "#909399",
                    "sentiment": "#F56C6C"
                }
                new_trends = []
                for item in ai_industry_trends:
                    lc = item.get("lifecycle", "mature")
                    new_trends.append({
                        "name": item.get("name", ""),
                        "lifecycle": lc,
                        "lifecycleLabel": item.get("lifecycleLabel", ""),
                        "tags": item.get("tags", []),
                        "phaseFeature": item.get("phaseFeature", ""),
                        "insight": item.get("insight", ""),
                        "color": color_map.get(lc, "#409EFF")
                    })
                if new_trends:
                    industry_trends = new_trends

        return {
            "marketProfile": market_profile,

            "sentimentIndex": {
                "score": sentiment_score,
                "level": self._sentiment_level(sentiment_score),
                "positivePct": round(pos_pct, 1),
                "neutralPct": round(overview.get("neutral_pct", 0), 1),
                "negativePct": round(neg_pct, 1),
                "trend": self._sentiment_trend_direction(trend),
            },
            "hotFocus": hot_focus,
            "eventChain": event_chain,
            "cycleSentiment": cycle_sentiment,
            "industryTrends": industry_trends,
            "analysisDate": analysis_date.strftime("%Y-%m-%d"),
            "updateTime": (fallback_time if is_fallback else (overview.get("update_time") if overview else None)) or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "isFallback": is_fallback,
            "fallbackDate": fallback_date,
            "fallbackTime": fallback_time,
        }

    @staticmethod
    def _resolve_analysis_date(trade_date: str = None) -> date:
        """解析 AI 分析使用的日期，未指定时默认今天。"""
        if not trade_date:
            return date.today()
        try:
            return datetime.strptime(str(trade_date), "%Y-%m-%d").date()
        except ValueError:
            logger.warning(f"无效日期格式: {trade_date}")
            return date.today()

    async def _calc_news_count_change(self, analysis_date: date, current_count: int, trend: list = None) -> Dict[str, Any]:
        """计算较昨日新闻数量变化。"""
        previous_date = analysis_date - timedelta(days=1)
        previous_count = None

        if self.db_manager:
            try:
                prev_stats = await self.db_manager.get_daily_sentiment_stats(previous_date)
                if prev_stats:
                    previous_count = int(prev_stats.get("total_count", 0))
                else:
                    prev_overview = await self.db_manager.get_news_overview(trade_date=previous_date)
                    if prev_overview:
                        previous_count = int(prev_overview.get("total_count", 0))
            except Exception as e:
                logger.warning(f"获取 {previous_date} 新闻数量失败: {e}")

        if previous_count is None and trend:
            previous_date_str = previous_date.strftime("%Y-%m-%d")
            for item in trend:
                if item.get("date") == previous_date_str:
                    previous_count = int(item.get("total_count", 0))
                    break

        change = None if previous_count is None else current_count - previous_count
        change_pct = None
        if previous_count and previous_count > 0 and change is not None:
            change_pct = round(change / previous_count * 100, 1)

        return {
            "previousDate": previous_date.strftime("%Y-%m-%d"),
            "previousNewsCount": previous_count,
            "newsCountChange": change,
            "newsCountChangePct": change_pct,
            "newsCountChangeRate": change_pct,
        }

    def _calc_sentiment_index(self, overview: Dict, trend: list) -> int:
        """计算情绪综合指数 0-100"""
        pos = overview.get("positive_pct", 0)
        neg = overview.get("negative_pct", 0)
        neu = overview.get("neutral_pct", 0)
        base = 50 + (pos - neg) * 0.8 + neu * 0.1

        if trend and len(trend) >= 2:
            recent = trend[-1]
            prev = trend[-2]
            if recent.get("total_count", 0) > 0 and prev.get("total_count", 0) > 0:
                delta = recent.get("positive_count", 0) - prev.get("positive_count", 0)
                base += delta * 2

        return max(5, min(95, int(base)))

    @staticmethod
    def _sentiment_level(score: int) -> str:
        if score >= 75:
            return "积极"
        elif score >= 60:
            return "偏积极"
        elif score >= 45:
            return "中性"
        elif score >= 30:
            return "偏谨慎"
        else:
            return "谨慎"

    @staticmethod
    def _sentiment_trend_direction(trend: list) -> str:
        if not trend or len(trend) < 2:
            return "持平"
        recent = sum(t.get("positive_count", 0) for t in trend[-2:])
        older = sum(t.get("positive_count", 0) for t in trend[:2])
        if recent > older * 1.1:
            return "上升"
        elif recent < older * 0.9:
            return "下降"
        return "持平"

    def _analyze_market_profile(
        self,
        overview: Dict,
        trend: list,
        analysis_date: date = None,
        news_count_change: Dict[str, Any] = None,
    ) -> Dict:
        """生成市场特征和 AI 研判"""
        analysis_date = analysis_date or date.today()
        news_count_change = news_count_change or {}
        pos = overview.get("positive_pct", 0)
        neg = overview.get("negative_pct", 0)
        total = overview.get("total_count", 0)
        keywords = overview.get("keywords", [])

        top_words = [k["name"] for k in keywords[:10]] if keywords else []
        tech_words = {"AI", "人工智能", "算力", "芯片", "半导体", "机器人", "CPO", "光模块",
                      "大模型", "智能", "数据", "信创", "自动驾驶", "新能源", "光伏", "储能"}
        matched_tech = [w for w in top_words if w in tech_words]

        features = []
        if pos > 45:
            features.append("市场情绪偏暖，多头占优")
        elif neg > 45:
            features.append("市场情绪偏冷，空头占优")
        else:
            features.append("多空均衡，市场分歧明显")

        if total > 100:
            features.append("信息量密集，舆情活跃度处于高位")
        elif total > 50:
            features.append("舆情活跃度适中")
        else:
            features.append("舆情活跃度偏低，市场关注度不足")

        if matched_tech:
            features.append(f"科技题材关注度领先（{','.join(matched_tech[:3])}）")

        conclusion = "市场情绪"
        ai_conclusion = ""
        risk_note = ""

        if pos > 50:
            ai_conclusion = "积极信号占主导，科技成长风格交投热度较高。复盘可重点跟踪 AI 算力、半导体等主线方向的资金延续性与轮动节奏。"
            risk_note = "注意高位题材获利回吐压力，警惕短期情绪过热后的技术性回调。"
        elif neg > 50:
            ai_conclusion = "市场风险偏好回落，避险情绪升温。盘面整体趋于防御，复盘需重点观察防御性板块抗跌表现与情绪企稳信号。"
            risk_note = "警惕恐慌情绪蔓延导致的非理性杀跌，关注政策面维稳信号。"
        elif pos > neg:
            ai_conclusion = "情绪偏积极但分歧仍在，结构性行情延续。题材内部分化明显，需结合基本面与估值匹配度观察前排核心承接。"
            risk_note = "板块轮动加快，追高风险加大。警惕北向资金短期波动对权重股的影响。"
        else:
            ai_conclusion = "市场情绪偏谨慎，资金观望氛围浓厚。盘面处于方向选择窗口，需密切跟踪成交量变化与政策面边际信号。"
            risk_note = "市场处于方向选择窗口，交投活跃度偏低，需注意短期波动与外部环境扰动风险。"

        return {
            "analysisDate": analysis_date.strftime("%Y-%m-%d"),
            "newsCount": total,
            "previousDate": news_count_change.get("previousDate"),
            "previousNewsCount": news_count_change.get("previousNewsCount"),
            "newsCountChange": news_count_change.get("newsCountChange"),
            "newsCountChangePct": news_count_change.get("newsCountChangePct"),
            "newsCountChangeRate": news_count_change.get("newsCountChangeRate"),
            "features": features,
            "conclusion": ai_conclusion,
            "riskNote": risk_note,
        }

    def _build_hot_focus(self, keywords: list, overview: Dict) -> Dict:
        """构建热点聚焦数据"""
        industry_keywords = {
            "半导体": "industry", "芯片": "industry", "AI算力": "industry",
            "光伏": "industry", "储能": "industry", "锂电池": "industry",
            "医药": "industry", "白酒": "industry", "券商": "industry",
            "银行": "industry", "地产": "industry", "军工": "industry",
        }
        concept_keywords = {
            "CPO": "concept", "光模块": "concept", "机器人": "concept",
            "数据要素": "concept", "信创": "concept", "自动驾驶": "concept",
            "低空经济": "concept", "商业航天": "concept", "合成生物": "concept",
            "固态电池": "concept", "氢能": "concept", "数字经济": "concept",
        }
        style_keywords = {
            "大盘": "style", "小盘": "style", "成长": "style", "价值": "style",
            "红利": "style", "微盘": "style",
        }

        hot_industries = []
        concept_themes = []
        style_sectors = []
        risk_tags = []

        word_map = {k["name"]: k["value"] for k in keywords} if keywords else {}

        for word, wtype in industry_keywords.items():
            if word in word_map:
                hot_industries.append({
                    "name": word, "heat": min(99, word_map[word] * 3 + 40),
                    "type": "industry",
                })

        for word, wtype in concept_keywords.items():
            if word in word_map:
                concept_themes.append({
                    "name": word, "heat": min(99, word_map[word] * 3 + 40),
                    "trend": "up", "type": "concept",
                })

        for word, wtype in style_keywords.items():
            if word in word_map:
                style_sectors.append({
                    "name": word, "performance": round(word_map[word] * 0.5, 2),
                    "type": "style",
                })

        hot_industries.sort(key=lambda x: x["heat"], reverse=True)
        concept_themes.sort(key=lambda x: x["heat"], reverse=True)

        if overview.get("negative_pct", 0) > 35:
            risk_tags.append({"name": "情绪偏冷", "level": "warning", "type": "risk"})
        if overview.get("positive_pct", 0) > 55:
            risk_tags.append({"name": "短期过热", "level": "warning", "type": "risk"})
        risk_tags.append({"name": "轮动加速", "level": "info", "type": "risk"})

        return {
            "hotIndustries": hot_industries[:8],
            "conceptThemes": concept_themes[:8],
            "styleSectors": style_sectors[:6],
            "riskTags": risk_tags,
        }

    def _build_event_chain(self, overview: Dict) -> Dict:
        """构建事件链与逻辑推演"""
        pos = overview.get("positive_pct", 0)
        neg = overview.get("negative_pct", 0)

        events = [
            {"time": "盘前", "title": "隔夜外盘涨跌互现，美股科技股走强",
             "level": "macro", "impact": "positive" if pos > 40 else "neutral"},
            {"time": "09:30", "title": "A股开盘，市场情绪" + ("偏暖" if pos > 45 else "偏谨慎"),
             "level": "macro", "impact": "positive" if pos > 45 else "negative"},
            {"time": "10:30", "title": "行业板块分化，资金向" + ("科技成长" if pos > neg else "防御板块") + "集中",
             "level": "meso", "impact": "positive"},
            {"time": "13:00", "title": "午后市场" + ("维持强势震荡" if pos > 40 else "延续弱势整理"),
             "level": "meso", "impact": "positive" if pos > 40 else "negative"},
            {"time": "14:30", "title": "尾盘资金" + ("小幅流入" if pos > neg else "流出加速"),
             "level": "micro", "impact": "positive" if pos > neg else "negative"},
        ]

        direction = "偏多" if pos > 45 else ("偏空" if neg > 45 else "中性")

        return {
            "events": events,
            "deduction": {
                "macro": {
                    "title": "宏观层面",
                    "subtitle": "政策与流动性",
                    "content": f"当前宏观环境整体{direction}，流动性维持合理充裕。"
                              f"政策端持续发力稳增长，市场对经济复苏预期逐步改善。",
                    "indicators": [
                        {"label": "流动性", "value": "合理充裕", "trend": "stable"},
                        {"label": "政策力度", "value": "积极", "trend": "up"},
                        {"label": "外部环境", "value": "分化", "trend": "down"},
                    ],
                },
                "meso": {
                    "title": "中观层面",
                    "subtitle": "产业与资金",
                    "content": f"行业轮动加速，资金从传统板块向科技成长切换。"
                              f"AI产业链景气度持续走高，成为市场核心主线。",
                    "indicators": [
                        {"label": "资金流向", "value": "科技成长", "trend": "up"},
                        {"label": "行业景气", "value": "结构性分化", "trend": "stable"},
                        {"label": "产业趋势", "value": "AI为主线", "trend": "up"},
                    ],
                },
                "micro": {
                    "title": "微观层面",
                    "subtitle": "筹码与情绪",
                    "content": f"市场情绪{direction}，个股活跃度{'提升' if pos > 40 else '下降'}。"
                              f"龙头股筹码集中度提升，资金聚焦核心标的。",
                    "indicators": [
                        {"label": "个股活跃度", "value": "中等偏高" if pos > 40 else "中等偏低", "trend": "up" if pos > 40 else "down"},
                        {"label": "筹码集中度", "value": "提升", "trend": "up"},
                        {"label": "赚钱效应", "value": "回升" if pos > 40 else "回落", "trend": "up" if pos > 40 else "down"},
                    ],
                },
            },
            "allocation": {
                "title": "潜在配置方向",
                "items": ["AI算力基建", "半导体设备材料", "数据要素", "机器人产业链", "低空经济"],
            },
            "riskAvoidance": {
                "title": "重点规避领域",
                "items": ["纯概念炒作题材", "业绩持续亏损个股", "大比例解禁标的", "高位次新股"],
            },
        }

    def _build_cycle_sentiment(self, overview: Dict, trend: list) -> Dict:
        """构建周期定位与情绪监控"""
        pos = overview.get("positive_pct", 0)
        neg = overview.get("negative_pct", 0)
        keywords = overview.get("keywords", [])

        word_names = {k["name"] for k in keywords} if keywords else set()

        growth_keywords = {"增长", "复苏", "扩张", "景气", "盈利", "订单", "扩产"}
        inflation_keywords = {"涨价", "通胀", "CPI", "PPI", "原材料", "成本"}

        growth_momentum = 50 + len(word_names & growth_keywords) * 6
        inflation_expect = 40 + len(word_names & inflation_keywords) * 5

        growth_momentum = min(95, max(10, growth_momentum))
        inflation_expect = min(90, max(10, inflation_expect))

        if pos > 50 and growth_momentum > 55:
            phase = "复苏扩张"
        elif pos < 40 and growth_momentum < 45:
            phase = "收缩筑底"
        elif growth_momentum > 55:
            phase = "增长阶段"
        else:
            phase = "震荡整理"

        return {
            "cyclePhase": phase,
            "growthMomentum": growth_momentum,
            "inflationExpectation": inflation_expect,
            "radar": [
                {"name": "敏感度", "value": min(90, max(15, 50 + (pos - neg) * 0.6)), "max": 100},
                {"name": "波动性", "value": min(90, max(15, 60 - pos * 0.3 + neg * 0.3)), "max": 100},
                {"name": "一致性", "value": min(90, max(15, 50 + (pos - neg) * 0.4)), "max": 100},
                {"name": "积极性", "value": min(90, max(15, pos * 0.8)), "max": 100},
                {"name": "持续性", "value": min(90, max(15, 45 + len(trend) * 3)), "max": 100},
            ],
            "behaviorFeatures": [
                {"label": "追涨意愿", "value": "强" if pos > 50 else ("弱" if pos < 35 else "中等")},
                {"label": "恐慌指数", "value": "低" if neg < 25 else ("高" if neg > 45 else "中等")},
                {"label": "轮动速度", "value": "快" if len(word_names) > 30 else ("慢" if len(word_names) < 15 else "中等")},
                {"label": "资金偏好", "value": "成长" if pos > 45 else ("防御" if neg > 40 else "均衡")},
            ],
        }

    def _build_industry_trends(self, keywords: list) -> list:
        """构建产业趋势卡片"""
        word_map = {k["name"]: k["value"] for k in keywords} if keywords else {}

        industries = [
            {
                "name": "AI算力基建",
                "lifecycle": "growth",
                "lifecycleLabel": "成长期",
                "tags": ["算力", "CPO", "服务器", "数据中心"],
                "phaseFeature": "需求爆发期，全球AI资本开支持续上调",
                "insight": "算力是AI时代的基础设施，确定性最强。关注光模块、服务器、散热等细分方向，龙头公司订单能见度已延伸至2027年。",
                "color": "#409EFF",
            },
            {
                "name": "半导体国产替代",
                "lifecycle": "growth",
                "lifecycleLabel": "成长期",
                "tags": ["设备", "材料", "EDA", "先进封装"],
                "phaseFeature": "国产化率加速提升，政策持续加码",
                "insight": "外部制裁倒逼国产替代加速，设备与材料环节优先受益。关注刻蚀、薄膜沉积、检测等前道设备龙头。",
                "color": "#67C23A",
            },
            {
                "name": "机器人产业链",
                "lifecycle": "growth",
                "lifecycleLabel": "成长期",
                "tags": ["人形机器人", "减速器", "传感器", "电机"],
                "phaseFeature": "产业化从0到1，特斯拉Optimus持续迭代",
                "insight": "人形机器人商业化进程加速，核心零部件供应商率先受益。关注谐波减速器、力矩传感器等壁垒高的细分环节。",
                "color": "#409EFF",
            },
            {
                "name": "数据要素",
                "lifecycle": "growth",
                "lifecycleLabel": "成长期",
                "tags": ["数据交易", "数据确权", "隐私计算"],
                "phaseFeature": "政策框架逐步完善，数据资产入表落地",
                "insight": "数据要素市场化配置改革深化，拥有数据资源的企业价值重估。关注政务数据、行业数据平台类公司。",
                "color": "#E6A23C",
            },
            {
                "name": "新能源",
                "lifecycle": "mature",
                "lifecycleLabel": "成熟期",
                "tags": ["光伏", "储能", "锂电", "风电"],
                "phaseFeature": "行业进入洗牌期，产能过剩问题逐步消化",
                "insight": "行业从增量竞争转向存量博弈，龙头集中度提升。关注技术迭代（TOPCon/HJT）和出海能力强的企业。",
                "color": "#909399",
            },
            {
                "name": "低空经济",
                "lifecycle": "sentiment",
                "lifecycleLabel": "情绪驱动",
                "tags": ["eVTOL", "无人机", "空域管理"],
                "phaseFeature": "政策催化密集，商业化路径尚不清晰",
                "insight": "低空经济写入政府工作报告，政策预期强烈。但产业处于极早期，投资以主题炒作为主，注意波动风险。",
                "color": "#F56C6C",
            },
        ]

        for ind in industries:
            for tag in ind["tags"]:
                if tag in word_map:
                    pass

        return industries

    async def generate_daily_ai_report(
        self, trade_date: str = None, operator: str = "system", *, user: Optional[dict] = None,
    ) -> bool:
        """每日收盘后生成 AI 深度新闻概览并入库"""
        from services.ai_llm_service import ai_llm_service
        import json
        
        target_date = self._parse_optional_trade_date(trade_date)
        news_list = await self.db_manager.get_news_list(trade_date=target_date)
        if not news_list:
            logger.warning(f"{target_date} 没有新闻数据，跳过 AI 生成")
            return False
            
        # 数据瘦身策略
        # 1. 过滤掉极短的废话新闻
        valid_news = [n for n in news_list if len(n.get("title", "")) > 5]
        # 2. 选取重要新闻: 按情感分绝对值降序，取前100条
        valid_news = sorted(valid_news, key=lambda x: abs(float(x.get("sentiment_score", 0))), reverse=True)[:100]
        
        news_text_lines = []
        for n in valid_news:
            t = n.get("publish_time", "")
            title = n.get("title", "")
            content = n.get("content", "")
            # 取摘要前50字
            summary = content[:50].replace("\n", " ") if content else ""
            news_text_lines.append(f"[{t}] {title[:200]} - {summary}")
            
        news_text = "\n".join(news_text_lines)
        
        if not ai_llm_service.api_key or not news_text:
            return False
        if user is not None:
            allowed, _, message = await consume_ai_quota(user)
            if not allowed:
                raise HTTPException(status_code=429, detail=message)
        previous_attempt = NewsService._last_ai_generated_at
        NewsService._last_ai_generated_at = time.time()
        logger.info(f"开始向大模型请求 {target_date} 的新闻深度分析, 数据量: {len(valid_news)}条, 操作人: {operator}")
        try:
            ai_result = await ai_llm_service.analyze_daily_news(news_text, operator=operator)
        except AITokenBudgetError:
            NewsService._last_ai_generated_at = previous_attempt
            raise
        
        if not ai_result:
            logger.error(f"{target_date} 大模型返回结果为空")
            return False
            
        # 存入数据库 (使用连接池与 UPSERT 保证绝不静默丢失数据)
        ai_json_str = json.dumps(ai_result, ensure_ascii=False)
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    upsert_sql = """
                        INSERT INTO news_overview (trade_date, ai_analysis_json, update_time)
                        VALUES (%s, %s, NOW())
                        ON DUPLICATE KEY UPDATE
                            ai_analysis_json = VALUES(ai_analysis_json),
                            update_time = NOW()
                    """
                    await cursor.execute(upsert_sql, (target_date, ai_json_str))
                    await conn.commit()
            logger.info(f"{target_date} AI 深度新闻分析报告已生成并入库")

            # 清除缓存
            from core.cache_utils import dashboard_cache
            cache_key = f"news_overview_{target_date.strftime('%Y-%m-%d')}"
            dashboard_cache._cache.pop(cache_key, None)
            return True
        except Exception as e:
            logger.error("保存 AI 结果到数据库失败: %s", type(e).__name__)
            return False

    async def safe_generate_daily_ai_report(
        self, trade_date: str = None, operator: str = "system", *, user: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """
        带并发互斥锁与 10 分钟全局业务冷却的安全大模型研报生成方法 (四重防刷保护)
        返回:
            {
                "status": "generated" | "cooldown" | "in_progress" | "failed",
                "message": str,
                "cooldown_remaining": int,
                "data": Dict[str, Any]
            }
        """
        target_date_str = str(self._parse_optional_trade_date(trade_date))
        now = time.time()
        last_attempt = NewsService._last_ai_generated_at
        elapsed = now - last_attempt

        # 1. 检查并发锁状态：若有其他请求正在等待大模型（耗时 30-50s），直接软性返回
        if NewsService._ai_generate_lock.locked():
            logger.info("当前已有大模型研报生成任务正在执行，软性返回当前数据")
            current_data = await self.get_ai_overview(retry_count=3, trade_date=trade_date)
            return {
                "status": "in_progress",
                "message": "全站 AI 深度分析任务正在进行中，已为您展示当前最新内容，请耐心等待片刻...",
                "cooldown_remaining": 60,
                "data": current_data
            }

        # 2. 检查全站 10 分钟业务冷却
        if last_attempt > 0 and elapsed < NewsService._COOLDOWN_SECONDS:
            rem = int(NewsService._COOLDOWN_SECONDS - elapsed)
            rem_min = max(1, (rem + 59) // 60)
            logger.info(f"触发 {target_date_str} 的 10 分钟业务冷却拦截，剩余 {rem} 秒，直接返回当前最新数据")
            current_data = await self.get_ai_overview(retry_count=3, trade_date=trade_date)
            return {
                "status": "cooldown",
                "message": f"当前研报已是最新版本（全站共享，距上次生成不足10分钟，冷却期剩余约 {rem_min} 分钟）",
                "cooldown_remaining": rem,
                "data": current_data
            }

        # 3. 争抢并发锁
        async with NewsService._ai_generate_lock:
            # 双重锁校验 (Double-checked locking)
            now = time.time()
            last_attempt = NewsService._last_ai_generated_at
            elapsed = now - last_attempt
            if last_attempt > 0 and elapsed < NewsService._COOLDOWN_SECONDS:
                rem = int(NewsService._COOLDOWN_SECONDS - elapsed)
                rem_min = max(1, (rem + 59) // 60)
                current_data = await self.get_ai_overview(retry_count=3, trade_date=trade_date)
                return {
                    "status": "cooldown",
                    "message": f"当前研报已是最新版本（全站共享，冷却期剩余约 {rem_min} 分钟）",
                    "cooldown_remaining": rem,
                    "data": current_data
                }

            # 4. 真正触发大模型分析与生成
            success = await self.generate_daily_ai_report(trade_date=trade_date, operator=operator, user=user)
            if success:
                NewsService._last_ai_generated_at = time.time()

                latest_data = await self.get_ai_overview(retry_count=3, trade_date=trade_date)
                return {
                    "status": "generated",
                    "message": "AI 深度分析研报已重新生成并更新！",
                    "cooldown_remaining": NewsService._COOLDOWN_SECONDS,
                    "data": latest_data
                }
            else:
                current_data = await self.get_ai_overview(retry_count=3, trade_date=trade_date)
                return {
                    "status": "failed",
                    "message": "大模型生成未返回有效结果，已为您展示当前已有数据",
                    "cooldown_remaining": max(
                        0, math.ceil(NewsService._COOLDOWN_SECONDS - (time.time() - NewsService._last_ai_generated_at))
                    ),
                    "data": current_data
                }

    async def refine_keywords_sentiment_by_ai(
        self, trade_date: str = None, operator: str = "system", *, user: Optional[dict] = None,
    ) -> Dict[str, Any]:
        target_date = self._parse_optional_trade_date(trade_date)
        return await self._ai_keywords_singleflight.do(
            target_date.isoformat(), lambda: self._refine_keywords_for_date(target_date, operator, user),
        )

    async def _refine_keywords_for_date(self, target_date: date, operator: str, user: Optional[dict]) -> Dict[str, Any]:
        """拉取当天的词云热词及新闻，使用大模型对词汇情绪进行重分类"""
        from services.ai_llm_service import ai_llm_service
        import json
        
        # 1. 检查数据库是否已经有当天的 AI 词云结果 (通过连接池读取)
        try:
            import asyncmy
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("SELECT ai_keywords_json FROM news_overview WHERE trade_date = %s", (target_date,))
                    row = await cursor.fetchone()
                    if row and row.get("ai_keywords_json"):
                        cached_json = row["ai_keywords_json"]
                        if isinstance(cached_json, str):
                            try:
                                return json.loads(cached_json)
                            except Exception:
                                pass
                        elif isinstance(cached_json, dict):
                            return cached_json
        except Exception as e:
            logger.error("读取 AI 词云缓存失败: %s", type(e).__name__)
            raise HTTPException(status_code=503, detail="AI 词云缓存暂不可用") from None

        # 2. 如果没有缓存，则获取当天基础数据
        overview = await self.get_news_overview(retry_count=1, trade_date=target_date.strftime("%Y-%m-%d"))
        if not overview or not overview.get("keywords"):
            return {}

        keywords_list = overview["keywords"][:40] # 取前40个最重要的热词，避免大模型生成时间过长导致超时
        keyword_names = [k["name"] for k in keywords_list]

        # 拉取关联新闻标题 (数据瘦身)
        news_list = await self.db_manager.get_news_list(trade_date=target_date)
        if not news_list:
            return {}
        
        # 选取带有热词的新闻标题，组成上下文（限制在30条以内避免超长）
        import random
        selected_news = random.sample(news_list, min(len(news_list), 30))
        news_text = "\n".join([n.get("title", "")[:200] for n in selected_news if len(n.get("title", "")) > 5])

        if not ai_llm_service.api_key:
            return {}
        allowed, _, message = await consume_ai_quota(user)
        if not allowed:
            raise HTTPException(status_code=429, detail=message)
        logger.info(f"开始向大模型请求 {target_date} 词云情感重塑, 词数: {len(keyword_names)}, 操作人: {operator}")
        ai_result = await ai_llm_service.refine_keywords_sentiment(keyword_names, news_text, operator=operator)
        
        if not ai_result:
            logger.error("大模型返回的词云情感结果为空")
            return {}

        # 3. 将 AI 的分析结果落库缓存 (使用连接池与原子 UPSERT)
        try:
            ai_json_str = json.dumps(ai_result, ensure_ascii=False)
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    upsert_sql = """
                        INSERT INTO news_overview (trade_date, ai_keywords_json, update_time)
                        VALUES (%s, %s, NOW())
                        ON DUPLICATE KEY UPDATE
                            ai_keywords_json = VALUES(ai_keywords_json),
                            update_time = NOW()
                    """
                    await cursor.execute(upsert_sql, (target_date, ai_json_str))
                    await conn.commit()
            logger.info(f"{target_date} AI 词云情感重塑完毕，已入库")
        except Exception as e:
            logger.error("保存 AI 词云情感结果失败: %s", type(e).__name__)

        return ai_result
