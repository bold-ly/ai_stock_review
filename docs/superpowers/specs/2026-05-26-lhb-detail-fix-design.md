# 游资龙虎榜营业部明细修复方案

## 目标

修复游资龙虎榜页面中营业部交易明细数据无法显示的问题，保持现有架构不变。

## 问题诊断

当前 `stock_lhb_hyyyb_em`（营业部列表）正常工作，点击左侧营业部后右侧明细无法显示。排查发现以下根因：

### 根因 1：数据库写入范围过大（关键 Bug）

**位置：** `stock_api/stock_ai_system/get_lhb_yyb.py:351`

```python
cursor.execute("DELETE FROM lhb_yyb_detail WHERE trade_date = %s", (date_str,))
```

`save_yyb_detail_to_db` 在保存单个营业部明细时，按 `trade_date` 删除了该日期**全部营业部**的数据。当查询营业部 A 后，其明细被写入；再查询营业部 B 时，A 的数据被清空。反复切换会导致数据不断丢失。

### 根因 2：API 异常静默吞掉

**位置：** `stock_api/services/lhb_yyb_service.py:132-134`

`ak.stock_lhb_yyb_detail_em()` 调用失败时，异常被 catch 后仅写日志，返回空列表。前端看到空表格，无法区分"API 挂了"还是"确实无数据"。

### 根因 3：收盘价数据源单一

**位置：** `stock_api/stock_ai_system/get_lhb_yyb.py:451-480`

`get_close_price_from_lhb` 仅查询 `lhb_detail` 表。如果用户只使用游资龙虎榜页面而未触发龙虎榜列表页的数据拉取，`lhb_detail` 表为空，收盘价永远显示空。

---

## 修复方案

### 后端改动

#### 1. 修复 DELETE 范围（`get_lhb_yyb.py`）

将 `save_yyb_detail_to_db` 中的 DELETE 语句从按 `trade_date` 删除改为按 `(trade_date, yyb_code)` 删除：

```python
# 修改前
cursor.execute("DELETE FROM lhb_yyb_detail WHERE trade_date = %s", (date_str,))

# 修改后
cursor.execute(
    "DELETE FROM lhb_yyb_detail WHERE trade_date = %s AND yyb_code = %s",
    (date_str, yyb_code)
)
```

#### 2. 明细接口返回错误标识（`lhb_yyb_service.py`）

`get_hot_money_detail` 返回结果增加 `error` 字段：

| error 值 | 含义 |
|----------|------|
| `null` / 不存在 | 正常 |
| `"NO_DATA"` | 营业部代码未找到，或该营业部确实无当日明细 |
| `"API_ERROR"` | AkShare `stock_lhb_yyb_detail_em` 调用失败 |

同时在 AkShare 调用异常处增加详细日志（异常类型 + 营业部代码 + 日期）。

#### 3. 收盘价 fallback（`get_lhb_yyb.py`）

`get_close_price_from_lhb` 增加降级逻辑：

1. 优先查 `lhb_detail` 表
2. 查不到时返回 `"--"`（而非空字符串）

#### 4. API 路由层区分响应（`lhb_yyb.py`）

`/hot-money/detail` 端点：当 `error` 字段为 `"API_ERROR"` 时，HTTP 响应仍为 200，message 中说明具体失败原因，前端据此展示错误提示。

### 前端改动

#### `HotMoneyDetail.vue`

**新增状态：**
- `errorType`: `null | 'NO_DATA' | 'API_ERROR' | 'NETWORK_ERROR'`

**模板新增状态提示区（位于表格区域）：**

- `errorType === null && !currentName`：显示 "请在左侧列表中选择营业部查看明细"
- `errorType === 'NO_DATA'`：显示 "该营业部暂无当日明细数据"
- `errorType === 'API_ERROR'`：显示 "数据获取失败，请稍后重试" + 重试按钮
- `errorType === 'NETWORK_ERROR'`：显示 "网络请求失败，请检查网络连接" + 重试按钮
- 正常数据：保持现有表格展示

**fetchDetail 调整：**
- 解析 `res.data.error` 字段设置 `errorType`
- 网络异常 catch 中设置 `errorType = 'NETWORK_ERROR'`
- 重试按钮直接调用 `fetchDetail()`

---

## 改动文件清单

| 文件 | 改动 |
|------|------|
| `stock_api/stock_ai_system/get_lhb_yyb.py` | DELETE 语句增加 `yyb_code` 条件；`get_close_price_from_lhb` 增加 `"--"` fallback |
| `stock_api/services/lhb_yyb_service.py` | `get_hot_money_detail` 返回增加 `error` 字段；异常日志增强 |
| `stock_api/api/routes/lhb_yyb.py` | `/hot-money/detail` 根据 `error` 字段设置不同的 message |
| `stock-frontend/src/components/capital/HotMoneyDetail.vue` | 增加 `errorType` 状态和对应的状态提示 UI |

### 不改动的文件

- `HotMoneySidebar.vue` — 列表功能正常
- `CapitalHotMoneyLhb.vue` — 页面布局正常
- `hotMoney.js` — API 调用层正常
- 数据模型 (`lhb_yyb.py`) — 结构不变
- 数据库表结构 — 不变

---

## 验证方式

1. 启动后端，调用 `/api/v1/lhb/hot-money/detail?date=2026-05-22&name=深股通专用`，确认返回正常明细数据
2. 切换查询不同营业部，确认各自数据独立、不互相覆盖
3. 模拟 AkShare API 不可用场景，确认前端展示"数据获取失败" + 重试按钮
4. 查询无明细数据的营业部，确认前端展示"暂无当日明细数据"
