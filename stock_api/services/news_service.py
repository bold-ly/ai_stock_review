"""
新闻情绪分析服务
获取新闻 → 情绪分类 → 热词提取 → 统计汇总
"""
import sys
import os
import jieba
import logging
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List
from collections import Counter

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_news_data import fetch_all_news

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

    words = []
    for item in news_list:
        title = item.get("title", "")
        if not title:
            continue
        seg = jieba.lcut(title)
        words.extend([w for w in seg if len(w) >= 2 and w not in STOPWORDS])

    counter = Counter(words)
    return [{"name": w, "value": c} for w, c in counter.most_common(top_n)]


class NewsService:
    """新闻情绪分析服务类"""

    def __init__(self):
        try:
            from stock_ai_system.db_manager import DatabaseManager
            self.db_manager = DatabaseManager()
        except ImportError:
            try:
                from db_manager import DatabaseManager
                self.db_manager = DatabaseManager()
            except ImportError:
                self.db_manager = None
                logger.warning("DatabaseManager 不可用，新闻数据将不会持久化")

    def get_news_overview(self, retry_count: int = 3, trade_date: str = None) -> Optional[Dict[str, Any]]:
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
            return self._get_overview_by_date(trade_date)

        # 不指定日期 → 优先返回缓存，后台异步刷新
        if self.db_manager:
            try:
                cached = self.db_manager.get_news_overview()
                if cached:
                    logger.info("返回数据库缓存，后台异步刷新中...")
                    cached["from_cache"] = True
                    return cached
            except Exception as e:
                logger.warning(f"从数据库获取新闻缓存失败: {e}")

        # 无缓存时同步拉取
        return self._do_news_refresh(retry_count)

    def _get_overview_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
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
        overview = self.db_manager.get_news_overview(trade_date=target_date)
        if overview:
            overview["from_cache"] = True
            overview["update_time"] = overview.get("update_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            # 趋势以选定日期为基准重新计算
            overview["trend"] = self._get_sentiment_trend(end_date=target_date)
            return overview

        # 2. 从 news_list 表实时计算
        day_stats = self.db_manager.get_daily_sentiment_stats(target_date)
        if not day_stats:
            logger.info(f"{trade_date} 无新闻数据")
            return None

        news_list = self.db_manager.get_news_list(trade_date=target_date)
        keywords = extract_keywords(news_list) if news_list else []

        # 消极TOP
        negative_list = [n for n in news_list if n.get("sentiment") == "negative"]
        top_negative = sorted(negative_list, key=lambda x: x.get("sentiment_score", 0))[:10]

        # 趋势以选定日期为基准
        trend = self._get_sentiment_trend(end_date=target_date)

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

    def _do_news_refresh(self, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """拉取新闻 → 情绪分类 → 增量入库 → 从数据库统计全量概览（供同步/后台调用）"""
        logger.info("开始获取新闻数据...")
        news_list = fetch_all_news(retry_count)

        if not news_list:
            logger.warning("未获取到任何新闻数据")
            # 即使实时拉取失败，仍尝试从数据库返回已有数据
            if self.db_manager:
                today = date.today()
                db_list = self.db_manager.get_news_list(trade_date=today)
                if db_list:
                    return self._build_overview_from_db(today)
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
                self.db_manager.save_news_list(news_list)
                logger.info(f"增量入库 {len(news_list)} 条新闻")

                # 入库后从数据库读取今日全量数据来构建概览
                today = date.today()
                return self._build_overview_from_db(today)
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
        trend = self._get_sentiment_trend()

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

    def _build_overview_from_db(self, target_date: date) -> Optional[Dict[str, Any]]:
        """从数据库全量数据构建概览（入库后调用，确保统计准确）"""
        try:
            day_stats = self.db_manager.get_daily_sentiment_stats(target_date)
            if not day_stats or day_stats.get("total_count", 0) == 0:
                return None

            news_list = self.db_manager.get_news_list(trade_date=target_date)
            keywords = extract_keywords(news_list) if news_list else []

            negative_list = [n for n in news_list if n.get("sentiment") == "negative"]
            top_negative = sorted(negative_list, key=lambda x: x.get("sentiment_score", 0))[:10]

            trend = self._get_sentiment_trend(end_date=target_date)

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
            self.db_manager.save_news_overview(overview, trade_date=target_date)
            logger.info(f"从数据库构建概览完成，今日共 {day_stats['total_count']} 条新闻")
            return overview
        except Exception as e:
            logger.warning(f"从数据库构建概览失败: {e}")
            return None

    def get_news_list(self, retry_count: int = 3, sentiment: str = None) -> List[Dict[str, Any]]:
        """
        增量获取新闻列表（带情绪标签）

        流程：实时抓取最新新闻 → 情绪分类 → 入库 → 从数据库返回今日全量去重数据

        参数:
            retry_count: 重试次数
            sentiment: 情绪过滤 (positive/neutral/negative)

        返回:
            list: 新闻列表
        """
        # 1. 实时抓取最新新闻
        news_list = fetch_all_news(retry_count)

        # 2. 情绪分类 + 入库（增量，ON DUPLICATE KEY 自动去重）
        if news_list and self.db_manager:
            for item in news_list:
                text = item.get("title", "") + " " + item.get("content", "")
                result = classify_sentiment(text)
                item["sentiment"] = result["sentiment"]
                item["sentiment_score"] = result["score"]

            try:
                self.db_manager.save_news_list(news_list)
                logger.info(f"增量入库 {len(news_list)} 条新闻")
            except Exception as e:
                logger.warning(f"增量保存新闻列表失败: {e}")

        # 3. 从数据库返回今日全量数据（已去重）
        if self.db_manager:
            try:
                today = date.today()
                db_list = self.db_manager.get_news_list(trade_date=today, sentiment=sentiment)
                if db_list:
                    logger.info(f"返回今日数据库新闻 {len(db_list)} 条")
                    return db_list
            except Exception as e:
                logger.warning(f"从数据库获取今日新闻失败: {e}")

        # 4. 数据库不可用时降级返回实时数据
        if sentiment and news_list:
            news_list = [n for n in news_list if n.get("sentiment") == sentiment]
        return news_list or []

    def _get_sentiment_trend(self, days: int = 7, end_date: date = None) -> List[Dict[str, Any]]:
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

        trend = []
        for i in range(days - 1, -1, -1):
            check_date = end_date - timedelta(days=i)
            try:
                # 始终从 news_list 表实时聚合统计（数据源的真实值）
                day_stats = self.db_manager.get_daily_sentiment_stats(check_date)
                if day_stats and day_stats.get("total_count", 0) > 0:
                    trend.append({
                        "date": check_date.strftime("%Y-%m-%d"),
                        "positive_count": day_stats["positive_count"],
                        "neutral_count": day_stats["neutral_count"],
                        "negative_count": day_stats["negative_count"],
                        "total_count": day_stats["total_count"],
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
            except Exception as e:
                logger.warning(f"获取 {check_date} 情绪趋势失败: {e}")
                trend.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "positive_count": 0,
                    "neutral_count": 0,
                    "negative_count": 0,
                    "total_count": 0,
                    "avg_sentiment_score": 0.0,
                })

        return trend
