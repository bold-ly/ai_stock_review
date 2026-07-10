# 后端数据库连接纯异步化重构 — 可行性评估

> 评估日期: 2026-07-08
> 当前状态: db_manager.py (同步) + db_manager_async.py (异步) 并存

---

## 一、当前同步DB调用全景

```
项目同步DB调用分布:

┌─────────────────────────────────────────────────────────┐
│  ✅ 已异步化 (80%)                                      │
│  main.py · scheduler.py · 25+ services via get_async_db │
├─────────────────────────────────────────────────────────┤
│  ⚠️ 桥接模式 (15%)                                     │
│  服务层同步方法 → route 用 asyncio.to_thread 包装        │
│  · theme_echelon_service (get_stats/get_list)           │
│  · stock_ai_system/get_*.py (7个数据拉取脚本)           │
├─────────────────────────────────────────────────────────┤
│  🔒 必须保持同步 (3%)                                   │
│  · sentiment_service 后台采样线程 (_sample_loop)        │
│  · 不可改造：采样器在独立 daemon 线程中运行              │
├─────────────────────────────────────────────────────────┤
│  🗑️ 死代码 (2%)                                        │
│  · fund_direction_service.db_manager (创建但从未使用)    │
│  · lhb_yyb_service.db_manager (创建但实际调_async函数)   │
│  · get_lhb_data.py main() (测试入口)                    │
├─────────────────────────────────────────────────────────┤
│  📦 独立工具                                            │
│  · fix_db.py · test_sample.py (一次性运维脚本)          │
└─────────────────────────────────────────────────────────┘
```

---

## 二、逐项分析

### 2.1 数据拉取脚本 (stock_ai_system/get_*.py)

| 文件 | 同步DB调用次数 | 主要用途 | 调用方式 |
|------|:---:|------|------|
| `get_sentiment_data.py` | 7 | 情绪数据拉取+存入DB | `asyncio.to_thread(get_market_sentiment)` |
| `get_market_distribution.py` | 3 | 涨跌分布拉取+存入DB | `asyncio.to_thread(get_market_distribution)` |
| `get_market_volume.py` | 2 | 成交额拉取+存入DB | `asyncio.to_thread(analyze_market_volume)` |
| `get_limit_board_data.py` | 4 | 涨停板拉取+存入DB | `asyncio.to_thread(get_limit_board_statistics)` |
| `get_hot_sectors.py` | 2 | 热点板块拉取 | 旧版trigger_analysis路径 |
| `get_intraday_data.py` | 3 | 分时数据拉取+存入DB | `asyncio.to_thread(get_intraday_data_with_fallback)` |
| `get_north_flow.py` | 2 | 北向资金拉取+存入DB | `asyncio.to_thread` |

**分析**：
这些脚本的同步DB操作与AKShare调用紧密耦合。AKShare本身是同步库，所以整条链路"拉取外部数据→处理→存入DB"本来就在线程池中执行。将其中DB部分改为async需要拆分成"async DB操作"和"sync AKShare操作"两段，反而增加复杂度且无实际收益（线程池已经隔离了事件循环）。

**结论**：⭐ **不建议改造**。当前 `asyncio.to_thread` 桥接方案是最优解。

---

### 2.2 theme_echelon_service.py

| 方法 | 同步性 | DB操作 |
|------|:---:|------|
| `get_stats()` | sync | `_get_zt_pool_from_db()` → mysql.connector |
| `get_list()` | sync | `_get_today_zt_pool()` → DB读 + AKShare |
| `_save_zt_pool_to_db()` | sync | mysql.connector INSERT |
| `_get_zt_pool_from_db()` | sync | mysql.connector SELECT |

**调用链**：
```
route /stats → asyncio.to_thread(service.get_stats)
route /list  → asyncio.to_thread(service.get_list, ...)
```

这两个方法是整个类中唯一被外部调用的公共方法，它们内部调用了AKShare (`ak.stock_zt_pool_em`)，所以天然需要在线程中运行。

**分析**：
改造需要拆成两步：
1. 异步DB操作（读zt_pool表）→ 可在事件循环中完成
2. 同步AKShare操作 → 仍需线程池
结果：一次请求 = 异步DB查 + 线程池AKShare + 异步DB写 = 3段式，比现在的"一次to_thread全包"更复杂。

