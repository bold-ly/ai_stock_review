"""
龙虎榜营业部 (LHB YYB) 数据模型
"""
from pydantic import BaseModel, Field
from typing import List


class HotMoneyListItem(BaseModel):
    """热门营业部列表项"""
    id: int = Field(..., description="序号")
    yybCode: str = Field("", description="营业部代码")
    name: str = Field(..., description="营业部名称")
    netBuy: str = Field("", description="净买额(千万)")
    buyAmount: str = Field("", description="买入额(千万)")
    sellAmount: str = Field("", description="卖出额(千万)")


class HotMoneyDetailSummary(BaseModel):
    """明细汇总"""
    buy: str = Field("", description="总买入额(千万)")
    sell: str = Field("", description="总卖出额(千万)")
    net: str = Field("", description="净额(千万)")


class HotMoneyDetailItem(BaseModel):
    """明细列表项"""
    id: int = Field(..., description="序号")
    type: str = Field(..., description="类型: 买入/卖出")
    stockCode: str = Field(..., description="股票代码")
    stockName: str = Field(..., description="股票名称")
    limitInfo: str = Field("", description="上榜原因")
    department: str = Field("", description="营业部简称")
    price: str = Field("", description="收盘价")
    change: str = Field("", description="涨跌幅")
    amount: str = Field("", description="金额(千万)")


class HotMoneyDetailData(BaseModel):
    """明细响应数据"""
    summary: HotMoneyDetailSummary = Field(default_factory=HotMoneyDetailSummary)
    list: List[HotMoneyDetailItem] = Field(default_factory=list)
    total: int = Field(0, description="总记录数")
