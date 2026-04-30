"""
获取主要指数的实时数据
上证指数、深证成指、创业板指、科创综指
支持多数据源自动切换：新浪财经 → 东方财富
"""
import akshare as ak
import pandas as pd
from datetime import datetime
from typing import Dict, Optional
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 指数代码映射（不同数据源的代码格式）
INDEX_CODES = {
    "上证指数": {"sina": "sh000001", "em": "000001"},
    "深证成指": {"sina": "sz399001", "em": "399001"},
    "创业板指": {"sina": "sz399006", "em": "399006"},
    "科创综指": {"sina": "sh000688", "em": "000688"},
}


def _try_sina() -> Optional[pd.DataFrame]:
    """尝试从新浪财经获取数据"""
    try:
        df = ak.stock_zh_index_spot_sina()
        if df is not None and not df.empty:
            return df
        return None
    except Exception as e:
        logger.warning(f"新浪财经失败: {e}")
        return None


def _try_em() -> Optional[pd.DataFrame]:
    """尝试从东方财富获取数据"""
    try:
        df = ak.stock_zh_index_spot_em()
        if df is not None and not df.empty:
            return df
        return None
    except Exception as e:
        logger.warning(f"东方财富失败: {e}")
        return None


def get_index_realtime(index_name: str) -> Optional[Dict]:
    """
    获取指定指数的实时行情，自动切换数据源

    Args:
        index_name: 指数名称，如 "上证指数"

    Returns:
        包含实时行情的字典，失败返回 None
    """
    if index_name not in INDEX_CODES:
        return None

    codes = INDEX_CODES[index_name]

    # 数据源优先级：新浪 > 东方财富
    sources = [
        ("新浪财经", _try_sina, codes["sina"]),
        ("东方财富", _try_em, codes["em"]),
    ]

    for source_name, fetch_func, code in sources:
        df = fetch_func()
        if df is None:
            continue

        # 查找目标指数
        if code not in df["代码"].values:
            continue

        # 提取数据
        row = df[df["代码"] == code].iloc[0]

        try:
            return {
                "name": index_name,
                "code": code,
                "price": float(row["最新价"]),
                "change": float(row["涨跌额"]),
                "change_pct": float(row["涨跌幅"]),
                "open": float(row["今开"]),
                "high": float(row["最高"]),
                "low": float(row["最低"]),
                "prev_close": float(row["昨收"]),
                "volume": int(row["成交量"]) if pd.notna(row["成交量"]) else 0,
                "amount": float(row["成交额"]) if pd.notna(row["成交额"]) else 0.0,
                "source": source_name
            }
        except Exception as e:
            logger.error(f"解析 {source_name} 数据失败: {e}")
            continue

    return None


def get_index_realtime_data():
    """获取四大指数的实时分时数据（兼容旧接口）"""

    # 指数代码映射
    index_codes = {
        "上证指数": "sh000001",
        "深证成指": "sz399001",
        "创业板指": "sz399006",
        "科创综指": "sh000688"
    }

    index_data = {}

    for name, code in index_codes.items():
        try:
            print(f"正在获取 {name} ({code}) 的分时数据...")
            # 获取指数分时数据
            df = ak.stock_zh_index_daily_tx(symbol=code)

            if df is not None and not df.empty:
                index_data[name] = df
                print(f"✓ {name} 数据获取成功，共 {len(df)} 条记录")
            else:
                print(f"✗ {name} 数据为空")

        except Exception as e:
            print(f"✗ {name} 获取失败: {e}")

    return index_data

if __name__ == "__main__":
    print("开始获取指数数据...\n")
    data = get_index_realtime_data()
    
    print("\n" + "=" * 50)
    print("数据获取完成")
    print("=" * 50)
    for name, df in data.items():
        print(f"{name}: {len(df)} 条数据")
        if not df.empty:
            print(f"  日期范围: {df.index[0]} 至 {df.index[-1]}")
            print(f"  最新收盘价: {df['close'].iloc[-1]:.2f}")
