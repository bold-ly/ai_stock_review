<template>
  <div class="chain-module-wrapper">
    <!-- 面包屑 + 工具栏 -->
    <div class="chain-header-bar">
      <el-breadcrumb separator="/">
        <el-breadcrumb-item :to="{ path: '/dashboard' }">📊 股票复盘系统</el-breadcrumb-item>
        <el-breadcrumb-item>🔗 产业链图谱</el-breadcrumb-item>
      </el-breadcrumb>
      <div class="chain-toolbar">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索行业、个股、产品关键词..."
          class="chain-search-input"
          clearable
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button @click="exportGraph">
          <el-icon><Download /></el-icon>导出图谱
        </el-button>
        <el-button type="primary" @click="generateReport">
          <el-icon><Document /></el-icon>生成研报
        </el-button>
      </div>
    </div>

    <!-- 主体三栏布局 -->
    <el-container class="chain-body-container">
      <!-- 左侧：行业分类树 -->
      <el-aside width="240px" class="chain-sidebar">
        <div class="sidebar-header">
          <el-icon><FolderOpened /></el-icon>
          <span>行业分类</span>
        </div>
        <el-tree
          :data="industryTree"
          :props="treeProps"
          node-key="id"
          :default-expanded-keys="['electronics', 'ic_design']"
          :highlight-current="true"
          @node-click="handleTreeClick"
          class="industry-tree"
        >
          <template #default="{ node, data }">
            <span class="tree-node-content">
              <span class="tree-label">{{ node.label }}</span>
              <!-- <el-tag v-if="data.count" size="small" class="tree-count">{{ data.count }}</el-tag> -->
            </span>
          </template>
        </el-tree>
      </el-aside>

      <!-- 中间：ECharts 画布 -->
      <el-main class="chain-canvas-main">
        <div class="canvas-header">
          <div>
            <h3 class="canvas-title">📍 {{ currentIndustry }}产业链</h3>
            <p class="canvas-subtitle">
              ChainKnowledgeGraph 骨架 + AKShare 实时行情
              <el-divider direction="vertical" />
              共 {{ graphData.nodes?.length || 0 }} 个节点，{{ graphData.links?.length || 0 }} 条关系
            </p>
          </div>
        </div>

        <!-- 悬浮控制面板 -->
        <div class="float-control-panel">
          <div class="float-row">
            <span class="float-label">展开深度</span>
            <el-radio-group v-model="depth" size="small" @change="handleDepthChange">
              <el-radio-button label="1">1层</el-radio-button>
              <el-radio-button label="2">2层</el-radio-button>
              <el-radio-button label="3">3层</el-radio-button>
            </el-radio-group>
          </div>
          <div class="float-row">
            <span class="float-label">布局模式</span>
            <el-radio-group v-model="layoutMode" size="small" @change="handleLayoutChange">
              <el-radio-button label="tree">树形</el-radio-button>
              <el-radio-button label="force">力导向</el-radio-button>
            </el-radio-group>
          </div>
          <div class="float-row">
            <span class="float-label">显示行情</span>
            <el-switch v-model="showPrice" @change="handlePriceToggle" />
          </div>
          <div class="float-row">
            <span class="float-label">节点大小</span>
            <el-radio-group v-model="nodeSize" size="small" @change="handleNodeSizeChange">
              <el-radio-button label="small">小</el-radio-button>
              <el-radio-button label="medium">中</el-radio-button>
              <el-radio-button label="large">大</el-radio-button>
            </el-radio-group>
          </div>
        </div>

        <!-- ECharts 容器 -->
        <div ref="chartRef" class="echarts-container"></div>

        <!-- 图例 -->
        <div class="canvas-legend">
          <div class="legend-item">
            <span class="legend-dot" style="background:#e6a23c;"></span>
            <span>上游原材料</span>
          </div>
          <div class="legend-item">
            <span class="legend-dot" style="background:#409eff;"></span>
            <span>中游制造</span>
          </div>
          <div class="legend-item">
            <span class="legend-dot" style="background:#67c23a;"></span>
            <span>下游应用</span>
          </div>
          <div class="legend-item">
            <span class="legend-dot" style="background:#f56c6c;"></span>
            <span>当前选中</span>
          </div>
          <el-divider style="margin: 8px 0;" />
          <div style="font-size: 11px; color: #909399; line-height: 1.6;">
            🦴 骨架: ChainKnowledgeGraph<br>
            🩸 血液: AKShare 实时行情
          </div>
        </div>

        <!-- 折叠按钮 -->
        <div class="detail-toggle-btn" @click="toggleDetailPanel">
          <el-icon><ArrowLeft v-if="!detailCollapsed" /><ArrowRight v-else /></el-icon>
        </div>
      </el-main>

      <!-- 右侧：详情面板 -->
      <el-aside
        :width="detailCollapsed ? '0px' : '360px'"
        class="chain-detail-panel"
        :class="{ collapsed: detailCollapsed }"
      >
        <div v-if="selectedNode" class="detail-inner">
          <div class="detail-header">
            <h3>📋 {{ selectedNode.name }}</h3>
            <el-icon class="detail-close" @click="toggleDetailPanel"><Close /></el-icon>
          </div>

          <el-tabs v-model="activeTab" class="detail-tabs">
            <el-tab-pane label="概览" name="overview">
              <div class="tab-content">
                <div class="detail-section">
                  <div class="section-title">📊 板块实时行情</div>
                  <el-card shadow="never" class="info-card">
                    <div class="info-row">
                      <span class="label">板块涨幅</span>
                      <span class="value" :class="getChangeClass(selectedNode.changePct)">
                        {{ formatChange(selectedNode.changePct) }}
                      </span>
                    </div>
                    <div class="info-row">
                      <span class="label">板块成交额</span>
                      <span class="value">{{ selectedNode.turnover || '--' }}</span>
                    </div>
                  </el-card>
                </div>

                <div class="detail-section" v-if="selectedNode.level">
                  <div class="section-title">🔗 产业链位置</div>
                  <el-card shadow="never" class="info-card">
                    <div class="info-row">
                      <span class="label">当前层级</span>
                      <span class="value">{{ selectedNode.level === 'upstream' ? '上游' : (selectedNode.level === 'downstream' ? '下游' : '中游') }}</span>
                    </div>
                  </el-card>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="关联个股" name="stocks">
              <div class="tab-content">
                <div class="detail-section">
                  <div class="section-title">🏢 核心标的 (实时行情)</div>
                  <div
                    v-for="stock in relatedStocks"
                    :key="stock.code"
                    class="stock-card"
                    @click="highlightStock(stock.code)"
                    :class="{ active: highlightedStock === stock.code }"
                  >
                    <div class="stock-info">
                      <div class="stock-code">{{ stock.code }}</div>
                      <div class="stock-name">{{ stock.name }}</div>
                    </div>
                    <div class="stock-price">
                      <div class="price">¥{{ stock.price }}</div>
                      <div class="pct" :class="getChangeClass(stock.changePct)">
                        {{ formatChange(stock.changePct) }}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="深度研报" name="report">
              <div class="tab-content">
                <div class="detail-section">
                  <div class="section-title">🧠 LLM 产业链深度分析</div>
                  <div class="report-tags">
                    <el-tag type="primary" size="small">🦴 骨架数据</el-tag>
                    <el-tag type="warning" size="small">🩸 AKShare 行情</el-tag>
                    <el-tag type="success" size="small">🧠 LLM 洞察</el-tag>
                  </div>
                  <el-button
                    type="primary"
                    class="generate-report-btn"
                    :loading="reportLoading"
                    @click="generateReport"
                  >
                    <el-icon><Document /></el-icon>
                    生成产业链深度研报
                  </el-button>

                  <div v-if="reportContent" class="report-content" v-html="renderedReport"></div>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <div v-else class="detail-empty">
          <el-empty description="点击图谱节点查看详情" :image-size="80">
            <template #image>
              <el-icon :size="48" color="#c0c4cc"><Pointer /></el-icon>
            </template>
          </el-empty>
        </div>
      </el-aside>
    </el-container>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, computed, watch, toRaw } from 'vue'
