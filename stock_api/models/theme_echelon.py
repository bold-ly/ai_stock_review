"""
题材梯队 (Theme Echelon) 数据模型
"""
from typing import List, Optional
from pydantic import BaseModel, Field


class StockInfo(BaseModel):
    """单只股票信息"""
    code: str = Field(..., description="股票代码")
    name: str = Field(..., description="股票名称")
    time: str = Field("", description="首封时间 (HH:MM:SS)")
    desc: str = Field("", description="描述文字")
    type: str = Field("new", description="股票类型: lianban / new / yesterday")


class StockPair(BaseModel):
    """今日-昨日股票配对"""
    today: Optional[StockInfo] = Field(None, description="今日涨停股")
    yesterday: Optional[StockInfo] = Field(None, description="昨日涨停股")


class EchelonSector(BaseModel):
    """梯队板块"""
    id: int = Field(..., description="板块序号")
    name: str = Field(..., description="板块名称")
    todayCount: int = Field(0, description="今日涨停股数")
    yesterdayCount: int = Field(0, description="昨日涨停股数")
    stockPairs: List[StockPair] = Field(default_factory=list, description="股票配对列表")


class EchelonStats(BaseModel):
    """梯队统计数据"""
    limitUpCount: int = Field(0, description="今日涨停总数")
    upSectorCount: int = Field(0, description="上涨概念(板块数)")
    activeThemeCount: int = Field(0, description="活跃题材(涨停股数)")


class EchelonListResponse(BaseModel):
    """梯队列表响应"""
    list: List[EchelonSector] = Field(default_factory=list, description="板块列表")
    total: int = Field(0, description="总条数")
    page: int = Field(1, description="当前页")
    pageSize: int = Field(10, description="每页大小")