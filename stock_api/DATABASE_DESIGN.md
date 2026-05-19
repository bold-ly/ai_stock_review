# 数据库表设计文档

> 数据库：`stock_ai_system` (MySQL)，字符集 `utf8mb4`，共 **18 张表**

---

## 一、分时与K线数据

### 1.1 `index_intraday_data` — 指数分时数据表

**用途**：存储东方财富数据源的指数日内分时行情。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| index_name | VARCHAR(50) | 指数名称（如"上证指数"） |
| trade_date | DATE | 交易日期 |
| trade_time | TIME | 交易时间点 |
| open_price | DECIMAL(10,2) | 开盘价 |
| high_price | DECIMAL(10,2) | 最高价 |
| low_price | DECIMAL(10,2) | 最低价 |
| close_price | DECIMAL(10,2) | 收盘价 |
| volume | BIGINT | 成交量 |
| amount | DECIMAL(15,2) | 成交额（元） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(index_name, trade_date, trade_time)`，普通索引 `(index_name, trade_date)`

---

### 1.2 `qmt_intraday_data` — QMT 专属分时数据表

**用途**：存储 QMT 数据源获取的 K线/分时数据。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| symbol | VARCHAR(20) | 股票代码（如 `000001.SH`） |
| index_name | VARCHAR(50) | 指数/股票名称 |
| trade_date | DATE | 交易日期 |
| trade_time | TIME | 交易时间点 |
| open_price | DECIMAL(12,4) | 开盘价（精度更高） |
| high_price | DECIMAL(12,4) | 最高价 |
| low_price | DECIMAL(12,4) | 最低价 |
| close_price | DECIMAL(12,4) | 收盘价 |
| volume | BIGINT | 成交量 |
| amount | DECIMAL(20,2) | 成交额（元） |
| period | VARCHAR(10) | K线周期（1m/5m/15m/1h/1d 等） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(symbol, trade_date, trade_time, period)`，普通索引 `(symbol, trade_date)`

---

## 二、全市场指标

### 2.1 `qmt_market_metrics` — QMT 全市场指标表

**用途**：存储 QMT 实时全推行情计算出的市场综合指标。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| total_amount | DECIMAL(20,2) | 全市场总成交额（亿） |
| up_count | INT | 上涨家数 |
| down_count | INT | 下跌家数 |
| flat_count | INT | 平盘家数 |
| limit_up_count | INT | 涨停家数 |
| limit_down_count | INT | 跌停家数 |
| sentiment_score | DECIMAL(5,2) | 市场情绪得分（0-100） |
| avg_limit_up_strength | DECIMAL(10,4) | 涨停强度均值 |
| distribution_json | JSON | 涨跌分布区间详情（11档） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

### 2.2 `market_distribution` — 市场涨跌分布表

**用途**：存储全市场 A 股涨跌幅分布（11 档）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源 |
| total_stocks | INT | 总统计股票数 |
| limit_down | INT | 跌停 |
| down_5_to_limit | INT | -5% ~ 跌停 |
| down_1_to_5 | INT | -1% ~ -5% |
| down_0_to_1 | INT | 0% ~ -1% |
| flat | INT | 平盘 |
| up_0_to_1 | INT | 0% ~ +1% |
| up_1_to_5 | INT | +1% ~ +5% |
| up_5_to_limit | INT | +5% ~ 涨停 |
| limit_up | INT | 涨停 |
| total_up | INT | 上涨总数 |
| total_down | INT | 下跌总数 |
| total_flat | INT | 平盘总数 |
| up_ratio | DECIMAL(5,2) | 上涨占比(%) |
| down_ratio | DECIMAL(5,2) | 下跌占比(%) |
| flat_ratio | DECIMAL(5,2) | 平盘占比(%) |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

## 三、市场情绪与涨停板

### 3.1 `market_sentiment` — 市场情绪表

**用途**：存储每日市场情绪指标（基于东方财富数据）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源 |
| sentiment_score | DECIMAL(5,1) | 情绪得分 |
| yesterday_avg_change | DECIMAL(10,2) | 昨日涨停股今日平均涨幅(%) |
| max_continuous_board | INT | 最高连板数 |
| limit_up_count | INT | 涨停家数 |
| limit_down_count | INT | 跌停家数 |
| continuous_board_rate | DECIMAL(5,2) | 连板晋级率(%) |
| bomb_rate | DECIMAL(5,2) | 炸板率(%) |
| yesterday_up_count | INT | 昨日涨停家数 |
| yesterday_down_count | INT | 昨日跌停家数 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

