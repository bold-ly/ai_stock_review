# 进度日志 — 2025年5月15日

## 一、热点题材看板优化

### 1. 修复缓存数据未刷新问题
- **问题**：热点题材看板显示的是旧缓存数据，未获取最新数据
- **方案**：API 请求增加 `refresh: true` 参数，强制后端重新抓取数据而非返回缓存

### 2. 修复前端与控制台 TOP 数据不一致
- **问题**：前端看板显示的 TOP5 板块与后台控制台输出不一致
- **原因**：`db_manager.py` 中排序为 `avg_change DESC`，而 `get_hot_sectors.py` 为 `limit_up_count DESC, avg_change DESC`，排序逻辑不统一
- **方案**：统一排序规则为 `limit_up_count DESC, avg_change DESC`

### 3. 看板头部 UI 改版
- **改动**：右上角新增「全部板块」链接按钮，点击跳转 `/sectors` 页面
- **改动**：刷新图标按钮移至「全部板块」左侧
- **效果**：标题区左侧为图标+标题+更新时间，右侧为刷新按钮+全部板块链接

### 4. 缓存优先加载策略
- **目标**：页面打开时立即显示缓存数据，后台静默加载最新数据存入缓存，下次刷新时展示
- **实现**：
  - `loadCache()`：从 localStorage 读取缓存数据并立即渲染
  - `silentLoad()`：后台静默请求最新数据，仅更新缓存，不触发界面 loading
  - `refreshData()`：手动刷新，显示 loading 状态，数据返回后立即更新界面和缓存
  - `onMounted` 流程：先加载缓存 → 触发静默加载 → 若无缓存则执行完整刷新

---

## 二、北向资金功能开发

### 1. 北向资金数据爬取
- **数据源**：akshare `stock_hsgt_hist_em` 接口
- **数据内容**：北向资金、沪股通、深股通的每日净流入/买入/卖出金额
- **存储**：数据库新增 `north_flow_data` 表，包含 trade_date、north_net、sh_net、sz_net、north_buy、north_sell 等字段

### 2. 重构 `get_northbound_funds` 方法
- 废弃原有逻辑，改用 `stock_hsgt_hist_em` 统一获取北向资金数据
- 分别请求北向资金、沪股通、深股通三个 symbol 的历史数据
- 返回当前净流入值 + 近 N 天趋势数据（`north_trend`）

### 3. 全栈集成到市场成交额看板
- **后端**：`volume.py` 路由增加 `northTrend` 字段，包含 `{date, northNet, shNet, szNet}`
- **前端**：`VolumeCard.vue` 合并成交额柱状图与北向净流入折线图，双轴展示
  - 左轴：成交额（柱状图）
  - 右轴：北向净流入（折线图）
  - 日期轴自动对齐两套数据

---

## 三、排序规则调整

- 热点题材看板排序改为按**涨跌幅降序**（`ORDER BY avg_change DESC`），突出涨幅最大的板块

---

## 涉及文件

| 文件 | 改动说明 |
|------|---------|
| `stock_api/stock_ai_system/db_manager.py` | 修复排序、新增 north_flow_data 表及读写方法 |
| `stock_api/stock_ai_system/get_market_volume.py` | 重写 get_northbound_funds，增加 north_trend |
| `stock_api/api/routes/volume.py` | 返回 northTrend 数据 |
| `stock-frontend/src/components/dashboard/HotSectorsCard.vue` | UI改版、缓存策略、刷新逻辑 |
| `stock-frontend/src/components/dashboard/VolumeCard.vue` | 集成北向资金折线图 |
| `stock_api/api/routes/north_flow.py` | 新增北向资金独立路由 |
| `stock_api/services/north_flow_service.py` | 新增北向资金服务 |
| `stock_api/main.py` | 注册 north_flow 路由 |
