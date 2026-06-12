# coding: utf-8
import akshare as ak
df = ak.stock_sector_fund_flow_rank(indicator='今日', sector_type='概念资金流')
print(list(df.columns))
print(df.head(1).to_dict('records'))
