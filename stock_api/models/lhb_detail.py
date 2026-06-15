"""
龙虎榜明细数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime

class LHBRawData(BaseModel):
    """
    龙虎榜原始明细数据模型
    支持从包含中文 Key 的原始接口 JSON 数据进行校验和解析
    宽松校验策略：使用 Optional 和默认值
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: Optional[int] = Field(None, validation_alias="序号", description="序号")
    code: Optional[str] = Field("", validation_alias="代码", description="股票代码")
    name: Optional[str] = Field("", validation_alias="名称", description="股票名称")
    list_date_ms: Optional[Any] = Field(None, validation_alias="上榜日", description="上榜日期时间戳(毫秒)")
    analysis: Optional[str] = Field("", validation_alias="解读", description="解读")
    close_price: Optional[float] = Field(0.0, validation_alias="收盘价", description="收盘价")
    change_pct: Optional[float] = Field(0.0, validation_alias="涨跌幅", description="涨跌幅(%)")
    net_buy_amount: Optional[float] = Field(0.0, validation_alias="龙虎榜净买额", description="龙虎榜净买额")
    buy_amount: Optional[float] = Field(0.0, validation_alias="龙虎榜买入额", description="龙虎榜买入额")
    sell_amount: Optional[float] = Field(0.0, validation_alias="龙虎榜卖出额", description="龙虎榜卖出额")
    turnover_rate: Optional[float] = Field(0.0, validation_alias="换手率", description="换手率(%)")
    circulating_market_cap: Optional[float] = Field(0.0, validation_alias="流通市值", description="流通市值")
    reason: Optional[str] = Field("", validation_alias="上榜原因", description="上榜原因")

    # 历史后向涨幅数据
    post_1d: Optional[float] = Field(None, validation_alias="上榜后1日")
    post_2d: Optional[float] = Field(None, validation_alias="上榜后2日")
    post_5d: Optional[float] = Field(None, validation_alias="上榜后5日")
    post_10d: Optional[float] = Field(None, validation_alias="上榜后10日")
    buy_seats: Optional[str] = Field("[]", validation_alias="buy_seats", description="买入席位JSON")
    sell_seats: Optional[str] = Field("[]", validation_alias="sell_seats", description="卖出席位JSON")
    max_buy_amount: Optional[float] = Field(0.0, validation_alias="max_buy_amount", description="最大买入金额")


class LHBListItem(BaseModel):
    """
    匹配前端表格展现形式的标准化龙虎榜数据项模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    id: int = Field(..., description="序号")
    stockName: str = Field(..., description="股票名称")
    stockCode: str = Field(..., description="股票代码")
    logicTag: str = Field(..., description="逻辑标签")
    logicDesc: str = Field(..., description="逻辑详情")
    price: str = Field(..., description="收盘价格式化字符串")
    changePercent: str = Field(..., description="涨跌幅格式化字符串")
    buyAmount: str = Field(..., description="龙虎榜净买额格式化字符串（亿元）")
    continuousBoards: str = Field(..., description="连板数估算")
    openBoards: str = Field("-", description="开板（占位符）")
    boardTime: str = Field("-", description="封板时间（占位符）")
    turnoverRate: str = Field(..., description="换手率格式化字符串")
    circulatingValue: str = Field(..., description="流通值格式化字符串（亿元）")
    buy_seats: Optional[str] = Field("[]", description="买入席位JSON")
    sell_seats: Optional[str] = Field("[]", description="卖出席位JSON")
    max_buy_amount: Optional[float] = Field(0.0, description="最大买入金额")

    @classmethod
    def from_raw(cls, fallback_index: int, raw: LHBRawData) -> "LHBListItem":
        """
        从原始龙虎榜数据中转换并格式化为前端渲染表格所需的字段
        """
        # 序号
        item_id = raw.index if raw.index is not None else fallback_index
        
        # 将 "解读" 字段解析为 logicTag 和 logicDesc
        analysis = raw.analysis or ""
        if "，" in analysis:
            parts = analysis.split("，", 1)
            logic_tag = parts[0]
            logic_desc = parts[1]
        else:
            if "买入" in analysis:
                logic_tag = "席位买入"
            elif "卖出" in analysis:
                logic_tag = "席位卖出"
            else:
                logic_tag = "龙虎榜"
            logic_desc = analysis
            
        # 从 "上榜原因" 粗略估算连板板数
        reason = raw.reason or ""
        if "三个交易日" in reason or "3个交易日" in reason:
            continuous_boards = "3板"
        elif "两个交易日" in reason or "2个交易日" in reason:
            continuous_boards = "2板"
        elif "涨停" in reason:
            continuous_boards = "1板"
        else:
            continuous_boards = "1板" # 默认情况
            
        # 净买额转换单位为亿元（保留两位小数）
        buy_amount_str = f"{raw.net_buy_amount / 1e8:.2f} 亿" if raw.net_buy_amount is not None else "0.00 亿"
        
        # 格式化换手率
        turnover_rate_str = f"{raw.turnover_rate:.2f}%" if raw.turnover_rate is not None else "-"
        
        # 格式化流通市值（流通值）
        circ_val_str = f"{raw.circulating_market_cap / 1e8:.1f}亿" if raw.circulating_market_cap is not None else "-"
        
        # 格式化涨跌幅
        if raw.change_pct is not None:
            change_pct_str = f"+{raw.change_pct:.2f}%" if raw.change_pct >= 0 else f"{raw.change_pct:.2f}%"
        else:
            change_pct_str = "-"
            
        return cls(
            id=item_id,
            stockName=raw.name or "-",
            stockCode=raw.code or "-",
            logicTag=logic_tag,
            logicDesc=logic_desc,
            price=f"{raw.close_price:.2f}" if raw.close_price is not None else "-",
            changePercent=change_pct_str,
            buyAmount=buy_amount_str,
            continuousBoards=continuous_boards,
            openBoards="-",  # 暂无该数据
            boardTime="-", # 暂无该数据
            turnoverRate=turnover_rate_str,
            circulatingValue=circ_val_str,
            buy_seats=raw.buy_seats,
            sell_seats=raw.sell_seats,
            max_buy_amount=raw.max_buy_amount
        )
