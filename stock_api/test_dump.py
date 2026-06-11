import requests
import json
url = 'https://datacenter.eastmoney.com/securities/api/data/v1/get'
params = {
    'pageNumber': 1,
    'pageSize': 1,
    'sortColumns': 'NOTICE_DATE,END_DATE',
    'sortTypes': '-1,-1',
    'source': 'SECURITIES',
    'client': 'APP',
    'reportName': 'RPT_APP_UNUSUALBASIC',
    'filter': '(UNUSUAL_TYPE="001")(IS_HIS="1")'
}
r = requests.get(url, params=params)
print(json.dumps(r.json()['result']['data'][0], indent=2, ensure_ascii=False))
