import akshare as ak

# df = ak.stock_info_global_futu()
# print(df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak
#
# stock_zt_pool_em_df = ak.stock_board_concept_name_ths()
# print(stock_zt_pool_em_df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak

# stock_lhb_stock_detail_em_df = ak.stock_lhb_stock_detail_em(symbol="600077", date="20070416", flag="买入")
# stock_lhb_stock_detail_em_df=ak.stock_lhb_hyyyb_em(start_date="20260422", end_date="20260422")
# print(stock_lhb_stock_detail_em_df.to_json(orient="records", force_ascii=False, indent=4))

stock_lhb_detail_em_df = ak.stock_lhb_detail_em(start_date="20260525", end_date="20260526")
print(stock_lhb_detail_em_df)