import * as echarts from 'echarts'
import { marked } from 'marked'
import {
  Search, Download, Document, FolderOpened,
  ArrowLeft, ArrowRight, Close, Pointer
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { 
  getIndustryChainGraph, 
  getIndustryChainCompanies, 
  getIndustryChainResearchReport,
  getChainPrices 
} from '@/api/industryChain'
import config from '@/utils/echarts-chain-config'

// ==================== 响应式状态 ====================
const chartRef = ref(null)
const miniKlineRef = ref(null)
let chartInstance = null
let miniKlineInstance = null

const searchKeyword = ref('')
const currentIndustry = ref('存储芯片')
const selectedNode = ref(null)
const detailCollapsed = ref(false)
const activeTab = ref('overview')
const highlightedStock = ref('')

// 控制面板状态
const depth = ref('3')
const layoutMode = ref('force')
const showPrice = ref(true)
const nodeSize = ref('medium')

// 研报
const reportLoading = ref(false)
const reportContent = ref('')
const renderedReport = computed(() => {
  return reportContent.value ? marked.parse(reportContent.value) : ''
})

// ==================== 行业树数据 ====================
const treeProps = {
  children: 'children',
  label: 'label'
}

const industryTree = ref([
  {
    id: 'electronics',
    label: '电子',
    count: 511,
    children: [
      { id: 'semi_equip', label: '半导体设备', count: 32 },
      { id: 'semi_mat', label: '半导体材料', count: 28 },
      {
        id: 'ic_design',
        label: '集成电路设计',
        count: 156,
        children: [
          { id: 'ai_chip', label: 'AI芯片', count: 18 },
          { id: 'storage_chip', label: '存储芯片', count: 24 },
          { id: 'analog_chip', label: '模拟芯片', count: 31 }
        ]
      }
    ]
  },
  {
    id: 'new_energy',
    label: '电力设备',
    count: 203,
    children: [
      { id: 'solar', label: '光伏', count: 68 },
      { id: 'wind', label: '风电', count: 45 },
      { id: 'battery', label: '锂电池', count: 89 }
    ]
  },
  {
    id: 'medicine',
    label: '医药生物',
    count: 387,
    children: [
      { id: 'cxo', label: 'CXO', count: 32 },
      { id: 'innov_drug', label: '创新药', count: 56 },
      { id: 'medical_dev', label: '医疗器械', count: 78 }
    ]
  },
  {
    id: 'automotive',
    label: '汽车',
    count: 176,
    children: [
      { id: 'auto_parts', label: '汽车零部件', count: 89 },
      { id: 'new_energy_vehicle', label: '新能源汽车', count: 45 },
      { id: 'auto_elec', label: '汽车电子', count: 42 }
    ]
  }
])

// ==================== 图谱数据 ====================
const graphData = ref({
  nodes: [],
  links: []
})

// 关联个股
const relatedStocks = ref([])

// ==================== 初始化 ECharts ====================
onMounted(() => {
  initChart()
  loadGraphData('storage_chip')
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance) chartInstance.dispose()
  if (miniKlineInstance) miniKlineInstance.dispose()
})