### 3.2 `limit_timeseries` — 涨跌停分时数据表

**用途**：存储全天每分钟的涨停/跌停数量，用于绘制分时折线图。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| time_point | TIME | 时间点 |
| limit_up_count | INT | 该时刻涨停数 |
| limit_down_count | INT | 该时刻跌停数 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, time_point)`，普通索引 `(trade_date)`

---

### 3.3 `limit_board_statistics` — 涨停板统计表

**用途**：存储涨停板核心统计数据（炸板率、封板资金、连板梯队等）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源 |
| bomb_rate | DECIMAL(5,2) | 炸板率(%) |
| seal_amount | DECIMAL(15,2) | 封板资金（亿） |
| max_board_stock | VARCHAR(50) | 最高连板股票名称 |
| max_board_count | INT | 最高连板数 |
| max_board_change | DECIMAL(10,2) | 最高连板股涨幅(%) |
| one_board | INT | 首板数量 |
| two_board | INT | 二板数量 |
| three_board | INT | 三板数量 |
| high_board | INT | 高位板(≥4板)数量 |
| one_board_rate | DECIMAL(5,2) | 首板占比(%) |
| two_board_rate | DECIMAL(5,2) | 二板占比(%) |
| three_board_rate | DECIMAL(5,2) | 三板占比(%) |
| high_board_rate | DECIMAL(5,2) | 高位板占比(%) |
| limit_up_count | INT | 涨停总数 |
| bomb_count | INT | 炸板总数 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

### 3.4 `limit_board_effect` — 打板效应数据表

**用途**：存储打板后的次日开盘收益分布（10档），评估打板策略的盈亏效果。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源 |
| non_yizi_count | INT | 非一字板数量 |
| success_rate | DECIMAL(5,2) | 打板成功率(%) |
| profit_rate | DECIMAL(10,2) | 打板收益率(%) |
| comprehensive_score | DECIMAL(5,1) | 综合评分 |
| dist_down_10 ~ dist_up_10 | INT | 开盘收益率分布（-10%~+10% 共11档） |
| success_count | INT | 成功次数 |
| total_count | INT | 总次数 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

## 四、板块与龙头

### 4.1 `hot_sectors` — 热点题材板块数据表

**用途**：存储同花顺全量概念板块的实时行情数据。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源（同花顺） |
| sector_name | VARCHAR(100) | 板块名称（如"锂电池"） |
| concept_code | VARCHAR(20) | 概念代码 |
| avg_change | DECIMAL(10,2) | 板块平均涨跌幅(%) |
| limit_up_count | INT | 板块内涨停家数 |
| leader_stock | VARCHAR(50) | 龙头股名称 |
| leader_code | VARCHAR(20) | 龙头股代码 |
| leader_change | DECIMAL(10,2) | 龙头股涨跌幅(%) |
| strength | VARCHAR(20) | 强度标签（极强/强势/较强/关注/轮动） |
| stock_count | INT | 板块内成分股总数 |
| rank | INT | 涨幅排名 |
| up_count | INT | 上涨家数 |
| down_count | INT | 下跌家数 |
| net_money_flow | DECIMAL(10,2) | 资金净流入（亿） |
| turnover | DECIMAL(10,2) | 成交额（亿） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time, sector_name)`，普通索引 `(trade_date)`, `(strength)`, `(avg_change)`

---

### 4.2 `core_leader` — 核心龙头数据表

