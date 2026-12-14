# 后端接口与数据访问

## 路由与响应

- 由 [main.py](../../../../stock_api/main.py) 核对路由前缀、lifespan 和中间件，再检查路由级与端点级依赖。
- 常规 JSON 业务接口使用 [BaseResponse](../../../../stock_api/models/common.py) 的 `success`、`message`、`data`、`errorCode`。文件导出、流式响应和探针沿用各自契约。
- 校验股票代码、日期、排序枚举、分页与批量上限。保留 FastAPI 鉴权、参数校验与限流状态，避免统一吞成 HTTP 200。
- 业务失败返回稳定错误码与可读消息。内部日志记录调用位置、耗时和脱敏上下文，禁止直接把 `str(e)`、上游响应、令牌、会话标识或连接串返回客户端。
- 复用 [limiter](../../../../stock_api/core/limiter.py)。登录、验证码、高频读和昂贵重算按各自成本限流。公开端点明确允许公开的字段与用途。

## 身份、权益与刷新

依赖集中在 [api/dependencies.py](../../../../stock_api/api/dependencies.py)。

| 场景 | 约束 |
| --- | --- |
| 需登录的读写 | `get_current_user` 校验用户、会话撤销与单点登录 |
| 付费功能 | `require_vip(level)` 使用有效权益，例如 [领涨股路由](../../../../stock_api/api/routes/leader_analysis.py) 要求 VIP 1 |
| 后台操作 | `get_current_admin_user`，跨用户操作走明确的管理入口 |
| 对外强刷 | `resolve_force_refresh`，非管理员的强刷参数降为普通读取，保留原路由的身份要求 |

- [自选股](../../../../stock_api/api/routes/watchlist.py) 等私有资源的用户 ID 取自登录态。查询、统计、更新、删除和导出都在 SQL 中限定归属，批量操作逐项约束。
- 私有缓存键包含用户及影响结果的授权维度。进入缓存前完成权限检查，会话撤销、角色变化或权益到期时更新或失效相关缓存。
- 多 worker 部署明确失效时限。需即时撤销时使用跨进程可见的状态或权限版本，验证不同 worker 上旧令牌、会员降级和导出访问。
- 管理员和调度器发起的强刷仍共享同键任务、并发上限和上游冷却。只有内部调度路径可直接按服务契约发起重算。

## MySQL 生命周期与容量

[db_manager_async.py](../../../../stock_api/stock_ai_system/db_manager_async.py) 通过 `asyncmy` 管理连接池。
`init_async_db` 在应用 lifespan 中初始化。模块导入或单例构造期间提前调用 `get_async_db()` 会在初始化前失败。

- 在执行查询时获取管理器，复用数据层方法或专项 Store。异步 API 不直接使用同步 `db_manager.py`。
- 使用参数化批量 SQL，按参数量和池容量分批。热路径检查索引与执行计划，避免按标的逐行查库。
- 工厂默认 `minsize=5`、`maxsize=50`、`autocommit=True`。以实际启动参数核算容量，多语句原子写显式管理事务与回滚。
- 网络 I/O 放在事务外。归档、预热、补跑共用后台连接预算，扣除各进程前台峰值和会话锁长期持有的连接。
- 后台额度耗尽时分批或延后。并发盘后任务验收时同时测登录、轻量查询及连接池等待，区分 SQL 慢与获取连接慢。
