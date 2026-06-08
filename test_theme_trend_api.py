"""
题材趋势后端接口测试脚本

使用方法:
1. 先启动 FastAPI 服务: python main.py
2. 运行本脚本: python test_theme_trend_api.py

测试5个API端点:
  - GET /api/v1/theme-trend/sectors   (轻量，先测)
  - GET /api/v1/theme-trend/scatter   (较重，全量板块K线)
  - GET /api/v1/theme-trend/table     (较重，全量板块K线)
  - GET /api/v1/theme-trend/line      (中等，2个板块K线)
  - GET /api/v1/theme-trend/stocks    (中等，单板块成分股)
"""
import requests
import json
import time

BASE_URL = "http://127.0.0.1:8000/api/v1/theme-trend"


def print_result(name, resp):
    """打印请求结果"""
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"{'='*60}")
    print(f"  HTTP状态码: {resp.status_code}")
    try:
        data = resp.json()
        print(f"  success: {data.get('success')}")
        print(f"  message: {data.get('message')}")
        result_data = data.get("data")
        if isinstance(result_data, dict):
            # 散点图/表格
            if "data" in result_data:
                items = result_data["data"]
                print(f"  数据条数: {len(items)}")
                if items and len(items) > 0:
                    print(f"  第一条: {json.dumps(items[0], ensure_ascii=False)}")
            # 折线图
            elif "dates" in result_data:
                print(f"  日期数: {len(result_data.get('dates', []))}")
                print(f"  板块数: {len(result_data.get('sectors', []))}")
                for name, values in result_data.get("seriesData", {}).items():
                    print(f"    {name}: {len(values)}个数据点, 首值={values[0] if values else 'N/A'}")
            # 板块列表
            elif isinstance(result_data, list):
                print(f"  板块数: {len(result_data)}")
                if result_data:
                    print(f"  前5个: {result_data[:5]}")
        elif isinstance(result_data, list):
            print(f"  数据条数: {len(result_data)}")
            if result_data:
                print(f"  前3个: {result_data[:3]}")
    except Exception as e:
        print(f"  解析响应失败: {e}")
        print(f"  原始响应: {resp.text[:500]}")


def test_sectors():
    """测试1: 获取可用板块列表（轻量）"""
    resp = requests.get(f"{BASE_URL}/sectors", timeout=30)
    print_result("获取可用板块列表", resp)


def test_scatter():
    """测试2: 获取散点图数据（较重，约30-60秒）"""
    print("\n[提示] 散点图接口需要拉取全量板块K线，预计耗时30-60秒...")
    start = time.time()
    resp = requests.get(f"{BASE_URL}/scatter", params={"period": 20}, timeout=120)
    elapsed = time.time() - start
    print_result("散点图数据", resp)
    print(f"  耗时: {elapsed:.1f}秒")


def test_table():
    """测试3: 获取表格数据（较重，约30-60秒）"""
    print("\n[提示] 表格接口需要拉取全量板块K线，预计耗时30-60秒...")
    start = time.time()
    resp = requests.get(f"{BASE_URL}/table", params={"period": 20}, timeout=120)
    elapsed = time.time() - start
    print_result("表格数据", resp)
    print(f"  耗时: {elapsed:.1f}秒")


def test_line():
    """测试4: 获取折线图数据（中等，约5-10秒）"""
    # 先获取板块列表，取前2个
    sectors_resp = requests.get(f"{BASE_URL}/sectors", timeout=30)
    sectors_data = sectors_resp.json().get("data", [])
    if len(sectors_data) >= 2:
        test_sectors = f"{sectors_data[0]},{sectors_data[1]}"
    else:
        test_sectors = "人工智能,新能源"

    start = time.time()
    resp = requests.get(
        f"{BASE_URL}/line",
        params={"sectors": test_sectors, "start_date": "2026-01-01"},
        timeout=60,
    )
    elapsed = time.time() - start
    print_result(f"折线图数据 (板块: {test_sectors})", resp)
    print(f"  耗时: {elapsed:.1f}秒")


def test_stocks():
    """测试5: 获取成分股数据（中等，约5-10秒）"""
    start = time.time()
    resp = requests.get(
        f"{BASE_URL}/stocks",
        params={"sector_code": "BK0890", "period": 20},
        timeout=60,
    )
    elapsed = time.time() - start
    print_result("成分股数据 (BK0890)", resp)
    print(f"  耗时: {elapsed:.1f}秒")


if __name__ == "__main__":
    print("题材趋势后端接口测试")
    print("=" * 60)
    print(f"目标: {BASE_URL}")
    print()

    # 先检查服务是否启动
    try:
        resp = requests.get(f"{BASE_URL}/", timeout=5)
        print(f"服务状态: 已启动 (HTTP {resp.status_code})")
    except Exception as e:
        print(f"[错误] 服务未启动或无法访问: {e}")
        print("请先启动 FastAPI 服务: cd stock_api && python main.py")
        exit(1)

    # 按重量级递增测试
    test_sectors()       # 轻量
    test_stocks()        # 中等
    test_line()          # 中等
    test_scatter()       # 较重
    test_table()         # 较重

    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
