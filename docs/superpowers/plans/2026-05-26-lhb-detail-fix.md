# LHB 营业部明细修复 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复游资龙虎榜页面营业部交易明细无法显示的问题

**Architecture:** 保持现有左右分栏 + 懒加载缓存架构，针对性修复数据库写入范围 bug、增加前后端错误状态传递、收盘价查询增加降级

**Tech Stack:** Python (FastAPI + AkShare + MySQL), Vue 3 (Element Plus)

---

### Task 1: 修复明细写入的 DELETE 范围

**Files:**
- Modify: `stock_api/stock_ai_system/get_lhb_yyb.py:350-351`

- [ ] **Step 1: 修改 DELETE 语句，增加 yyb_code 条件**

找到 `save_yyb_detail_to_db` 函数中第 350-351 行：

```python
# 修改前
cursor.execute("DELETE FROM lhb_yyb_detail WHERE trade_date = %s", (date_str,))
```

改为：

```python
cursor.execute(
    "DELETE FROM lhb_yyb_detail WHERE trade_date = %s AND yyb_code = %s",
    (date_str, yyb_code),
)
```

- [ ] **Step 2: Commit**

```bash
git add stock_api/stock_ai_system/get_lhb_yyb.py
git commit -m "fix: scope DELETE in save_yyb_detail_to_db to yyb_code instead of entire trade_date"
```

---

### Task 2: 收盘价查询增加 fallback

**Files:**
- Modify: `stock_api/stock_ai_system/get_lhb_yyb.py:451-480`

- [ ] **Step 1: 修改 get_close_price_from_lhb，查不到时返回 "--"**

找到 `get_close_price_from_lhb` 函数，将最后的 `return ""` 改为 `return "--"`（共两处）：

```python
# 第一处：数据库连接获取失败（约 456 行）
if not conn:
    return "--"

# 第二处：查询结果为空或异常（约 477-480 行）
        if row and row.get("close_price") is not None:
            from decimal import Decimal
            price = row["close_price"]
            if isinstance(price, Decimal):
                price = float(price)
            return f"{price:.2f}"
        return "--"   # <-- 原来是 return ""
    except Exception as e:
        logger.error(f"查询收盘价失败 ({stock_code} {date_str}): {e}")
        if conn:
            conn.close()
        return "--"   # <-- 原来是 return ""
```

- [ ] **Step 2: Commit**

```bash
git add stock_api/stock_ai_system/get_lhb_yyb.py
git commit -m "fix: return '--' instead of empty string when close_price unavailable"
```

---

### Task 3: 明细服务层增加 error 字段和日志

**Files:**
- Modify: `stock_api/services/lhb_yyb_service.py:95-203`

- [ ] **Step 1: 在 yyb_code 未找到的返回中增加 error 字段**

找到 `get_hot_money_detail` 中第一个空返回（约 114-119 行），增加 `"error": "NO_DATA"`：

```python
if not yyb_code:
    logger.warning(f"未找到营业部代码，返回空明细: date={date}, name={name}")
    return {
        "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
        "list": [],
        "total": 0,
        "error": "NO_DATA",
    }
```

- [ ] **Step 2: 在明细数据库为空的返回中增加 error 字段**

找到第二个空返回（约 137-141 行），增加 `"error": "API_ERROR"` 或 `"error": "NO_DATA"`，区分是 AkShare 失败还是确实无数据：

```python
# 区分 AkShare 调用失败 vs 确实无数据
if not records:
    return {
        "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
        "list": [],
        "total": 0,
        "error": "NO_DATA",
    }
```

- [ ] **Step 3: 在 AkShare 调用异常处增加详细日志**

找到 AkShare 调用异常处（约 132-134 行），增强日志：

```python
except Exception as e:
    logger.error(
        f"AkShare stock_lhb_yyb_detail_em 调用失败: "
        f"yyb_code={yyb_code}, date={date}, name={name}, error={e}",
        exc_info=True
    )
    records = []
```

并在该分支后续返回时标记 `"error": "API_ERROR"`。需要将 records 为空时的返回拆分：

```python
# 在 AkShare 失败后 records 为空时
# 将原有的 if not records 返回块改为区分处理

# 方案：在 AkShare 调用前加一个标志
api_failed = False

# ... 在 except 块中：
api_failed = True

# ... 在 if not records 处：
if not records:
    return {
        "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
        "list": [],
        "total": 0,
        "error": "API_ERROR" if api_failed else "NO_DATA",
    }
```

- [ ] **Step 4: 在成功返回中也加上 error 字段（null 表示正常）**

找到最终正常返回（约 195-203 行），增加 `"error": None`：

```python
return {
    "summary": {...},
    "list": paginated,
    "total": total,
    "error": None,
}
```

- [ ] **Step 5: Commit**

```bash
git add stock_api/services/lhb_yyb_service.py
git commit -m "feat: add error field to detail response and enhance error logging"
```

---

### Task 4: API 路由层根据 error 调整响应 message

**Files:**
- Modify: `stock_api/api/routes/lhb_yyb.py:50-90`

- [ ] **Step 1: 修改 /hot-money/detail 端点，根据 error 字段区分 message**

