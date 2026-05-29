import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'stock_ai_system'))
from eastmoney_api import fetch_stocks_kline_batch, fetch_stocks_fund_flow_batch

codes = ['688622', '300212', '600000']
start = '2026-05-25'
end = '2026-05-29'

print('1. K-line batch...')
klines = fetch_stocks_kline_batch(codes, start, end, max_workers=3)
for c in codes:
    print(f'  {c}: {len(klines.get(c, []))} bars')

print('2. Fund flow batch...')
flows = fetch_stocks_fund_flow_batch(codes, max_workers=3)
for c in codes:
    data = flows.get(c, [])
    period = [f for f in data if start <= f['date'] <= end]
    mb = sum(f['mainNetInflow'] for f in period if f['mainNetInflow'] > 0)
    ms = sum(f['mainNetInflow'] for f in period if f['mainNetInflow'] < 0)
    print(f'  {c}: total={len(data)}, period={len(period)}, buy={mb/1e8:.1f}亿, sell={ms/1e8:.1f}亿')
