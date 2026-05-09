import akshare as ak
import pandas as pd
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('concept_sector.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def get_concept_sector_data():
    """
    获取东方财富-概念板块的实时行情数据
    
    接口: stock_board_concept_name_em
    目标地址: https://quote.eastmoney.com/center/boardlist.html#concept_board
    描述: 东方财富网-行情中心-沪深京板块-概念板块
    限量: 单次返回当前时刻所有概念板块的实时行情数据
    """
    try:
        logger.info("开始获取东方财富-概念板块实时行情数据...")
        start_time = datetime.now()
        
        stock_board_concept_name_em_df = ak.stock_board_concept_name_em()
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        if stock_board_concept_name_em_df is not None and not stock_board_concept_name_em_df.empty:
            logger.info(f"成功获取概念板块数据，共 {len(stock_board_concept_name_em_df)} 条记录，耗时 {duration:.2f} 秒")
            
            logger.info("数据预览:")
            logger.info(stock_board_concept_name_em_df.head().to_string())
            
            return stock_board_concept_name_em_df
        else:
            logger.warning("获取到的概念板块数据为空")
            return None
            
    except Exception as e:
        logger.error(f"获取概念板块数据时发生错误: {str(e)}", exc_info=True)
        return None

def save_to_csv(dataframe, filename=None):
    """
    将数据保存为CSV文件
    """
    if dataframe is None or dataframe.empty:
        logger.warning("没有数据可保存")
        return None
    
    if filename is None:
        filename = f"concept_sector_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    try:
        dataframe.to_csv(filename, index=False, encoding='utf-8-sig')
        logger.info(f"数据已成功保存到文件: {filename}")
        return filename
    except Exception as e:
        logger.error(f"保存文件时发生错误: {str(e)}", exc_info=True)
        return None

if __name__ == "__main__":
    # 获取概念板块数据
    concept_data = get_concept_sector_data()
    
    # 如果获取成功，保存到CSV文件
    if concept_data is not None:
        save_to_csv(concept_data)
        
        # 打印完整数据（可选）
        print("\n" + "="*80)
        print("东方财富-概念板块实时行情数据")
        print("="*80)
        print(concept_data)