找到 `get_hot_money_detail` 端点函数，修改无数据时的响应（约 68-77 行）：

```python
if not data or data.get("total", 0) == 0:
    error_type = data.get("error") if data else None
    if error_type == "API_ERROR":
        msg = f"获取营业部 [{name}] 明细失败，AkShare 接口异常"
    else:
        msg = f"暂无营业部 [{name}] 在 {date} 的明细数据"
    return BaseResponse(
        success=True,
        message=msg,
        data=data or {
            "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
            "list": [],
            "total": 0,
            "error": error_type or "NO_DATA",
        },
    )
```

同时，有数据时也要确保 `error` 字段透传：

```python
return BaseResponse(
    success=True,
    message=f"获取成功，共 {data['total']} 条记录",
    data=data,
)
```

- [ ] **Step 2: Commit**

```bash
git add stock_api/api/routes/lhb_yyb.py
git commit -m "feat: differentiate API error vs no data in detail endpoint response"
```

---

### Task 5: 前端明细组件增加状态提示 UI

**Files:**
- Modify: `stock-frontend/src/components/capital/HotMoneyDetail.vue`

- [ ] **Step 1: 在 script 中增加 errorType 状态和重试逻辑**

在 `<script setup>` 中，在现有状态声明后增加：

```js
const errorType = ref(null) // null | 'NO_DATA' | 'API_ERROR' | 'NETWORK_ERROR'
```

修改 `fetchDetail` 函数：

```js
const fetchDetail = async () => {
  if (!props.currentName) {
    errorType.value = null
    return
  }
  
  loading.value = true
  errorType.value = null
  try {
    const res = await getHotMoneyDetail({ 
      date: props.currentDate, 
      name: props.currentName,
      page: currentPage.value,
      pageSize: pageSize.value
    })
    
    if (res.success && res.data) {
      if (res.data.error === 'API_ERROR') {
        errorType.value = 'API_ERROR'
        tableData.value = []
        total.value = 0
      } else if (res.data.error === 'NO_DATA' || res.data.total === 0) {
        errorType.value = 'NO_DATA'
        tableData.value = []
        total.value = 0
      } else {
        summary.value = res.data.summary || summary.value
        tableData.value = res.data.list || []
        total.value = res.data.total || 0
      }
    } else {
      errorType.value = 'NO_DATA'
    }
  } catch (error) {
    console.error('Failed to fetch hot money detail', error)
    errorType.value = 'NETWORK_ERROR'
  } finally {
    loading.value = false
  }
}
```

- [ ] **Step 2: 在模板中替换表格区域为条件渲染**

将现有的 `<el-table>` 和分页区域用条件渲染包裹。在 `<div class="table-section">` 内部，`table-header` 之后：

```html
<!-- 状态提示 -->
<div v-if="!currentName" class="status-hint">
  <span>请在左侧列表中选择营业部查看明细</span>
</div>

<div v-else-if="errorType === 'NO_DATA' && !loading" class="status-hint">
  <span>该营业部暂无当日明细数据</span>
</div>

<div v-else-if="errorType === 'API_ERROR' && !loading" class="status-hint">
  <span>数据获取失败，请稍后重试</span>
  <el-button type="primary" size="small" @click="fetchDetail" style="margin-left: 12px;">重试</el-button>
</div>

<div v-else-if="errorType === 'NETWORK_ERROR' && !loading" class="status-hint">
  <span>网络请求失败，请检查网络连接</span>
  <el-button type="primary" size="small" @click="fetchDetail" style="margin-left: 12px;">重试</el-button>
</div>

<template v-else>
  <el-table :data="tableData" v-loading="loading" ...>
    <!-- 保持原有表格列不变 -->
  </el-table>
  <div class="pagination-wrapper">
    <!-- 保持原有分页不变 -->
  </div>
</template>
```

- [ ] **Step 3: 增加状态提示样式**

在 `<style scoped>` 末尾增加：

```css
.status-hint {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #909399;
  font-size: 14px;
  min-height: 200px;
}
```

- [ ] **Step 4: Commit**

```bash
git add stock-frontend/src/components/capital/HotMoneyDetail.vue
git commit -m "feat: add error states and retry to HotMoneyDetail component"
```

---

### Task 6: 端到端验证

- [ ] **Step 1: 启动后端并测试明细接口**

```bash
cd stock_api && python -m uvicorn main:app --reload --port 8000
```

用浏览器或 curl 测试：
```
GET http://localhost:8000/api/v1/lhb/hot-money/detail?date=2026-05-22&name=深股通专用&page=1&pageSize=10
```

确认返回 `error: null` 且有明细数据。

- [ ] **Step 2: 测试切换营业部后数据不丢失**

查询营业部 A → 查询营业部 B → 再查询营业部 A，确认 A 的明细数据仍然存在。

- [ ] **Step 3: 测试前端状态展示**

启动前端 `npm run dev`，打开游资龙虎榜页面：
- 点击左侧营业部，确认右侧展示表格
- 切换营业部，确认数据切换正常
- 输入一个不存在的日期，确认展示"暂无当日明细数据"

- [ ] **Step 4: Commit any verification fixes if needed**
