---
name: prevent-eventloop-blocking
description: >-
  在 ai_stock 新增或审查异步外部 I/O、同步金融 SDK、爬虫、线程池、批量并发或高频任务时使用。
  排查 504、全站 Pending、探针超时、任务堆积与取消后资源不释放时使用。
---

# 事件循环与并发预算

本地 API、调度协程与探针共享主事件循环。检查从协程到实际 I/O 的调用链，包括普通 `def` 包装的同步调用。
遇到线上症状时读 [故障定位与复盘索引](references/root_cause_and_fixes.md)。

## 选择执行方式

| 工作 | 执行边界 |
| --- | --- |
| 休眠、重试、限速 | `await asyncio.sleep(...)`，重试计入总预算 |
| 外部 HTTP | 复用生命周期明确的 `httpx.AsyncClient`，行情直连用 `trust_env=False`，设置连接、读写、池等待超时 |
| AKShare 等同步 SDK | 低频可用 `await asyncio.wait_for(asyncio.to_thread(fn, ...), timeout=budget)`，传入函数本身，另设 SDK/socket 超时 |
| 高频或易挂起的同步源 | 在提交前按源限制在途与排队数量，隔离关键前台任务。底层无法限时时移出前台，必要时用可终止的进程 |
| 大文件、哈希、大型 DataFrame 或序列化 | 依据实际阻塞时间选择分批、线程、进程或预计算，检查结果合并阶段是否回到主循环执行重计算 |

## 超时后仍要计入资源占用

- 在请求总预算内分配排队、查库、主源、重试和兜底时间。上游已限流或剩余时间不足时直接降级。
- `wait_for` 限制等待，已运行的同步线程可能继续工作。并发名额由底层工作实际结束时释放，避免在等待者的 `finally` 中提前归还。
- 区分包装协程取消和工作线程完成。跟踪真实工作句柄，旧任务仍占线程时不要再为同键重复提交。
- 多进程部署按所有进程合计的源配额、连接池和线程容量核算上限。后台任务需为登录、探针和轻量查询保留余量。

## 批量与取消

- 优先批量 SDK、批量 SQL。独立 I/O 可分批或限并发执行，`gather(..., return_exceptions=True)` 需逐项处理异常。
- 分页依赖、源端限速、事务顺序允许串行。领涨股资金榜有主动间隔和冷却，见 [采集任务](../../../stock_api/services/leader_analysis_jobs.py)。
- 同键共享任务保留强引用，单个等待者取消时保护其他等待者，结束或失败后清理。参考 [LeaderAnalysisService.cached](../../../stock_api/services/leader_analysis_service.py) 的 `shield` 与版本校验。
- 区分可用的部分结果、合法空集与来源失败。超时不得将空表或全零结果发布为最新有效快照。

## 静态扫描与运行验证

全量命令见 [交付门禁](../../../AGENTS.md)。[扫描脚本](scripts/check_blocking_calls.py) 也接受单个文件或多个目标路径。

- 扫描器按 AST 中的调用名检查协程内直接使用的 `time.sleep`、`requests.*`、`ak.*` / `akshare.*` 和 `urllib.request.*`。
- 退出码只取决于 `FATAL`。`for ... await` 的 `WARN` 当前不打印，解析错误不计为致命，缺失路径会跳过。先确认扫描目标存在。
- 别名、跨函数同步调用、提交前已执行的阻塞表达式、CPU 热点与资源饱和都可能漏检。
- 涉及高频链路时，模拟慢源、部分失败和取消，并行测 `GET /health` 与无关轻量查询。记录排队时间、实际在途峰值、超时与降级次数，确认恢复后没有遗留任务或旧版本回填。
