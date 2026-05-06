"""
打板效应数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional


class OpeningDistribution(BaseModel):
    """开盘收益分布模型"""
    down_10: int = Field(..., description="-10%以下股票数量")
    down_8: int = Field(..., description="-10%~-8%股票数量")
    down_6: int = Field(..., description="-8%~-6%股票数量")
    down_4: int = Field(..., description="-6%~-4%股票数量")
    down_2: int = Field(..., description="-4%~-2%股票数量")
    flat: int = Field(..., description="-2%~0%股票数量")
    up_2: int = Field(..., description="0%~2%股票数量")
    up_4: int = Field(..., description="2%~4%股票数量")
    up_6: int = Field(..., description="4%~6%股票数量")
    up_8: int = Field(..., description="6%~8%股票数量")
    up_10: int = Field(..., description="8%以上股票数量")


class LimitBoardEffect(BaseModel):
    """打板效应数据模型"""
    non_yizi_count: int = Field(..., description="昨日非一字涨停股票总数")
    success_rate: float = Field(..., description="打板成功率(%)")
    profit_rate: float = Field(..., description="打板盈利率(%)")
    comprehensive_score: float = Field(..., description="打板综合评分(0-100分)")
    dist_down_10: int = Field(..., description="-10%以下股票数量")
    dist_down_8: int = Field(..., description="-10%~-8%股票数量")
    dist_down_6: int = Field(..., description="-8%~-6%股票数量")
    dist_down_4: int = Field(..., description="-6%~-4%股票数量")
    dist_down_2: int = Field(..., description="-4%~-2%股票数量")
    dist_flat: int = Field(..., description="-2%~0%股票数量")
    dist_up_2: int = Field(..., description="0%~2%股票数量")
    dist_up_4: int = Field(..., description="2%~4%股票数量")
    dist_up_6: int = Field(..., description="4%~6%股票数量")
    dist_up_8: int = Field(..., description="6%~8%股票数量")
    dist_up_10: int = Field(..., description="8%以上股票数量")
    success_count: int = Field(..., description="成功股票数量")
    total_count: int = Field(..., description="统计股票总数")
    date: str = Field(..., description="数据获取时间")
    data_source: str = Field(..., description="数据来源")


class LimitBoardEffectSummary(BaseModel):
    """打板效应摘要模型"""
    non_yizi_count: int = Field(..., description="昨日非一字涨停股票总数")
    success_rate: float = Field(..., description="打板成功率(%)")
    profit_rate: float = Field(..., description="打板盈利率(%)")
    comprehensive_score: float = Field(..., description="打板综合评分(0-100分)")
    effect_level: str = Field(..., description="打板效应等级")
    risk_level: str = Field(..., description="风险等级")
    opening_distribution: OpeningDistribution = Field(..., description="开盘收益分布")
    analysis: str = Field(..., description="效应分析")
    date: str = Field(..., description="数据时间")


class LimitBoardEffectQueryParams(BaseModel):
    """打板效应查询参数"""
    force_refresh: Optional[bool] = Field(False, description="是否强制刷新数据")
    retry_count: Optional[int] = Field(3, description="重试次数", ge=1, le=5)
    trade_date: Optional[str] = Field(None, description="交易日期(YYYY-MM-DD)")