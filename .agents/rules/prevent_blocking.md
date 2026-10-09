---
trigger: always_on
description: Mandatory non-blocking and concurrency rules for Python FastAPI backend
---

# FastAPI/AsyncIO 事件循环防阻塞开发守则 (Mandatory Rules)

在本项目（`stock_api` 及相关 Python 服务）中编写或修改任何代码时，必须严格遵守以下异步非阻塞规范：

1. **绝对禁令**：
   - 严禁在 `async def` 函数中调用 `time.sleep()`，必须使用 `await asyncio.sleep()`。
   - 严禁在 `async def` 函数中直接调用同步 `requests.get/post`，必须使用 `httpx.AsyncClient`。
   - 严禁在 `async def` 函数中直接调用 `akshare` 或第三方同步爬虫/SDK。

2. **同步库隔离规范**：
   - 当调用 `akshare` 或其他同步外部 I/O 库时，必须使用线程池卸载并设置硬超时：
     ```python
     result = await asyncio.wait_for(
         asyncio.to_thread(sync_func, *args, **kwargs),
         timeout=10.0  # 必须设硬超时
     )
     ```

3. **并发优先原则**：
   - 列表/批量独立 I/O 任务严禁使用 `for item in items: await fetch(item)` 串行执行，必须使用 `await asyncio.gather(*tasks, return_exceptions=True)` 并发化。

4. **缓存削峰**：
   - 高频或大体量外部数据拉取（如全市场个股快照、频繁鉴权查库）必须配备内存 TTL 缓存。

5. **代码提交前验证**：
   - 修改 Python 代码后，运行静态扫描工具验证：
     `python .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api`
