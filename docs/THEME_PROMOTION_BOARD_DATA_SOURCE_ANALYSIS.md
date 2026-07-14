# 多题材连板晋级看板 — 数据来源分析文档

## 概述

当前 `多题材连板晋级看板` 页面完全使用 mock 数据渲染，需要接入真实数据。本文档分析页面中每个字段的数据来源、获取接口、以及现有项目的匹配程度。

---

## 一、当前架构

### 1.1 现有后端（已实现 70%+）

后端 `theme_promotion_board_service.py` 已经完成了核心数据计算：

```
theme_promotion_board_service.get_dashboard(date, days)
  ├── _resolve_trade_dates()        → 交易日列表
  ├── _build_rankings_for_date()    → 每日题材排名计算
  │   ├── _collect_theme_stock_map() → 涨停池 → 股票→题材映射
  │   ├── _fetch_board_meta()       → 板块日快照（涨跌幅、涨停数）
  │   └── _calc_intensity_score()   → 题材强度评分（涨停数×3.5 + 涨幅×2.0 + 龙连板×6.0 + 热×0.4）
  ├── _build_trend()                → 多日趋势数据
  ├── _build_stacked_ranking_fixed() → 堆叠排名
  └── _build_metric_heatmap_fixed()  → 指标热力图
```

**已有数据源**：
- `ak.stock_zt_pool_em(date)` — 涨停池（通过 get_zt_data.py）
- 东方财富 push2 API — 概念板块成分股 + 板块日快照（通过 eastmoney_api.py）
- `stock_concept_map.json` — 股票→概念反向映射（通过 concept_map_cache.py）

### 1.2 现有前端

```
themePromotionBoard.js
  └── getThemePromotionDashboard() → 当前硬编码返回 mock 数据
       └── getMockDataByTheme(themeName) → mockThemePromotion.js
```

### 1.3 前端页面结构（12个子组件）

| 布局位置 | 组件 | 数据字段 |
|---------|------|---------|
| 左上 | MarketSentiment | marketSentiment |
| 左中 | TodayHot | todayHot |
| 中上 | ThemeRanking | themeRanking |
| 右上 | CurrentThemeHeader | currentTheme |
| 中左 | ThemeDistribution | distribution |
| 中右 | LimitUpTimeline | timeline |
| 下左 | LimitUpEchelon | echelon |
| 下中 | PromotionRadar | radar |
| 下中 | MarketKeyMetrics | metrics |
| 下左2 | StockPromotionScore | score |
| 下中2 | ThemePromotionCompare | comparison |
| 下右2 | OperationSuggestion | suggestion |

---

## 二、逐字段数据来源映射

### 📊 MarketSentiment（全市场情绪）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `value` | 31.25 | 市场情绪指数 | 后端计算：(涨停数/max(涨停数,1))*50 + (1-炸板率)*30 + (连板高度/max(连板高度,1))*20 | ✅ 可计算 |
| `text` | "偏冷" | 情绪等级映射 | value>60→"偏热", >40→"适中", ≤40→"偏冷" | ✅ 规则推导 |
| `limitUpCount` | 88 | 今日涨停总数 | `ak.stock_zt_pool_em(date)` 返回行数 | ✅ 已有 |
| `limitDownCount` | 0 | 今日跌停总数 | `ak.stock_zt_pool_dtgc_em(date)` 返回行数 | ✅ 已有(get_zt_data.py) |
| `brokenRate` | "60%" | 炸板率 | 炸板数/(涨停成功+炸板数) ×100% | ✅ 可计算 |
| `height` | "2板" | 最高连板空间板 | 涨停池中 `连板数` 最大值，格式化为"X板" | ✅ 已有 |

**实现方式**：新增 `_build_market_sentiment()` 方法到 service 或调用 `sentiment_service`

---

### 📰 TodayHot（今天炒什么）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `title` | "人形机器人" | 当日热点新闻标题 | `news_service.get_news_overview()` 中的 top keywords 或 `get_expected_hotspots()` | ✅ 已有 |
| `desc` | "特斯拉二代..." | 新闻摘要描述 | 同上，取热点关联的新闻 content 摘要 | ✅ 已有 |

**实现方式**：调用已有的 `news_service` 取当日 Top 3 热点关键词 + 关联新闻摘要

---

