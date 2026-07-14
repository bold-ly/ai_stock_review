import akshare as ak
import xtquant as xtdata

stock_lhb_yyb_detail_em_df = ak.stock_lhb_yyb_detail_em(symbol="10188715")
print(stock_lhb_yyb_detail_em_df["交易日期"])
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

