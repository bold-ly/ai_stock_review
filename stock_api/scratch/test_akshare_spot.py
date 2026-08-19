import akshare as ak

print("Testing stock_zh_a_spot...")
df = ak.stock_zh_a_spot()
print(df.head())
print("Columns:", df.columns.tolist())
