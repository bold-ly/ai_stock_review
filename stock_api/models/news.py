"""
新闻数据模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class NewsItem(BaseModel):
    """新闻条目模型"""
    title: str = Field(..., description="新闻标题")
    content: str = Field("", description="新闻内容")
    source: str = Field("", description="新闻来源")
    publish_time: str = Field("", description="发布时间")
    url: str = Field("", description="新闻链接")
    sentiment: str = Field("neutral", description="情绪标签: positive/neutral/negative")
    sentiment_score: float = Field(0.0, description="情绪得分(-1到1)")


class KeywordItem(BaseModel):
    """热词项模型"""
    name: str = Field(..., description="关键词")
    value: int = Field(..., description="词频")


class SentimentTrendItem(BaseModel):
    """情绪趋势项模型"""
    date: str = Field(..., description="日期")
    positive_count: int = Field(0, description="积极新闻数")
    neutral_count: int = Field(0, description="中性新闻数")
    negative_count: int = Field(0, description="消极新闻数")
    total_count: int = Field(0, description="总新闻数")
    avg_sentiment_score: float = Field(0.0, description="平均情绪得分")


class NewsOverview(BaseModel):
    """新闻概览模型"""
    total_count: int = Field(0, description="新闻总数")
    positive_count: int = Field(0, description="积极新闻数")
    neutral_count: int = Field(0, description="中性新闻数")
    negative_count: int = Field(0, description="消极新闻数")
    positive_pct: float = Field(0.0, description="积极占比(%)")
    neutral_pct: float = Field(0.0, description="中性占比(%)")
    negative_pct: float = Field(0.0, description="消极占比(%)")
    keywords: List[KeywordItem] = Field(default_factory=list, description="热词列表")
    top_negative: List[NewsItem] = Field(default_factory=list, description="消极TOP新闻")
    trend: List[SentimentTrendItem] = Field(default_factory=list, description="情绪趋势")
    update_time: str = Field("", description="更新时间")