### 🏆 ThemeRanking（题材强度排名）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `rank` | 1 | 排名序号 | 后端 `rankings[i]["rank"]` | ✅ 已有 |
| `name` | "航天" | 题材名称 | 后端 `rankings[i]["themeName"]` | ✅ 已有 |
| `score` | 59 | 题材强度评分 | 后端 `rankings[i]["intensityScore"]` | ✅ 已有 |
| `details` | "涨停22家，龙头2板..." | 题材摘要文本 | 后端 `rankings[i]["summary"]` | ✅ 已有 |

**实现方式**：直接使用后端 `rankings` 数组，格式转换即可

---

### 📌 CurrentThemeHeader（当前题材详情）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `name` | "航天" | 选中题材名 | `rankings[selected]["themeName"]` | ✅ 已有 |
| `limitUpCount` | 22 | 题材涨停数 | `rankings[selected]["limitUpCount"]` | ✅ 已有 |
| `leaderHeight` | "2板" | 龙头连板高度 | `rankings[selected]["leaderBoards"]` + "板" | ✅ 已有 |
| `leaderSeal` | "-" | 龙头封单 | `rankings[selected]["leaderSealAmountYi"]` + "亿" | ✅ 已有 |
| `sectorChange` | "+3.3%" | 板块涨跌幅 | `rankings[selected]["sectorChangePct"]` | ✅ 已有 |
| **`leaderInfo`** | | | | |
| `leaderInfo.name` | "星网宇达" | 龙头股名 | `roles` 中 role="龙头" 的 name | ✅ 已有 |
| `leaderInfo.height` | "2板" | 龙头连板 | role 的 boardLabel | ✅ 已有 |
| `leaderInfo.time` | "09:53:18" | 首封时间 | role 的 firstSealTime | ✅ 已有 |
| `leaderInfo.seal` | "—" | 封单金额 | role 的 sealAmountYi | ✅ 已有 |
| `leaderInfo.turnover` | "10.2%" | 换手率 | role 的 turnoverRate | ✅ 已有 |
| `leaderInfo.bigOrder` | "+3357万" | 特大单净流入 | 🟡 需东方财富个股资金流向 API | ⚠️ 待接入 |
| **`mainInfo`** | | | | |
| `mainInfo.name` | "中航机载" | 中军股名 | `roles` 中 role="中军" 的 name | ✅ 已有 |
| `mainInfo.change` | "+2.8%" | 涨幅 | role 的 changePct | ✅ 已有 |
| `mainInfo.flow` | "+3907万" | 资金流入 | 🟡 需东方财富个股资金流向 API | ⚠️ 待接入 |
| `mainInfo.turnover` | "1.6%" | 换手率 | role 的 turnoverRate | ✅ 已有 |
| **`coreInfo`** | | | | |
| `coreInfo.name` | "海兰信" | 核心股名 | `roles` 中 role="核心" 的 name | ✅ 已有 |
| `coreInfo.d5/d10/d20` | "+28.8%/+34.0%/+58.9%" | 5/10/20日涨幅 | 🟡 需个股K线数据 | ⚠️ 待接入 |
| `coreInfo.limitUpStr` | "1/1/1 (5/10/20日)" | 涨停统计 | role 的 ztStat | ✅ 已有 |
| `coreInfo.turnover` | "18.6%" | 换手率 | role 的 turnoverRate | ✅ 已有 |

---

### 📈 ThemeDistribution（题材分布散点图）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `name` | "航天" | 题材名 | `bubbleData[i]["name"]` | ✅ 已有 |
| `x` | 22 | 涨停家数 | `bubbleData[i]["x"]` (= limitUpCount) | ✅ 已有 |
| `y` | 2 | 龙头连板高度 | `bubbleData[i]["y"]` (= leaderBoards) | ✅ 已有 |
| `score` | 59 | 强度评分 | `bubbleData[i]["score"]` (= intensityScore) | ✅ 已有 |
| `isCurrent` | true | 是否当前选中 | 前端自行判断 | ✅ 前端处理 |

---

### ⏱️ LimitUpTimeline（封板时间线）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `name` | "星网宇达" | 股票名 | `rankings[selected]["sealTimeline"]` | ✅ 已有 |
| `time` | "09:53:18" | 首封时间 | timeline item 的 time | ✅ 已有 |
| `color` | "#ff7f50" | 颜色编码 | 按封板批次映射颜色（早盘→暖色，午后→冷色） | ✅ 前端计算 |

---

### 📋 LimitUpEchelon（涨停梯队明细）

