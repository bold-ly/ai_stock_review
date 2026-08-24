import akshare as ak
import xtquant as xtdata



# 尝试获取平均股价指数（880003）的历史日线数据
# 注意：此方法大概率会失败，因为腾讯数据源不一定包含该指数
# 获取平均股价指数（880003）的日线历史数据
df = ak.index_zh_a_hist(
    symbol="880003",           # 指数代码，此处不用市场标识
    period="daily",            # 可选：'daily'、'weekly'、'monthly'
    start_date="20240101",     # 开始日期，格式YYYYMMDD
    end_date="20260723"        # 结束日期，格式YYYYMMDD
)
# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

