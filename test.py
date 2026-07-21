import akshare as ak
import xtquant as xtdata

index_zh_a_hist_min_em_df = ak.index_zh_a_hist_min_em(symbol="000001", period="1", start_date="2026-7-21 09:30:00", end_date="2026-7-21 19:00:00")
print(index_zh_a_hist_min_em_df)

# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