function initChart() {
  if (!chartRef.value) return
  chartInstance = echarts.init(chartRef.value)
  chartInstance.on('click', handleChartClick)
}

function handleResize() {
  chartInstance?.resize()
  miniKlineInstance?.resize()
}

// ==================== 数据加载 ====================
async function loadGraphData(industryName) {
  if (!chartInstance) chartInstance = echarts.init(chartRef.value);
  chartInstance.showLoading();
  try {
    const res = await getIndustryChainGraph(industryName, depth.value);
    if (!res || !res.nodes) {
        chartInstance.hideLoading();
        return;
    }
    
    // Fetch prices for company nodes
    const companyCodes = res.nodes
        .filter(n => n.stocks && n.stocks.length > 0)
        .map(n => n.stocks);
        
    let pricesMap = {};
    if (companyCodes.length > 0) {
        const pricesRes = await getChainPrices(companyCodes.join(','));
        if (pricesRes && pricesRes.data) {
            pricesMap = pricesRes.data;
        }
    }
    
    // Map prices back to nodes
    res.nodes = res.nodes.map(n => {
        const priceData = pricesMap[n.stocks] || {};
        return {
            ...n,
            changePct: priceData.change_pct || 0,
            price: priceData.price || 0,
            turnover: priceData.turnover || 0
        };
    });
    
    // Apply tree coordinates
    res.nodes = config.calculateTreeLayout(res.nodes);
    
    graphData.value = res;
    renderGraph();
  } catch (error) {
    console.error("Failed to load graph:", error);
    ElMessage.error("加载图谱失败");
  } finally {
    chartInstance.hideLoading();
  }
}


// ==================== ECharts 渲染 ====================
function renderGraph() {
  if (!chartInstance) return

  const option = config.buildChainGraphOption(toRaw(graphData.value), {
    layoutMode: layoutMode.value,
    showPrice: showPrice.value,
    nodeSize: nodeSize.value,
    selectedId: selectedNode.value?.id
  })

  chartInstance.setOption(option, true)
}

// 监听配置变化自动重绘
watch([layoutMode, showPrice, nodeSize], () => {
  renderGraph()
})