| 字段 | Mock值 | 数据来源 | 获取方式 | 状态 |
|------|--------|---------|---------|------|
| `code` | "600992" | 股票代码 | stock["code"] | ✅ 已有 |
| `name` | "贵绳股份" | 股票名 | stock["name"] | ✅ 已有 |
| `height` | "2板" | 连板数 | stock["boardCount"] → "X板" | ✅ 已有 |
| `time` | "10:03:27" | 封板时间 | stock["firstSealTime"] | ✅ 已有 |
| `role` | "前排" | 角色标签 | 由 `_pick_roles` 分配 | ✅ 已有 |
| `seal` | "—" | 封单 | stock["sealAmount"] /1e8 + "亿" | ✅ 已有 |
| `turnover` | "7.0%" | 换手率 | stock["turnoverRate"] | ✅ 已有 |
| **`breakCount`** | "—" | 开板次数 | ⚠️ `stock_zt_pool_em()` **不包含**此字段，使用**连板数**替代展示 | ✅ 已决策 |
| **`bigOrder`** | "+2094万" | 特大单净流入 | 新增 `ak.stock_individual_fund_flow_rank()` 逐股拉取 | ⚠️ 待接入 |
| **`auc`** | "13.0" | 集合竞价量比 | `stock_zt_pool_em()` 确认包含"量比"字段 | ✅ 已有数据源 |

---

### 🎯 PromotionRadar（晋级概率雷达）

| 字段 | 数据来源 | 获取方式 | 状态 |
|------|---------|---------|------|
| `indicator` | 6个固定维度 | 固定：情绪环境(25)、题材强度(25)、个股强度(30)、技术位置(20)、竞价质量(15)、封单健康度(15) | ✅ 固定 |
| `data` | 6个维度评分值 | 需评分算法逐维度计算（详见下方评分体系） | ⚠️ 需实现 |

---

### 📊 MarketKeyMetrics（盘口关键指标）

| 指标 | 数据来源 | 获取方式 | 状态 |
|------|---------|---------|------|
| 集合竞价量比 | 个股分时数据 | 🟡 东方财富 API `secid` + `klt=1` 分钟K线计算量比 | ⚠️ 待接入 |
| 封单/流通市值 | 封单额 + 流通市值 | `sealAmount / floatMarketCap` ×100% | 🟡 需流通市值 |
| 实际换手率 | 涨停池数据 | stock["turnoverRate"] 已有 | ✅ 已有 |
| 特大单净流入 | 个股资金流向 | 🟡 东方财富 `fflow/daykline/get` | ⚠️ 待接入 |
| 封单留存 | 最后一次封单/首封单 | 🟡 需盘中封单快照 | 🔴 数据量大 |
| 均线排列 | K线数据 | 🟡 5/10/20日均线计算排列形态 | ⚠️ 待接入 |
| 突破压力位 | K线 + 压力分析 | 🔴 需多周期K线 + 压力位识别 | 🔴 复杂度高 |
| 成交量阶梯放大 | 成交量序列 | 🟡 近5日成交量对比 | ⚠️ 需K线 |

---

### 🎖️ StockPromotionScore（个股晋级评分）

| 维度 | 满分 | 计算依据 | 状态 |
|------|------|---------|------|
| 情绪环境 | 25 | 全市场情绪值映射（value/100 × 25） | ✅ 可计算 |
| 题材强度 | 25 | 题材评分归一化（intensityScore/100 × 25） | ✅ 已有 |
| 个股强度 | 30 | 个股连板数、封单、首封时间综合评分 | ⚠️ 需设计 |
| 技术位置 | 20 | 均线、突破形态综合 | ⚠️ 需K线 |
| 竞价质量 | 15 | 量比、竞价换手 | ⚠️ 待接入 |
| 封单健康度 | 15 | 封单/流通市值、留存 | ⚠️ 待接入 |
| `total` | 100 | 以上6项之和 | ✅ 可计算 |
| `conclusion` | — | 规则推导或LLM | 🟡 可规则 |

---

### 📊 ThemePromotionCompare（同题材晋级对比）

| 字段 | 数据来源 | 状态 |
|------|---------|------|
| `name` | 题材内各股票 name | ✅ 已有 |
| `score` | 各股票的晋级评分 total | ⚠️ 依赖评分体系 |

---

### 💡 OperationSuggestion（综合操作建议）

| 字段 | 数据来源 | 状态 |
|------|---------|------|
| `title` | 结论标题 | 🟡 基于评分规则推导 |
| `lines` | 建议文本列表 | 🟡 基于评分 + 关键指标模板生成 |

---

## 三、数据状态总览

