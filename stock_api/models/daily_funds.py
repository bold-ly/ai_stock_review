"""
每日资金 (涨停/炸板/跌停) 数据模型 (DTO)
严格区分真实零值与缺失值（None / NaN / Inf），不在缺失时伪造 0 / 1板。
"""
import math
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def _clean_finite_float(val: Any) -> Optional[float]:
    if val is None or val == "" or val == "-":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _clean_finite_int(val: Any) -> Optional[int]:
    num = _clean_finite_float(val)
    if num is None:
        return None
    return int(num)


def format_time(t: Optional[str]) -> str:
    if not t:
        return "—"
    clean_t = str(t).strip().zfill(6)
    if clean_t.isdigit() and len(clean_t) == 6:
        return ":".join(clean_t[i:i + 2] for i in range(0, 6, 2))
    return str(t)


def _fmt_yi(val: Optional[float], digits: int = 2) -> str:
    num = _clean_finite_float(val)
    if num is None:
        return "—"
    return f"{num / 1e8:.{digits}f}亿"


def _fmt_pct(val: Optional[float], signed: bool = False) -> str:
    num = _clean_finite_float(val)
    if num is None:
        return "—"
    if signed and num > 0:
        return f"+{num:.2f}%"
    return f"{num:.2f}%"


class LimitUpRawData(BaseModel):
    """涨停股原始数据模型"""
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": (),
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(None, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(None, validation_alias="最新价", description="最新价")
    volume: Optional[float] = Field(None, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(None, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(None, validation_alias="总市值", description="总市值")
    turnover_rate: Optional[float] = Field(None, validation_alias="换手率", description="换手率")
    seal_fund: Optional[float] = Field(None, validation_alias="封板资金", description="封板资金")
    first_board_time: Optional[str] = Field("", validation_alias="首次封板时间", description="首次封板时间")
    last_board_time: Optional[str] = Field("", validation_alias="最后封板时间", description="最后封板时间")
    broken_times: Optional[int] = Field(None, validation_alias="炸板次数", description="炸板次数")
    limit_up_stats: Optional[str] = Field("", validation_alias="涨停统计", description="涨停统计")
    consecutive_boards: Optional[int] = Field(None, validation_alias="连板数", description="连板数")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")

    @field_validator(
        "change_pct", "price", "volume", "circulating_market_cap",
        "total_market_cap", "turnover_rate", "seal_fund", mode="before",
    )
    @classmethod
    def _validate_float(cls, v: Any) -> Optional[float]:
        return _clean_finite_float(v)

    @field_validator("index", "broken_times", "consecutive_boards", mode="before")
    @classmethod
    def _validate_int(cls, v: Any) -> Optional[int]:
        return _clean_finite_int(v)


class BrokenLimitUpRawData(BaseModel):
    """炸板股原始数据模型"""
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": (),
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(None, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(None, validation_alias="最新价", description="最新价")
    limit_up_price: Optional[float] = Field(None, validation_alias="涨停价", description="涨停价")
    volume: Optional[float] = Field(None, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(None, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(None, validation_alias="总市值", description="总市值")
    turnover_rate: Optional[float] = Field(None, validation_alias="换手率", description="换手率")
    speed: Optional[float] = Field(None, validation_alias="涨速", description="涨速")
    first_board_time: Optional[str] = Field("", validation_alias="首次封板时间", description="首次封板时间")
    broken_times: Optional[int] = Field(None, validation_alias="炸板次数", description="炸板次数")
    limit_up_stats: Optional[str] = Field("", validation_alias="涨停统计", description="涨停统计")
    amplitude: Optional[float] = Field(None, validation_alias="振幅", description="振幅")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")

    @field_validator(
        "change_pct", "price", "limit_up_price", "volume", "circulating_market_cap",
        "total_market_cap", "turnover_rate", "speed", "amplitude", mode="before",
    )
    @classmethod
    def _validate_float(cls, v: Any) -> Optional[float]:
        return _clean_finite_float(v)

    @field_validator("index", "broken_times", mode="before")
    @classmethod
    def _validate_int(cls, v: Any) -> Optional[int]:
        return _clean_finite_int(v)


class LimitDownRawData(BaseModel):
    """跌停股原始数据模型"""
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": (),
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="代码")
    name: Optional[str] = Field("", validation_alias="名称", description="名称")
    change_pct: Optional[float] = Field(None, validation_alias="涨跌幅", description="涨跌幅")
    price: Optional[float] = Field(None, validation_alias="最新价", description="最新价")
    volume: Optional[float] = Field(None, validation_alias="成交额", description="成交额")
    circulating_market_cap: Optional[float] = Field(None, validation_alias="流通市值", description="流通市值")
    total_market_cap: Optional[float] = Field(None, validation_alias="总市值", description="总市值")
    pe_ratio: Optional[float] = Field(None, validation_alias="动态市盈率", description="动态市盈率")
    turnover_rate: Optional[float] = Field(None, validation_alias="换手率", description="换手率")
    seal_fund: Optional[float] = Field(None, validation_alias="封单资金", description="封单资金")
    last_board_time: Optional[str] = Field("", validation_alias="最后封板时间", description="最后封板时间")
    board_volume: Optional[float] = Field(None, validation_alias="板上成交额", description="板上成交额")
    consecutive_boards: Optional[int] = Field(None, validation_alias="连续跌停", description="连续跌停")
    broken_times: Optional[int] = Field(None, validation_alias="开板次数", description="开板次数")
    industry: Optional[str] = Field("", validation_alias="所属行业", description="所属行业")

    @field_validator(
        "change_pct", "price", "volume", "circulating_market_cap", "total_market_cap",
        "pe_ratio", "turnover_rate", "seal_fund", "board_volume", mode="before",
    )
    @classmethod
    def _validate_float(cls, v: Any) -> Optional[float]:
        return _clean_finite_float(v)

    @field_validator("index", "consecutive_boards", "broken_times", mode="before")
    @classmethod
    def _validate_int(cls, v: Any) -> Optional[int]:
        return _clean_finite_int(v)


class DailyFundsListItem(BaseModel):
    """匹配前端表格展现形式的标准化每日资金数据项模型"""
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": (),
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
        first_t = format_time(raw.first_board_time)
        last_t = format_time(raw.last_board_time)
        board_time_str = f"{first_t} - {last_t}" if first_t != "—" else last_t
        price_num = _clean_finite_float(raw.price)
        logic_desc = (
            f"涨停分析：所属行业【{raw.industry or '—'}】，"
            f"首次封板时间【{first_t}】，最后封板时间【{last_t}】，"
            f"连板统计【{raw.limit_up_stats or '—'}】"
        )
        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{price_num:.2f}" if price_num is not None else "—",
            changePercent=_fmt_pct(raw.change_pct, signed=True),
            buyAmount=_fmt_yi(raw.seal_fund, digits=2),
            continuousBoards=f"{raw.consecutive_boards}板" if raw.consecutive_boards else "—",
            openBoards=f"{raw.broken_times}次" if raw.broken_times is not None else "—",
            boardTime=board_time_str,
            turnoverRate=_fmt_pct(raw.turnover_rate),
            circulatingValue=_fmt_yi(raw.circulating_market_cap, digits=1),
        )

    @classmethod
    def from_broken_limit_up(cls, fallback_index: int, raw: BrokenLimitUpRawData) -> "DailyFundsListItem":
        """从炸板股原始数据转换"""
        item_id = raw.index if raw.index is not None else fallback_index
        first_t = format_time(raw.first_board_time)
        broken_str = f"{raw.broken_times}次" if raw.broken_times is not None else "—"
        amp_str = _fmt_pct(raw.amplitude)
        price_num = _clean_finite_float(raw.price)
        logic_desc = (
            f"炸板分析：所属行业【{raw.industry or '—'}】，"
            f"首次封板时间【{first_t}】，炸板次数【{broken_str}】，"
            f"日内振幅【{amp_str}】"
        )
        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{price_num:.2f}" if price_num is not None else "—",
            changePercent=_fmt_pct(raw.change_pct, signed=True),
            buyAmount="—",
            continuousBoards="—",
            openBoards=broken_str,
            boardTime=first_t,
            turnoverRate=_fmt_pct(raw.turnover_rate),
            circulatingValue=_fmt_yi(raw.circulating_market_cap, digits=1),
        )

    @classmethod
    def from_limit_down(cls, fallback_index: int, raw: LimitDownRawData) -> "DailyFundsListItem":
        """从跌停股原始数据转换"""
        item_id = raw.index if raw.index is not None else fallback_index
        last_t = format_time(raw.last_board_time)
        pe_num = _clean_finite_float(raw.pe_ratio)
        pe_str = f"{pe_num:.1f}" if pe_num is not None else "—"
        board_vol_str = _fmt_yi(raw.board_volume, digits=2)
        price_num = _clean_finite_float(raw.price)
        logic_desc = (
            f"跌停分析：所属行业【{raw.industry or '—'}】，"
            f"最后封板时间【{last_t}】，动态市盈率【{pe_str}】，"
            f"板上成交额【{board_vol_str}】"
        )
        return cls(
            id=item_id,
            stockName=raw.name or "",
            stockCode=raw.code or "",
            logicTag=raw.industry or "未分类",
            logicDesc=logic_desc,
            price=f"{price_num:.2f}" if price_num is not None else "—",
            changePercent=_fmt_pct(raw.change_pct, signed=False),
            buyAmount=_fmt_yi(raw.seal_fund, digits=2),
            continuousBoards=f"{raw.consecutive_boards}板" if raw.consecutive_boards else "—",
            openBoards=f"{raw.broken_times}次" if raw.broken_times is not None else "—",
            boardTime=last_t,
            turnoverRate=_fmt_pct(raw.turnover_rate),
            circulatingValue=_fmt_yi(raw.circulating_market_cap, digits=1),
        )


class DailyFundsStockCard(BaseModel):
    """标准化个股卡片展示数据模型"""
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": (),
    }

    id: str = Field(..., description="唯一标识，通常使用代码")
    code: str = Field(..., description="股票代码")
    name: str = Field(..., description="股票名称")
    time: str = Field(..., description="涨停/首次封板/最后封板时间")
    price: str = Field(..., description="最新价")
    value: str = Field(..., description="流通值")
