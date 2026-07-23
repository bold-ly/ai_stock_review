import akshare as ak
import xtquant as xtdata



# 获取深证成指日线数据
stock_market_activity_legu_df = ak.stock_market_activity_legu()
print(stock_market_activity_legu_df)

# stock_sector_fund_flow_rank_df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="概念资金流")
# print(stock_sector_fund_flow_rank_df)

