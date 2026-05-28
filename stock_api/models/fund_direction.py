"""
游资板块方向 (Fund Direction) 数据模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class FundDirectionRequest(BaseModel):
    """请求参数模型"""
    base_date: str = Field(..., description="基准日期 (YYYY-MM-DD)")
    days: int = Field(10, ge=1, le=60, description="统计天数")


class FundDirectionStatsItem(BaseModel):
    """顶部卡片数据项"""
    title: str = Field(..., description="卡片标题")
    value: str = Field(..., description="卡片主值")
    desc: str = Field("", description="卡片描述")


class FundDirectionSectorItem(BaseModel):
    """左侧板块列表项"""
    sectorName: str = Field(..., description="板块名称")
    buyCount: int = Field(0, description="买入营业部数")
    sellCount: int = Field(0, description="卖出营业部数")
    totalCount: int = Field(0, description="总营业部数")
    netBuyCount: int = Field(0, description="净买入游资家数")
    netFlowRatio: str = Field("0.0%", description="净流入占比")
    netAmount: float = Field(0.0, description="净额(万元)")


class FundDirectionDetailSummary(BaseModel):
    """右侧详情汇总"""
    hotMoneyCount: int = Field(0, description="参与游资家数")
    stockCount: int = Field(0, description="涉及股票数")
    totalBuy: float = Field(0.0, description="总买入(万元)")
    totalSell: float = Field(0.0, description="总卖出(万元)")
    netAmount: float = Field(0.0, description="净额(万元)")
    buyRatio: str = Field("0.0%", description="买入占比")
    sellRatio: str = Field("0.0%", description="卖出占比")


class FundDirectionDetailItem(BaseModel):
    """右侧游资明细行"""
    hotMoneyName: str = Field(..., description="游资名称")
    buyAmount: float = Field(0.0, description="买入金额(万元)")
    sellAmount: float = Field(0.0, description="卖出金额(万元)")
    netAmount: float = Field(0.0, description="净额(万元)")
    stockCount: int = Field(0, description="操作股票数")


class FundDirectionDetailData(BaseModel):
    """右侧详情完整响应体"""
    summary: FundDirectionDetailSummary = Field(default_factory=FundDirectionDetailSummary)
    list: List[FundDirectionDetailItem] = Field(default_factory=list)