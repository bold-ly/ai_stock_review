# 行情、缓存与交易日调度

## 证券标识与数据源

先区分个股、指数和板块。保留六位个股代码的前导零，按目标接口转换市场标识。

| 用途 | 北交所示例 | 实现入口 |
| --- | --- | --- |
| 腾讯行情 | `bj920113` | [自选股](../../../../stock_api/services/watchlist_service.py) 的 `_to_tx_symbol`、[行业](../../../../stock_api/services/industry_panorama_service.py) 的 `_qt_symbol` |
| 东财 secid | `0.920113` | `_to_em_secid`、[原生适配器](../../../../stock_api/stock_ai_system/eastmoney_api.py) 的 `_get_secid` |
| 东财 F10 | `920113.BJ` | 同一适配器的 `_code_to_f10_market` |
| 东财个股链接 | `bj920113.html` | [stockUtils.js](../../../../stock-frontend/src/utils/stockUtils.js) 的 `getEastMoneyUrl` |

- 当前相关行情分支按 `4`、`8`、`92` 前缀识别北交所，覆盖 `920xxx`。不能把所有 `9` 开头的股票归为同一市场。沪市 B 股 `900901` 的腾讯代码为 `sh900901`，东财 secid 为 `1.900901`。
- 修改号段时交叉检查 [QMT 行情](../../../../stock_api/services/qmt_service.py)、[指数服务中的个股映射](../../../../stock_api/services/sh_index_service.py) 和前端工具测试。
- 个股诊断走 `_fetch_tencent_batch_quotes(..., include_fund_flow=False)`。资金流用 [独立路由](../../../../stock_api/api/routes/stock_diagnosis.py) `/api/v1/stock/{code}/fund-flow`，新浪兜底接口为 `MoneyFlow.ssi_ssfx_flzjtj`。
- 行业概览可从同花顺行业榜核对。行业指数、板块资金榜、抽样成分股资金合计的口径不同，前端分别标明来源、覆盖范围与时间。
- 调研可用开源封装及官方公开 API、页面、公告和下载文件。按平台允许的方式低频验证，遇限流或断连按预算退避。记录原始发布方、访问条件、更新时间、整榜覆盖与跨时段稳定性。

## 数据真实性与日线

- 关键字段保留交易日、采样时间、来源、单位和统计范围。多源时间差超出业务容忍范围时标注延迟或部分覆盖。
- 区分真实零、合法空集、未采集与来源失败。无法核实的原因或题材留空或标明限制，派生指标说明算法与样本范围。
- 个股历史收益、波动率与 K 线先批量查本地日线。按股票和交易日核对末端日期，单看行数会漏掉最新交易日。
- 补拉时匹配复权口径、按标的和日期去重，入库前统一成交量单位。读取时对照 [工作台](../../../../stock_api/services/stock_workbench_service.py) 与 [日线归一化](../../../../stock_api/services/sh_index_service.py)。
- [题材趋势](../../../../stock_api/services/theme_trend_service.py) 的 `_is_valid_cache_rows` 区分不同数据类型。表格无有效区间时跳过脏记录，使用 `get_latest_theme_trend_cache` 查找有效归档。

## 缓存与发布

- 键覆盖影响结果的交易日、市场、标的、分类、周期、复权和筛选条件。高基数缓存限制容量并清理过期键，区分正常 TTL 与允许的旧值期限。
- 同键普通与强制刷新共享在途重算。单个请求取消不影响其他等待者，成功或失败都清理任务引用。失败不覆盖上次成功结果。
- 校验日期、字段、覆盖率后提交。要求完整的多批次快照先写待发布版本，分区齐全后再原子切换。用版本或采样时间防止旧请求回填。
- `dashboard_cache` 和服务内缓存位于单进程。按精确键或模块前缀失效，多 worker 需即时一致时使用共享状态或同步失效。
- 降级返回标注实际数据日、更新时间或状态。普通读取、强刷、空响应和写库失败分别验证，不能从其中一个路径推断其他路径。

### 行业全景

[行业服务](../../../../stock_api/services/industry_panorama_service.py) 的 `_remaining_cache_ttl` 同时约束 `overview_v3` 和 `detail_v4:{sector_name}`。

- 工作日 09:25～15:10（含该分钟）按 `updatedAt` 判断 60 秒时效，DB 命中回填内存只给剩余寿命。
- 15:10 之后要求当日 15:05 起生成的收盘快照。周末与盘前分支直接给 1800 秒，这一判断不能识别法定休市。
- 普通读取可持有旧快照用于回源失败降级。`force_refresh=True` 跳过预读，验收时单独检查上游异常后的可用性。

### 领涨股分析

- [采集任务](../../../../stock_api/services/leader_analysis_jobs.py) 按交易日历和时间窗采集，源失败触发冷却。使用进程锁和 [Store](../../../../stock_api/services/leader_analysis_store.py) 的 MySQL 会话锁协调多个任务。
- `leader_analysis_snapshots` 主键为 `(dataset, trade_date)`，按数据集发布，`as_of` 和 `is_final` 防止旧样本或盘中值覆盖收盘版本。
- 成功发布后由 [服务](../../../../stock_api/services/leader_analysis_service.py) 的 `invalidate` 变更版本并清缓存。整轮无成功发布时保留原缓存。

## 调度与补跑

- [trading_utils.is_trading_day](../../../../stock_api/stock_ai_system/trading_utils.py) 只排除周末。`_is_extended_hours` 只筛时段。日历不可用时沿用最近确认归档并记录原因，确认交易日后再补跑。
- [调度器](../../../../stock_api/core/scheduler.py) 使用稳定任务 ID。周期任务通常设 `max_instances=1`、`coalesce=True`，按数据有效期配置 `misfire_grace_time`。
- 盘中考虑午休，盘后避免复用已关闭的 `_is_trading_time`。领涨股当前盘中每 5 分钟采集，15:20 收盘归档，15:35 补缺。不同模块以各自上游产出为准。
- 调用带缓存的查询服务刷库时传 `force_refresh=True`。独立采集任务按目标日期和数据集幂等发布。多进程使用唯一调度实例或跨进程互斥。
- 启动预热、用户回源与补跑共享业务键和源预算，允许时错峰并加入抖动。限制批量、总时长与重试，记录任务名、目标日期、耗时和成功条数。
