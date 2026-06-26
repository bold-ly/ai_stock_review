import akshare as ak
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

print("Testing stock_lhb_jgmmtj_em...")
try:
    df_jgmmtj = ak.stock_lhb_jgmmtj_em(start_date="20240520", end_date="20240520")
    print("jgmmtj_em columns:")
    print(df_jgmmtj.columns.tolist())
    print(df_jgmmtj.head())
except Exception as e:
    print(f"jgmmtj Error: {e}")

print("\nTesting stock_lhb_jgmx_sina...")
try:
    df_jgmx = ak.stock_lhb_jgmx_sina()
    print("jgmx_sina columns:")
    print(df_jgmx.columns.tolist())
    print(df_jgmx.head())
except Exception as e:
    print(f"jgmx Error: {e}")
