"""
获取同花顺全量概念板块数据（纯同花顺）
数据源：stock_board_concept_name_ths（概念名称）
       + 同花顺概念详情页（摘要信息 + 成分股表格 -> 龙头股）
包括：板块涨跌幅、涨跌家数、涨幅排名、龙头股、资金净流入、强度标签等
"""
import akshare as ak
import time
import random
import os
import concurrent.futures
import threading
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Dict, Any, Optional
from db_manager import DatabaseManager

os.environ["AKSHARE_RAISE_V"] = "false"
CONCURRENCY = 5
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleChrome/89.0.4389.90 Safari/537.36",
}


def random_delay(min_s: float = 0.1, max_s: float = 0.3):
    time.sleep(random.uniform(min_s, max_s))


def get_all_concept_names(retry_count: int = 3):
    """获取同花顺所有概念板块名称和代码"""
    print("  → [stock_board_concept_name_ths] 获取所有概念名称...")
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            random_delay()
            df = ak.stock_board_concept_name_ths()
            if df is not None and not df.empty:
                print(f"  [OK] {len(df)} 个概念板块")
                return df
        except Exception as e:
            print(f"  [FAIL] 尝试 {attempt+1}/{retry_count}: {e}")
    return None


def fetch_concept_page(name: str, code: str) -> Optional[Dict[str, Any]]:
    """
    抓取同花顺概念详情页，同时提取摘要信息和成分股龙头股
    页面 URL: http://q.10jqka.com.cn/gn/detail/code/{code}/
    """
    try:
        random_delay(0.1, 0.3)
        url = f"http://q.10jqka.com.cn/gn/detail/code/{code}/"
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.encoding = "gbk"
        soup = BeautifulSoup(r.text, "lxml")

        # ---- 1. 解析摘要信息（board-infos） ----
        info_div = soup.find("div", attrs={"class": "board-infos"})
        if info_div is None:
            return None
        dts = [dt.text.strip() for dt in info_div.find_all("dt")]
        dds = [dd.text.strip().replace("\n", "/") for dd in info_div.find_all("dd")]

        result = {"avg_change": 0, "rank": 0, "up_count": 0, "down_count": 0,
                  "net_money_flow": 0.0, "turnover": 0.0}
        for key, val in zip(dts, dds):
            if key == "板块涨幅":
                result["avg_change"] = float(val.replace("%", ""))
            elif key == "涨幅排名":
                parts = val.split("/")
                result["rank"] = int(parts[0]) if parts else 0
            elif key == "涨跌家数":
                parts = val.split("/")
                result["up_count"] = int(parts[0]) if parts else 0
                result["down_count"] = int(parts[1]) if len(parts) > 1 else 0
            elif key == "资金净流入(亿)":
                result["net_money_flow"] = float(val)
            elif key == "成交额(亿)":
                result["turnover"] = float(val)

        # ---- 2. 解析成分股表格找龙头股（手动解析避免编码问题） ----
        try:
            stock_table = soup.find("table", class_="m-table")
            if stock_table:
                rows = stock_table.find_all("tr")
                if len(rows) > 1:
                    # 表头 -> 列索引
                    headers = [th.text.strip() for th in rows[0].find_all("th")]
                    name_idx = next((i for i, h in enumerate(headers) if h in ("名称", "股票名称")), -1)
                    code_idx = next((i for i, h in enumerate(headers) if h == "代码"), -1)
                    chg_idx = next((i for i, h in enumerate(headers) if h in ("涨跌幅", "涨跌幅(%)", "涨幅")), -1)
                    if chg_idx >= 0:
                        best_name = ""
                        best_code = ""
                        best_chg = -999
                        for tr in rows[1:]:
                            tds = tr.find_all("td")
                            if len(tds) <= max(name_idx, code_idx, chg_idx):
                                continue
                            try:
                                chg = float(tds[chg_idx].text.strip().replace("%", ""))
                            except ValueError:
                                continue
                            if chg > best_chg:
                                best_chg = chg
                                best_name = tds[name_idx].text.strip() if name_idx >= 0 else ""
                                best_code = tds[code_idx].text.strip() if code_idx >= 0 else ""
                        if best_name:
                            result["leader_name"] = best_name
                            result["leader_code"] = best_code
                            result["leader_change"] = best_chg
        except Exception:
            pass

        return result

    except Exception:
        return None


