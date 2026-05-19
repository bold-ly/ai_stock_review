# Stock AI System API 接口文档

> 本文档列出所有股票数据获取接口，共 **62 个端点**（60 个已实现，2 个待实现）。

## 基础信息

| 项目 | 说明 |
|------|------|
| 基础地址 | `http://{服务器IP}:8000` |
| 数据格式 | JSON |
| 在线文档 | `http://{服务器IP}:8000/docs` (Swagger) |
| 在线文档 | `http://{服务器IP}:8000/redoc` (ReDoc) |
| 健康检查 | `GET /health` |

---

## 一、市场数据

### 1.1 全市场核心指标（QMT 实时）

**数据源**：QMT 全市场实时全推行情

| 接口 | 说明 |
|------|------|
| `GET /api/v1/qmt_market/metrics` | **全市场核心指标**：总成交额、上涨/下跌/平盘家数、涨跌分布区间(11档)、情绪得分、涨停/跌停数量、炸板率、连板晋级率、昨日涨停溢价、涨停强度均值 |
| `GET /api/v1/qmt_market/limit_up` | **涨停个股强度分析**：涨停股票列表(按强度排序)、每只股票的强度系数、封单金额 |
| `GET /api/v1/qmt_market/volume` | **全市场成交额+资金流向**：沪市/深市成交额、北向资金、主力资金、近10日成交额趋势 |

### 1.2 指数分时 / K线数据（QMT 数据源）

| 接口 | 说明 |
|------|------|
| `GET /api/v1/qmt/index/{name}` | **指数分时数据**：支持 sh(上证)、sz(深证)、cyb(创业板)、kczz(科创综指)、kc50(科创50)；参数 `period`(1m/5m/15m/30m/1h/1d)、`count`(条数) |
| `GET /api/v1/qmt/kline/{symbol}` | **通用 K线数据**：任意股票代码，参数同上 |

### 1.3 指数分时（双数据源，QMT 优先）

**数据源**：QMT → 东方财富（回退）

| 接口 | 说明 |
|------|------|
| `GET /api/v1/intraday/{index_code}` | **指数分时数据**：`index_code`=000001(上证)/399001(深证)/399006(创业板)/000688(科创综指)；返回 `{ current, change, changePercent, intradayData[], date, dataSource }` |
| `GET /api/v1/intraday/{index_code}/from-db` | **从数据库获取历史分时数据**：含 `isHistorical` 标识 |
| `GET /api/v1/intraday/single` | **单指数分时（GET）**：参数 `em_code`, `name`, `target_date`, `retry_count` |
| `POST /api/v1/intraday/single` | **单指数分时（POST）**：Body 传入参数 |
| `GET /api/v1/intraday/fallback` | **分时数据带回溯**：参数 `em_code`, `name`, `max_days_back` |
| `POST /api/v1/intraday/batch` | **批量获取多指数分时** |
| `GET /api/v1/intraday/default` | **默认四指数分时**：上证+深证+创业板+科创综指 |

---

## 二、情绪与涨跌数据

### 2.1 市场情绪

**数据源**：东方财富涨停板数据 + 逐笔行情

| 接口 | 说明 |
|------|------|
| `GET /api/v1/sentiment/market` | **完整市场情绪数据**：情绪得分、昨日涨停平均涨幅、最高连板数、涨停/跌停数量、连板晋级率、炸板率、涨跌停分时序列、昨日涨停个股数 |
| `GET /api/v1/sentiment/summary` | **情绪摘要**：`{ sentiment_score, sentiment_level, limit_up_count, limit_down_count, net_limit_count, ... }` |
| `GET /api/v1/sentiment/limit-up` | **涨停板列表**：`{ count, stocks[] }` |
| `GET /api/v1/sentiment/limit-down` | **跌停板列表**：`{ count, stocks[] }` |
| `GET /api/v1/sentiment/timeseries` | **涨跌停分时序列**：`[{ time, limit_up_count, limit_down_count }]` |
| `GET /api/v1/sentiment/from-db` | **数据库历史情绪数据** |

### 2.2 涨停板分析

**数据源**：东方财富涨停板数据

| 接口 | 说明 |
|------|------|
| `GET /api/v1/limit-board/statistics` | **完整涨停统计**：炸板率、封板资金、最高连板股票、首板~高位板数量及比率、连板梯队分布 |
| `GET /api/v1/limit-board/summary` | **涨停摘要**：最高连板股票信息、连板梯队 |
| `GET /api/v1/limit-board/ladder` | **连板梯队分析** |
| `GET /api/v1/limit-board/bomb-rate` | **炸板率分析** |
| `GET /api/v1/limit-board/effect` | **打板效应**：非一字板成功率、收益率、综合评分、开盘收益分布 |
| `GET /api/v1/limit-board/effect/summary` | **打板效应摘要** |
| `GET /api/v1/limit-board/effect/distribution` | **开盘收益分布** |
| `GET /api/v1/limit-board/from-db` | **数据库历史涨停数据** |
| `GET /api/v1/limit-board/effect/from-db` | **数据库历史打板效应数据** |

### 2.3 市场涨跌分布

**数据源**：东方财富实时行情

| 接口 | 说明 |
|------|------|
| `GET /api/v1/distribution/market` | **全市场涨跌分布**：11档分布(跌停~涨停)、上涨/下跌/平盘总数及占比、含沪深创科全部A股，自动剔除停牌退市新股 |
| `GET /api/v1/distribution/from-db` | **数据库历史分布数据** |

