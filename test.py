import akshare as ak
import xtquant as xtdata



# 获取深证成指日线数据
# 获取北向资金每日净流入（沪股通+深股通合计）
df = ak.stock_em_hsgt_north_net_flow_in(indicator="北上")
print(df.tail())
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

