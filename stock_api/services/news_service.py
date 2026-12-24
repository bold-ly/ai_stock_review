"""
新闻情绪分析服务
获取新闻 → 情绪分类 → 热词提取 → 统计汇总
"""
import sys
import os
import re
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
from services.ai_guard import consume_ai_quota, has_news_investment_advice
from services.ai_token_budget import AITokenBudgetError
from stock_ai_system.trading_utils import shanghai_now

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_news_data import fetch_all_news
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

_CATALYST_DATE_RE = re.compile(r"(?:(\d{4})年\s*)?(\d{1,2})月(\d{1,2})日")
_CATALYST_TIME_RE = re.compile(r"\s*(上午|下午|晚间|晚上|凌晨|晚)?\s*(\d{1,2})(?:[:：](\d{2})|[时点](?:(\d{1,2})分)?)")
_CATALYST_BEFORE_RE = re.compile(r"(?:将于|定于|拟于|计划于|预计于|预定于|将在|拟在|计划在|预计在)\s*$")
_CATALYST_ACTION_RE = re.compile(
    r"^(?:(?:将|拟|计划|预计)(?:正式)?|正式)?(?:召开|举行|举办|开幕|发布|公布|披露|生效|施行|"
    r"实施|上市|解禁|开售|启用|上线|启动|交付|下调|上调|开放|发售|投产)"
)


