import requests, json, urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = 'https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/PageAjax'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

# 测试几个不同市场的股票
test_codes = ['600519.SH', '002594.SZ', '300124.SZ', '688981.SH']

for code in test_codes:
    print(f'\n{"="*60}')
    print(f'测试: {code}')
    print(f'{"="*60}')
    try:
        resp = requests.get(url, params={'code': code}, headers=headers, timeout=15, verify=False)
        data = resp.json()
        
        print(f'返回顶层键: {list(data.keys())}')
        
        if 'jbzl' in data and data['jbzl']:
            jbzl = data['jbzl'][0]
            print(f'\n[jbzl] 关键字段:')
            print(f'  股票名称: {jbzl.get("SECURITY_NAME_ABBR", "")}')
            print(f'  所属行业: {jbzl.get("INDUSTRY_CSNAME", "")}')
            print(f'  公司简介: {jbzl.get("ORG_PROFILE", "")[:120]}...')
            print(f'  经营范围: {jbzl.get("BUSINESS_SCOPE", "")[:120]}...')
            print(f'\n  全部字段: {list(jbzl.keys())}')
    except Exception as e:
        print(f'错误: {e}')
