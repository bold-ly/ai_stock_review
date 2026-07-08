"""
获取北向资金净流入数据
数据源：akshare（东方财富）
包括：每日北向资金净流入、沪股通/深股通分项、近N日趋势等

注意：2024年8月19日起沪深港通信息披露机制调整，
      不再实时披露买入/卖出金额，改为收市后公布成交总额。
      stock_hsgt_hist_em 接口可能返回空值，需多数据源容错。
"""
import akshare as ak
import time
import random
import math
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from db_manager import DatabaseManager

os.environ["AKSHARE_RAISE_V"] = "false"


def random_delay(min_s: float = 0.3, max_s: float = 1.0):
    time.sleep(random.uniform(min_s, max_s))


def _safe_float(val, default=0.0):
    """安全转换为float，处理NaN/Inf/None"""
    if val is None:
        return default
    try:
        v = float(val)
        if math.isnan(v) or math.isinf(v):
            return default
        return v
    except (ValueError, TypeError):
        return default


def get_north_flow_hist(symbol: str = "北向资金", retry: int = 3) -> Optional[List[Dict[str, Any]]]:
    """
    方法1：通过 stock_hsgt_hist_em 获取历史资金流向
    返回最近若干天的北向资金净流入数据列表
    """
    print(f"  → [方法1] stock_hsgt_hist_em(symbol='{symbol}') ...")
    for attempt in range(retry):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            random_delay()
            df = ak.stock_hsgt_hist_em(symbol=symbol)
            if df is None or df.empty:
                print(f"    [FAIL] 返回空数据 (尝试 {attempt+1}/{retry})")
                continue

            print(f"    → 列名: {list(df.columns)}, 行数: {len(df)}")

            results = []
            for _, row in df.iterrows():
                date_str = str(row.get("日期", ""))[:10]
                if not date_str:
                    continue

                # 当日资金流入（亿）
                net_flow = _safe_float(row.get("当日资金流入"), None)
                # 当日成交净买额（亿）— 备选字段
                net_buy = _safe_float(row.get("当日成交净买额"), None)

                # 优先用当日资金流入，若为空则用成交净买额
                actual_net = net_flow if net_flow is not None else net_buy
                if actual_net is None:
                    continue

                results.append({
                    "trade_date": date_str,
                    "north_net": actual_net,
                    "north_buy": _safe_float(row.get("当日买入成交额", 0)),
                    "north_sell": _safe_float(row.get("当日卖出成交额", 0)),
                    "data_source": "东方财富-历史数据",
                })

            # 过滤掉 net=0 且 buy=0 且 sell=0 的记录（2024-08-19后可能全是0）
            valid = [r for r in results if r["north_net"] != 0 or r["north_buy"] != 0 or r["north_sell"] != 0]
            if valid:
                print(f"    [OK] 获取 {len(valid)} 条有效数据")
                return valid[-30:]  # 最近30天
            else:
                print(f"    [FAIL] 数据全为0（可能是2024-08-19后披露调整）")
        except Exception as e:
            print(f"    [FAIL] 尝试 {attempt+1}/{retry} 失败: {e}")

    return None


def get_north_flow_detail(retry: int = 3) -> Optional[Dict[str, Any]]:
    """
    方法2：通过 stock_hsgt_individual_em 获取个股资金流向汇总
    分别获取沪股通和深股通的个股净买额，汇总计算北向资金净流入
    """
    print("  → [方法2] stock_hsgt_individual_em ...")

    sh_net = 0.0
    sz_net = 0.0

    for symbol in ["沪股通", "深股通"]:
        for attempt in range(retry):
            try:
                if attempt > 0:
                    time.sleep(attempt * 2)
                random_delay()
                df = ak.stock_hsgt_individual_em(symbol=symbol)
                if df is None or df.empty:
                    print(f"    [FAIL] {symbol} 返回空数据 (尝试 {attempt+1}/{retry})")
                    continue

                print(f"    → {symbol} 列名: {list(df.columns)}, 行数: {len(df)}")

                # 查找净买额列
                net_col = None
                for col_name in ["成交净买额", "当日成交净买额", "净买额"]:
                    if col_name in df.columns:
                        net_col = col_name
                        break

                if net_col is None:
                    print(f"    [FAIL] {symbol} 未找到净买额列，可用列: {list(df.columns)}")
                    break

                total_net = _safe_float(df[net_col].sum()) / 1e8  # 转为亿
                if symbol == "沪股通":
                    sh_net = total_net
                else:
                    sz_net = total_net

                print(f"    [OK] {symbol} 净买额合计: {total_net:.2f}亿")
                break
            except Exception as e:
                print(f"    [FAIL] {symbol} 尝试 {attempt+1}/{retry} 失败: {e}")

    north_net = sh_net + sz_net
    if north_net == 0 and sh_net == 0 and sz_net == 0:
        print("    [FAIL] 沪深股通净买额均为0")
        return None

    return {
        "trade_date": datetime.now().strftime("%Y-%m-%d"),
        "north_net": north_net,
        "sh_net": sh_net,
        "sz_net": sz_net,
        "data_source": "东方财富-个股汇总",
    }


