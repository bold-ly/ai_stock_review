# ai_stock 项目约束

## 架构边界

- 本地 FastAPI / Uvicorn 进程共用一个主事件循环。协程内禁止同步网络、休眠、直接调用同步金融 SDK 或阻塞式重计算。外部 HTTP 用 `httpx.AsyncClient` 并设超时，同步工作隔离并限制实际并发。
- 路由负责校验、鉴权、限流与响应契约，Service 编排业务、缓存和降级，数据层处理 SQL 与事务。私有数据按登录用户隔离，缓存命中也要鉴权。日志和响应不得泄露凭据或会话。
- Vue 3 页面消费后端契约。新增普通个股点击复用 `AppLayout.vue` 提供的 `openStockDiagnosis`，保留明确的外链用途。

## 本地环境

| 项目 | 约定 |
| --- | --- |
| Python | `D:\software\anaconda\envs\stock\python.exe` |
| 后端 | [start_api.py](stock_api/start_api.py)，`127.0.0.1:8007`，`UVICORN_RELOAD=False` |
| 前端 | `stock-frontend/` 下 `npm run dev`，Vite 端口 `8080` |
| MySQL | `127.0.0.1:3306 / stock_db`，`asyncmy`，`pool_recycle=1800` |
| 交易时间 | `Asia/Shanghai`，按 A 股交易日历和数据源就绪时间判断 |

修改 `stock_api/` 代码后重启对应的 8007 服务，检查 `GET /health`。另核对业务交易日、覆盖率和降级状态。

## 八条项目红线

1. **单股与小批量**（≤20 股）实时行情走腾讯 `qt.gtimg.cn` 批量接口，禁止触发东财全市场 56 页快照。确需全量的高频链路使用 20～60 秒内存 TTL。
2. **个股资金流**从诊断主请求剥离，独立懒加载。东财 `push2` 单次探测 ≤1.8 秒，断连立即切新浪，最近成功值缓存 60 秒。禁止前台串行重试多个节点。
3. **F10 与脏缓存**。列表禁止批量抓 F10。缓存读写都校验有效性，题材趋势表至少有一条 `rangeDays >= 2`，全零脏表回退最近有效归档。
4. **刷新与发布**。盘前、盘中、盘后各用自己的时间窗。定时刷库强制重算，同键合并回源（singleflight）。先成功提交 DB 再更新或淘汰关联缓存，失败保留上次成功结果。
5. **日线**优先批量查 `stock_kline_daily`。交易日 15:05 起结合源就绪时间核对当日缺口，只增量补缺失尾部，去重回写。停牌或未就绪时退避。
6. **成交量**统一按手入库。展示历史量时同时查 `amount`，调用 `_normalize_stock_kline_volumes(rows)` 处理股与手混用导致的百倍断层。
7. **真实性与双主题**。禁止用模板、估算或行业名冒充市场事实，缺失与真实零值分开。页面和弹窗用 `--dash-*` / `--el-*` 变量适配科技深色与简约浅色，避免 `v-loading` 遮挡轴标签。全局字体统一为 `'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif`（数字配合 `tabular-nums`，详见 [前端交互规范](.agents/skills/stock-dev-standards/references/frontend.md)）。
8. **降级、熔断与容灾**。默认严禁普通 `GET` 触发上游抓取与写库；按源组共享熔断冷却（单次 `429/403` 或连续 2 次失败即冷却，限流优先归因、整轮计数、慢响应禁升频），首屏与翻页共用信号量及总超时预算；多语句事务取消时须 `shield(rollback)`，回滚失败直接丢弃连接；存量脏数据先查询隔离、严禁擅自删库；前端按查询键隔离缓存、部分取消不报成功、失活中断后续批次（详见 [降级、兜底与容灾规范](.agents/skills/stock-dev-standards/references/resilience.md)）。

## 按任务加载 Skill

| 任务 | 入口 |
| --- | --- |
| API、鉴权、数据库、行情、缓存、调度、降级容灾、TDD 与测试、Vue 交互与主题 | [stock-dev-standards](.agents/skills/stock-dev-standards/SKILL.md)，只读相关专题 |
| 异步 I/O、金融 SDK、并发预算、服务假死或探针超时 | [prevent-eventloop-blocking](.agents/skills/prevent-eventloop-blocking/SKILL.md) |
| 用户明确要求发布到 `origin/master` | [sync-master-safely](.agents/skills/sync-master-safely/SKILL.md) |

## 测试驱动开发（TDD）约束

- **核心链路先测后写**：新增或修改核心业务逻辑、数据处理、API、权限、数据库、缓存、异步并发与异常处理，遵循 **Red-Green-Refactor**——开发前明确验收标准与场景，先写失败测试（修 Bug 先写复现测试），再实现最小代码转绿，最后在测试通过前提下重构（细则见 [TDD 与分层测试](.agents/skills/stock-dev-standards/references/tdd-and-testing.md)）。
- **合理例外与实测**：纯视觉样式调整、探索性原型不强制严格 TDD，但须完成构建与页面实测；第三方数据源须独立核验真实数据准确性与可用性；存量历史代码通过渐进补测试治理，禁止无关大重构。
- **测试诚信与验收**：优先复用现有测试框架与目录（`tests/`、`stock-frontend/src/**/__tests__/`），重高风险边界有效性而不盲追覆盖率。严禁弱化断言、删除失败用例、无依据跳过测试或硬编码凑过；必要测试未全过前不得判定验收完成，汇报须包含实际结果、未覆盖场景与遗留风险。

## 交付门禁

在仓库根目录用 PowerShell 执行以下三项，分别确认退出码为 0。扫描须出现 `[SUCCESS] All clear!`，pytest 全部通过，生产构建成功。

```powershell
D:\software\anaconda\envs\stock\python.exe .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api
D:\software\anaconda\envs\stock\python.exe -m pytest tests/
Push-Location stock-frontend
npm run build
Pop-Location
```

改动前端工具函数或页面刷新/状态机逻辑时，在 `stock-frontend/` 下执行对应的 `node --test` 用例（`npm test` 与新增 `.test.mjs`）。例如：

```powershell
node --test src/utils/__tests__/stockUtils.test.mjs src/utils/__tests__/tradingTime.test.mjs
```
