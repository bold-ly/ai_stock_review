import akshare as ak

print("Testing stock_lhb_detail_em...")
df = ak.stock_lhb_detail_em(start_date="20240520", end_date="20240520")
print(df.head())
print(df.columns.tolist())

print("\nTesting stock_lhb_jgstatistic_em...")
try:
    df_jg = ak.stock_lhb_jgstatistic_em(symbol="近一月")
    print(df_jg.columns.tolist())
except Exception as e:
    print(f"Error: {e}")

print("\nLooking for daily institution data...")
methods = [m for m in dir(ak) if 'lhb' in m and 'jg' in m]
print(methods)

if 'stock_lhb_jgmx_em' in methods:
    df_jgmx = getattr(ak, 'stock_lhb_jgmx_em')()
    print("stock_lhb_jgmx_em columns:")
    print(df_jgmx.columns.tolist())
    print(df_jgmx.head())