```
✅ 已有 (后端 service 直接提供):  约 60% 字段
🟡 需接入 (已有基础但需新增):     约 30% 字段
🔴 复杂 (需K线分析/LLM):         约 10% 字段
```

### 三个阶段的实现建议

**Phase A — 核心接入（已有数据）**：
- 主题排名、分布散点图、时间线、题材摘要（全部已有）
- 全市场情绪（简单计算）
- 今日热点（调用 news_service）
- 当前题材头部的 leaderInfo/mainInfo/coreInfo 基本信息
- `breakCount`字段：使用**连板数**替代（`stock_zt_pool_em()` 不包含开板次数）

**Phase B — 增强指标（需新增数据源）**：
- 特大单净流入（`bigOrder`, `flow`）→ 使用 `ak.stock_individual_fund_flow_rank()` 逐股拉取
- 5/10/20日涨幅（`d5/d10/d20`）→ 复用 `stock_kline_sync_service.py`，只取最近20日K线
- 集合竞价量比（`auc`）→ `stock_zt_pool_em()` 已包含量比字段

**Phase C — 智能评分（纯规则引擎）**：
- 个股晋级评分体系 → 6维度加权规则引擎
- 雷达图数据 → 评分驱动
- 操作建议 → 纯模板规则（后期可升级LLM）
- 盘口高级指标（均线、突破）→ K线分析 + 规则判断

---

## 四、用户决策确认

| # | 问题 | 决策 |
|---|------|------|
| Q1 | 特大单净流入来源 | ✅ 使用 `ak.stock_individual_fund_flow_rank()` 逐股拉取 |
| Q2 | K线指标来源 | ✅ 复用已有 `stock_kline_sync_service.py`，只取最近20日K线 |
| Q3 | 评分与建议生成 | ✅ 纯规则模板引擎（快速可控），后期可升级LLM |
| Q4 | 开板次数不可用 | ✅ `stock_zt_pool_em()` 不含此字段，用**连板数**替代展示 |
| Q5 | 固定题材列表 | ✅ 保持默认10个题材 |
| Q6 | 数据定时任务 | ✅ 全部数据采集需配置定时任务。已有任务可直接复用，缺失的需新增 |

---

## 五、定时任务分析

### 5.1 已存在的定时任务（可直接复用）

| 已有定时任务 | 调度频率 | 提供的看板数据 | 状态 |
|-------------|---------|--------------|------|
| `_job_concept_board_realtime` | 每3分钟 | 板块日快照（涨跌幅、涨停数、领涨股、强度标签）→ concept_board_daily | ✅ |
| `_job_hot_sector_growth` | 每5分钟(9-15) | 涨停池（akshare → limit_up_stocks） | ✅ |
| `_job_news_fetch` | 每5分钟 | 新闻+情绪 → news DB | ✅ |
| `_job_theme_promotion_board_refresh` | 每5分钟 | zt_pool同步 + 看板缓存预热（调用 maintain_daily_data） | ✅ |
| `_job_theme_promotion_board_after_close` | 收盘后 | 盘后涨停池入库（历史查询） | ✅ |
| `_job_stock_kline_sync` | 盘后16:00 | 全市场个股日K线 → stock_kline_daily | ✅ |
| `_job_concept_map_build` | 每交易日9:25 | 股票→概念映射 → stock_concept_map.json | ✅ |
| `_job_promotion_trend_refresh` | 每5分钟 | 连板晋级与表现趋势 | ✅ |
| `_job_news_limit_stocks_aggregate` | 每5分钟(9-15) | 涨停股池分组聚合 | ✅ |
| `_job_theme_and_sectors_refresh` | 每5分钟 | 题材梯队缓存预热 | ✅ |

### 5.2 需新增的定时任务

| 新增定时任务 | 调度频率 | 提供的数据 | 存储表 |
|-------------|---------|-----------|--------|
| `_job_stock_fund_flow_sync` | 每10分钟(9-15) | 涨停池个股资金流向（特大单、主力净流入） | `stock_fund_flow`（新建） |
| `_job_kline_recent_sync` | 每交易日9:30 | 涨停股最近20日K线 | `stock_kline_daily`（已有表） |

### 5.3 完整数据定时采集链路

