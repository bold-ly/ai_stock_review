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
#
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
#
# yybdf = ak.stock_lhb_yybph_em("近一月")
# print(yybdf.to_json(orient="records", force_ascii=False, indent=4))
#
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
#
# df = ak.stock_lhb_detail_em(start_date="20260525", end_date="20260525")
# print(df.to_json(orient="records", force_ascii=False, indent=4))
#
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
#
# ph = ak.stock_lhb_hyyyb_em()
# print(ph.to_json(orient="records", force_ascii=False, indent=4))
#
#
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")
# print("——————————————————————————————————————————————————————————————————")

cfg = ak.stock_board_concept_cons_em()
print(cfg.to_json(orient="records", force_ascii=False, indent=4))
df = ak.stock_lhb_yyb_detail_em(symbol="10634757")
print(df.to_json(orient="records", force_ascii=False, indent=4))
