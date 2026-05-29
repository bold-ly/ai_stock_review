"""
上证指数 (SH Index) 数据模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Any


class ShCandlestickItem(BaseModel):
    """单根 K 线数据项"""
    date: str = Field(..., description="交易日期 (YYYY-MM-DD)")
    open: float = Field(0.0, description="开盘价")
    close: float = Field(0.0, description="收盘价")
    high: float = Field(0.0, description="最高价")
    low: float = Field(0.0, description="最低价")
    volume: int = Field(0, description="成交量(手)")
    amount: float = Field(0.0, description="成交额(元)")
    amplitude: float = Field(0.0, description="振幅(%)")
    changePct: float = Field(0.0, description="涨跌幅(%)")
    changeVal: float = Field(0.0, description="涨跌额(元)")
    turnover: float = Field(0.0, description="换手率(%)")


class ShIndexSpot(BaseModel):
    """实时行情"""
    code: str = Field("sh000001", description="代码")
    name: str = Field("上证指数", description="名称")
    latestPrice: float = Field(0.0, description="最新价")
    changeVal: float = Field(0.0, description="涨跌额")
    changePct: float = Field(0.0, description="涨跌幅(%)")
    prevClose: float = Field(0.0, description="昨收")
    open: float = Field(0.0, description="今开")
    high: float = Field(0.0, description="最高")
    low: float = Field(0.0, description="最低")
    volume: int = Field(0, description="成交量")
    amount: float = Field(0.0, description="成交额(元)")


class ZtPoolItem(BaseModel):
    """涨停热点板块个股"""
    rank: int = Field(0, description="序号")
    code: str = Field("", description="股票代码")
    name: str = Field("", description="股票名称")
    changePct: float = Field(0.0, description="涨跌幅(%)")
    latestPrice: float = Field(0.0, description="最新价")
    amount: float = Field(0.0, description="成交额(元)")
    circulatingValue: float = Field(0.0, description="流通市值(元)")
    totalValue: float = Field(0.0, description="总市值(元)")
    turnoverRate: float = Field(0.0, description="换手率(%)")
    sealAmount: float = Field(0.0, description="封板资金(元)")
    firstSealTime: str = Field("", description="首次封板时间")
    lastSealTime: str = Field("", description="最后封板时间")
    bombCount: int = Field(0, description="炸板次数")
    ztStat: str = Field("", description="涨停统计")
    boardCount: int = Field(0, description="连板数")
    industry: str = Field("", description="所属行业")


class ShIndexSummary(BaseModel):
    """顶部统计卡片摘要"""
    latestClose: float = Field(0.0, description="最新收盘价")
    changeVal: float = Field(0.0, description="涨跌额")
    changePct: float = Field(0.0, description="涨跌幅(%)")
    totalDays: int = Field(0, description="总数据天数")


class ShIndexResponse(BaseModel):
    """上证指数 K 线页面完整响应"""
    kline: List[ShCandlestickItem] = Field(default_factory=list, description="K 线数据列表")
    spot: Optional[ShIndexSpot] = Field(None, description="实时行情")
    ztPool: List[ZtPoolItem] = Field(default_factory=list, description="涨停热点板块")
    summary: ShIndexSummary = Field(default_factory=ShIndexSummary, description="统计摘要")