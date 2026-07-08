# 🚀 AI股票复盘系统 — 性能优化方案

> 分析日期: 2026-07-08
> 分析范围: 全栈（前端30+页面、后端30+服务、30+DB表、28个定时任务）

---

## 一、问题诊断总览

经过对全系统数据链路的完整排查，识别出 **4大类、14个具体性能瓶颈**：

| 类别 | 问题数 | 影响范围 | 严重程度 |
|------|--------|---------|---------|
| 缓存命中缺陷 | 4 | 板块资金流向、涨停明细、题材趋势 | 🔴 高 |
| 前端加载策略 | 3 | 首页Dashboard、板块资金流向 | 🔴 高 |
| 调度器效率 | 3 | 服务端资源、API调用量 | 🟡 中 |
| 事件循环阻塞 | 4 | 上证指数、情绪服务 | 🟡 中 |

---

## 二、14个具体瓶颈详情

### 🔴 瓶颈1：`get_sectors()` 优先级顺序导致每次请求浪费2次DB查询
- **位置**: `hot_sectors_service.py:55-96`
- **现状**: 优先读 `hot_sectors` 表 → `hot_sectors`(通用) → 最后才读 `concept_board_daily`
- **问题**: 调度器 `_job_concept_board_realtime` 每3分钟写入的是 `concept_board_daily` 表，但 `get_sectors()` 前两级查的是 `hot_sectors` 表——这个表里已经没有新数据了。所以前两级查询永远是空，白白浪费2次DB往返。
- **影响**: 每次 `/analysis` 请求多 2 次 DB 查询（~50-100ms）

### 🔴 瓶颈2：`get_board_stocks()` 完全无缓存
- **位置**: `hot_sectors_service.py:293`
- **现状**: 每次用户点开板块展开成分股，直接调用东方财富API `fetch_board_constituent_stocks()`
- **问题**: 调度器完全没有预缓存成分股数据，每个板块展开都是一次实时HTTP请求
- **影响**: 用户每点一个板块展开 → 等待15秒超时或成功

### 🔴 瓶颈3：情绪接口涨跌停明细永远调用AKShare实时API
- **位置**: `sentiment.py:151-268` (limit-up/limit-down/timeseries 三个端点)
- **现状**: 这三个端点各自直接调用 `ak.stock_zt_pool_em()` / `ak.stock_zt_pool_dtgc_em()` 等AKShare函数
- **问题**: `limit_up_stocks` 表已被 `job_hot_sector_growth` 每5分钟写入，但这三个端点完全绕过DB
- **影响**: 每次请求都是3-5秒的AKShare API等待

### 🔴 瓶颈4：Dashboard首页8个卡片全部发起实时API（竞速模式）
- **位置**: `DataSourceMixin.js:35-98` + 8个Dashboard卡片组件
- **现状**: `fetchWithFallback` 同时启动实时API和DB API，谁先返回用谁
- **问题**: 就算DB返回了数据(50-200ms)，实时API请求仍在服务端继续执行，**纯属浪费服务端资源**。8个卡片 × 2个API = 最多同时16个HTTP请求打到服务端
- **影响**: 每次首页加载产生大量无效服务端负载

### 🔴 瓶颈5：板块资金流向页面深度串行加载
- **位置**: `CapitalSectorFlow.vue:1108-1228`
- **现状**: `bootstrapPage()` → `getSectorDates()` → 等返回 → `loadPageData()` + `loadLimitFlowData()`
- **问题**: `loadPageData` 内部又是 `ensureSectorSnapshots(先getHotSectors再getHotSectorsTrend)` → 然后 `loadLimitGroups`。整个链路串行了4-5步
- **影响**: 页面首屏加载需要 4-5 个串行等待，即使每个步骤只需200ms，总延迟也达到1秒+

### 🟡 瓶颈6：`get_sectors()` 的 `_enrich_limit_up_counts` 每次都调AKShare
- **位置**: `hot_sectors_service.py:348`
- **现状**: 补充涨停家数时调用 `get_ztgc_today()` (AKShare)
- **问题**: 涨停池数据已在 `limit_up_stocks` 表中有缓存，但这里每次从AKShare重新拉取
- **影响**: 每次 `/analysis` 请求额外增加 2-5秒

### 🟡 瓶颈7：调度器重复任务
- **位置**: `scheduler.py`
- **现状**: `_job_concept_board_realtime`(3min) 和 `theme_and_sectors_refresh`(5min) 都调用 `trigger_analysis()` → `get_concept_board_realtime(save_to_db=True)`
- **问题**: 两者都拉取 `fetch_board_multi_day()` + `fetch_all_boards_leader_laggard()`，每隔一段时间就会重叠
- **影响**: 每小时可能出现 2-3 次重复API调用

