import akshare as ak
import xtquant as xtdata



# 获取深证成指日线数据
# 获取北向资金每日净流入（沪股通+深股通合计）
stock_zh_index_daily_tx_df = ak.stock_zh_index_daily_tx(symbol="sh800005", start_date="20260101", end_date="20260429")
print(stock_zh_index_daily_tx_df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

