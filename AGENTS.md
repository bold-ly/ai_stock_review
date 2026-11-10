# ai_stock Project Guidelines & Knowledge Base

## 1. 核心开发守则：防止主事件循环阻塞与服务假死 (Non-Blocking EventLoop Standard)

本项目后端（`stock_api`）基于 FastAPI + Uvicorn 单线程事件循环架构。任何在 `async def` 协程中的同步阻塞调用都会直接导致整个后端服务假死、监控探针超时报警以及前台 API 报 504 错误。

### 核心铁律：
1. **严禁同步休眠与同步网络请求**：
   - 严禁在 `async def` 中调用 `time.sleep()`，必须使用 `await asyncio.sleep()`。
   - 严禁在 `async def` 中调用同步 `requests.get/post`，必须使用 `httpx.AsyncClient`。
   - 严禁在 `async def` 中直接调用 `akshare` 或同步金融 SDK。
2. **三方同步库标准封装**：
   - 所有同步网络/爬虫操作必须使用 `await asyncio.wait_for(asyncio.to_thread(func, *args), timeout=N)` 隔离到操作系统线程池，并设置硬超时。
3. **列表 I/O 并发化**：
   - 遍历列表查询或请求时，严禁使用 `for ... await` 串行累加，必须使用 `await asyncio.gather(*tasks, return_exceptions=True)`。
4. **高频外部数据内存缓存**：
   - 东方财富全市场快照、全量个股列表等重型外部接口必须加装内存 TTL 缓存（20s~60s）。

### 相关 Skill 与自动化工具：
- **项目全栈工程与架构规范 Skill**：`.agents/skills/stock-dev-standards/`（包含分层架构、响应规范、异步数据库、鉴权限流、缓存与定时任务）
- **事件循环防阻塞专用 Skill**：`.agents/skills/prevent-eventloop-blocking/`（包含完整规范与正反面对照表）
- **复盘报告**：`docs/后端服务周期性假死与同步阻塞全量修复总结报告.md`
- **静态扫描工具**：
  ```bash
  python .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api
  ```
