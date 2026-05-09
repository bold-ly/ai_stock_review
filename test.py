import akshare as ak
import tushare as ts

"""
东方财富-概念板块
接口: stock_board_concept_name_em

目标地址: https://quote.eastmoney.com/center/boardlist.html#concept_board

描述: 东方财富网-行情中心-沪深京板块-概念板块

限量: 单次返回当前时刻所有概念板块的实时行情数据


输出参数

名称	类型	描述
排名	int64	-
板块名称	object	-
板块代码	object	-
最新价	float64	-
涨跌额	float64	-
涨跌幅	float64	注意单位：%
总市值	int64	-
换手率	float64	注意单位：%
上涨家数	int64	-
下跌家数	int64	-
领涨股票	object	-
领涨股票-涨跌幅	float64	注意单位：%
"""
stock_board_concept_name_em_df = ak.stock_board_concept_name_em()
print(stock_board_concept_name_em_df)


"""
同花顺-概念板块简介
接口: stock_board_concept_info_ths

目标地址: http://q.10jqka.com.cn/gn/detail/code/301558/

描述: 同花顺-板块-概念板块-板块简介

限量: 单次返回所有数据


"""
#
# stock_board_concept_info_ths_df = ak.stock_board_concept_info_ths()
# print(stock_board_concept_info_ths_df)


# # 龙虎榜
# stock_lhb_detail_em_df = ak.stock_lhb_detail_em(start_date="20230403", end_date="20230417")
# print(stock_lhb_detail_em_df)