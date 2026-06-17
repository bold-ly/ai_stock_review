import akshare as ak
import xtquant as xtdata

stock_list = ['601005.SH', '600010.SH']
for stock in stock_list:
    xtdata.subscribe_quote(stock, period='tick')

# 获取全推行情
full_tick = xtdata.get_full_tick(stock_list)
print( full_tick)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

