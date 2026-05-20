import akshare as ak

df = ak.stock_lhb_detail_em("20260519", "20260519")
print(df.to_json(orient="records", force_ascii=False, indent=4))