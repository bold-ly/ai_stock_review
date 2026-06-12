"""
分时数据相关的Pydantic模型
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class IntradayDataPoint(BaseModel):
    """单个分时数据点"""
    time: datetime = Field(..., description="时间")
    open_price: float = Field(..., description="开盘价")
    high_price: float = Field(..., description="最高价")
    low_price: float = Field(..., description="最低价")
    close_price: float = Field(..., description="收盘价")
    volume: int = Field(..., description="成交量")
    amount: float = Field(..., description="成交额")


class IntradayDataResponse(BaseModel):
    """分时数据响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="响应消息")
    data: Optional[List[IntradayDataPoint]] = Field(None, description="分时数据列表")
    index_name: str = Field(..., description="指数名称")
    trade_date: date = Field(..., description="交易日期")
    total_count: int = Field(..., description="数据总数")
    pre_close: Optional[float] = Field(None, description="昨日收盘价")


class IntradayRequest(BaseModel):
    """获取分时数据请求"""
    em_code: str = Field(..., description="东方财富指数代码")
    name: str = Field(..., description="指数名称")
    target_date: Optional[date] = Field(None, description="目标日期，默认为今天")
    max_days_back: int = Field(10, description="最大回溯天数", ge=1, le=30)


class BatchIntradayRequest(BaseModel):
    """批量获取分时数据请求"""
    indices: List[dict] = Field(..., description="指数列表")
    target_date: Optional[date] = Field(None, description="目标日期，默认为今天")
    max_days_back: int = Field(10, description="最大回溯天数", ge=1, le=30)


class BatchIntradayResponse(BaseModel):
    """批量分时数据响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="响应消息")
    results: List[IntradayDataResponse] = Field(..., description="各指数数据结果")
    total_indices: int = Field(..., description="总指数数量")
    success_count: int = Field(..., description="成功获取数据的指数数量")