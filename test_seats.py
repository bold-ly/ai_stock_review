import akshare as ak
import json

try:
    df_buy = ak.stock_lhb_stock_detail_em(symbol='300283', date='20260511', flag='买入')
    columns = df_buy.columns.tolist() if df_buy is not None and not df_buy.empty else []
    
    with open('temp_seats.json', 'w', encoding='utf-8') as f:
        json.dump({'columns': columns, 'empty': df_buy.empty if df_buy is not None else True}, f, ensure_ascii=False)
except Exception as e:
    with open('temp_seats.json', 'w', encoding='utf-8') as f:
        json.dump({'error': str(e)}, f, ensure_ascii=False)
