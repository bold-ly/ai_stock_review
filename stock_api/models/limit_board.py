"""
涨停板数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional


class BoardLadder(BaseModel):
    """连板梯队数据模型"""
    one_board: int = Field(..., description="一板数量")
    two_board: int = Field(..., description="二板数量")
    three_board: int = Field(..., description="三板数量")
    high_board: int = Field(..., description="高度板数量(4板及以上)")
    one_board_rate: float = Field(..., description="一板占比(%)")
    two_board_rate: float = Field(..., description="二板占比(%)")
    three_board_rate: float = Field(..., description="三板占比(%)")
    high_board_rate: float = Field(..., description="高度板占比(%)")


class MaxBoardStock(BaseModel):
    """最高连板股票信息"""
    stock_name: str = Field(..., description="股票名称")
    board_count: int = Field(..., description="连板数")
    change_pct: float = Field(..., description="涨跌幅(%)")


class LimitBoardStatistics(BaseModel):
    """涨停板统计数据模型"""
    bomb_rate: float = Field(..., description="炸板率(%)")
    seal_amount: float = Field(..., description="封板资金(亿)")
    max_board_stock: str = Field(..., description="最高连板股票名称")
    max_board_count: int = Field(..., description="最高连板数")
    max_board_change: float = Field(..., description="最高连板股票涨跌幅(%)")
    one_board: int = Field(..., description="一板数量")
    two_board: int = Field(..., description="二板数量")
    three_board: int = Field(..., description="三板数量")
    high_board: int = Field(..., description="高度板数量")
    one_board_rate: float = Field(..., description="一板占比(%)")
    two_board_rate: float = Field(..., description="二板占比(%)")
    three_board_rate: float = Field(..., description="三板占比(%)")
    high_board_rate: float = Field(..., description="高度板占比(%)")
    limit_up_count: int = Field(..., description="涨停数量")
    bomb_count: int = Field(..., description="炸板数量")
    date: str = Field(..., description="数据获取时间")
    data_source: str = Field(..., description="数据来源")


class LimitBoardSummary(BaseModel):
    """涨停板数据摘要模型"""
    bomb_rate: float = Field(..., description="炸板率(%)")
    seal_amount: float = Field(..., description="封板资金(亿)")
    max_board_info: MaxBoardStock = Field(..., description="最高连板股票信息")
    board_ladder: BoardLadder = Field(..., description="连板梯队")
    total_stats: dict = Field(..., description="总体统计")
    date: str = Field(..., description="数据时间")


class LimitBoardQueryParams(BaseModel):
    """涨停板查询参数"""
    force_refresh: Optional[bool] = Field(False, description="是否强制刷新数据")
    retry_count: Optional[int] = Field(3, description="重试次数", ge=1, le=5)
    trade_date: Optional[str] = Field(None, description="交易日期(YYYY-MM-DD)")