def get_north_flow_today_em(retry: int = 3) -> Optional[Dict[str, Any]]:
    """
    方法3：通过 stock_hsgt_north_net_flow_in_em 获取当日北向资金净流入
    （较新接口，可能适配了2024-08-19后的披露调整）
    """
    print("  → [方法3] stock_hsgt_north_net_flow_in_em ...")
    for attempt in range(retry):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            random_delay()

            # 尝试不同的接口名称
            df = None
            for func_name in [
                "stock_hsgt_north_net_flow_in_em",
                "stock_hsgt_fund_flow_summary_em",
            ]:
                func = getattr(ak, func_name, None)
                if func is None:
                    continue
                try:
                    df = func()
                    if df is not None and not df.empty:
                        print(f"    → {func_name} 成功，列名: {list(df.columns)}, 行数: {len(df)}")
                        break
                except Exception as e:
                    print(f"    → {func_name} 失败: {e}")
                    df = None

            if df is None or df.empty:
                print(f"    [FAIL] 无可用接口 (尝试 {attempt+1}/{retry})")
                continue

            # 解析数据
            latest = df.iloc[-1]
            north_net = 0.0
            sh_net = 0.0
            sz_net = 0.0

            # 尝试不同列名
            for col in ["北向资金", "当日资金流入", "净流入"]:
                if col in latest.index or col in df.columns:
                    north_net = _safe_float(latest.get(col, 0))
                    break

            for col in ["沪股通", "沪股通净流入"]:
                if col in latest.index or col in df.columns:
                    sh_net = _safe_float(latest.get(col, 0))
                    break

            for col in ["深股通", "深股通净流入"]:
                if col in latest.index or col in df.columns:
                    sz_net = _safe_float(latest.get(col, 0))
                    break

            if north_net == 0 and sh_net == 0 and sz_net == 0:
                print("    [FAIL] 数据全为0")
                continue

            # 取日期
            date_str = datetime.now().strftime("%Y-%m-%d")
            for col in ["日期", "date", "交易日期"]:
                if col in latest.index or col in df.columns:
                    date_str = str(latest.get(col, date_str))[:10]
                    break

            return {
                "trade_date": date_str,
                "north_net": north_net,
                "sh_net": sh_net,
                "sz_net": sz_net,
                "data_source": "东方财富-资金流向",
            }
        except Exception as e:
            print(f"    [FAIL] 尝试 {attempt+1}/{retry} 失败: {e}")

    return None


def analyze_north_flow(days: int = 30) -> List[Dict[str, Any]]:
    """
    获取北向资金净流入数据（多数据源容错）
    返回最近 N 天的数据列表
    """
    print("=" * 60)
    print("  北向资金净流入数据获取")
    print("=" * 60 + "\n")

    db = DatabaseManager()

    # 方法1：历史数据接口（可获取多天）
    hist_data = get_north_flow_hist(symbol="北向资金")

    if hist_data and len(hist_data) > 0:
        print(f"\n  [OK] 方法1成功，共 {len(hist_data)} 天数据")

        # 补充沪股通/深股通分项
        sh_hist = get_north_flow_hist(symbol="沪股通")
        sz_hist = get_north_flow_hist(symbol="深股通")

        # 合并分项数据
        sh_map = {r["trade_date"]: r["north_net"] for r in (sh_hist or [])}
        sz_map = {r["trade_date"]: r["north_net"] for r in (sz_hist or [])}

        for item in hist_data:
            item["sh_net"] = sh_map.get(item["trade_date"], 0)
            item["sz_net"] = sz_map.get(item["trade_date"], 0)

        # 保存到数据库
        if db.save_north_flow_data(hist_data):
            print("  [OK] 历史数据已保存到数据库")
        else:
            print("  [FAIL] 历史数据保存失败")

        return hist_data[-days:]

    # 方法2：个股汇总（只有当日）
    detail = get_north_flow_detail()
    if detail:
        print(f"\n  [OK] 方法2成功：北向净流入 {detail['north_net']:.2f}亿")
        if db.save_north_flow_data([detail]):
            print("  [OK] 数据已保存到数据库")
        return [detail]

    # 方法3：资金流向接口
    flow_today = get_north_flow_today_em()
    if flow_today:
        print(f"\n  [OK] 方法3成功：北向净流入 {flow_today['north_net']:.2f}亿")
        if db.save_north_flow_data([flow_today]):
            print("  [OK] 数据已保存到数据库")
        return [flow_today]

    # 全部失败，从数据库读取
    print("\n  [FAIL] 所有数据源均失败，从数据库读取缓存")
    cached = db.get_north_flow_data(days=days)
    if cached:
        print(f"  [OK] 读取缓存 {len(cached)} 天数据")
    return cached or []


def main():
    db = DatabaseManager()
    db.init_database()
    print(f"开始获取: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    result = analyze_north_flow(days=30)

    if result:
        print(f"\n{'='*75}")
        print(f"  北向资金近 {len(result)} 日数据")
        print(f"{'='*75}")
        print(f"{'日期':<14} {'净流入(亿)':<12} {'沪股通(亿)':<12} {'深股通(亿)':<12} {'来源'}")
        print("-" * 75)
        for r in result[-10:]:
            print(f"{r.get('trade_date',''):<14} {r.get('north_net',0):>+8.2f}   "
                  f"{r.get('sh_net',0):>+8.2f}   {r.get('sz_net',0):>+8.2f}   "
                  f"{r.get('data_source','')}")
        print("=" * 75)
    else:
        print("\n[FAIL] 获取失败")


if __name__ == "__main__":
    main()
