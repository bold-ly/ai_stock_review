import requests

def get_sina_spot(codes):
    # codes: list of strings like ['sh600000', 'sz000001']
    url = "http://hq.sinajs.cn/list=" + ",".join(codes)
    headers = {
        "Referer": "https://finance.sina.com.cn/"
    }
    response = requests.get(url, headers=headers)
    print(response.text)

get_sina_spot(['sh600000', 'sz000001'])
