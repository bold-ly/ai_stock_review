"""
成交额数据模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class VolumeData(BaseModel):
    """市场成交额数据模型"""
    sh_volume: float = Field(..., description="沪市成交额(亿)")
    sz_volume: float = Field(..., description="深市成交额(亿)")
    total_volume: float = Field(..., description="总成交额(亿)")
    yesterday_volume: float = Field(0, description="昨日成交额(亿)")
    volume_change: float = Field(0, description="成交额变化(亿)")
    volume_change_pct: float = Field(0, description="成交额变化百分比")
    trade_date: str = Field(..., description="交易日期")


class FundsData(BaseModel):
    """资金流向数据模型"""
    sh_connect_net: float = Field(..., description="沪股通净流入(亿)")
    sz_connect_net: float = Field(..., description="深股通净流入(亿)")
    north_net: float = Field(..., description="北向资金净流入(亿)")
    main_net: float = Field(..., description="主力资金净流入(亿)")


class VolumeTrendItem(BaseModel):
    """成交额趋势单项数据模型"""
    date: str = Field(..., description="日期")
    sh_volume: float = Field(..., description="沪市成交额(亿)")
    sz_volume: float = Field(..., description="深市成交额(亿)")
    total_volume: float = Field(..., description="总成交额(亿)")


class MarketVolumeResponse(BaseModel):
    """市场成交额完整响应数据模型"""
    volume_data: VolumeData = Field(..., description="成交额数据")
    funds_data: FundsData = Field(..., description="资金流向数据")
    trend_data: List[VolumeTrendItem] = Field(..., description="成交额趋势数据")
    date: str = Field(..., description="数据获取时间")
    data_source: str = Field(..., description="数据来源")


class VolumeQueryParams(BaseModel):
    """成交额查询参数"""
    trade_date: Optional[str] = Field(None, description="交易日期(YYYY-MM-DD)")
    days: Optional[int] = Field(10, description="趋势数据天数", ge=1, le=30)
    force_refresh: Optional[bool] = Field(False, description="是否强制刷新数据")