**结论**：⭐ **不建议改造**。当前 `asyncio.to_thread` 是合理的。

---

### 2.3 后台采样线程 (sentiment_service._sample_loop)

```python
def _sample_loop():
    """采样循环 — 纯同步，使用独立的 DatabaseManager (mysql.connector)"""
    from stock_ai_system.db_manager import DatabaseManager as SyncDB
    sync_db = SyncDB()
    while not self._sampler_stop.is_set():
        self._do_sample(sync_db)
```

**分析**：采样器运行在**独立 daemon 线程**中，不在 FastAPI 事件循环内。如果在其中使用 `asyncmy`，需要 `asyncio.run()` 创建独立事件循环——这是已知的反模式。

**结论**：🔒 **不可改造**。这是唯一必须保留 `db_manager.py` 的地方。

---

### 2.4 死代码

| 位置 | 代码 | 状态 |
|------|------|:---:|
| `fund_direction_service.py:49` | `self.db_manager = DatabaseManager()` | 创建后从未调用任何方法 |
| `lhb_yyb_service.py:50` | `self.db_manager = DatabaseManager()` | 创建但DB操作全部走 `_async` 函数 |
| `get_lhb_data.py:254` | `db_manager = DatabaseManager()` | 仅在 `main()` 测试函数中 |

**结论**：🗑️ **直接删除**。

---

## 三、总体结论

### 能否100%消除 db_manager.py？

**不能。** 后台采样线程必须使用同步MySQL驱动。

### 实际可达到的状态？

```
重构后:
  db_manager_async.py  ── 100% 的生产DB操作（已经是）
  db_manager.py        ── 仅保留供:
                          1. 后台采样线程 (sentiment_service._sample_loop)
                          2. 一次性运维脚本 (fix_db.py等)
                          3. 紧急降级备用 (极少概率)
```

### 投入产出评估

| 改造项 | 工作量 | 收益 | 建议 |
|--------|:---:|------|:---:|
| 删除 fund_direction 死代码 | 5分钟 | 清理混淆 | ✅ 做 |
| 删除 lhb_yyb 死代码 | 5分钟 | 清理混淆 | ✅ 做 |
| 迁移 theme_echelon_service | 2-3小时 | 几乎为零（当前线程池已隔离） | ❌ 不做 |
| 迁移 get_*.py 脚本 | 4-6小时 | 负面（增加复杂度） | ❌ 不做 |
| 改造后台采样线程 | — | 不可行 | ❌ 不可做 |
| **清理死代码 + 文档标注** | **15分钟** | **消除混淆，明确边界** | ✅ 推荐 |

---

## 四、推荐方案：轻量清理

**不进行全量异步化重构**。理由是：

1. **80%已经是纯异步** — `db_manager_async.py` 已经是主力
2. **剩余15%有合理原因** — 它们与同步AKShare耦合，线程池是最佳隔离方案
3. **3%不可改造** — 后台线程天生不能异步
4. **全量重构的投入产出比极差** — 3-8小时工作量换来零性能提升

**推荐行动**（15分钟）：

```
1. 删除 fund_direction_service.py 中的死代码 DatabaseManager()
2. 删除 lhb_yyb_service.py 中的死代码 DatabaseManager()
3. 在 db_manager.py 文件头部加注释标注其受限用途:
   "⚠️ 此文件仅用于: (1)后台采样线程 (2)运维脚本 (3)紧急降级。
    生产环境所有DB操作请使用 db_manager_async.py"
4. 在 db_manager_async.py 文件头部加注释标注其为唯一生产DB管理器
```

---

> ⚠️ **待确认问题**：
>
> 1. 是否同意"轻量清理"方案（删除死代码+加文档注释），而非全量异步化重构？
> 2. 是否有其他我不知道的场景在使用 `db_manager.py`，比如定时运行的 cron 脚本或其他外部工具？
> 3. 后台采样线程 (`_sample_loop`) 目前是否正常运行？如果它本身有问题，我们可以讨论用其他方式替代它。
