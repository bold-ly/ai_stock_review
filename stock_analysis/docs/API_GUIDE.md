# AKShare API 使用指南

## 概述

本文档详细说明了项目中使用的AKShare数据接口，包括接口功能、参数说明、返回数据格式等。

## 指数数据接口

### 1. 新浪财经 - 指数实时行情

**接口函数**: `ak.stock_zh_index_spot_sina()`

**功能**: 获取A股主要指数的实时行情数据

**参数**: 无

**返回数据**:
| 字段 | 说明 | 类型 |
|------|------|------|
| 代码 | 指数代码 | str |
| 名称 | 指数名称 | str |
| 最新价 | 当前价格 | float |
| 涨跌额 | 涨跌点数 | float |
| 涨跌幅 | 涨跌百分比 | float |
| 开盘价 | 开盘价格 | float |
| 最高价 | 最高价格 | float |
| 最低价 | 最低价格 | float |
| 昨收价 | 昨日收盘价 | float |
| 成交量 | 成交量 | int |
| 成交额 | 成交金额 | float |

**使用示例**:
```python
import akshare as ak

# 获取所有指数实时行情
df = ak.stock_zh_index_spot_sina()
print(df)

# 筛选特定指数
sh_index = df[df['代码'] == 'sh000001']
print(f"上证指数: {sh_index['最新价'].values[0]}")
```

### 2. 东方财富 - 指数历史日线数据

**接口函数**: `ak.stock_zh_index_daily_em(symbol="sh000001")`

**功能**: 获取指定指数的历史日线数据

**参数**:
- `symbol` (str): 指数代码，如 "sh000001"

**支持的指数代码**:
- 上证指数: sh000001
- 深证成指: sz399001
- 创业板指: sz399006
- 科创综指: sh000688
- 沪深300: sh000300
- 中证500: sh000905
- 中证1000: sh000852

**返回数据**:
| 字段 | 说明 | 类型 |
|------|------|------|
| date | 日期（索引） | datetime |
| open | 开盘价 | float |
| close | 收盘价 | float |
| high | 最高价 | float |
| low | 最低价 | float |
| volume | 成交量 | int |
| amount | 成交额 | float |

**使用示例**:
```python
import akshare as ak

# 获取上证指数历史数据
df = ak.stock_zh_index_daily_em(symbol="sh000001")

# 获取最近30天数据
recent_data = df.tail(30)

# 计算涨跌幅
latest_close = df['close'].iloc[-1]
prev_close = df['close'].iloc[-2]
change_pct = (latest_close - prev_close) / prev_close * 100
print(f"涨跌幅: {change_pct:.2f}%")
```

### 3. 腾讯 - 指数历史日线数据

**接口函数**: `ak.stock_zh_index_daily_tx(symbol="sh000001")`

**功能**: 获取指定指数的历史日线数据（腾讯数据源）

**参数**:
- `symbol` (str): 指数代码，如 "sh000001"

**返回数据**: 与东方财富接口类似

**使用示例**:
```python
import akshare as ak

# 获取深证成指历史数据
df = ak.stock_zh_index_daily_tx(symbol="sz399001")
print(df.tail())
```

## 个股数据接口

### 4. 同花顺 - A股实时行情

**接口函数**: `ak.stock_zh_a_spot()`

**功能**: 获取所有A股的实时行情数据

**参数**: 无

**返回数据**:
| 字段 | 说明 | 类型 |
|------|------|------|
| 代码 | 股票代码 | str |
| 名称 | 股票名称 | str |
| 最新价 | 当前价格 | float |
| 涨跌幅 | 涨跌百分比 | float |
| 涨跌额 | 涨跌金额 | float |
| 成交量 | 成交量 | int |
| 成交额 | 成交金额 | float |
| 振幅 | 振幅 | float |
| 换手率 | 换手率 | float |
| 市盈率 | 市盈率 | float |
| 量比 | 量比 | float |

