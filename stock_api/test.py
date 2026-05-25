import akshare as ak

# df = ak.stock_info_global_futu()
# print(df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak
#
stock_zt_pool_em_df = ak.stock_board_concept_name_ths()
print(stock_zt_pool_em_df.to_json(orient="records", force_ascii=False, indent=4))