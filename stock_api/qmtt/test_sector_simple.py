
# coding:utf-8
import baostock as bs
import pandas as pd

def main():
    print("=" * 60)
    print("测试 Baostock 板块数据获取")
    print("=" * 60)

    lg = bs.login()
    if lg.error_code != '0':
        print(f"登录失败: {lg.error_msg}")
        return
    print("登录成功\n")

    print("获取股票列表...")
    rs = bs.query_stock_basic()
    all_stocks = []
    while rs.next():
        all_stocks.append(rs.get_row_data())
    df = pd.DataFrame(all_stocks, columns=['code', 'name', 'ipoDate', 'outDate', 'type', 'status'])
    print(f"总记录数: {len(df)}")

    print("\n筛选上市A股 (type=1, status=1)...")
    df_a = df[(df['type'] == '1') & (df['status'] == '1')]
    print(f"A股数量: {len(df_a)}")

    print("\n前20只A股:")
    for i in range(min(20, len(df_a))):
        print(f"  {i+1:2d}. {df_a.iloc[i]['code']} {df_a.iloc[i]['name']}")

    print("\n获取沪深300成分股...")
    rs_hs300 = bs.query_hs300_stocks()
    hs300 = []
    while rs_hs300.next():
        hs300.append(rs_hs300.get_row_data())
    if hs300:
        df_hs300 = pd.DataFrame(hs300, columns=rs_hs300.fields)
        print(f"沪深300成分股: {len(df_hs300)} 只")
        print("\n前10只:")
        for i in range(min(10, len(df_hs300))):
            print(f"  {i+1:2d}. {df_hs300.iloc[i]['code']} {df_hs300.iloc[i]['code_name']}")

    print("\n登出...")
    bs.logout()
    print("完成")

if __name__ == '__main__':
    main()