### 🟡 瓶颈8：6个定时任务无视非交易时段
- **位置**: `scheduler.py`
- **任务**: `news_fetch`, `news_cycle_classify`, `limit_board_effect_refresh`, `promotion_trend_refresh`, `job_market_increase_aggregate`, `job_anomaly_monitor_aggregate`
- **问题**: 这些任务没有 `_is_trading_time()` 守卫，在周末/凌晨也在空跑
- `job_market_increase_aggregate` 每次迭代检查 192 个缓存(32天×3窗口×2子标签)，每10分钟一次，周日凌晨3点也在跑
- **影响**: 非交易时段浪费CPU和API调用配额

### 🟡 瓶颈9：主题趋势多个端点完全无缓存
- **位置**: `theme_trend_service.py`
- **方法**: `get_line_data()`(line 163), `get_stocks_data()`(line 374), `get_available_sectors()`(line 462)
- **问题**: 三个方法永远直接调用东方财富API
- **影响**: 题材趋势页面的折线图、股票明细、板块下拉框每次访问都触发实时API

### 🟡 瓶颈10：`index_hot_money_service` 缓存逻辑颠倒
- **位置**: `index_hot_money_service.py:73`
- **现状**: `get_market_increase_data()` **先调实时API**，API失败才回退DB缓存
- **问题**: 与其他所有服务相反——其他服务都是先DB再API
- **影响**: 市场总涨幅页面每次请求必定触发实时API

### 🟡 瓶颈11：同步AKShare调用阻塞async事件循环
- **位置**: `sh_index_service.py:97,548,805` + `sentiment_service.py:76`
- **现状**: `ak.stock_zh_index_daily_tx()`, `ak.stock_zt_pool_em()`, `ak.stock_zh_index_spot_sina()` 等同步函数直接在async上下文中调用
- **问题**: 没有用 `asyncio.to_thread()` 包装，会阻塞整个事件循环
- **影响**: DB缓存miss时，整个FastAPI进程卡住3-10秒

### 🟡 瓶颈12：DataSourceMixin竞速超时配置不合理
- **位置**: `DataSourceMixin.js:37-38`
- **现状**: 实时API和DB API的竞速超时都是 `15000ms`
- **问题**: 实时API的axios超时是 **900000ms (15分钟)**！即使竞速15秒超时，服务端仍在处理这个请求
- **影响**: 服务端资源被长时间无效占用

### 🟡 瓶颈13：内存TTL缓存30秒偏短
- **位置**: `cache_utils.py:8` + 6个service的 `dashboard_cache.set(key, val, ttl_seconds=30)`
- **现状**: 定时器每1分钟写入DB，但内存缓存30秒就过期
- **问题**: 30-60秒窗口内每次请求都要读DB。延长到60秒可以消除一半的DB查询
- **影响**: DB查询量可减少约50%

### 🟡 瓶颈14：`popularity_service._fetch_realtime` 的人工延迟
- **位置**: `popularity_service.py:91`
- **现状**: `await asyncio.sleep(random.uniform(0.3, 0.8))` 在两个API调用之间
- **问题**: 每次人气排行刷新都被强制等待0.3-0.8秒
- **影响**: 无意义的延迟，应移除或用更合理的节流替代

---

## 三、优化方案（分三阶段执行）

### 📍 Phase 1：快速止血（预计2-3小时）

这4个修复可以立即解决80%的"慢"和"超时"问题：

