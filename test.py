import akshare as ak
import json
stock_board_industry_index_ths_df = ak.stock_board_industry_index_ths(symbol="元件", start_date="20240101", end_date="20240718")
print(stock_board_industry_index_ths_df[["日期","开盘价"]])