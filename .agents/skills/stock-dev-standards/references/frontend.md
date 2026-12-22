# Vue 页面交互与验证

## 个股诊断入口

- [AppLayout.vue](../../../../stock-frontend/src/layout/AppLayout.vue) 挂载共享的 [StockDiagnosisDrawer](../../../../stock-frontend/src/components/StockDiagnosisDrawer.vue) 并通过 `provide('openStockDiagnosis', ...)` 提供入口。普通个股点击在子组件注入后传入代码与名称。
- [stockUtils.js](../../../../stock-frontend/src/utils/stockUtils.js) 的 `normalizeStockCode` 接受六位代码、`sh/sz/bj` 前缀或 `.SH/.SZ/.BJ` 后缀。保留前导零，空值、局部匹配和非法输入不打开抽屉。
- 表格行或卡片已有点击行为时对个股点击阻止冒泡。确认只打开目标抽屉，父级没有联动或跳转，也没有新标签页。
- 指数跑马灯、板块榜单按钮和抽屉内完整 K 线等明确外链可保留。北交所 `920xxx` 的外链走 `bj` 路径。
- 仍有局部挂载的场景包括 ThemeSearch、IndustryPanorama、MarketAnalysis、LeaderAnalysis 和 KplThemeDialog。改动时检查嵌套弹窗、层级与关闭后的状态，避免一次点击打开两个实例。

## 科技深色与简约浅色

以 [dashboard-theme.scss](../../../../stock-frontend/src/styles/dashboard-theme.scss) 中的 `tech` 和 `minimal` 为准。页面与弹窗使用主题变量，包含传送到 body 的弹层。

- 固定表头、日期列、悬停和选中状态分别使用 `--dash-table-sticky-bg`、`--dash-table-sticky-cell-bg`、`--dash-table-sticky-hover-bg`、`--dash-table-sticky-selected-bg`。
- 固定区域需要不透明背景。对照 [市场分析矩阵](../../../../stock-frontend/src/views/MarketAnalysis.vue)，双向滚动后检查左上角层级、命中元素和实际计算背景，留意 scoped 样式编译后的选择器。
- 图表切换主题后核对文字、图例、提示框与轴标签，避免把绝对定位标签放在会遮挡它的加载遮罩内。
- AI 生成的研判或体检结果附近应展示完整备注，检查窄屏换行、生成时间和深浅背景对比度。

> 注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。

## 全局字体规范

全站正文、控件、表格、弹窗及图表统一使用以下字体栈（英文/数字优先匹配 `Arial`，苹果电脑中文使用 `PingFang SC`，Windows 中文回落 `Microsoft YaHei`）：

```css
'Arial', 'PingFang SC', 'Microsoft YaHei', sans-serif
```

- **CSS 唯一真源**：在 [typography.scss](../../../../stock-frontend/src/styles/typography.scss) 中定义 `--font-family-sans`，并将 `--font-family-mono` 与 `--el-font-family` 指向 `var(--font-family-sans)`。新增或修改样式时引用 `var(--font-family-sans)`，禁止重新硬编码 `DIN`、`Inter`、`Roboto`、`Segoe UI`、`JetBrains Mono`、`Consolas`、`-apple-system`、`monospace` 等旧字体栈。
- **数字等宽对齐**：需要列对齐的价格、涨跌幅、金额、股票代码使用 `font-variant-numeric: tabular-nums;`，不另设独立数字字体。
- **ECharts 图表**：Canvas 不继承 CSS 字体，统一由 [echartsFont.js](../../../../stock-frontend/src/utils/echartsFont.js) 导出的 `APP_FONT_FAMILY` 与 `setupEChartsGlobalFont()` 预处理器注入（已在 [main.js](../../../../stock-frontend/src/main.js) 全局注册）。若个别配置（如词云）需显式声明 `fontFamily`，引用 `APP_FONT_FAMILY`。
- **独立打印/导出 HTML**：如无法继承应用根样式，直接声明 `font-family: 'Arial', 'PingFang SC', 'Microsoft YaHei', sans-serif;`。

## 轮询、取消与并发响应

- [useAutoRefresh](../../../../stock-frontend/src/composables/useAutoRefresh.js) 处理挂载、激活、失活和卸载注册。[刷新 Store](../../../../stock-frontend/src/stores/refresh.js) 负责可见性和刷新互斥。页面返回实际请求 Promise，避免另开重复轮询。
- 暂停调度与取消在途请求分别验证。隐藏、失活或卸载时停止调度并清理请求，恢复后避免重复注册。独立轮询可参考 [领涨股分析](../../../../stock-frontend/src/views/LeaderAnalysis.vue) 的 `AbortController`、`syncPolling` 和请求身份检查。
- 前一次请求完成后再安排下一轮，失败或 429 退避。轮询频率与服务 TTL、上游更新节奏匹配，自动轮询不得传 `force_refresh`。历史日期读归档。
- 切换标的、日期和筛选时忽略旧响应，包括错误和加载态。静默刷新避免全屏闪烁，验证手动请求被静默请求接替后遮罩仍能结束。
- [行业全景](../../../../stock-frontend/src/views/IndustryPanorama.vue) 使用 60 秒静默刷新。快速切换行业时核对矩阵选中项、详情、K 线和明细的日期及口径。

## 验证入口

- 工具层测试见 [股票代码](../../../../stock-frontend/src/utils/__tests__/stockUtils.test.mjs) 与 [交易时间](../../../../stock-frontend/src/utils/__tests__/tradingTime.test.mjs)。使用 [根文档](../../../../AGENTS.md) 的 Node 命令，当前 `npm test` 只覆盖后者。
- 浏览器验证时记录页面、主题、操作顺序和实际数据，结合 Console 与 Network 区分主动取消、权限拒绝和服务失败。
