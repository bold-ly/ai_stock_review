import akshare as ak
import xtquant as xtdata



# 获取深证成指日线数据
# 获取北向资金每日净流入（沪股通+深股通合计）
df = ak.index_zh_a_hist(
    symbol="800005",           # 指数代码，此处不用市场标识
    period="daily",            # 可选：'daily'、'weekly'、'monthly'
    start_date="20240101",     # 开始日期，格式YYYYMMDD
    end_date="20260723"        # 结束日期，格式YYYYMMDD
)
print(df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

