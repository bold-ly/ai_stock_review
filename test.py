import akshare as ak
import xtquant as xtdata



# 尝试获取平均股价指数（880003）的历史日线数据
# 注意：此方法大概率会失败，因为腾讯数据源不一定包含该指数
# 获取平均股价指数（880003）的日线历史数据
index_zh_a_hist_min_em_df = ak.index_zh_a_hist_min_em(symbol="000001", period="1", start_date="2026-09-29 09:30:00", end_date="2026-09-29 19:00:00")
print(index_zh_a_hist_min_em_df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

