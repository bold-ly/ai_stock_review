import akshare as ak
import xtquant as xtdata

stock_lhb_detail_em_df = ak.stock_lhb_detail_em(start_date="20260603", end_date="20260627")
print(stock_lhb_detail_em_df)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

