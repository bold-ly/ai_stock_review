# 添加stock_ai_system路径
import os
import sys
from datetime import date, datetime
from typing import Optional, List, Dict, Any
import akshare as ak
import logging

from stock_ai_system.get_lhb_data import save_lhb_data_to_db, get_lhb_data_from_db

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_lhb_data(start_date: str = datetime.now().strftime("%Y%m%d"),
                 end_date: str = "") -> Optional[List[Dict[str, Any]]]:
    """
    调用akshare接口获取龙虎榜数据，返回字典类型
    """

    if end_date == "":
        logger.info("end_date为空")
        end_date = start_date

    lhb_data = get_lhb_data_from_db(start_date, end_date)
    logging.info("获取到的lhb_data: %s", lhb_data)
    if not lhb_data:
        logging.info("数据库中无龙虎榜数据")
        df = ak.stock_lhb_detail_em(start_date, end_date)
        logging.debug(df.to_json(orient="records", force_ascii=False, indent=4))
        if df.empty or df is None:
            logging.info("数据为空")
            return None
        else:
            logging.debug("测试要被存入数据库的数据：",df.to_dict(orient="records"))
            save_lhb_data_to_db(df.to_dict(orient="records"))
            lhb_data = df.to_dict(orient="records")


    return lhb_data

def main():
    lhb_data = get_lhb_data("20260519")


if __name__ == '__main__':
    main()
