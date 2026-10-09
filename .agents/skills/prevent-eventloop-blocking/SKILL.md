---
name: prevent-eventloop-blocking
description: >-
  Use this skill whenever developing, modifying, reviewing, or debugging backend code in stock_api,
  FastAPI route handlers, APScheduler jobs, financial crawlers, or service layers. Enforces non-blocking asyncio patterns,
  prevents event loop freezing (504 timeout / health check failure / server hang), provides thread offloading with hard timeouts,
  and includes an AST-based static blocking scanner tool.
---

# 防止主事件循环阻塞与服务假死规范 (EventLoop Non-Blocking Skill)

> **历史教训**：系统曾因在 `async def` 协程中直接调用同步网络请求（如华尔街见闻、东方财富爬虫）和 `time.sleep`，导致 Uvicorn 主事件循环被冻结 90~180 秒，前台所有 API 挂起（504/Pending），监控探针频繁报警。
> 详见历史复盘报告：[root_cause_and_fixes.md](./references/root_cause_and_fixes.md)

---

## 1. 核心理论根因 (Why Blocking Kills FastAPI)

FastAPI + Uvicorn 底层基于 Python 的 **单主线程 asyncio 事件循环 (Event Loop)**：
- 所有的 `async def` 路由处理函数、APScheduler 后台调度任务、WebSocket 协程都在**同一个主线程事件循环**中排队执行。
- **致命约束**：如果任何协程内部执行了**同步阻塞操作**（同步网络 I/O、同步 sleep、耗时同步爬虫、同步大文件处理），主线程 CPU 将被该任务完全独占，**整个事件循环瞬间被冻结**。
- **级联雪崩**：冻结期间，所有到达的请求（包括基础探针 `GET /health`、用户鉴权、页面加载）在操作系统内核 socket 队列中积压排队，直至超时报警或网关 504。

---

## 2. 四大核心铁律 (The Golden Rules)

### 铁律 ①：绝对严禁在 `async def` 协程内调用同步阻塞方法
- ❌ **严禁 `time.sleep()`**：必须使用 `await asyncio.sleep()`。
- ❌ **严禁同步 `requests.get/post`**：必须使用 `httpx.AsyncClient`，或者通过 `asyncio.to_thread` 卸载。
- ❌ **严禁直接调用 `akshare` 或同步金融 SDK**：`akshare` 底层基于同步 `requests`，必须使用线程池隔离与硬超时保护。

### 铁律 ②：三方同步库标准封装范式（线程池隔离 + 硬超时）
当必须调用同步爬虫或第三方无异步接口的库时，**必须且只能**使用如下范式：

```python
import asyncio

# 必须包裹 asyncio.to_thread 并设定 asyncio.wait_for 硬超时熔断
try:
    result = await asyncio.wait_for(
        asyncio.to_thread(sync_blocking_crawler_func, arg1, arg2),
        timeout=10.0  # 根据接口特性设置硬超时，绝不允许无休止挂起
    )
except asyncio.TimeoutError:
    logger.warning("Crawler timed out after 10s, fallback to cache or empty")
    result = fallback_value
except Exception as e:
    logger.error(f"Crawler error: {e}")
    result = fallback_value
```

### 铁律 ③：列表 I/O 严禁串行 `await`，必须采用 `asyncio.gather` 并发化
- ❌ **反模式（串行累加耗时）**：
  ```python
  # 若单次查询 50ms，10个就是 500ms，20个就是 1 秒
  results = []
  for code in stock_codes:
      res = await fetch_stock_data(code)
      results.append(res)
  ```
- ✅ **推荐范式（并发单轮发起，耗时仅取决于最慢的单个请求）**：
  ```python
  tasks = [fetch_stock_data(code) for code in stock_codes]
  results = await asyncio.gather(*tasks, return_exceptions=True)
  ```

### 铁律 ④：高频/重型外部网络数据必须配备内存 TTL 缓存
- 凡涉及全市场 5000+ 只股票快照拉取、东财 56 页分页爬取、或极高频的用户鉴权查库，**严禁裸穿网络或数据库**。
- 必须加装短时（20s~60s）内存 TTL 缓存（如 `cachetools.TTLCache` 或模块内全局时间戳缓存），消除突发网络风暴与排队。

---

## 3. 典型代码正反面对比速查表

| 场景 | ❌ 错误写法（会冻结服务） | ✅ 正确写法（非阻塞安全） |
| :--- | :--- | :--- |
| **协程休眠** | `time.sleep(1)` | `await asyncio.sleep(1)` |
| **外部 HTTP 请求** | `resp = requests.get(url, timeout=30)` | `async with httpx.AsyncClient(timeout=5.0) as client:`<br>&nbsp;&nbsp;&nbsp;&nbsp;`resp = await client.get(url)` |
| **AKShare 爬虫** | `df = ak.stock_info_a_code_name()` | `df = await asyncio.wait_for(asyncio.to_thread(ak.stock_info_a_code_name), timeout=15.0)` |
| **多指数/多板块刷新** | `for idx in indices:`<br>&nbsp;&nbsp;&nbsp;&nbsp;`await refresh(idx)` | `await asyncio.gather(*[refresh(idx) for idx in indices], return_exceptions=True)` |
| **数据库历史多日查询** | `for date in date_list:`<br>&nbsp;&nbsp;&nbsp;&nbsp;`await query_db(date)` | `await asyncio.gather(*[query_db(d) for d in date_list])` |
| **定时任务防重入** | 在长耗时任务结束后才更新 `last_run` | 进入定时任务首行**立即预占** `last_run = now`，防止同周期内重入雪崩 |

---

## 4. 自动化静态扫描与验证 (Automated Check)

在完成代码编写或提交审查前，可运行本 Skill 自带的 AST 静态扫描脚本，自动排查是否有直接阻塞调用：

### 执行扫描命令：
```bash
# 扫描整个 stock_api 目录
python .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api

# 扫描指定文件
python .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api/services/qmt_market_service.py
```

### 扫描器会重点拦截：
1. `async def` 内部的 `time.sleep()` 调用（[FATAL] 级别，直接拒绝）
2. `async def` 内部直接调用 `requests.*`（[FATAL] 级别）
3. `async def` 内部直接调用 `ak.*` 或 `akshare.*`（[FATAL] 级别）
4. `async def` 内部的 `for ... await` 串行慢操作（[WARN] 提示评估 gather）

---

## 5. 开发检查清单 (PR Pre-flight Checklist)

在修改或新增 Python 异步代码时，逐项确认：
- [ ] 1. 新引入的代码中没有使用 `time.sleep`，如需休眠均使用 `await asyncio.sleep`；
- [ ] 2. 所有外网 HTTP 请求均使用 `httpx.AsyncClient`，且必须设置显式超时（一般 $\le 5$ 秒）；
- [ ] 3. 所有三方同步库（如 AKShare、TA-Lib、同步文件 I/O）均已放入 `asyncio.to_thread` 并包裹 `asyncio.wait_for` 超时；
- [ ] 4. 多个无依赖的 await 操作使用了 `asyncio.gather` 并行执行；
- [ ] 5. 定时调度任务（Scheduler）中长耗时方法有并发隔离与异常熔断保护；
- [ ] 6. 运行了 `check_blocking_calls.py` 扫描器，结果为 `[SUCCESS] All clear!`。