**用途**：存储每日核心龙头股票的详细分析。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| rank | INT | 排名 |
| code | VARCHAR(20) | 股票代码 |
| name | VARCHAR(50) | 股票名称 |
| change_pct | DECIMAL(8,2) | 涨跌幅(%) |
| board_count | INT | 连板数 |
| seal_time | VARCHAR(20) | 涨停封板时间 |
| turnover | DECIMAL(15,2) | 成交额（亿） |
| market_cap | DECIMAL(15,2) | 流通市值（亿） |
| turnover_rate | DECIMAL(8,2) | 换手率(%) |
| title_stats | VARCHAR(100) | 标题特征统计 |
| industry | VARCHAR(100) | 所属行业 |
| latest_price | DECIMAL(10,2) | 最新价 |
| is_yizi | TINYINT(1) | 是否一字板 |
| is_new_high | TINYINT(1) | 是否创阶段新高 |
| score | DECIMAL(5,1) | 综合评分 |
| leader_type | VARCHAR(20) | 龙头类型（空间板/题材龙/连板龙等） |
| label | VARCHAR(50) | 标签 |
| theme | VARCHAR(20) | 所属主题 |
| total_limit_up | INT | 当日总涨停数 |
| review | TEXT | 市场综述文本 |
| data_source | VARCHAR(50) | 数据来源 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：普通索引 `(trade_date)`, `(trade_date, rank)`

---

### 4.3 `popularity_rank` — 人气排行榜表

**用途**：存储东方财富和同花顺两个平台的人气排行数据。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| platform | VARCHAR(10) | 平台标识（`em`=东方财富, `ths`=同花顺） |
| rank | INT | 排名 |
| code | VARCHAR(20) | 股票代码 |
| name | VARCHAR(50) | 股票名称 |
| price | DECIMAL(10,2) | 最新价 |
| change_pct | DECIMAL(8,2) | 涨跌幅(%) |
| change_amount | DECIMAL(8,2) | 涨跌额 |
| hot_value | VARCHAR(20) | 热度值 |
| concept | VARCHAR(200) | 所属概念 |
| reason | VARCHAR(500) | 上榜原因 |
| board_status | VARCHAR(50) | 涨停状态 |
| update_time | DATETIME | 数据更新时间 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：普通索引 `(trade_date, platform)`, `(code)`

---

### 4.4 `stock_concept_map` — 概念映射缓存表

**用途**：缓存股票代码与概念板块的映射关系（股票→概念，多对多）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| code | VARCHAR(20) | 股票代码 |
| concept_name | VARCHAR(100) | 概念板块名称 |
| update_date | DATE | 更新日期 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(code, concept_name)`，普通索引 `(code)`, `(update_date)`

---

## 五、成交额与资金

### 5.1 `market_volume_data` — 市场成交额数据表

**用途**：存储全市场成交额及资金流向数据。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| trade_time | DATETIME | 计算时间 |
| data_source | VARCHAR(50) | 数据来源 |
| sh_volume | DECIMAL(15,2) | 沪市成交额（亿） |
| sz_volume | DECIMAL(15,2) | 深市成交额（亿） |
| total_volume | DECIMAL(15,2) | 总成交额（亿） |
| yesterday_volume | DECIMAL(15,2) | 昨日总成交额（亿） |
| volume_change | DECIMAL(15,2) | 成交额变化量 |
| volume_change_pct | DECIMAL(10,2) | 成交额变化率(%) |
| sh_connect_net | DECIMAL(15,2) | 沪股通净流入（亿） |
| sz_connect_net | DECIMAL(15,2) | 深股通净流入（亿） |
| north_net | DECIMAL(15,2) | 北向资金净流入合计（亿） |
| main_net | DECIMAL(15,2) | 主力资金净流入（亿） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date, trade_time)`，普通索引 `(trade_date)`

---

### 5.2 `volume_trend_data` — 成交额趋势数据表

**用途**：存储每日成交额趋势（按天聚合，用于展示历史趋势图）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| sh_volume | DECIMAL(15,2) | 沪市成交额（亿） |
| sz_volume | DECIMAL(15,2) | 深市成交额（亿） |
| total_volume | DECIMAL(15,2) | 总成交额（亿） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date)`，普通索引 `(trade_date)`

---

### 5.3 `north_flow_data` — 北向资金净流入表

**用途**：存储北向资金（沪股通+深股通）每日净流入数据。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| north_net | DECIMAL(15,4) | 北向合计净流入（亿） |
| sh_net | DECIMAL(15,4) | 沪股通净流入（亿） |
| sz_net | DECIMAL(15,4) | 深股通净流入（亿） |
| north_buy | DECIMAL(15,4) | 北向买入额（亿） |
| north_sell | DECIMAL(15,4) | 北向卖出额（亿） |
| data_source | VARCHAR(50) | 数据来源 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date)`，普通索引 `(trade_date)`