| # | 修复 | 文件 | 改动量 | 预期效果 |
|---|------|------|--------|---------|
| 1.1 | **修正`get_sectors()`优先级** — 把 `concept_board_daily` 提到第一优先级 | `hot_sectors_service.py` | ~10行 | 每次/analysis请求减少2次无用DB查询 |
| 1.2 | **延长内存TTL** — 30s → 120s | `cache_utils.py` + 6个service的 `set()` 调用 | ~6行 | DB查询量减少50-75% |
| 1.3 | **修复DataSourceMixin** — 改为"先DB后实时"而非"竞速" | `DataSourceMixin.js` | ~30行 | 首页加载不再触发16个实时API |
| 1.4 | **降低前端API超时** — 实时API: 15min→60s, DB API: 30s→15s | 7个api/*.js文件 | ~10行 | 防止无效等待耗尽连接池 |
| 1.5 | **给6个always-on定时任务加交易时段守卫** | `scheduler.py` | ~6行 | 非交易时段停止无效API调用 |
| 1.6 | **移除popularity人工延迟** | `popularity_service.py` | ~2行 | 每次人气刷新快0.5秒 |

### 📍 Phase 2：补齐缓存（预计4-6小时）

这些修复让更多页面走DB缓存，而非实时API：

| # | 修复 | 文件 | 改动量 | 预期效果 |
|---|------|------|--------|---------|
| 2.1 | **涨停明细端点改读DB** — limit-up/limit-down/timeseries优先读 `limit_up_stocks` 表 | `sentiment.py` + `sentiment_service.py` | ~40行 | 涨停明细从3-5秒降到50ms |
| 2.2 | **`get_sectors()` 涨停家数改从DB读取** — 从 `limit_up_stocks` 表聚合而非调AKShare | `hot_sectors_service.py:_enrich_limit_up_counts` | ~30行 | /analysis请求减少2-5秒 |
| 2.3 | **板块成分股缓存** — 调度器新增任务定期拉取热点板块成分股存入新表 | `scheduler.py` + `db_manager_async.py` + `hot_sectors_service.py` | ~60行 | 板块展开从15秒降到50ms |
| 2.4 | **题材趋势端点加缓存** — `get_line_data`/`get_stocks_data`/`get_available_sectors` 加DB缓存 | `theme_trend_service.py` | ~50行 | 题材趋势页从10秒降到200ms |
| 2.5 | **修正 `index_hot_money_service` 倒置逻辑** — 改为DB优先 | `index_hot_money_service.py:73` | ~20行 | 市场总涨幅不再每次调实时API |
| 2.6 | **合并两个重复的调度器任务** — 去掉 `theme_and_sectors_refresh` 中的 `trigger_analysis()` | `scheduler.py` | ~15行 | 消除重复的fetch_board_multi_day调用 |

### 📍 Phase 3：架构加固（预计4-8小时）

这些修复消除深度性能隐患，提升系统稳定性：

| # | 修复 | 文件 | 改动量 | 预期效果 |
|---|------|------|--------|---------|
| 3.1 | **AKShare同步调用包装** — 4处同步调用加上 `asyncio.to_thread()` | `sh_index_service.py` + `sentiment_service.py` | ~12行 | 消除事件循环阻塞 |
| 3.2 | **板块资金流向页面并行化** — `ensureSectorSnapshots` 内的 baseDate 和 trend 改为并行 | `CapitalSectorFlow.vue` | ~20行 | 页面加载时间减半 |
| 3.3 | **Dashboard卡片改为先DB后按需刷新** — 首页加载全部走DB，后台静默更新 | `Dashboard.vue` + 8个卡片组件 | ~80行 | 首页首屏从5-15秒降到<1秒 |
| 3.4 | **ThemeTrend页面并行化** — `getSectors` 与 scatter+table 并行加载 | `ThemeTrend.vue` | ~10行 | 节省1个串行步骤 |

---

## 四、预期优化效果

| 指标 | 优化前 | Phase 1 后 | Phase 1+2 后 | 全部完成后 |
|------|--------|-----------|-------------|-----------|
| 首页Dashboard首屏 | 5-15秒 | 1-3秒 | <1秒 | <500ms |
| 板块资金流向首屏 | 3-10秒 | 1-3秒 | <1秒 | <500ms |
| 涨停明细查询 | 3-5秒 | 3-5秒 | <50ms | <50ms |
| 题材趋势页面 | 5-15秒 | 3-10秒 | <500ms | <300ms |
| 板块成分股展开 | 2-15秒 | 2-15秒 | <50ms | <50ms |
| 非交易时段CPU/API | 高(24/7) | 极低 | 极低 | 极低 |
| 事件循环阻塞风险 | 中 | 中 | 中 | 低 |
| 每日东方财富API调用量 | ~15,000+ | ~8,000 | ~3,000 | ~2,000 |

---

## 五、风险与注意事项

1. **Phase 1.3（改DataSourceMixin竞速为串行）** — 有争议，需确认：当前竞速模式的优势是"DB快就秒出，实时快也秒出"。改为"先DB后实时"后，如果DB是空的（首次启动），等待时间会更长。建议改为：先DB，如果DB有数据立即返回同时后台异步更新；如果DB空则实时拉取。

2. **Phase 2.3（板块成分股缓存）** — 需要确认：板块成分股数据量大（500板块 × 每板块N只股票），需要评估存储成本。建议只缓存TOP100热点板块。

3. **Phase 3.3（Dashboard全走DB）** — 需要确认：这意味着交易时段内数据最多有1分钟延迟（高频调度器间隔）。是否符合业务需求？

---

## 六、建议执行顺序

```
Phase 1.1 + 1.2 + 1.4 + 1.5 + 1.6  ← 立即执行，最低风险
    ↓
Phase 1.3                              ← 需确认方案
    ↓
Phase 2.1 + 2.2 + 2.5 + 2.6          ← 核心缓存修复
    ↓
Phase 2.3 + 2.4                        ← 新缓存表需要评估
    ↓
Phase 3.1 + 3.2 + 3.4                  ← 架构加固
    ↓
Phase 3.3                              ← 需确认方案
```

---

> ⚠️ **请确认以下问题后，我开始执行：**
>
> 1. Phase 1.3 你倾向于哪种方案？
>    - A) 先DB → DB有数据直接返回+后台静默更新（推荐）
>    - B) 保持竞速但降低实时API优先级
>    - C) 全部走DB（舍弃实时数据，等定时器刷新）
>
> 2. Phase 3.3 Dashboard全走DB你能接受1分钟数据延迟吗？
>
> 3. 是否同意 Phase 1.1-1.2-1.4-1.5-1.6 先执行（无争议的快速修复）？
