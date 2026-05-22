from datetime import datetime
from typing import Optional, List, Dict, Any

import akshare as ak
import logging

date = datetime.today().strftime('%Y%m%d')

def get_ztgc_today() -> Optional[List[Dict[str,Any]]]:
    try:
        df = ak.stock_zt_pool_em(date=date)
    except TypeError as e:
        return []

    record = df.to_dict(orient="records")
    logging.info(record)
    return record


def get_dtgc_today() -> Optional[List[Dict[str,Any]]]:
    try:
        df = ak.stock_zt_pool_dtgc_em(date=date)
    except TypeError as e:
        return []

    record = df.to_dict(orient="records")
    logging.info(record)
    return record


def get_zbgc_today() -> Optional[List[Dict[str,Any]]]:
    try:
        df = ak.stock_zt_pool_zbgc_em(date=date)
    except TypeError as e:
        return []

    record = df.to_dict(orient="records")
    logging.info(record)
    return record


if __name__ == '__main__':
    print("测试涨停股:")
    print(get_ztgc_today())
    print("————————————")
    print("测试炸板股：")
    print(get_zbgc_today())
    print("————————————")
    print("测试跌停股：")
    print(get_dtgc_today())
    print("————————————")