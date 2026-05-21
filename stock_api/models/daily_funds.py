"""
每日资金 (涨停/炸板/跌停) 数据模型 (DTO)
仿照 lhb_detail.py 结构进行封装
"""
import logging

from pydantic import BaseModel, Field
from typing import Optional, List


def format_time(t: Optional[str]) -> str:
    if not t:
        return "-"
    clean_t = str(t).strip().zfill(6)
    if clean_t.isdigit() and len(clean_t) == 6:
        # 每两位切一次，变成 ['HH', 'MM', 'SS']，然后用冒号拼接
        return ":".join(clean_t[i:i + 2] for i in range(0, 6, 2))

    return str(t)

class LimitUpRawData(BaseModel):
    """
    涨停股原始数据模型
    支持从包含中文 Key 的原始接口 JSON 数据进行校验和解析
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(0.0, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(0.0, validation_alias="最新价", description="最新价")
    volume: Optional[float] = Field(0.0, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(0.0, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(0.0, validation_alias="总市值", description="总市值")
    turnover_rate: Optional[float] = Field(0.0, validation_alias="换手率", description="换手率")
    seal_fund: Optional[float] = Field(0.0, validation_alias="封板资金", description="封板资金")
    first_board_time: Optional[str] = Field("", validation_alias="首次封板时间", description="首次封板时间")
    last_board_time: Optional[str] = Field("", validation_alias="最后封板时间", description="最后封板时间")
    broken_times: Optional[int] = Field(0, validation_alias="炸板次数", description="炸板次数")
    limit_up_stats: Optional[str] = Field("", validation_alias="涨停统计", description="涨停统计")
    consecutive_boards: Optional[int] = Field(0, validation_alias="连板数", description="连板数")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")


class BrokenLimitUpRawData(BaseModel):
    """
    炸板股原始数据模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(0.0, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(0.0, validation_alias="最新价", description="最新价")
    limit_up_price: Optional[float] = Field(0.0, validation_alias="涨停价", description="涨停价")
    volume: Optional[float] = Field(0.0, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(0.0, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(0.0, validation_alias="总市值", description="总市值")
    turnover_rate: Optional[float] = Field(0.0, validation_alias="换手率", description="换手率")
    speed: Optional[float] = Field(0.0, validation_alias="涨速", description="涨速")
    first_board_time: Optional[str] = Field("", validation_alias="首次封板时间", description="首次封板时间")
    broken_times: Optional[int] = Field(0, validation_alias="炸板次数", description="炸板次数")
    limit_up_stats: Optional[str] = Field("", validation_alias="涨停统计", description="涨停统计")
    amplitude: Optional[float] = Field(0.0, validation_alias="振幅", description="振幅")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")


class LimitDownRawData(BaseModel):
    """
    跌停股原始数据模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(0.0, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(0.0, validation_alias="最新价", description="最新价")
    volume: Optional[float] = Field(0.0, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(0.0, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(0.0, validation_alias="总市值", description="总市值")
    pe_ratio: Optional[float] = Field(0.0, validation_alias="动态市盈率", description="动态市盈率")
    turnover_rate: Optional[float] = Field(0.0, validation_alias="换手率", description="换手率")
    seal_fund: Optional[float] = Field(0.0, validation_alias="封单资金", description="封单资金")
    last_board_time: Optional[str] = Field("", validation_alias="最后封板时间", description="最后封板时间")
    board_volume: Optional[float] = Field(0.0, validation_alias="板上成交额", description="板上成交额")
    consecutive_boards: Optional[int] = Field(0, validation_alias="连续跌停", description="连续跌停")
    broken_times: Optional[int] = Field(0, validation_alias="开板次数", description="开板次数")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")


class DailyFundsListItem(BaseModel):
    """
    匹配前端表格展现形式的标准化每日资金数据项模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    id: int = Field(..., description="序号")
    stockName: str = Field(..., description="股票名称")
    stockCode: str = Field(..., description="股票代码")
    logicTag: str = Field(..., description="逻辑标签 (行业)")
    logicDesc: str = Field(..., description="逻辑详情")
    price: str = Field(..., description="最新价格式化字符串")
    changePercent: str = Field(..., description="涨跌幅格式化字符串")
    buyAmount: str = Field(..., description="封单额格式化")
    continuousBoards: str = Field(..., description="连板数/跌停数")
    openBoards: str = Field(..., description="开板/炸板次数")
    boardTime: str = Field(..., description="封板时间")
    turnoverRate: str = Field(..., description="换手率")
    circulatingValue: str = Field(..., description="流通值")

    @classmethod
    def from_limit_up(cls, fallback_index: int, raw: LimitUpRawData) -> "DailyFundsListItem":
        """从涨停股原始数据转换"""
        item_id = raw.index if raw.index is not None else fallback_index
        buy_amount_str = f"{raw.seal_fund / 1e8:.2f}亿" if raw.seal_fund is not None else "0.00亿"
        turnover_rate_str = f"{raw.turnover_rate:.2f}%" if raw.turnover_rate is not None else "-"
        circ_val_str = f"{raw.circulating_market_cap / 1e8:.1f}亿" if raw.circulating_market_cap is not None else "-"
        
        change_pct_val = raw.change_pct or 0.0
        change_pct_str = f"+{change_pct_val:.2f}%" if change_pct_val >= 0 else f"{change_pct_val:.2f}%"
        
        first_t = format_time(raw.first_board_time)
        last_t = format_time(raw.last_board_time)
        board_time_str = f"{first_t} - {last_t}" if first_t != "-" else last_t
        
        logic_desc = f"涨停分析：所属SW行业【{raw.industry or '-'}】，首次封板时间【{first_t}】，最后封板时间【{last_t}】，连板统计【{raw.limit_up_stats or '-'}】"

        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{raw.price or 0:.2f}",
            changePercent=change_pct_str,
            buyAmount=buy_amount_str,
            continuousBoards=f"{raw.consecutive_boards or 1}板",
            openBoards=f"{raw.broken_times or 0}次",
            boardTime=board_time_str,
            turnoverRate=turnover_rate_str,
            circulatingValue=circ_val_str
        )

    @classmethod
    def from_broken_limit_up(cls, fallback_index: int, raw: BrokenLimitUpRawData) -> "DailyFundsListItem":
        """从炸板股原始数据转换"""
        item_id = raw.index if raw.index is not None else fallback_index
        turnover_rate_str = f"{raw.turnover_rate:.2f}%" if raw.turnover_rate is not None else "-"
        circ_val_str = f"{raw.circulating_market_cap / 1e8:.1f}亿" if raw.circulating_market_cap is not None else "-"
        
        change_pct_val = raw.change_pct or 0.0
        change_pct_str = f"+{change_pct_val:.2f}%" if change_pct_val >= 0 else f"{change_pct_val:.2f}%"
        
        first_t = format_time(raw.first_board_time)
        logic_desc = f"炸板分析：所属SW行业【{raw.industry or '-'}】，首次封板时间【{first_t}】，炸板次数【{raw.broken_times or 0}次】，日内振幅【{raw.amplitude or 0:.2f}%】"

        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{raw.price or 0:.2f}",
            changePercent=change_pct_str,
            buyAmount="-",  # 炸板无封单额
            continuousBoards="-",
            openBoards=f"{raw.broken_times or 0}次",
            boardTime=first_t,
            turnoverRate=turnover_rate_str,
            circulatingValue=circ_val_str
        )

    @classmethod
    def from_limit_down(cls, fallback_index: int, raw: LimitDownRawData) -> "DailyFundsListItem":
        """从跌停股原始数据转换"""
        item_id = raw.index if raw.index is not None else fallback_index
        buy_amount_str = f"{raw.seal_fund / 1e8:.2f}亿" if raw.seal_fund is not None else "0.00亿"
        turnover_rate_str = f"{raw.turnover_rate:.2f}%" if raw.turnover_rate is not None else "-"
        circ_val_str = f"{raw.circulating_market_cap / 1e8:.1f}亿" if raw.circulating_market_cap is not None else "-"
        
        change_pct_val = raw.change_pct or 0.0
        change_pct_str = f"{change_pct_val:.2f}%"  # 跌停本身就是负数，不带加号
        
        last_t = format_time(raw.last_board_time)
        logic_desc = f"跌停分析：所属SW行业【{raw.industry or '-'}】，最后封板时间【{last_t}】，动态市盈率【{raw.pe_ratio or 0:.1f}】，板上成交额【{raw.board_volume / 1e8 if raw.board_volume else 0:.2f}亿】"

        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{raw.price or 0:.2f}",
            changePercent=change_pct_str,
            buyAmount=buy_amount_str,
            continuousBoards=f"{raw.consecutive_boards or 1}板",
            openBoards=f"{raw.broken_times or 0}次",
            boardTime=last_t,
            turnoverRate=turnover_rate_str,
            circulatingValue=circ_val_str
        )


class DailyFundsStockCard(BaseModel):
    """
    标准化个股卡片展示数据模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    id: str = Field(..., description="唯一标识，通常使用代码")
    code: str = Field(..., description="股票代码")
    name: str = Field(..., description="股票名称")
    time: str = Field(..., description="涨停/首次封板/最后封板时间")
    price: str = Field(..., description="最新价")
    value: str = Field(..., description="流通值")