---

## 六、新闻数据

### 6.1 `news_overview` — 新闻概览表

**用途**：缓存每日新闻情绪分析的概要统计结果。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期 |
| total_count | INT | 新闻总数 |
| positive_count | INT | 积极情绪新闻数 |
| neutral_count | INT | 中性情绪新闻数 |
| negative_count | INT | 消极情绪新闻数 |
| positive_pct | DECIMAL(5,1) | 积极占比(%) |
| neutral_pct | DECIMAL(5,1) | 中性占比(%) |
| negative_pct | DECIMAL(5,1) | 消极占比(%) |
| keywords_json | JSON | 热词列表 |
| top_negative_json | JSON | 消极新闻TOP列表 |
| trend_json | JSON | 近7日情绪趋势 |
| update_time | DATETIME | 更新时间 |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(trade_date)`，普通索引 `(trade_date)`

---

### 6.2 `news_list` — 新闻列表表

**用途**：存储每一条新闻的原文及情绪分类结果。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 自增主键 |
| trade_date | DATE | 交易日期（从发布时间解析） |
| title | VARCHAR(500) | 新闻标题 |
| content | TEXT | 新闻正文 |
| source | VARCHAR(100) | 新闻来源 |
| publish_time | VARCHAR(50) | 发布时间（原始字符串） |
| url | VARCHAR(500) | 新闻链接 |
| sentiment | VARCHAR(20) | 情绪分类（positive/neutral/negative） |
| sentiment_score | DECIMAL(5,3) | 情绪得分（-1 ~ 1） |
| created_at | TIMESTAMP | 创建时间 |

**索引**：唯一键 `(title(200), trade_date)`，普通索引 `(trade_date)`, `(sentiment)`

---

## 七、表关系总览

```
                   ┌─ 分时/K线 ──── index_intraday_data
                   │               qmt_intraday_data
                   │
                   ├─ 全市场指标 ── qmt_market_metrics
                   │               market_distribution
                   │
 stock_ai_system ──┼─ 情绪/涨停 ── market_sentiment
                   │               limit_timeseries
                   │               limit_board_statistics
                   │               limit_board_effect
                   │
                   ├─ 板块/龙头 ── hot_sectors
                   │               core_leader
                   │               popularity_rank
                   │               stock_concept_map
                   │
                   ├─ 成交额/资金 ─ market_volume_data
                   │               volume_trend_data
                   │               north_flow_data
                   │
                   └─ 新闻 ─────── news_overview
                                   news_list
```

| 序号 | 表名 | 数据量级 | 更新频率 | 数据源 |
|------|------|---------|---------|--------|
| 1 | index_intraday_data | 数百~数千行/日 | 每日 | 东方财富 |
| 2 | qmt_intraday_data | 数千行/日 | 实时/每日 | QMT |
| 3 | qmt_market_metrics | 数十行/日 | 实时 | QMT |
| 4 | market_distribution | 数行/日 | 每日 | 东方财富 |
| 5 | market_sentiment | 数行/日 | 每日 | 东方财富 |
| 6 | limit_timeseries | 数百行/日 | 每日 | 东方财富 |
| 7 | limit_board_statistics | 数行/日 | 每日 | 东方财富 |
| 8 | limit_board_effect | 数行/日 | 每日 | 东方财富 |
| 9 | hot_sectors | 400+行/日 | 每日/手动 | 同花顺 |
| 10 | core_leader | 10~30行/日 | 每日 | 东方财富 |
| 11 | popularity_rank | 200行/日 | 每日 | 东财+同花顺 |
| 12 | stock_concept_map | 数万行（缓存） | 每日更新 | 同花顺 |
| 13 | market_volume_data | 数行/日 | 每日 | QMT+东方财富 |
| 14 | volume_trend_data | 10行/日 | 每日 | 东方财富 |
| 15 | north_flow_data | 数百行（历史） | 每日 | 东方财富 |
| 16 | news_overview | 1行/日 | 每日 | 东方财富新闻 |
| 17 | news_list | 数百行/日 | 每日 | 东方财富新闻 |