def calculate_strength(change_pct: float, up_count: int, stock_count: int) -> str:
    up_ratio = up_count / stock_count if stock_count > 0 else 0
    if change_pct >= 5 and up_ratio >= 0.8:
        return "极强"
    elif change_pct >= 4 and up_ratio >= 0.7:
        return "强势"
    elif change_pct >= 3 and up_ratio >= 0.6:
        return "较强"
    elif change_pct >= 2 and up_ratio >= 0.5:
        return "关注"
    else:
        return "轮动"


def analyze_hot_sectors():
    print("=" * 60)
    print("  同花顺全量概念板块分析")
    print("=" * 60 + "\n")

    db = DatabaseManager()

    # 1. 获取全量概念名称+代码映射
    print("【1/2】同花顺概念名称")
    df_names = get_all_concept_names()
    if df_names is None or df_names.empty:
        return db.get_hot_sectors() or []

    name_code_list = [
        (str(r.get("name", "")).strip(), str(r.get("code", "")).strip())
        for _, r in df_names.iterrows()
        if str(r.get("name", "")).strip()
    ]
    total = len(name_code_list)
    print(f"  → 共 {total} 个概念板块\n")

    # 2. 并发抓取概念详情页（摘要 + 成分股龙头股）
    est = total * 3 // CONCURRENCY // 60
    print(f"【2/2】并发抓取概念详情（{CONCURRENCY}线程，预计约 {est} 分钟）")
    lock = threading.Lock()
    sector_results = []
    success = 0
    fail = 0
    completed = 0

    def process_one(name: str, code: str):
        nonlocal success, fail, completed
        info = fetch_concept_page(name, code)
        with lock:
            completed += 1
            if info is None:
                fail += 1
                if completed % 10 == 0:
                    print(f"  进度: {completed}/{total}，成功 {success}，失败 {fail}")
                return None

            avg_change = info.get("avg_change", 0)
            up_count = info.get("up_count", 0)
            down_count = info.get("down_count", 0)
            stock_count = up_count + down_count

            result = {
                "sector_name": name,
                "concept_code": code,
                "avg_change": avg_change,
                "limit_up_count": up_count,
                "leader_stock": info.get("leader_name", ""),
                "leader_code": info.get("leader_code", ""),
                "leader_change": round(info.get("leader_change", 0), 2),
                "strength": calculate_strength(avg_change, up_count, stock_count),
                "stock_count": stock_count,
                "rank": info.get("rank", 0),
                "up_count": up_count,
                "down_count": down_count,
                "net_money_flow": info.get("net_money_flow", 0.0),
                "turnover": info.get("turnover", 0.0),
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "data_source": "同花顺",
            }
            success += 1
            if completed % 10 == 0:
                print(f"  进度: {completed}/{total}，成功 {success}，失败 {fail}")
            return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        fut_map = {executor.submit(process_one, n, c): n for n, c in name_code_list}
        for future in concurrent.futures.as_completed(fut_map):
            try:
                r = future.result()
                if r:
                    sector_results.append(r)
            except Exception:
                with lock:
                    fail += 1

    sector_results.sort(key=lambda x: (-x["limit_up_count"], -x["avg_change"]))

    print(f"\n  [OK] 完成: 成功 {success}，失败 {fail}，共 {len(sector_results)} 个板块\n")

    # TOP 10
    print("=" * 75)
    print("  全量概念板块 TOP 10")
    print("=" * 75)
    print(f"{'板块名称':<18} {'涨跌幅':<7} {'上涨/下跌':<10} {'龙头':<12} {'强度':<5} {'资金(亿)':<9}")
    print("-" * 75)
    for s in sector_results[:10]:
        ud = f"{s['up_count']}/{s['down_count']}"
        mf = f"{s['net_money_flow']:+.1f}" if s["net_money_flow"] else "-"
        print(f"{s['sector_name']:<18} {s['avg_change']:>+5.2f}% {ud:<10} {s['leader_stock']:<12} {s['strength']:<5} {mf}")
    print("=" * 75 + "\n")

    if db.save_hot_sectors(sector_results):
        print("[OK] 数据已保存到数据库")
    else:
        print("[FAIL] 数据保存失败")

    return sector_results


def main():
    db = DatabaseManager()
    db.init_database()
    print(f"开始获取: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    sectors = analyze_hot_sectors()
    if sectors:
        print(f"\n[OK] 完成，共 {len(sectors)} 个板块")
    else:
        print("\n[FAIL] 获取失败")


if __name__ == "__main__":
    main()
