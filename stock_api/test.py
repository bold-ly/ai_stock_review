from concurrent.futures import thread

import akshare as ak

# df = ak.stock_info_global_futu()
# print(df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak
#
# stock_zt_pool_em_df = ak.stock_board_concept_name_ths()
# print(stock_zt_pool_em_df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak

# stock_lhb_stock_detail_em_df = ak.stock_lhb_stock_detail_em(symbol="600077", date="20070416", flag="买入")
# stock_lhb_stock_detail_em_df=ak.stock_lhb_traderstatistic_em("近一月")
# print(stock_lhb_stock_detail_em_df.to_json(orient="records", force_ascii=False, indent=4))

# df = ak.stock_zt_pool_em("20260525")
# ss = ak.stock_zh_index_spot_sina()
# sh = ak.index_zh_a_hist(symbol="000001")
# tx = ak.stock_zh_index_daily_tx(symbol="sh000001",start_date="20260525")
zrzt = ak.stock_zt_pool_previous_em("20260603")
print(gn.to_json(orient="records", force_ascii=False, indent=4))

print("————————————————————————————————————————————————————————")
print("————————————————————————————————————————————————————————")
print("————————————————————————————————————————————————————————")
print("————————————————————————————————————————————————————————")

zt = ak.stock_zt_pool_em("20260602")
print(zt.to_json(orient="records", force_ascii=False, indent=4))
