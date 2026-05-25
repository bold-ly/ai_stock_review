import akshare as ak
import json


# # 获取同花顺所有概念板块名称
# df_concepts = ak.stock_board_concept_name_ths()
# # 返回字段通常包含：板块名称、板块代码、涨跌幅等
# print(df_concepts)  # 查看有哪些字段

stock_board_change_em_df = ak.stock_board_change_em()
print(stock_board_change_em_df)

# 选择需要的列
df_selected = stock_board_change_em_df[['板块具体异动类型列表及出现次数', '板块名称','板块异动最频繁个股及所属类型-股票代码', '板块异动最频繁个股及所属类型-股票名称']]

# 方法1: 输出格式化的 JSON 字符串（适合控制台查看）
json_str = df_selected.to_json(orient='records', force_ascii=False, indent=2)
print("\n=== 格式化 JSON 输出 ===")
print(json_str)

# 方法2: 输出为 Python 字典列表（适合进一步处理）
data_list = df_selected.to_dict(orient='records')
print("\n=== Python 字典列表 ===")
print(json.dumps(data_list, ensure_ascii=False, indent=2))
