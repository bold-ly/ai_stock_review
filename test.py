import akshare as ak

import akshare as ak

# # 获取同花顺所有概念板块名称
# df_concepts = ak.stock_board_concept_name_ths()
# # 返回字段通常包含：板块名称、板块代码、涨跌幅等
# print(df_concepts)  # 查看有哪些字段

stock_board_concept_name_em_df = ak.stock_board_concept_name_em()
print(stock_board_concept_name_em_df)