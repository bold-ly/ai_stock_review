"""
龙虎榜明细数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class LHBRawData(BaseModel):
    """
    龙虎榜原始明细数据模型
    支持从包含中文 Key 的原始接口 JSON 数据进行校验和解析
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: int = Field(..., validation_alias="序号", description="序号")
    code: str = Field(..., validation_alias="代码", description="股票代码")
    name: str = Field(..., validation_alias="名称", description="股票名称")
    list_date_ms: int = Field(..., validation_alias="上榜日", description="上榜日期时间戳(毫秒)")
    analysis: str = Field(..., validation_alias="解读", description="解读")
    close_price: float = Field(..., validation_alias="收盘价", description="收盘价")
    change_pct: float = Field(..., validation_alias="涨跌幅", description="涨跌幅(%)")
    net_buy_amount: float = Field(..., validation_alias="龙虎榜净买额", description="龙虎榜净买额")
    buy_amount: float = Field(..., validation_alias="龙虎榜买入额", description="龙虎榜买入额")
    sell_amount: float = Field(..., validation_alias="龙虎榜卖出额", description="龙虎榜卖出额")
    turnover_rate: float = Field(..., validation_alias="换手率", description="换手率(%)")
    circulating_market_cap: float = Field(..., validation_alias="流通市值", description="流通市值")
    reason: str = Field(..., validation_alias="上榜原因", description="上榜原因")
    
    # 历史后向涨幅数据
    post_1d: Optional[float] = Field(None, validation_alias="上榜后1日")
    post_2d: Optional[float] = Field(None, validation_alias="上榜后2日")
    post_5d: Optional[float] = Field(None, validation_alias="上榜后5日")
    post_10d: Optional[float] = Field(None, validation_alias="上榜后10日")


class LHBTableItem(BaseModel):
    """
    匹配前端表格展现形式的标准化龙虎榜数据项模型
    """
    model_config = {
        "populate_by_name": True,
        "protected_namespaces": ()
    }

    index: int = Field(..., alias="序号", description="对应表格列: 序号")
    stock_info: str = Field(..., alias="股票信息", description="对应表格列: 股票信息 (格式: 股票名称 股票代码)")
    logical_analysis: str = Field(..., alias="逻辑分析", description="对应表格列: 逻辑分析 (格式: [标签] 详情解读)")
    price_performance: str = Field(..., alias="价格表现", description="对应表格列: 价格表现 (格式: 收盘价 涨跌幅%)")
    seal_amount: str = Field(..., alias="封单额", description="对应表格列: 封单额 (此处映射龙虎榜净买额，格式化为万元/亿元)")
    lhb_type: str = Field(..., alias="连板", description="对应表格列: 连板 (此处映射上榜原因)")
    buy_sell_detail: str = Field(..., alias="开板", description="对应表格列: 开板 (此处映射买卖成交明细对比)")
    limit_time: str = Field(..., alias="封板时间", description="对应表格列: 封板时间 (此处映射上榜日期 YYYY-MM-DD)")
    turnover_rate: str = Field(..., alias="换手率", description="对应表格列: 换手率")
    circulating_value: str = Field(..., alias="流通值", description="对应表格列: 流通值")

    @classmethod
    def from_raw(cls, raw: LHBRawData) -> "LHBTableItem":
        """
        从原始龙虎榜数据中转换并格式化为前端渲染表格所需的字段
        """
        def format_money(val: float) -> str:
            abs_val = abs(val)
            if abs_val >= 1e8:
                return f"{val / 1e8:.2f}亿"
            return f"{val / 10000:.2f}万"

        # 1. 股票信息 (名称 代码)
        stock_info = f"{raw.name} {raw.code}"

        # 2. 逻辑分析 (将上榜原因作为标签，解读作为详情)
        short_reason = raw.reason
        if len(short_reason) > 8:
            if "换手率" in short_reason:
                short_reason = "换手超限"
            elif "涨幅" in short_reason or "涨停" in short_reason:
                short_reason = "涨幅超限"
            elif "跌幅" in short_reason or "跌停" in short_reason:
                short_reason = "跌幅超限"
            else:
                short_reason = short_reason[:8] + "..."
        logical_analysis = f"[{short_reason}] {raw.analysis}"

        # 3. 价格表现 (收盘价 涨跌幅%)
        sign = "+" if raw.change_pct > 0 else ""
        price_performance = f"{raw.close_price:.2f} {sign}{raw.change_pct:.2f}%"

        # 4. 封单额 (映射为龙虎榜净买额)
        seal_amount = format_money(raw.net_buy_amount)

        # 5. 连板 (映射上榜原因)
        lhb_type = raw.reason

        # 6. 开板 (映射买卖成交明细)
        buy_sell_detail = f"买: {format_money(raw.buy_amount)} / 卖: {format_money(raw.sell_amount)}"

        # 7. 封板时间 (映射上榜日期)
        limit_time = datetime.fromtimestamp(raw.list_date_ms / 1000).strftime("%Y-%m-%d")

        # 8. 换手率
        turnover_rate = f"{raw.turnover_rate:.2f}%"

        # 9. 流通值 (流通市值换算成亿)
        circulating_value = f"{raw.circulating_market_cap / 1e8:.2f}亿"

        return cls(
            index=raw.index,
            stock_info=stock_info,
            logical_analysis=logical_analysis,
            price_performance=price_performance,
            seal_amount=seal_amount,
            lhb_type=lhb_type,
            buy_sell_detail=buy_sell_detail,
            limit_time=limit_time,
            turnover_rate=turnover_rate,
            circulating_value=circulating_value
        )
