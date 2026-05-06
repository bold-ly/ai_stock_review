"""
市场情绪数据模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class TimeseriesItem(BaseModel):
    """分时数据项模型"""
    time: str = Field(..., description="时间")
    limit_up_count: int = Field(..., description="涨停数量")
    limit_down_count: int = Field(..., description="跌停数量")


class MarketSentiment(BaseModel):
    """市场情绪数据模型"""
    sentiment_score: float = Field(..., description="情绪分(℃)")
    yesterday_avg_change: float = Field(..., description="昨日涨停今日平均涨跌幅(%)")
    max_continuous_board: int = Field(..., description="最高连板数")
    limit_up_count: int = Field(..., description="涨停家数")
    limit_down_count: int = Field(..., description="跌停家数")
    continuous_board_rate: float = Field(..., description="连板晋级率(%)")
    bomb_rate: float = Field(..., description="炸板率(%)")
    yesterday_up_count: int = Field(..., description="昨日涨停今日上涨数量")
    yesterday_down_count: int = Field(..., description="昨日涨停今日下跌数量")
    timeseries_data: List[TimeseriesItem] = Field(..., description="涨跌停分时数据")
    date: str = Field(..., description="数据获取时间")
    data_source: str = Field(..., description="数据来源")


class SentimentQueryParams(BaseModel):
    """情绪数据查询参数"""
    force_refresh: Optional[bool] = Field(False, description="是否强制刷新数据")
    retry_count: Optional[int] = Field(3, description="重试次数", ge=1, le=5)
    trade_date: Optional[str] = Field(None, description="交易日期(YYYY-MM-DD)")


class SentimentSummary(BaseModel):
    """情绪数据摘要模型"""
    sentiment_score: float = Field(..., description="情绪分(℃)")
    sentiment_level: str = Field(..., description="情绪等级")
    limit_up_count: int = Field(..., description="涨停家数")
    limit_down_count: int = Field(..., description="跌停家数")
    net_limit_count: int = Field(..., description="净涨停数(涨停-跌停)")
    yesterday_avg_change: float = Field(..., description="昨日涨停溢价(%)")
    max_continuous_board: int = Field(..., description="最高连板数")
    date: str = Field(..., description="数据时间")