def _find_catalyst_date(text: str, target_date: date, reference: datetime, days_ahead: int) -> Optional[date]:
    candidates = []
    for clause in re.split(r"[。！？；\n]", text):
        matches = list(_CATALYST_DATE_RE.finditer(clause))
        for index, match in enumerate(matches):
            year, month, day = match.groups()
            year = int(year) if year else target_date.year + (target_date.month == 12 and int(month) <= 2)
            try:
                event_day = date(year, int(month), int(day))
            except ValueError:
                continue
            cutoff = matches[index + 1].start() if index + 1 < len(matches) else len(clause)
            tail = clause[match.end():cutoff]
            time_match = _CATALYST_TIME_RE.match(tail)
            after = tail[time_match.end():] if time_match else tail
            prefix = clause[max(0, match.start() - 12):match.start()]
            after = after.lstrip(" 、，,")
            starts_at = after.startswith("起") and prefix.endswith(("自", "从"))
            if not (_CATALYST_BEFORE_RE.search(prefix) or _CATALYST_ACTION_RE.match(after) or starts_at):
                continue
            if not 0 <= (event_day - target_date).days <= days_ahead:
                continue
            if not time_match:
                if event_day > target_date:
                    candidates.append(event_day)
                continue
            period, hour, colon_minute, chinese_minute = time_match.groups()
            hour, minute = int(hour), int(colon_minute or chinese_minute or 0)
            if hour > 24 or minute > 59 or (hour == 24 and minute):
                continue
            if period in {"下午", "晚间", "晚上", "晚"} and hour < 12:
                hour += 12
            event_at = datetime.combine(event_day, datetime.min.time()) + timedelta(hours=hour, minutes=minute)
            if event_at > reference and (event_at.date() - target_date).days <= days_ahead:
                candidates.append(event_at.date())
    return min(candidates, default=None)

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

        日期须与排期或事件动作同句。今日事件须有晚于当前时间的明确时点，历史查询以当日结束为基准。
        """
        try:
            target_date_obj = self._parse_optional_trade_date(trade_date)
        except ValueError:
            target_date_obj = shanghai_now().date()

        # 1. 读取当日新闻
        news_list: List[Dict[str, Any]] = []
        if self.db_manager:
            try:
                news_list = await self.db_manager.get_news_list(trade_date=target_date_obj) or []
            except Exception as e:
                logger.warning(f"读取新闻列表失败: {e}")

        if not news_list:
            return []

        now = shanghai_now()
        reference = now if target_date_obj == now.date() else datetime.combine(target_date_obj, datetime.max.time())
        results: List[Dict[str, Any]] = []
        seen_titles: set = set()

        for news in news_list:
            title = str(news.get("title", "")).strip()
            content = str(news.get("content", "")).strip()
            if not title or title in seen_titles:
                continue

            event_date = _find_catalyst_date(f"{title}\n{content}", target_date_obj, reference, days_ahead)
            if event_date is None:
                continue

            # 4. 提取关联题材
            tags = self._extract_intel_tags({"title": title, "content": content})
            if not tags:
                continue

            seen_titles.add(title)
            results.append({
                "summary": title,
                "fullContent": content,
                "eventDate": str(event_date),
                "relatedTheme": tags[0],
            })

        if results:
            change_map = await self._get_hot_sector_change_map(target_date_obj)
            for item in results:
                change_pct = change_map.get(item["relatedTheme"])
                if change_pct is not None:
                    item["relatedTheme"] += f" ({change_pct:+.2f}%)"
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
                    # 回退历史研报时整体使用历史记录做统计与证据来源，避免历史结论混用当日盘中统计
                    if is_fallback:
                        overview = latest_valid
                    elif not overview or overview.get("total_count", 0) == 0:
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

        # --- 读取大模型分析结果并深度覆盖（仅填真实来源，缺失留空） ---
        if ai_data:
            word_map = {k["name"]: k["value"] for k in keywords} if keywords else {}

            # 1. 覆盖市场特征和风险提示（同步做去建议化合规清洗）
            ai_char = self._sanitize_news_ai_text(ai_data.get("market_characteristics", ""))
            if ai_char:
                market_profile["conclusion"] = ai_char
                market_profile["features"] = ["基于大语言模型深度提炼", "基于当日新闻统计"]

            ai_risk = self._sanitize_news_ai_text(ai_data.get("risk_warning", ""))
            if ai_risk:
                market_profile["riskNote"] = ai_risk

            # 2. 覆盖热点聚焦：只保留模型识别的名称与真实词频，不编造热度/趋势/涨跌幅
            ai_hot = ai_data.get("hot_labels", {})
            if ai_hot:
                if "industry" in ai_hot and isinstance(ai_hot["industry"], list):
                    hot_focus["hotIndustries"] = [
                        {"name": n, "heat": None, "mentions": word_map.get(n), "type": "industry"}
                        for n in self._safe_news_ai_labels(ai_hot["industry"])[:5]
                    ]
                if "concept" in ai_hot and isinstance(ai_hot["concept"], list):
                    hot_focus["conceptThemes"] = [
                        {"name": n, "heat": None, "mentions": word_map.get(n), "trend": None, "type": "concept"}
                        for n in self._safe_news_ai_labels(ai_hot["concept"])[:5]
                    ]
                if "style" in ai_hot and isinstance(ai_hot["style"], list):
                    hot_focus["styleSectors"] = [
                        {"name": n, "performance": None, "mentions": word_map.get(n), "type": "style"}
                        for n in self._safe_news_ai_labels(ai_hot["style"])[:4]
                    ]

            # 3. 覆盖事件链与逻辑推演：事件时间/来源/情绪取真实匹配新闻，匹配不到留空
            ai_events = ai_data.get("core_events", [])
            if ai_events:
                evidence_news = []
                if self.db_manager:
                    try:
                        # 证据必须与研报同日，避免历史研报匹配到当日新闻
                        evidence_date = str(overview.get("trade_date") or (fallback_date or analysis_date.strftime("%Y-%m-%d")))
                        evidence_news = await self.get_news_list(trade_date=evidence_date) or []
                    except Exception:
                        evidence_news = []
                event_chain["events"] = self._match_event_evidence(ai_events, evidence_news)

            ai_deduction = ai_data.get("logical_deduction", {})
            if ai_deduction:
                event_chain["deduction"] = {
                    "macro": {"title": "宏观影响", "content": self._sanitize_news_ai_text(ai_deduction.get("macro", "")), "indicators": []},
                    "meso": {"title": "中观影响", "content": self._sanitize_news_ai_text(ai_deduction.get("mid", "")), "indicators": []},
                    "micro": {"title": "微观影响", "content": self._sanitize_news_ai_text(ai_deduction.get("micro", "")), "indicators": []},
                }

            # 4. 覆盖周期定位：仅取大模型原文，不填充公式派生雷达与动能数值
            ai_cycle = ai_data.get("cycle_position", {})
            if ai_cycle:
                stage = self._safe_news_ai_label(ai_cycle.get("stage"))
                if stage:
                    cycle_sentiment["cyclePhase"] = stage
                sentiment = self._sanitize_news_ai_text(ai_cycle.get("sentiment"))
                if sentiment:
                    cycle_sentiment["behaviorFeatures"] = [{"label": "大模型感知", "value": sentiment}]
                cycle_sentiment["radar"] = []
                cycle_sentiment["growthMomentum"] = None
                cycle_sentiment["inflationExpectation"] = None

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
                    name = self._safe_news_ai_label(item.get("name"))
                    if not name:
                        continue
                    lc = self._safe_news_ai_label(item.get("lifecycle")) or "mature"
                    new_trends.append({
                        "name": name,
                        "lifecycle": lc,
                        "lifecycleLabel": self._safe_news_ai_label(item.get("lifecycleLabel")),
                        "tags": self._safe_news_ai_labels(item.get("tags")),
                        "phaseFeature": self._safe_news_ai_label(item.get("phaseFeature")),
                        "insight": self._sanitize_news_ai_text(item.get("insight", "")),
                        "color": color_map.get(lc, "#409EFF")
                    })
                if new_trends:
                    industry_trends = new_trends

        report_date = fallback_date if is_fallback else analysis_date.strftime("%Y-%m-%d")
        input_meta = ai_data.get("input_meta") if isinstance(ai_data, dict) else None
        return {
            "marketProfile": market_profile,

            "sentimentIndex": {
                "score": sentiment_score,
                "level": self._sentiment_level(sentiment_score),
                "positivePct": round(pos_pct, 1),
                "neutralPct": round(overview.get("neutral_pct", 0), 1),
                "negativePct": round(neg_pct, 1),
                "trend": self._sentiment_trend_direction(trend),
                "basis": "仅按当日积极/消极/中性新闻占比换算，不含跨日绝对量差值",
            },
            "hotFocus": hot_focus,
            "eventChain": event_chain,
            "cycleSentiment": cycle_sentiment,
            "industryTrends": industry_trends,
            "analysisDate": analysis_date.strftime("%Y-%m-%d"),
            "dataDate": report_date,
            "updateTime": (fallback_time if is_fallback else (overview.get("update_time") if overview else None)) or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "isFallback": is_fallback,
            "fallbackDate": fallback_date,
            "fallbackTime": fallback_time,
            "dataProvenance": {
                "hasAiReport": bool(ai_data and ai_data.get("market_characteristics")),
                "reportDate": report_date,
                "isFallback": is_fallback,
                "fallbackDate": fallback_date,
                "fallbackTime": fallback_time,
                "generatedAt": (overview.get("update_time") if overview else None) or "",
                "inputMeta": input_meta if isinstance(input_meta, dict) else None,
                "sentimentBasis": "仅按当日积极/消极/中性新闻占比换算",
            },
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

    def _calc_sentiment_index(self, overview: Dict, trend: list = None) -> int:
        """计算情绪综合指数 0-100：仅基于当日真实占比，禁止拿盘中绝对量与昨日全日相减"""
        pos = float(overview.get("positive_pct", 0) or 0)
        neg = float(overview.get("negative_pct", 0) or 0)
        neu = float(overview.get("neutral_pct", 0) or 0)
        base = 50 + (pos - neg) * 0.8 + neu * 0.1
        return max(0, min(100, int(round(base))))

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
        """按每日积极占比比较趋势，避免盘中新闻量不完整导致的虚假升降"""
        if not trend:
            return ""
        pcts = []
        for item in trend:
            total = int(item.get("total_count", 0) or 0)
            if total >= 20:
                pcts.append(float(item.get("positive_count", 0) or 0) / total * 100)
        if len(pcts) < 2:
            return ""
        if len(pcts) == 2:
            recent, older = pcts[1], pcts[0]
        else:
            half = len(pcts) // 2
            recent = sum(pcts[-half:]) / half
            older = sum(pcts[:half]) / half
        if recent - older >= 3:
            return "上升"
        if older - recent >= 3:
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
        """构建热点聚焦数据：仅展示真实词频，不编造热度、趋势与板块涨跌幅"""
        industry_keywords = {
            "半导体", "芯片", "AI算力", "光伏", "储能", "锂电池",
            "医药", "白酒", "券商", "银行", "地产", "军工",
        }
        concept_keywords = {
            "CPO", "光模块", "机器人", "数据要素", "信创", "自动驾驶",
            "低空经济", "商业航天", "合成生物", "固态电池", "氢能", "数字经济",
        }
        style_keywords = {"大盘", "小盘", "成长", "价值", "红利", "微盘"}

        word_map = {k["name"]: k["value"] for k in keywords} if keywords else {}

        hot_industries = [
            {"name": word, "heat": None, "mentions": word_map[word], "type": "industry"}
            for word in industry_keywords if word in word_map
        ]
        concept_themes = [
            {"name": word, "heat": None, "mentions": word_map[word], "trend": None, "type": "concept"}
            for word in concept_keywords if word in word_map
        ]
        style_sectors = [
            {"name": word, "performance": None, "mentions": word_map[word], "type": "style"}
            for word in style_keywords if word in word_map
        ]
        hot_industries.sort(key=lambda x: x["mentions"], reverse=True)
        concept_themes.sort(key=lambda x: x["mentions"], reverse=True)

        risk_tags = []
        if overview.get("negative_pct", 0) > 35:
            risk_tags.append({"name": "消极新闻占比较高", "level": "warning", "type": "risk"})
        if overview.get("positive_pct", 0) > 55:
            risk_tags.append({"name": "积极新闻占比较高", "level": "warning", "type": "risk"})

        return {
            "hotIndustries": hot_industries[:8],
            "conceptThemes": concept_themes[:8],
            "styleSectors": style_sectors[:6],
            "riskTags": risk_tags,
        }

    @staticmethod
    def _sanitize_news_ai_text(text: str) -> str:
        """旧研报删除建议性语句，保留独立的事实和风险说明。"""
        raw = text.strip() if isinstance(text, str) else ""
        if not has_news_investment_advice(raw):
            return raw
        sentences = re.findall(r"[^。！？；\n]+[。！？；\n]*", raw)
        cleaned = "".join(sentence for sentence in sentences if not has_news_investment_advice(sentence)).strip("；\n ")
        return cleaned or "相关新闻与盘面变化仅供客观信息参考，不构成任何投资或操作建议。"

    @staticmethod
    def _safe_news_ai_label(value) -> str:
        text = value.strip() if isinstance(value, str) else ""
        return "" if has_news_investment_advice(text) else text

    @classmethod
    def _safe_news_ai_labels(cls, values) -> list:
        if not isinstance(values, list):
            return []
        return [label for value in values if (label := cls._safe_news_ai_label(value))]

    @classmethod
    def _match_event_evidence(cls, ai_events: list, news_list: list) -> list:
        """用真实新闻为大模型事件补时间/来源/链接/情绪，匹配不到一律留空"""
        def _bigrams(text: str) -> set:
            cleaned = "".join(ch for ch in (text or "") if "\u4e00" <= ch <= "\u9fff" or ch.isalnum())
            return {cleaned[i:i + 2] for i in range(len(cleaned) - 1)}

        enriched = []
        for ev in ai_events:
            title = cls._safe_news_ai_label(ev.get("title"))
            if not title:
                continue
            ev_bg = _bigrams(title)
            best, best_score = None, 0
            for item in news_list:
                score = len(ev_bg & _bigrams(item.get("title", "")))
                if score > best_score:
                    best, best_score = item, score
            matched = best if best_score >= 2 else None
            pub = (matched.get("publish_time") or "") if matched else ""
            raw_assets = ev.get("related_assets") or ev.get("relatedAssets") or []
            enriched.append({
                "time": pub[11:16] if len(pub) >= 16 else "",
                "publishTime": pub or "",
                "title": title,
                "description": cls._sanitize_news_ai_text(ev.get("description")),
                "source": matched.get("source", "") if matched else "",
                "url": matched.get("url", "") if matched else "",
                "evidenceTitle": matched.get("title", "") if matched else "",
                "level": cls._safe_news_ai_label(ev.get("category")) or "high",
                "impact": matched.get("sentiment", "") if matched else "",
                "relatedAssets": cls._safe_news_ai_labels(raw_assets),
            })
            if len(enriched) == 5:
                break
        return enriched

    def _build_event_chain(self, overview: Dict) -> Dict:
        """构建事件链骨架：无大模型研报时留空，禁止用模板文案冒充市场事实"""
        return {
            "events": [],
            "deduction": {
                "macro": {"title": "宏观层面", "content": "", "indicators": []},
                "meso": {"title": "中观层面", "content": "", "indicators": []},
                "micro": {"title": "微观层面", "content": "", "indicators": []},
            },
        }

    def _build_cycle_sentiment(self, overview: Dict, trend: list) -> Dict:
        """构建周期定位骨架：无真实来源时留空，禁止用公式派生伪指标"""
        return {
            "cyclePhase": "",
            "growthMomentum": None,
            "inflationExpectation": None,
            "radar": [],
            "behaviorFeatures": [],
        }

    def _build_industry_trends(self, keywords: list) -> list:
        """构建产业趋势骨架：无大模型研报时留空，禁止用写死产业卡片冒充当日结论"""
        return []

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

        # 记录真实输入样本口径，供前端展示「喂给 AI 了什么」
        pub_times = sorted(str(n.get("publish_time", "")) for n in valid_news if n.get("publish_time"))
        ai_result["input_meta"] = {
            "newsTotal": len(news_list),
            "selectedCount": len(valid_news),
            "selectionRule": "按情绪分绝对值降序取前100条，标题≤200字、正文≤50字",
            "sampleTimeStart": pub_times[0] if pub_times else "",
            "sampleTimeEnd": pub_times[-1] if pub_times else "",
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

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
        """拉取当天词云热词及对应真实新闻，使用大模型对有效热词做语境情绪判读"""
        from services.ai_llm_service import ai_llm_service
        import json
        import re

        # 1. 读取当天的 AI 词云缓存（后续按当前热词集合校验是否仍有效）
        cached_result = None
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
                                cached_result = json.loads(cached_json)
                            except Exception:
                                cached_result = None
                        elif isinstance(cached_json, dict):
                            cached_result = cached_json
        except Exception as e:
            logger.error("读取 AI 词云缓存失败: %s", type(e).__name__)
            raise HTTPException(status_code=503, detail="AI 词云缓存暂不可用") from None

        # 2. 获取当天基础数据，过滤纯数字/百分比等噪声词后取前 40 个有效热词
        overview = await self.get_news_overview(retry_count=1, trade_date=target_date.strftime("%Y-%m-%d"))
        if not overview or not overview.get("keywords"):
            return {}

        noise_re = re.compile(r"^[\d.%％+\-]+$")
        keyword_names = [
            k["name"] for k in overview["keywords"]
            if len(k.get("name", "")) >= 2 and not noise_re.match(k["name"])
        ][:40]
        if not keyword_names:
            return {}

        if isinstance(cached_result, dict) and cached_result:
            hit = sum(1 for name in keyword_names if name in cached_result)
            if hit >= len(keyword_names) * 0.8:
                return cached_result

        # 3. 拉取当天真实新闻，按热词取对应证据标题（替代随机抽样）
        news_list = await self.db_manager.get_news_list(trade_date=target_date)
        if not news_list:
            return {}

        evidence_lines = []
        seen = set()
        for word in keyword_names:
            added = 0
            for item in news_list:
                title = (item.get("title") or "").strip()
                if not title or word not in title or title in seen:
                    continue
                pub = (item.get("publish_time") or "")[11:16]
                source = item.get("source") or ""
                evidence_lines.append(f"[{source} {pub}] {title[:120]}")
                seen.add(title)
                added += 1
                if added >= 2:
                    break
            if sum(len(line) for line in evidence_lines) > 6000:
                break
        news_text = "\n".join(evidence_lines)[:6000]
        if not news_text or not ai_llm_service.api_key:
            return {}

        allowed, _, message = await consume_ai_quota(user)
        if not allowed:
            raise HTTPException(status_code=429, detail=message)
        logger.info(f"开始向大模型请求 {target_date} 词云情感判读, 词数: {len(keyword_names)}, 操作人: {operator}")
        ai_result = await ai_llm_service.refine_keywords_sentiment(keyword_names, news_text, operator=operator)

        if not ai_result:
            logger.error("大模型返回的词云情感结果为空")
            return {}

        # 4. 将 AI 的分析结果落库缓存 (使用连接池与原子 UPSERT)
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
            logger.info(f"{target_date} AI 词云情感判读完毕，已入库")
        except Exception as e:
            logger.error("保存 AI 词云情感结果失败: %s", type(e).__name__)

        return ai_result