---

## 三、成交额与资金流向

### 3.1 成交额

**数据源**：东方财富

| 接口 | 说明 |
|------|------|
| `GET /api/v1/volume/market` | **完整成交额+资金流向**：`volumeData`(沪市/深市/总成交额、昨日成交量、变化量)、`fundsData`(沪股通/深股通/北向净额、主力净额)、`northTrend[]`, `trendData[]` |
| `GET /api/v1/volume/volume` | **成交额数据**：沪市/深市/总成交额、昨日对比、变化率 |
| `GET /api/v1/volume/trend` | **成交额趋势**：近N日趋势数组 |
| `GET /api/v1/volume/funds` | **北向资金**：沪股通净额、深股通净额、北向合计净额 |
| `GET /api/v1/volume/main-funds` | **主力资金** |
| `GET /api/v1/volume/from-db` | **数据库历史成交额数据** |

### 3.2 北向资金

**数据源**：akshare

| 接口 | 说明 |
|------|------|
| `GET /api/v1/north-flow/flow?days=30` | **北向资金净流入历史**：返回数组，每项`{ tradeDate, northNet, shNet, szNet, northBuy, northSell }`；可选参数 `refresh=true` 重新抓取 |
| `GET /api/v1/north-flow/today` | **最新一天北向资金** |

---

## 四、板块与龙头

### 4.1 热点板块

**数据源**：同花顺全量概念板块

| 接口 | 说明 |
|------|------|
| `GET /api/v1/hot-sectors/analysis?limit=50&refresh=false` | **热点板块分析**：返回概念板块列表，每项含 `sectorName`, `avgChange`, `limitUpCount`, `leaderStock`, `leaderCode`, `leaderChange`, `strength`(极强/强势/较强/关注/轮动), `stockCount`, `rank`, `upCount`, `downCount`, `netMoneyFlow`, `turnover`, `tradeDate` |
| `GET /api/v1/hot-sectors/dates` | **有数据的日期列表** |

### 4.2 核心龙头

**数据源**：东方财富涨停板数据 + 同花顺概念标签

| 接口 | 说明 |
|------|------|
| `GET /api/v1/core-leader/analysis?trade_date=YYYY-MM-DD` | **核心龙头分析**：返回 `{ leaders[] }`，每只龙头含 `rank`, `code`, `name`, `changePct`, `boardCount`, `sealTime`, `turnover`, `marketCap`, `turnoverRate`, `titleStats`, `industry`, `latestPrice`, `isYizi`(是否一字板), `isNewHigh`(是否新高), `score`, `leaderType`(龙头类型), `label`, `theme`(所属主题) |

### 4.3 人气排行

**数据源**：东方财富 + 同花顺 双平台

| 接口 | 说明 |
|------|------|
| `GET /api/v1/popularity/all` | **双平台人气排行榜汇总**：东财 Top100 + 同花顺 Top100 |
| `GET /api/v1/popularity/eastmoney` | **东方财富人气榜 Top100** |
| `GET /api/v1/popularity/tonghuashun` | **同花顺人气榜 Top100** |
| `POST /api/v1/popularity/build-concept-map` | **构建概念板块映射**：扫描全量概念板块，建立股票→概念反向索引（耗时30-60秒） |

---

## 五、新闻情绪分析

**数据源**：东方财富新闻 + AI 分析

| 接口 | 说明 |
|------|------|
| `GET /api/v1/news/overview` | **新闻概览**：`{ totalCount, positiveCount, neutralCount, negativeCount, positivePct, keywords[], topNegative[], trend[] }` |
| `GET /api/v1/news/list?sentiment=positive` | **新闻列表**（可选情绪过滤） |
| `GET /api/v1/news/keywords` | **热词云图数据**：按词频排序 |
| `GET /api/v1/news/trend` | **近7日情绪趋势** |
| `GET /api/v1/news/top-negative` | **消极情绪TOP新闻** |
| `GET /api/v1/news/ai-overview` | **AI新闻分析聚合**：市场特征总结、核心事件链、周期定位、情绪监控、产业趋势 |

---

## 六、待实现

| 接口 | 说明 |
|------|------|
| `GET /api/v1/market/distribution` | 市场涨跌分布（待实现，由 distribution 模块替代） |

---

## 调用示例

```python
import requests

BASE = "http://192.168.1.100:8000"

# 1. 全市场指标
r = requests.get(f"{BASE}/api/v1/qmt_market/metrics")
print(r.json()["data"]["sentiment"]["sentiment_score"])  # 情绪得分

# 2. 热点板块
r = requests.get(f"{BASE}/api/v1/hot-sectors/analysis", params={"limit": 10})
for s in r.json()["data"]:
    print(s["sectorName"], s["avgChange"], s["strength"])

# 3. 涨停板统计
r = requests.get(f"{BASE}/api/v1/limit-board/statistics")
print(r.json()["data"]["bombRate"])  # 炸板率

# 4. 北向资金
r = requests.get(f"{BASE}/api/v1/north-flow/today")
print(r.json()["data"]["northNet"])  # 北向净流入

# 5. 新闻情绪
r = requests.get(f"{BASE}/api/v1/news/overview")
print(r.json()["data"]["totalCount"], r.json()["data"]["positivePct"])
```
