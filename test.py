import akshare as ak
import xtquant as xtdata



# 尝试获取平均股价指数（880003）的历史日线数据
# 注意：此方法大概率会失败，因为腾讯数据源不一定包含该指数
# 获取平均股价指数（880003）的日线历史数据
stock_zh_index_daily_df = ak.stock_zh_index_daily(symbol="gn0100007")
print(stock_zh_index_daily_df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