```
交易时段 9:25-15:05
│
├── [3min] _job_concept_board_realtime
│   └── 东财 realtime → concept_board_daily (涨跌幅/涨停数/领涨股)
│
├── [5min] _job_hot_sector_growth
│   └── ak.stock_zt_pool_em() → limit_up_stocks (连板数/封单/封板时间/换手率/量比)
│
├── [5min] _job_theme_promotion_board_refresh
│   └── maintain_daily_data() → zt_pool同步 + 看板缓存预热
│       ├── DB读取: zt_pool + concept_board_daily + concept_map
│       ├── 计算: 题材排名/强度评分/角色分配/时间线/趋势
│       └── → dashboard_cache (TTL=300s)
│
├── [5min] _job_news_fetch
│   └── 新闻抓取+情绪分类 → news DB
│
├── [10min] _job_stock_fund_flow_sync          ← 🆕
│   └── ak.stock_individual_fund_flow_rank() → stock_fund_flow
│
├── [9:30] _job_kline_recent_sync              ← 🆕
│   └── stock_kline_sync_service(过滤涨停股) → stock_kline_daily
│
└── [user request] GET /api/v1/theme-promotion-board/dashboard
    └── theme_promotion_board_service.get_dashboard()
        ├── DB读取: zt_pool, concept_board_daily, stock_kline_daily, stock_fund_flow
        ├── 计算: 市场情绪/排名/评分/雷达/建议
        └── → 完整看板数据 (缓存5分钟, 可 force_refresh)
```

### 5.4 定时任务入库后页面数据同步保证

1. **`_job_theme_promotion_board_refresh`**（已有）每5分钟执行 `maintain_daily_data()` → 同步 zt_pool 入库 + 预热看板缓存（dashboard_cache.set）
2. **新增任务**会先确保数据入库，再调用 `maintain_daily_data()` 刷新缓存
3. 看板 API 优先读取缓存（TTL 300s），缓存失效则实时计算
4. `force_refresh=true` 参数可跳过缓存

---

## 六、推荐执行计划

### Phase A — 核心接入（已有数据，3-4h）

| 步骤 | 内容 | 涉及文件 |
|------|------|---------|
| A1 | 移除前端 mock，修改 `themePromotionBoard.js` 接回真实 API | `themePromotionBoard.js` |
| A2 | 新增 `_build_market_sentiment()` 到 service | `theme_promotion_board_service.py` |
| A3 | 新增 `_build_today_hot()`（调用 news_service） | 同上 |
| A4 | 新增 `_build_current_theme()` 格式化 roles→currentTheme | 同上 |
| A5 | 新增 `_build_echelon()` 补全字段（breakCount用连板数，auc用量比） | 同上 |
| A6 | 扩展 `get_dashboard()` 返回完整12个数据块 | 同上 |
| A7 | 前端适配字段名 | 前端4-5个组件 |

### Phase B — 增强数据（3-4h）

| 步骤 | 内容 | 涉及文件 |
|------|------|---------|
| B1 | 新建 `get_fund_flow.py` 封装 `ak.stock_individual_fund_flow_rank()` | 新建 |
| B2 | 新增 `_job_stock_fund_flow_sync` 定时任务 | `scheduler.py` |
| B3 | 新增 `_job_kline_recent_sync` 定时任务 | `scheduler.py` |
| B4 | 新增 `_build_metrics()` 盘口关键指标计算 | `theme_promotion_board_service.py` |

### Phase C — 评分体系（2-3h）

| 步骤 | 内容 | 涉及文件 |
|------|------|---------|
| C1 | 新增 `_calc_promotion_score()` 6维度评分引擎 | `theme_promotion_board_service.py` |
| C2 | 新增 `_build_radar()` / `_build_comparison()` / `_build_suggestion()` | 同上 |

---

## 七、改动文件清单

| # | 文件 | 操作 | 说明 |
|---|------|------|------|
| 1 | `stock_api/services/theme_promotion_board_service.py` | **修改** | 新增8个构建方法 + 扩展 get_dashboard 返回完整数据 |
| 2 | `stock-frontend/src/api/themePromotionBoard.js` | **修改** | 移除 mock，接回真实后端 API |
| 3 | `stock_api/core/scheduler.py` | **修改** | 新增2个定时任务注册 |
| 4 | `stock_api/stock_ai_system/get_fund_flow.py` | **新建** | 封装 ak.stock_individual_fund_flow_rank() |
| 5 | `stock-frontend/src/views/theme-promotion-board/index.vue` | **小改** | 适配字段名 + 错误处理 |
| 6 | `stock_api/api/routes/theme_promotion_board.py` | 不改 | 已有路由无需改动 |
| 7 | `stock-frontend/src/api/mockThemePromotion.js` | **移除引用** | 不再需要mock导入 |