// ==================== 事件处理 ====================
function handleTreeClick(data) {
  if (!data.children || data.children.length === 0) {
    currentIndustry.value = data.label
    loadGraphData(data.label)
    selectedNode.value = null
    detailCollapsed.value = false
  }
}

function handleChartClick(params) {
  if (params.dataType === 'node') {
    const node = graphData.value.nodes.find(n => n.id === params.data.id)
    if (node) {
      selectedNode.value = node
      detailCollapsed.value = false
      activeTab.value = 'overview'
      
      // Fetch related stocks
      relatedStocks.value = []
      if (node.category === 0 && node.stocks) {
        // It's already a company, show itself
        relatedStocks.value = [{
          code: node.stocks,
          name: node.name,
          price: node.price,
          changePct: node.changePct
        }]
      } else {
        // Fetch related companies for product/industry
        getIndustryChainCompanies(node.name).then(async comps => {
          if (comps && comps.length > 0) {
            const codes = comps.map(c => c.code)
            try {
              const pricesRes = await getChainPrices(codes.join(','))
              const pMap = pricesRes?.data || {}
              relatedStocks.value = comps.map(c => ({
                code: c.code,
                name: c.name,
                price: pMap[c.code]?.price || 0,
                changePct: pMap[c.code]?.change_pct || 0
              }))
            } catch (e) {
              relatedStocks.value = comps
            }
          }
        })
      }
    }
  }
}

function handleSearch() {
  if (!searchKeyword.value || !chartInstance) return
  
  const targetNode = graphData.value.nodes.find(n => n.name.includes(searchKeyword.value) || (n.stocks && n.stocks.includes(searchKeyword.value)))
  
  if (targetNode) {
    // 触发 ECharts 高亮和定位
    chartInstance.dispatchAction({
      type: 'focusNodeAdjacency',
      seriesIndex: 0,
      dataIndex: graphData.value.nodes.indexOf(targetNode)
    })
    
    // 打开右侧详情
    selectedNode.value = targetNode
    detailCollapsed.value = false
    activeTab.value = 'overview'
  } else {
    ElMessage.warning(`未在当前图谱中找到与 "${searchKeyword.value}" 相关的节点`)
  }
}

function handleDepthChange(val) {
  loadGraphData(currentIndustry.value)
}

function handleLayoutChange(val) {
  renderGraph()
}

function handlePriceToggle(val) {
  renderGraph()
}

function handleNodeSizeChange(val) {
  renderGraph()
}

function toggleDetailPanel() {
  detailCollapsed.value = !detailCollapsed.value
}

function highlightStock(code) {
  highlightedStock.value = code
}

function getChangeClass(pct) {
  if (pct > 0) return 'up'
  if (pct < 0) return 'down'
  return 'flat'
}

function formatChange(pct) {
  if (pct === undefined || pct === null) return '--'
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(2)}%`
}

function exportGraph() {
  if (!chartInstance) return
  const url = chartInstance.getDataURL({ type: 'png', pixelRatio: 2 })
  const link = document.createElement('a')
  link.download = `${currentIndustry.value}_产业链图谱.png`
  link.href = url
  link.click()
}

// ==================== 研报生成 ====================
async function generateReport() {
  if (!selectedNode.value) {
    ElMessage.warning('请先选中一个产业链节点')
    return
  }

  reportLoading.value = true
  reportContent.value = ''

  try {
    const res = await getIndustryChainResearchReport(selectedNode.value.name);
    if (res && !res.error) {
        // Convert JSON to Markdown
        let md = `## 📄 ${selectedNode.value.name} 深度分析报告

`;
        if (res.investment_logic) md += `### 一、核心投资逻辑
${res.investment_logic}

`;
        if (res.value_distribution) md += `### 二、价值分布
${res.value_distribution}

`;
        if (res.bottleneck) md += `### 三、卡脖子与壁垒环节
${res.bottleneck}

`;
        if (res.cycle_position) md += `### 四、周期位置
${res.cycle_position}

`;
        if (res.risk_warning) md += `### 五、风险警告
${res.risk_warning}

`;
        
        md += `
