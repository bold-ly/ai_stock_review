import akshare as ak

df = ak.stock_zt_pool_dtgc_em("20260520")
print(df.to_json(orient="records", force_ascii=False, indent=4))

# import akshare as ak
#
# stock_zt_pool_em_df = ak.stock_zt_pool_em(date='20260521')
# print(stock_zt_pool_em_df.to_json(orient="records", force_ascii=False, indent=4))
