import akshare as ak
import xtquant as xtdata



# 获取深证成指日线数据
# 获取北向资金每日净流入（沪股通+深股通合计）
index_zh_a_hist_df = ak.index_zh_a_hist(symbol="800005", period="daily", start_date="20260805", end_date="20260810")
print(index_zh_a_hist_df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