> **生成时间**: ${new Date().toLocaleString()} | **数据源**: AI 投研引擎
`;
        reportContent.value = md;
    } else {
        throw new Error(res.error || '生成失败');
    }
  } catch (err) {
    ElMessage.error('研报生成失败: ' + err.message)
  } finally {
    reportLoading.value = false
  }
}


// ==================== 迷你K线 ====================
function initMiniKline() {
  if (!miniKlineRef.value) return
  if (miniKlineInstance) miniKlineInstance.dispose()

  miniKlineInstance = echarts.init(miniKlineRef.value)

  // 模拟10日K线数据 [open, close, low, high]
  const data = [
    [20, 22, 19, 23], [22, 21, 20, 24], [21, 25, 20, 26],
    [25, 24, 23, 27], [24, 26, 23, 28], [26, 29, 25, 30],
    [29, 28, 27, 31], [28, 32, 27, 33], [32, 30, 29, 34], [30, 33, 29, 35]
  ]

  const option = {
    grid: { top: 5, bottom: 5, left: 0, right: 0 },
    xAxis: {
      type: 'category',
      data: ['08-05', '08-06', '08-07', '08-08', '08-11', '08-12', '08-13', '08-14', '08-15', '08-18'],
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { fontSize: 10, color: '#909399', interval: 0 }
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { show: false },
      axisLabel: { show: false }
    },
    series: [{
      type: 'candlestick',
      data: data,
      itemStyle: {
        color: '#f56c6c',
        color0: '#67c23a',
        borderColor: '#f56c6c',
        borderColor0: '#67c23a'
      }
    }]
  }

  miniKlineInstance.setOption(option)
}

</script>

<style scoped>
/* ==================== 布局框架 ==================== */
.chain-module-wrapper {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--page-bg-color, #f5f7fa);
  color: var(--text-color-primary, #303133);
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB',
    'Microsoft YaHei', Arial, sans-serif;
}

.chain-header-bar {
  height: 52px;
  background: var(--card-bg-color, #fff);
  border-bottom: 1px solid var(--border-color-base, #e4e7ed);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  flex-shrink: 0;
}

.chain-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chain-search-input {
  width: 280px;
}

.chain-body-container {
  flex: 1;
  overflow: hidden;
}

/* ==================== 左侧边栏 ==================== */
.chain-sidebar {
  background: var(--card-bg-color, #fff);
  border-right: 1px solid var(--border-color-base, #e4e7ed);
  display: flex;
  flex-direction: column;
}

.sidebar-header {
  padding: 14px 16px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color-primary, #303133);
  border-bottom: 1px solid var(--border-color-base, #ebeef5);
  display: flex;
  align-items: center;
  gap: 8px;
}

.industry-tree {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.tree-node-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding-right: 8px;
}

.tree-label {
  font-size: 13px;
}

.tree-count {
  margin-left: 8px;
  font-size: 11px;
  height: 18px;
  line-height: 16px;
  padding: 0 6px;
}

/* ==================== 中间画布 ==================== */
.chain-canvas-main {
  position: relative;
  padding: 0 !important;
  overflow: hidden;
  background: #fff;
}

.canvas-header {
  position: absolute;
  top: 16px;
  left: 20px;
  z-index: 10;
  background: rgba(255, 255, 255, 0.95);
  padding: 10px 16px;
  border-radius: 8px;
  border: 1px solid #e4e7ed;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}

.canvas-title {
  margin: 0;
  font-size: 16px;
  color: #303133;
  font-weight: 600;
}

.canvas-subtitle {
  margin: 4px 0 0 0;
  font-size: 12px;
  color: #909399;
}

.echarts-container {
  width: 100%;
  height: 100%;
}

/* 悬浮控制面板 */
.float-control-panel {
  position: absolute;
  top: 16px;
  right: 20px;
  z-index: 10;
  background: rgba(255, 255, 255, 0.95);
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 14px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
  min-width: 180px;
}

.float-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.float-row:last-child {
  margin-bottom: 0;
}

.float-label {
  font-size: 12px;
  color: #606266;
  margin-right: 10px;
  white-space: nowrap;
}

/* 图例 */
.canvas-legend {
  position: absolute;
  bottom: 16px;
  left: 20px;
  z-index: 10;
  background: rgba(255, 255, 255, 0.95);
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 12px 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
  font-size: 12px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.legend-item:last-child {
  margin-bottom: 0;
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

/* 折叠按钮 */
.detail-toggle-btn {
  position: absolute;
  right: 360px;
  top: 50%;
  transform: translateY(-50%);
  z-index: 15;
  width: 20px;
  height: 48px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-right: none;
  border-radius: 4px 0 0 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #909399;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.05);
  transition: right 0.3s ease;
}

.detail-toggle-btn:hover {
  color: #409eff;
  background: #f5f7fa;
}

/* ==================== 右侧详情面板 ==================== */
.chain-detail-panel {
  background: #fff;
  border-left: 1px solid #e4e7ed;
  transition: width 0.3s ease;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.chain-detail-panel.collapsed {
  border: none;
}

.detail-inner {
  width: 360px;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.detail-header {
  padding: 14px 16px;
  border-bottom: 1px solid #ebeef5;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-shrink: 0;
}

.detail-header h3 {
  margin: 0;
  font-size: 15px;
  color: #303133;
  font-weight: 600;
}

.detail-close {
  cursor: pointer;
  color: #909399;
  font-size: 16px;
  padding: 4px;
  border-radius: 4px;
  transition: all 0.2s;
}

.detail-close:hover {
  background: #f5f7fa;
  color: #409eff;
}

.detail-tabs {
  flex-shrink: 0;
}

.detail-tabs :deep(.el-tabs__header) {
  margin: 0;
  padding: 0 12px;
}

.tab-content {
  padding: 16px;
  overflow-y: auto;
  flex: 1;
}

.detail-empty {
  width: 360px;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* ==================== 详情内容样式 ==================== */
.detail-section {
  margin-bottom: 20px;
}

.section-title {
  font-size: 12px;
  color: #909399;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.info-card {
  background: #f5f7fa;
  border: 1px solid #ebeef5;
}

.info-card :deep(.el-card__body) {
  padding: 12px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 8px;
}

.info-row:last-child {
  margin-bottom: 0;
}

.info-row .label {
  color: #606266;
}

.info-row .value {
  color: #303133;
  font-weight: 500;
}

.info-row .value.up {
  color: #f56c6c;
}

.info-row .value.down {
  color: #67c23a;
}

.info-row .value.flat {
  color: #909399;
}

/* 个股卡片 */
.stock-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--card-bg-color, #fff);
  border: 1px solid var(--border-color-base, #ebeef5);
  border-radius: 6px;
  margin-bottom: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.stock-card:hover {
  border-color: var(--el-color-primary, #409eff);
  background-color: var(--tab-hover-bg, rgba(0, 240, 255, 0.05));
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.1);
}

.stock-card.active {
  border-color: var(--el-color-primary, #409eff);
  background: var(--el-color-primary-light-9, #ecf5ff);
}

html.dark .stock-card.active {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.18) 0%, rgba(13, 19, 36, 0.9) 100%);
  border-color: #00f0ff;
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.2);
}

.stock-info {
  flex: 1;
}

.stock-code {
  font-size: 12px;
  color: var(--text-color-secondary, #909399);
  font-family: var(--font-family-mono, monospace);
}

.stock-name {
  font-size: 14px;
  color: var(--text-color-primary, #303133);
  font-weight: 600;
  margin-top: 2px;
}

.stock-card.active .stock-name {
  color: var(--el-color-primary, #409eff);
}

html.dark .stock-card.active .stock-name {
  color: #00f0ff;
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.35);
}

.stock-price {
  text-align: right;
}

.stock-price .price {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-primary, #303133);
  font-family: var(--font-family-mono, monospace);
}

.stock-price .pct {
  font-size: 12px;
  margin-top: 2px;
}

.stock-price .pct.up {
  color: #f56c6c;
}

.stock-price .pct.down {
  color: #67c23a;
}

/* 迷你K线 */
.mini-kline-chart {
  width: 100%;
  height: 80px;
}

/* 研报区域 */
.report-tags {
  display: flex;
  gap: 6px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.generate-report-btn {
  width: 100%;
  height: 40px;
  font-size: 14px;
}

.report-content {
  margin-top: 16px;
  padding: 16px;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.8;
  color: #606266;
  max-height: 400px;
  overflow-y: auto;
}

.report-content :deep(h2) {
  font-size: 15px;
  color: #303133;
  margin: 16px 0 8px 0;
  border-bottom: 1px solid #e4e7ed;
  padding-bottom: 6px;
}

.report-content :deep(h3) {
  font-size: 14px;
  color: #303133;
  margin: 12px 0 6px 0;
}

.report-content :deep(strong) {
  color: #303133;
}

.report-content :deep(ul) {
  margin: 8px 0;
  padding-left: 20px;
}

.report-content :deep(li) {
  margin-bottom: 4px;
}

.report-content :deep(blockquote) {
  margin: 12px 0;
  padding: 10px 14px;
  background: #fff;
  border-left: 3px solid #409eff;
  border-radius: 0 4px 4px 0;
  font-size: 12px;
}
</style>