**使用示例**:
```python
import akshare as ak

# 获取所有A股实时行情
df = ak.stock_zh_a_spot()

# 筛选涨幅前10的股票
top_gainers = df.nlargest(10, '涨跌幅')
print(top_gainers[['代码', '名称', '最新价', '涨跌幅']])
```

### 5. 东方财富 - A股实时行情

**接口函数**: `ak.stock_zh_a_spot_em()`

**功能**: 获取所有A股的实时行情数据（东方财富数据源）

**参数**: 无

**返回数据**: 与同花顺接口类似，但字段更丰富

**使用示例**:
```python
import akshare as ak

# 获取所有A股实时行情
df = ak.stock_zh_a_spot_em()

# 筛选成交额前20的股票
top_volume = df.nlargest(20, '成交额')
print(top_volume[['代码', '名称', '最新价', '成交额']])
```

## 数据更新频率

| 接口类型 | 更新频率 | 延迟时间 |
|---------|---------|---------|
| 实时行情 | 3-5秒 | 1-3分钟 |
| 日线数据 | 每日收盘后 | 15-30分钟 |
| 分时数据 | 1分钟 | 1-3分钟 |

## 使用注意事项

1. **请求频率限制**
   - 建议每次请求间隔至少5秒
   - 避免在短时间内大量请求
   - 可能会被临时封禁IP

2. **交易时间**
   - 实时数据仅在交易时间更新（9:30-15:00）
   - 非交易时间返回上一交易日数据
   - 节假日无数据更新

3. **数据准确性**
   - 免费接口可能存在延迟
   - 建议交叉验证多个数据源
   - 重要决策应使用官方数据

4. **错误处理**
   ```python
   import akshare as ak
   
   try:
       df = ak.stock_zh_index_daily_em(symbol="sh000001")
       if df is not None and not df.empty:
           print("数据获取成功")
       else:
           print("数据为空")
   except Exception as e:
       print(f"获取失败: {e}")
   ```

5. **数据缓存**
   - 建议缓存历史数据，减少请求次数
   - 可使用pandas保存为CSV或数据库

## 常用代码片段

### 获取多个指数数据
```python
import akshare as ak
import pandas as pd

indices = {
    "上证指数": "sh000001",
    "深证成指": "sz399001",
    "创业板指": "sz399006",
    "科创综指": "sh000688"
}

data = {}
for name, code in indices.items():
    try:
        df = ak.stock_zh_index_daily_em(symbol=code)
        data[name] = df
        print(f"✓ {name} 获取成功")
    except Exception as e:
        print(f"✗ {name} 获取失败: {e}")
```

### 计算技术指标
```python
import akshare as ak
import pandas as pd

# 获取数据
df = ak.stock_zh_index_daily_em(symbol="sh000001")

# 计算5日均线
df['MA5'] = df['close'].rolling(window=5).mean()

# 计算20日均线
df['MA20'] = df['close'].rolling(window=20).mean()

# 计算涨跌幅
df['change_pct'] = df['close'].pct_change() * 100

print(df.tail())
```

### 数据可视化
```python
import akshare as ak
import matplotlib.pyplot as plt

# 获取数据
df = ak.stock_zh_index_daily_em(symbol="sh000001")
df = df.tail(60)  # 最近60天

# 绘制K线图
plt.figure(figsize=(12, 6))
plt.plot(df.index, df['close'], label='收盘价')
plt.title('上证指数 - 近60日走势')
plt.xlabel('日期')
plt.ylabel('价格')
plt.legend()
plt.grid(True, alpha=0.3)
plt.show()
```

## 更多资源

- AKShare 官方文档: https://akshare.akfamily.xyz/
- GitHub 仓库: https://github.com/akfamily/akshare
- 问题反馈: https://github.com/akfamily/akshare/issues

## 版本信息

- AKShare 版本要求: >= 1.12.0
- 最后更新: 2026-04-16
