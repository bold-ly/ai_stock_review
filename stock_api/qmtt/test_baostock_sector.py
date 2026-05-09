
# coding:utf-8
"""
测试 Baostock 板块/股票池数据获取
"""
import baostock as bs
import pandas as pd


def test_baostock_sector():
    """测试Baostock板块数据"""
    print("=" * 60)
    print("1. 登录 Baostock...")
    print("=" * 60)
    
    lg = bs.login()
    if lg.error_code != '0':
        print(f"✗ 登录失败: {lg.error_msg}")
        return
    print("✓ 登录成功")

    print("\n" + "=" * 60)
    print("2. 获取股票基本信息列表...")
    print("=" * 60)
    
    rs = bs.query_stock_basic()
    stock_list = []
    
    while rs.next():
        row = rs.get_row_data()
        stock_list.append({
            'code': row[0],
            'name': row[1],
            'ipoDate': row[2],
            'outDate': row[3],
            'type': row[4],
            'status': row[5]
        })
    
    df = pd.DataFrame(stock_list)
    print(f"✓ 共获取 {len(df)} 条记录")

    print("\n" + "=" * 60)
    print("3. 筛选上市的A股（type=1, status=1）...")
    print("=" * 60)
    
    df_a = df[(df['type'] == '1') & (df['status'] == '1')].copy()
    print(f"✓ 上市A股数量: {len(df_a)} 只")
    
    print("\n前30只A股:")
    for i, row in df_a.head(30).iterrows():
        print(f"  {i+1:2d}. {row['code']} {row['name']}")
    
    if len(df_a):
        print(f"  ... 还有 {len(df_a) - 30} 只股票")

    print("\n" + "=" * 60)
    print("4. 获取主要指数成分股（示例：沪深300）...")
    print("=" * 60)
    
    rs_hs300 = bs.query_hs300_stocks()
    hs300_list = []
    while rs_hs300.next():
        hs300_list.append(rs_hs300.get_row_data())
    
    if hs300_list:
        df_hs300 = pd.DataFrame(hs300_list, columns=rs_hs300.fields)
        print(f"✓ 沪深300成分股数量: {len(df_hs300)} 只")
        print("\n前20只:")
        for i, row in df_hs300.head(20).iterrows():
            print(f"  {i+1:2d}. {row['code']} {row['code_name']}")
    else:
        print("- 未获取到沪深300成分股")

    print("\n" + "=" * 60)
    print("5. 登出 Baostock...")
    print("=" * 60)
    
    bs.logout()
    print("✓ 登出完成")
    
    return df_a


if __name__ == '__main__':
    df_stocks = test_baostock_sector()

