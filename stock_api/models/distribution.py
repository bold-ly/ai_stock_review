"""
市场涨跌分布数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional


class MarketDistribution(BaseModel):
    """市场涨跌分布数据模型"""
    limit_down: int = Field(..., description="跌停股票数量")
    down_5_to_limit: int = Field(..., description="跌停-5%股票数量")
    down_1_to_5: int = Field(..., description="-5%~-1%股票数量")
    down_0_to_1: int = Field(..., description="-1%~0%股票数量")
    flat: int = Field(..., description="平盘股票数量")
    up_0_to_1: int = Field(..., description="0%~1%股票数量")
    up_1_to_5: int = Field(..., description="1%~5%股票数量")
    up_5_to_limit: int = Field(..., description="5%~涨停股票数量")
    limit_up: int = Field(..., description="涨停股票数量")
    total_up: int = Field(..., description="上涨股票总数")
    total_down: int = Field(..., description="下跌股票总数")
    total_flat: int = Field(..., description="平盘股票总数")
    up_ratio: float = Field(..., description="上涨股票占比")
    down_ratio: float = Field(..., description="下跌股票占比")
    flat_ratio: float = Field(..., description="平盘股票占比")
    total_stocks: int = Field(..., description="统计股票总数")
    data_source: str = Field(..., description="数据来源")
    date: str = Field(..., description="统计时间")


class DistributionQueryParams(BaseModel):
    """涨跌分布查询参数"""
    force_refresh: Optional[bool] = Field(False, description="是否强制刷新数据")
    retry_count: Optional[int] = Field(3, description="重试次数", ge=1, le=5)