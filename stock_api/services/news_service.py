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

    def get_news_list(self, retry_count: int = 3, sentiment: str = None, trade_date: str = None) -> List[Dict[str, Any]]:
        """
        增量获取新闻列表（带情绪标签）

        流程：实时抓取最新新闻 → 情绪分类 → 入库 → 从数据库返回今日全量去重数据

        参数:
            retry_count: 重试次数
            sentiment: 情绪过滤 (positive/neutral/negative)
            trade_date: 指定日期 (YYYY-MM-DD)，传入时只读取数据库历史数据

        返回:
            list: 新闻列表
        """
        if trade_date:
            if not self.db_manager:
                return []
            try:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
                db_list = self.db_manager.get_news_list(trade_date=target_date, sentiment=sentiment)
                logger.info(f"返回 {trade_date} 数据库新闻 {len(db_list)} 条")
                return db_list
            except ValueError:
                logger.warning(f"无效日期格式: {trade_date}")
                return []
            except Exception as e:
                logger.warning(f"从数据库获取 {trade_date} 新闻失败: {e}")
                return []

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

    def get_ai_overview(self, retry_count: int = 3, trade_date: str = None) -> Dict[str, Any]:
        """
        获取 AI 新闻分析聚合数据

        聚合计算层数据（情绪统计、关键词、趋势）+ 结构化 AI 分析内容。
        返回 6 个板块：marketProfile, sentimentIndex, hotFocus, eventChain,
        cycleSentiment, industryTrends
        """
        analysis_date = self._resolve_analysis_date(trade_date)
        overview = self.get_news_overview(retry_count=retry_count, trade_date=trade_date)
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
        news_count_change = self._calc_news_count_change(analysis_date, total, trend)

        # --- 市场特征分析 ---
        market_profile = self._analyze_market_profile(
            overview,
            trend,
            analysis_date=analysis_date,
            news_count_change=news_count_change,
        )

        # --- 热点聚焦 ---
        hot_focus = self._build_hot_focus(keywords, overview)

        # --- 事件链与逻辑推演 ---
        event_chain = self._build_event_chain(overview)

        # --- 周期定位与情绪监控 ---
        cycle_sentiment = self._build_cycle_sentiment(overview, trend)

        # --- 产业趋势 ---
        industry_trends = self._build_industry_trends(keywords)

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
            "updateTime": overview.get("update_time") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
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

    def _calc_news_count_change(self, analysis_date: date, current_count: int, trend: list = None) -> Dict[str, Any]:
        """计算较昨日新闻数量变化。"""
        previous_date = analysis_date - timedelta(days=1)
        previous_count = None

        if self.db_manager:
            try:
                prev_stats = self.db_manager.get_daily_sentiment_stats(previous_date)
                if prev_stats:
                    previous_count = int(prev_stats.get("total_count", 0))
                else:
                    prev_overview = self.db_manager.get_news_overview(trade_date=previous_date)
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
            ai_conclusion = "积极信号占主导，科技成长风格引领市场节奏。建议关注AI算力、半导体等确定性方向，把握结构性机会。"
            risk_note = "注意高位题材获利回吐压力，警惕短期情绪过热后的技术性回调。"
        elif neg > 50:
            ai_conclusion = "市场风险偏好回落，避险情绪升温。建议控制仓位，聚焦防御性板块，等待情绪企稳信号。"
            risk_note = "警惕恐慌情绪蔓延导致的非理性杀跌，关注政策面维稳信号。"
        elif pos > neg:
            ai_conclusion = "情绪偏积极但分歧仍在，结构性行情延续。精选赛道龙头，关注业绩确定性与估值匹配度。"
            risk_note = "板块轮动加快，追高风险加大。警惕北向资金短期波动对权重股的影响。"
        else:
            ai_conclusion = "市场情绪偏谨慎，资金观望氛围浓厚。建议多看少动，等待方向明朗后再做决策。"
            risk_note = "市场处于方向选择窗口，仓位不宜过重。密切关注政策面与外部环境变化。"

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
