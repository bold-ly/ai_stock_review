<template>
  <div class="chain-module-wrapper">
    <!-- 面包屑 + 工具栏 -->
    <div class="chain-header-bar">
      <div class="header-left">
        <el-breadcrumb separator="/">
          <el-breadcrumb-item :to="{ path: '/dashboard' }">📊 股票复盘系统</el-breadcrumb-item>
          <el-breadcrumb-item>投研</el-breadcrumb-item>
          <el-breadcrumb-item>🔗 产业链图谱</el-breadcrumb-item>
        </el-breadcrumb>
        <span class="chain-badge-tag" v-if="boardData.keyword">
          {{ boardData.keyword }}
        </span>
      </div>

      <div class="chain-toolbar">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索产业链、股票名、代码、产品..."
          class="chain-search-input"
          clearable
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <!-- 视图切换：流向看板 ⇋ 拓扑图 -->
        <el-radio-group v-model="viewMode" size="default" class="view-switch-group">
          <el-radio-button label="board">
            <el-icon><DataBoard /></el-icon> 流向看板
          </el-radio-button>
          <el-radio-button label="graph">
            <el-icon><Connection /></el-icon> 拓扑网络
          </el-radio-button>
        </el-radio-group>

        <el-button @click="refreshCurrentChain" :loading="loading" plain>
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button type="primary" @click="generateReport" :loading="reportLoading">
          <el-icon><Document /></el-icon> 生成AI研报
        </el-button>
      </div>
    </div>

    <!-- 主体布局 -->
    <el-container class="chain-body-container">
      <!-- 左侧：热门风口 / 全景分类 双Tab -->
      <el-aside width="270px" class="chain-sidebar">
        <div class="sidebar-tabs-header">
          <div
            class="tab-btn"
            :class="{ active: sidebarTab === 'hot' }"
            @click="sidebarTab = 'hot'"
          >
            🔥 热门风口
          </div>
          <div
            class="tab-btn"
            :class="{ active: sidebarTab === 'tree' }"
            @click="sidebarTab = 'tree'"
          >
            📂 全景行业
          </div>
        </div>

        <!-- 热门风口列表 -->
        <div v-if="sidebarTab === 'hot'" class="hot-chains-list">
          <div
            v-for="item in hotChains"
            :key="item.id"
            class="hot-chain-card"
            :class="{ active: currentIndustry === item.name || currentIndustry === item.id }"
            @click="switchChain(item.name)"
          >
            <div class="card-main">
              <span class="chain-icon">{{ item.icon || '⚡' }}</span>
              <div class="chain-info">
                <div class="chain-name-row">
                  <span class="chain-name">{{ item.name }}</span>
                  <span class="hot-badge" v-if="item.isHot">热度 {{ item.hotLevel || 95 }}</span>
                </div>
                <div class="chain-tags">
                  <span v-for="tag in (item.tags || []).slice(0, 2)" :key="tag" class="tag-item">
                    {{ tag }}
                  </span>
                </div>
              </div>
            </div>
            <div class="chain-desc">{{ item.summary }}</div>
          </div>
        </div>

        <!-- 全景行业树 -->
        <div v-else class="industry-tree-wrap">
          <el-tree
            :data="industryTree"
            :props="treeProps"
            node-key="id"
            :default-expanded-keys="['electronics', 'ic_design', 'computing', 'robotics']"
            :highlight-current="true"
            @node-click="handleTreeClick"
            class="industry-tree"
          >
            <template #default="{ node, data }">
              <span class="tree-node-content">
                <span class="tree-label">{{ node.label }}</span>
                <el-tag v-if="data.count" size="small" class="tree-count" type="info">
                  {{ data.count }}
                </el-tag>
              </span>
            </template>
          </el-tree>
        </div>
      </el-aside>

      <!-- 中间内容区 -->
      <el-main class="chain-main-content">
        <!-- 顶部 AI 战情速览横幅 -->
        <div class="ai-briefing-banner" v-if="aiBriefing.catalyst">
          <div class="ai-banner-header">
            <div class="title-wrap">
              <span class="ai-spark-icon">🤖</span>
              <span class="ai-banner-title">AI 产业链战情研判 · {{ boardData.keyword || currentIndustry }}</span>
              <span class="ai-time-tag" v-if="aiBriefing.timestamp">{{ aiBriefing.timestamp }}</span>
            </div>
            <div class="ai-header-tags">
              <el-tag size="small" type="danger" effect="dark" v-if="boardData.hottestSegment">
                🔥 抢筹焦点: {{ boardData.hottestSegment }}
              </el-tag>
              <el-tag size="small" type="success" effect="plain" v-if="boardData.totalNetText">
                全链主力: {{ boardData.totalNetText }}
              </el-tag>
            </div>
          </div>

          <div class="ai-briefing-grid">
            <div class="brief-item catalyst-box">
              <div class="item-label">🎯 核心催化</div>
              <div class="item-text">{{ aiBriefing.catalyst }}</div>
            </div>
            <div class="brief-item capital-box">
              <div class="item-label">💰 资金进攻方向</div>
              <div class="item-text">{{ aiBriefing.capitalFlow }}</div>
            </div>
            <div class="brief-item strategy-box">
              <div class="item-label">🏆 选股策略与标的</div>
              <div class="item-text">{{ aiBriefing.keyTakeaway }}</div>
            </div>
            <div class="brief-item risk-box" v-if="aiBriefing.risk">
              <div class="item-label">⚠️ 风险提示</div>
              <div class="item-text">{{ aiBriefing.risk }}</div>
            </div>
          </div>
        </div>

        <!-- 模式一：全新三段泳道流向看板 (默认) -->
        <div v-show="viewMode === 'board'" class="swimlane-board-view" v-loading="loading">
          <!-- 链条状态信息条 -->
          <div class="chain-stats-bar">
            <div class="stat-meta">
              <span class="meta-label">全链覆盖标的：</span>
              <span class="meta-val highlight">{{ boardData.totalStocks || 0 }} 只</span>
              <el-divider direction="vertical" />
              <span class="meta-label">全链平均涨幅：</span>
              <span class="meta-val" :class="getValClass(boardData.avgChangePct)">
                {{ formatPct(boardData.avgChangePct) }}
              </span>
              <el-divider direction="vertical" />
              <span class="meta-label">全链主力净流入：</span>
              <span class="meta-val" :class="getValClass(boardData.totalNetMoneyFlow)">
                {{ boardData.totalNetText || '--' }}
              </span>
            </div>

            <div class="top-leaders-wrap" v-if="boardData.topLeaders && boardData.topLeaders.length">
              <span class="leaders-title">🎖️ 领涨龙头：</span>
              <div
                v-for="leader in boardData.topLeaders"
                :key="leader.code"
                class="leader-chip"
                @click="selectStock(leader)"
              >
                <span class="l-name">{{ leader.name }}</span>
                <span class="l-pct" :class="getValClass(leader.changePct)">
                  {{ formatPct(leader.changePct) }}
                </span>
                <span class="l-net">{{ leader.mainNetText }}</span>
              </div>
            </div>
          </div>

          <!-- 三段流向看板主体 -->
          <div class="swimlanes-container">
            <!-- 循环渲染三大泳道 -->
            <template v-for="(lane, idx) in boardData.swimlanes" :key="lane.level">
              <!-- 泳道卡片 -->
              <div
                class="swimlane-card"
                :class="[
                  `lane-${lane.level}`,
                  { 'is-hottest': boardData.hottestSegment && boardData.hottestSegment.includes(lane.name) }
                ]"
              >
                <!-- 泳道头部 -->
                <div class="lane-header">
                  <div class="lane-title-group">
                    <span class="lane-badge">{{ laneStepText(lane.level) }}</span>
                    <h3 class="lane-title">{{ lane.name }}</h3>
                  </div>

                  <div class="lane-stats-summary">
                    <div class="sub-stat">
                      <span class="lbl">均涨:</span>
                      <span class="val" :class="getValClass(lane.avgChangePct)">
                        {{ formatPct(lane.avgChangePct) }}
                      </span>
                    </div>
                    <div class="sub-stat">
                      <span class="lbl">主力净额:</span>
                      <span class="val" :class="getValClass(lane.totalNetMoneyFlow)">
                        {{ lane.totalNetText || '--' }}
                      </span>
                    </div>
                    <div class="sub-stat">
                      <span class="lbl">标的:</span>
                      <span class="val">{{ lane.stockCount }}只</span>
                    </div>
                  </div>
                </div>

                <!-- 细分产品/环节列表 -->
                <div class="lane-subsegments-list">
                  <div
                    v-for="(sub, subIdx) in lane.subSegments"
                    :key="subIdx"
                    class="subsegment-block"
                  >
                    <div class="sub-header">
                      <div class="sub-title-row">
                        <span class="sub-dot"></span>
                        <span class="sub-name">{{ sub.name }}</span>
                      </div>
                      <span class="sub-desc" v-if="sub.desc">{{ sub.desc }}</span>
                    </div>

                    <!-- 股票标的网格 -->
                    <div class="stocks-grid">
                      <div
                        v-for="stock in sub.stocks"
                        :key="stock.code"
                        class="stock-tile"
                        :class="{
                          selected: selectedStock?.code === stock.code,
                          'limit-up': stock.isLimitUp
                        }"
                        @click="selectStock(stock, sub.name, lane.name)"
                      >
                        <div class="tile-top">
                          <span class="stk-name">{{ stock.name }}</span>
                          <span class="stk-code">{{ stock.code }}</span>
                        </div>

                        <div class="tile-mid">
                          <span class="stk-price">¥{{ stock.price }}</span>
                          <span class="stk-pct" :class="getValClass(stock.changePct)">
                            {{ formatPct(stock.changePct) }}
                          </span>
                        </div>

                        <div class="tile-bot">
                          <span class="stk-flow" :class="getValClass(stock.mainNetInflow)">
                            主力: {{ stock.mainNetText || '--' }}
                          </span>
                          <el-tag
                            v-if="stock.isLimitUp"
                            size="small"
                            type="danger"
                            effect="dark"
                            class="limit-tag"
                          >
                            涨停
                          </el-tag>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 泳道间流向连接指示器 (仅在前两段后渲染) -->
              <div v-if="idx < (boardData.swimlanes?.length || 0) - 1" class="flow-arrow-separator">
                <div class="arrow-line"></div>
                <div class="arrow-bubble">
                  <el-icon><Right /></el-icon>
                  <span class="flow-text">供需传导</span>
                </div>
                <div class="arrow-line"></div>
              </div>
            </template>
          </div>
        </div>

        <!-- 模式二：ECharts 拓扑图 (备选网络视图) -->
        <div v-show="viewMode === 'graph'" class="topology-graph-view">
          <div class="canvas-header-ctrl">
            <div class="ctrl-group">
              <span class="ctrl-label">布局模式:</span>
              <el-radio-group v-model="layoutMode" size="small" @change="handleLayoutChange">
                <el-radio-button label="force">力导向</el-radio-button>
                <el-radio-button label="tree">树形</el-radio-button>
              </el-radio-group>
            </div>
            <div class="ctrl-group">
              <span class="ctrl-label">展开深度:</span>
              <el-radio-group v-model="depth" size="small" @change="handleDepthChange">
                <el-radio-button label="1">1层</el-radio-button>
                <el-radio-button label="2">2层</el-radio-button>
                <el-radio-button label="3">3层</el-radio-button>
              </el-radio-group>
            </div>
          </div>
          <div ref="chartRef" class="echarts-container"></div>
        </div>
      </el-main>

      <!-- 右侧：环节 & 标的 AI 深度解析抽屉 -->
      <el-aside
        :width="detailCollapsed ? '0px' : '360px'"
        class="chain-detail-panel"
        :class="{ collapsed: detailCollapsed }"
      >
        <div v-if="selectedStock" class="detail-inner">
          <div class="detail-header">
            <div class="stock-title-row">
              <h3>{{ selectedStock.name }}</h3>
              <span class="stk-code-badge">{{ selectedStock.code }}</span>
            </div>
            <el-icon class="detail-close" @click="closeDetail"><Close /></el-icon>
          </div>

          <div class="stock-quick-metrics">
            <div class="metric-box">
              <div class="lbl">最新价</div>
              <div class="val">¥{{ selectedStock.price }}</div>
            </div>
            <div class="metric-box">
              <div class="lbl">今日涨跌幅</div>
              <div class="val" :class="getValClass(selectedStock.changePct)">
                {{ formatPct(selectedStock.changePct) }}
              </div>
            </div>
            <div class="metric-box">
              <div class="lbl">主力净流入</div>
              <div class="val" :class="getValClass(selectedStock.mainNetInflow)">
                {{ selectedStock.mainNetText }}
              </div>
            </div>
          </div>

          <el-tabs v-model="detailActiveTab" class="detail-tabs">
            <el-tab-pane label="环节穿透" name="segment">
              <div class="panel-section">
                <div class="sec-title">🔗 产业链位置与主营定位</div>
                <div class="info-cell">
                  <span class="c-lbl">所在层级:</span>
                  <span class="c-val highlight">{{ currentSelectedLane }}</span>
                </div>
                <div class="info-cell">
                  <span class="c-lbl">细分环节:</span>
                  <span class="c-val">{{ currentSelectedSub || selectedStock.productRole }}</span>
                </div>
                <div class="info-cell">
                  <span class="c-lbl">主营匹配:</span>
                  <span class="c-val">{{ selectedStock.productRole || '核心标的' }}</span>
                </div>
              </div>

              <div class="panel-section">
                <div class="sec-title-row">
                  <span class="sec-title">🧠 AI 核心投资逻辑解析</span>
                  <span v-if="stockInsight.isLLM" class="ai-source-badge">✨ 大模型实时生成</span>
                  <span v-else class="ai-source-badge quant">📊 量化投研透视</span>
                </div>

                <div v-if="stockInsightLoading" class="insight-loading">
                  <el-icon class="is-loading"><Loading /></el-icon>
                  <span>AI 正在深度剖析该标的业务壁垒与主力动向...</span>
                </div>

                <div v-else class="ai-logic-card">
                  <div class="logic-row">
                    <span class="l-tag tag-bottleneck">🛡️ 技术壁垒与卡脖子</span>
                    <p class="l-desc">{{ stockInsight.bottleneck || '该标的具备关键制程准入门槛，是产业链自主可控的核心一环。' }}</p>
                  </div>
                  <div class="logic-row">
                    <span class="l-tag tag-business">🚀 业务看点与放量弹性</span>
                    <p class="l-desc">{{ stockInsight.businessAdvantage || '受益于行业高景气上行与下游订单高确定性放量。' }}</p>
                  </div>
                  <div class="logic-row">
                    <span class="l-tag tag-capital">💰 主力资金博弈意图</span>
                    <p class="l-desc">{{ stockInsight.capitalIntent || '主力资金积极主买承接，筹码结构处于良性进攻态势。' }}</p>
                  </div>
                  <div class="logic-row" v-if="stockInsight.risk">
                    <span class="l-tag tag-risk">⚠️ 关键风险提示</span>
                    <p class="l-desc">{{ stockInsight.risk }}</p>
                  </div>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="AI 完整研报" name="report">
              <div class="panel-section">
                <div class="sec-title">📄 产业链深度投研报告</div>
                <div v-if="reportLoading" class="report-loading">
                  <el-icon class="is-loading"><Loading /></el-icon>
                  <span>AI 大模型正在全网投研检索中...</span>
                </div>
                <div v-else-if="reportContent" class="report-content" v-html="renderedReport"></div>
                <div v-else class="report-empty">
                  <p>暂无缓存研报，点击下方一键生成该链深度研报</p>
                  <el-button type="primary" size="small" @click="generateReport">
                    生成研报
                  </el-button>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <div v-else class="detail-empty">
          <el-empty description="点击任意环节或股票卡片查看 AI 穿透解析" :image-size="80">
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
import { ref, onMounted, onUnmounted, computed, toRaw, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { renderAiMarkdown } from '@/utils/aiMarkdown'
import {
  Search, Refresh, Document, DataBoard, Connection,
  Right, Close, Pointer, Loading
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  getHotIndustryChains,
  getIndustryChainBoard,
  getIndustryChainAiBriefing,
  getIndustryChainStockInsight,
  getIndustryChainGraph,
  getIndustryChainResearchReport,
  getChainPrices
} from '@/api/industryChain'
import config from '@/utils/echarts-chain-config'

// ==================== 响应式状态 ====================
const searchKeyword = ref('')
const currentIndustry = ref('CPO / 光模块')
const viewMode = ref('board') // 'board' (流向看板) | 'graph' (拓扑图)
const sidebarTab = ref('hot') // 'hot' | 'tree'
const loading = ref(false)

// 选中的标的与右侧抽屉
const selectedStock = ref(null)
const currentSelectedSub = ref('')
const currentSelectedLane = ref('')
const detailCollapsed = ref(false)
const detailActiveTab = ref('segment')

// 标的级 AI 深度透视
const stockInsightLoading = ref(false)
const stockInsight = ref({
  bottleneck: '',
  businessAdvantage: '',
  capitalIntent: '',
  risk: '',
  isLLM: false
})

// 产业链看板数据
const boardData = ref({
  keyword: 'CPO / 光模块',
  totalStocks: 0,
  avgChangePct: 0.0,
  totalNetMoneyFlow: 0.0,
  totalNetText: '--',
  hottestSegment: '',
  topLeaders: [],
  swimlanes: []
})

// AI 战情速览
const aiBriefing = ref({
  catalyst: '',
  capitalFlow: '',
  keyTakeaway: '',
  risk: '',
  timestamp: ''
})

// 热门产业链列表
const hotChains = ref([])

// 拓扑图状态
const chartRef = ref(null)
let chartInstance = null
const depth = ref('2')
const layoutMode = ref('force')
const graphData = ref({ nodes: [], links: [] })

// 研报
const reportLoading = ref(false)
const reportContent = ref('')
const renderedReport = computed(() => {
  return reportContent.value ? renderAiMarkdown(reportContent.value) : ''
})

// 行业树静态结构
const treeProps = { children: 'children', label: 'label' }
const industryTree = ref([
  {
    id: 'electronics',
    label: '电子 / 半导体',
    count: 511,
    children: [
      { id: 'cpo', label: 'CPO / 光模块', count: 48 },
      { id: 'storage', label: '存储芯片', count: 35 },
      { id: 'semi_equip', label: '半导体设备', count: 32 },
      { id: 'semi_mat', label: '半导体材料', count: 28 },
      { id: 'ic_design', label: '集成电路设计', count: 64 }
    ]
  },
  {
    id: 'computing',
    label: '计算机 / 算力',
    count: 320,
    children: [
      { id: 'servers', label: '算力 / 服务器', count: 42 },
      { id: 'huawei_ascend', label: '华为产业链 / 昇腾鸿蒙', count: 56 },
      { id: 'ai_cloud', label: '算力租赁与调度', count: 28 }
    ]
  },
  {
    id: 'robotics',
    label: '机械 / 机器人',
    count: 240,
    children: [
      { id: 'robot', label: '人形机器人', count: 45 },
      { id: 'reducer', label: '精密减速器', count: 18 },
      { id: 'screw', label: '行星滚柱丝杠', count: 15 }
    ]
  },
  {
    id: 'new_energy',
    label: '电力设备 / 新能源',
    count: 280,
    children: [
      { id: 'solid_battery', label: '固态电池', count: 38 },
      { id: 'solar', label: '光伏设备', count: 52 },
      { id: 'battery', label: '锂电池', count: 68 }
    ]
  },
  {
    id: 'military',
    label: '国防军工 / 空天',
    count: 160,
    children: [
      { id: 'low_alt', label: '低空经济 / eVTOL', count: 36 },
      { id: 'aerospace', label: '商业航天', count: 24 }
    ]
  }
])

// ==================== 生命周期 ====================
let themeObserver = null

onMounted(async () => {
  await loadHotChains()
  await loadChainData(currentIndustry.value)
  window.addEventListener('resize', handleResize)
  themeObserver = new MutationObserver(() => {
    if (viewMode.value === 'graph' && chartInstance && graphData.value) {
      const option = config.buildChainGraphOption(toRaw(graphData.value), {
        layoutMode: layoutMode.value,
        showPrice: true,
        nodeSize: 'medium',
        selectedId: selectedStock.value?.code
      })
      chartInstance.setOption(option, true)
    }
  })
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme', 'class']
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  themeObserver?.disconnect()
  if (chartInstance) chartInstance.dispose()
})

function handleResize() {
  chartInstance?.resize()
}

// ==================== 数据请求 ====================
async function loadHotChains() {
  try {
    const list = await getHotIndustryChains()
    if (list && list.length) {
      hotChains.value = list
    }
  } catch (e) {
    console.error('获取热门风口失败:', e)
    ElMessage.warning('热门风口加载失败，可直接搜索产业链名称')
  }
}

async function loadChainData(keyword) {
  loading.value = true
  try {
    // 并行获取看板数据与 AI 战情速览
    const [boardRes, briefRes] = await Promise.all([
      getIndustryChainBoard(keyword),
      getIndustryChainAiBriefing(keyword)
    ])

    if (boardRes) {
      boardData.value = boardRes
      if (boardRes.keyword) currentIndustry.value = boardRes.keyword
      
      // 默认选中第一只领跑标的，方便展示右侧
      if (boardRes.topLeaders && boardRes.topLeaders.length) {
        selectedStock.value = boardRes.topLeaders[0]
        currentSelectedLane.value = boardRes.hottestSegment || '中游制造'
        currentSelectedSub.value = boardRes.topLeaders[0].productRole || '核心标的'
        fetchStockInsight(boardRes.topLeaders[0], currentSelectedSub.value, currentSelectedLane.value)
      }
    }

    if (briefRes) {
      aiBriefing.value = briefRes
    }

    // 若当前为拓扑网络视图，按需加载拓扑数据
    if (viewMode.value === 'graph') {
      loadGraphData(keyword)
    }
  } catch (e) {
    console.error('加载产业链数据失败:', e)
    ElMessage.error('加载产业链数据失败')
  } finally {
    loading.value = false
  }
}

async function loadGraphData(keyword) {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
    chartInstance.on('click', handleChartClick)
  }
  chartInstance.showLoading()

  try {
    const res = await getIndustryChainGraph(keyword, depth.value)
    if (!res || !res.nodes) {
      chartInstance.hideLoading()
      return
    }

    const companyCodes = res.nodes
      .filter(n => n.stocks && n.stocks.length > 0)
      .map(n => n.stocks)

    let pricesMap = {}
    if (companyCodes.length > 0) {
      const pricesRes = await getChainPrices(companyCodes.join(','))
      if (pricesRes && pricesRes.data) {
        pricesMap = pricesRes.data
      }
    }

    res.nodes = res.nodes.map(n => {
      const priceData = pricesMap[n.stocks] || {}
      return {
        ...n,
        changePct: priceData.change_pct || 0,
        price: priceData.price || 0,
        turnover: priceData.turnover || 0
      }
    })

    res.nodes = config.calculateTreeLayout(res.nodes)
    graphData.value = res

    const option = config.buildChainGraphOption(toRaw(graphData.value), {
      layoutMode: layoutMode.value,
      showPrice: true,
      nodeSize: 'medium',
      selectedId: selectedStock.value?.code
    })
    chartInstance.setOption(option, true)
  } catch (e) {
    console.error('加载拓扑图失败:', e)
    ElMessage.error('拓扑图加载失败')
  } finally {
    chartInstance?.hideLoading()
  }
}

watch(viewMode, async (mode) => {
  if (mode !== 'graph') return
  await nextTick()
  await loadGraphData(currentIndustry.value)
  chartInstance?.resize()
})

// ==================== 交互事件 ====================
function switchChain(name) {
  currentIndustry.value = name
  searchKeyword.value = name
  loadChainData(name)
}

function handleSearch() {
  const keyword = searchKeyword.value.trim()
  if (!keyword) {
    ElMessage.warning('请输入产业链、产品或公司名称')
    return
  }
  currentIndustry.value = keyword
  loadChainData(keyword)
}

function refreshCurrentChain() {
  loadChainData(currentIndustry.value)
}

function handleTreeClick(node) {
  if (!node.children || node.children.length === 0) {
    switchChain(node.label)
  }
}

function selectStock(stock, subName, laneName) {
  selectedStock.value = stock
  if (subName) currentSelectedSub.value = subName
  if (laneName) currentSelectedLane.value = laneName
  detailCollapsed.value = false
  fetchStockInsight(stock, currentSelectedSub.value, currentSelectedLane.value)
}

async function fetchStockInsight(stock, subName, laneName) {
  if (!stock || !stock.code || stock.code === '--') return
  stockInsightLoading.value = true
  try {
    const res = await getIndustryChainStockInsight({
      code: stock.code,
      name: stock.name || '',
      chain: boardData.value?.keyword || currentIndustry.value || '',
      segment: subName || currentSelectedSub.value || '',
      product_role: stock.productRole || ''
    })
    if (res) {
      stockInsight.value = res
    }
  } catch (e) {
    console.error('获取AI标的透视失败:', e)
  } finally {
    stockInsightLoading.value = false
  }
}

function closeDetail() {
  detailCollapsed.value = true
}

function handleChartClick(params) {
  if (params.dataType === 'node' && params.data) {
    const node = params.data
    const stk = {
      name: node.name,
      code: node.code || node.stocks || '--',
      price: node.price || '--',
      changePct: node.changePct || 0,
      mainNetText: '--',
      productRole: node.level === 'upstream' ? '上游部件' : (node.level === 'downstream' ? '下游应用' : '中游制造')
    }
    selectedStock.value = stk
    currentSelectedLane.value = node.level === 'upstream' ? '上游' : (node.level === 'downstream' ? '下游' : '中游')
    currentSelectedSub.value = node.name
    detailCollapsed.value = false
    if (stk.code && stk.code !== '--') {
      fetchStockInsight(stk, currentSelectedSub.value, currentSelectedLane.value)
    }
  }
}

function handleLayoutChange() {
  if (viewMode.value === 'graph') {
    loadGraphData(currentIndustry.value)
  }
}

function handleDepthChange() {
  if (viewMode.value === 'graph') {
    loadGraphData(currentIndustry.value)
  }
}

async function generateReport() {
  reportLoading.value = true
  detailCollapsed.value = false
  detailActiveTab.value = 'report'

  try {
    const res = await getIndustryChainResearchReport(currentIndustry.value)
    if (res && !res.error) {
      reportContent.value = `### 📑【${currentIndustry.value}】产业链顶级投研深度分析\n\n`
        + `#### 1. 价值分布利润池\n${res.value_distribution || '暂无数据'}\n\n`
        + `#### 2. 卡脖子与扩产壁垒\n${res.bottleneck || '暂无数据'}\n\n`
        + `#### 3. 供需周期位置\n${res.cycle_position || '暂无数据'}\n\n`
        + `#### 4. 反证校验与风险预警\n${res.risk_warning || '暂无数据'}\n\n`
        + `#### 5. 核心投资逻辑\n**${res.investment_logic || '暂无数据'}**`
    } else {
      ElMessage.warning(res?.error || '生成研报失败')
    }
  } catch (e) {
    ElMessage.error('生成研报失败')
  } finally {
    reportLoading.value = false
  }
}

// ==================== 格式化与样式辅助 ====================
function laneStepText(level) {
  if (level === 'upstream') return 'STEP 1 · 上游'
  if (level === 'midstream') return 'STEP 2 · 中游'
  return 'STEP 3 · 下游'
}

function formatPct(val) {
  if (val === undefined || val === null || isNaN(val)) return '0.00%'
  const num = Number(val)
  return (num > 0 ? '+' : '') + num.toFixed(2) + '%'
}

function getValClass(val) {
  const num = Number(val)
  if (isNaN(num) || num === 0) return 'text-neutral'
  return num > 0 ? 'text-up' : 'text-down'
}
</script>

<style scoped lang="scss">
.chain-module-wrapper {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 64px);
  padding: 0 24px;
  box-sizing: border-box;
  background-color: transparent;
  color: var(--dash-text-label);
  overflow: hidden;
}

/* 顶部导航与工具栏 */
.chain-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 20px;
  background: var(--dash-metric-bg);
  border-bottom: 1px solid var(--dash-panel-border-color);
  box-shadow: var(--dash-panel-shadow);
  z-index: 10;

  .header-left {
    display: flex;
    align-items: center;
    gap: 12px;

    .chain-badge-tag {
      font-size: 13px;
      font-weight: 600;
      color: var(--dash-link);
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid var(--dash-grid-border-accent);
      padding: 2px 10px;
      border-radius: 12px;
    }
  }

  .chain-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;

    .chain-search-input {
      width: 260px;
    }

    .view-switch-group {
      :deep(.el-radio-button__inner) {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 8px 14px;
      }
    }
  }
}

/* 主体容器 */
.chain-body-container {
  flex: 1;
  display: flex;
  overflow: hidden;
}

/* 左侧栏 */
.chain-sidebar {
  background: var(--dash-metric-bg);
  border-right: 1px solid var(--dash-panel-border-color);
  display: flex;
  flex-direction: column;

  .sidebar-tabs-header {
    display: flex;
    border-bottom: 1px solid var(--dash-grid-border);
    background: var(--dash-tab-bg);

    .tab-btn {
      flex: 1;
      text-align: center;
      padding: 12px 0;
      font-size: 13px;
      font-weight: 600;
      color: var(--dash-text-sub);
      cursor: pointer;
      border-bottom: 2px solid transparent;
      transition: all 0.2s;

      &:hover {
        color: var(--dash-link);
      }

      &.active {
        color: var(--dash-link);
        background: var(--dash-metric-bg);
        border-bottom-color: var(--dash-link);
      }
    }
  }

  .hot-chains-list {
    flex: 1;
    overflow-y: auto;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 8px;

    .hot-chain-card {
      padding: 10px 12px;
      background: var(--dash-box-bg);
      border: 1px solid var(--dash-grid-border);
      border-radius: 8px;
      cursor: pointer;
      transition: all 0.2s;

      &:hover {
        background: var(--dash-box-hover);
        border-color: var(--dash-link);
        transform: translateY(-1px);
      }

      &.active {
        background: var(--dash-tab-hover);
        border-color: var(--dash-link);
        box-shadow: 0 2px 10px rgba(56, 189, 248, 0.16);
      }

      .card-main {
        display: flex;
        align-items: flex-start;
        gap: 8px;

        .chain-icon {
          font-size: 18px;
          line-height: 1.2;
        }

        .chain-info {
          flex: 1;

          .chain-name-row {
            display: flex;
            align-items: center;
            justify-content: space-between;

            .chain-name {
              font-size: 13px;
              font-weight: 600;
              color: var(--dash-text-label);
            }

            .hot-badge {
              font-size: 12px;
              color: #f43f5e;
              background: rgba(244, 63, 94, 0.14);
              padding: 1px 6px;
              border-radius: 4px;
            }
          }

          .chain-tags {
            display: flex;
            gap: 4px;
            margin-top: 4px;

            .tag-item {
              font-size: 12px;
              color: var(--dash-text-sub);
              background: var(--dash-tab-bg);
              padding: 1px 4px;
              border-radius: 3px;
              border: 1px solid var(--dash-grid-border);
            }
          }
        }
      }

      .chain-desc {
        font-size: 12px;
        color: var(--dash-text-sub);
        margin-top: 6px;
        line-height: 1.4;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
    }
  }

  .industry-tree-wrap {
    flex: 1;
    overflow-y: auto;
    padding: 12px;

    .tree-node-content {
      display: flex;
      align-items: center;
      justify-content: space-between;
      width: 100%;
      padding-right: 8px;

      .tree-label {
        font-size: 13px;
        color: var(--dash-text-label);
      }
    }
  }
}

/* 主内容区 */
.chain-main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 14px 18px;
  overflow-y: auto;
  gap: 14px;
}

/* 顶部 AI 战情横幅 */
.ai-briefing-banner {
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-grid-border-accent);
  border-radius: 10px;
  padding: 14px 18px;
  box-shadow: var(--dash-panel-shadow);

  .ai-banner-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
    padding-bottom: 8px;
    border-bottom: 1px dashed var(--dash-grid-border);

    .title-wrap {
      display: flex;
      align-items: center;
      gap: 8px;

      .ai-spark-icon {
        font-size: 18px;
      }

      .ai-banner-title {
        font-size: 14px;
        font-weight: 700;
        color: var(--dash-link);
      }

      .ai-time-tag {
        font-size: 12px;
        color: var(--dash-text-sub);
      }
    }

    .ai-header-tags {
      display: flex;
      gap: 8px;
    }
  }

  .ai-briefing-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr) 0.8fr;
    gap: 12px;

    @media (max-width: 1400px) {
      grid-template-columns: repeat(2, 1fr);
    }

    .brief-item {
      background: var(--dash-box-bg);
      border: 1px solid var(--dash-grid-border);
      border-radius: 6px;
      padding: 8px 12px;

      .item-label {
        font-size: 12px;
        font-weight: 700;
        color: var(--dash-text-sub);
        margin-bottom: 4px;
      }

      .item-text {
        font-size: 12px;
        color: var(--dash-text-label);
        line-height: 1.5;
      }

      &.catalyst-box {
        border-left: 3px solid #3b82f6;
      }

      &.capital-box {
        border-left: 3px solid #ef4444;
      }

      &.strategy-box {
        border-left: 3px solid #10b981;
      }

      &.risk-box {
        border-left: 3px solid #f59e0b;
      }
    }
  }
}

/* 链条全景统计条 */
.chain-stats-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--dash-metric-bg);
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-panel-border-color);
  box-shadow: var(--dash-panel-shadow);

  .stat-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;

    .meta-label {
      color: var(--dash-text-sub);
    }

    .meta-val {
      font-weight: 700;

      &.highlight {
        color: var(--dash-number);
      }
    }
  }

  .top-leaders-wrap {
    display: flex;
    align-items: center;
    gap: 8px;

    .leaders-title {
      font-size: 12px;
      font-weight: 600;
      color: var(--dash-text-sub);
    }

    .leader-chip {
      display: flex;
      align-items: center;
      gap: 6px;
      background: rgba(245, 158, 11, 0.12);
      border: 1px solid rgba(245, 158, 11, 0.35);
      padding: 3px 8px;
      border-radius: 12px;
      font-size: 12px;
      cursor: pointer;
      transition: all 0.2s;

      &:hover {
        background: rgba(245, 158, 11, 0.22);
        transform: scale(1.02);
      }

      .l-name {
        font-weight: 600;
        color: var(--dash-text-label);
      }

      .l-pct {
        font-weight: 700;
      }

      .l-net {
        color: #f59e0b;
      }
    }
  }
}

/* 三段泳道流向看板 */
.swimlane-board-view {
  flex: 1;
  display: flex;
  flex-direction: column;

  .swimlanes-container {
    display: flex;
    gap: 12px;
    align-items: stretch;
    min-height: 480px;

    .swimlane-card {
      flex: 1;
      background: var(--dash-metric-bg);
      border: 1px solid var(--dash-panel-border-color);
      border-radius: 10px;
      display: flex;
      flex-direction: column;
      box-shadow: var(--dash-panel-shadow);
      transition: all 0.2s;

      &.is-hottest {
        border-color: rgba(244, 63, 94, 0.55);
        box-shadow: 0 4px 16px rgba(244, 63, 94, 0.14);

        .lane-header {
          background: linear-gradient(135deg, rgba(244, 63, 94, 0.14) 0%, var(--dash-box-bg) 100%);
        }
      }

      .lane-header {
        padding: 12px 14px;
        border-bottom: 1px solid var(--dash-grid-border);
        background: var(--dash-box-bg);
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;

        .lane-title-group {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 6px;

          .lane-badge {
            font-size: 12px;
            font-weight: 700;
            padding: 2px 6px;
            border-radius: 4px;
            background: rgba(56, 189, 248, 0.16);
            color: var(--dash-link);
          }

          .lane-title {
            margin: 0;
            font-size: 14px;
            font-weight: 700;
            color: var(--dash-text-label);
          }
        }

        .lane-stats-summary {
          display: flex;
          align-items: center;
          gap: 12px;
          font-size: 12px;

          .sub-stat {
            display: flex;
            align-items: center;
            gap: 4px;

            .lbl {
              color: var(--dash-text-sub);
            }

            .val {
              font-weight: 700;
            }
          }
        }
      }

      .lane-subsegments-list {
        flex: 1;
        overflow-y: auto;
        padding: 10px;
        display: flex;
        flex-direction: column;
        gap: 10px;

        .subsegment-block {
          background: var(--dash-box-bg);
          border: 1px solid var(--dash-grid-border);
          border-radius: 8px;
          padding: 8px 10px;

          .sub-header {
            margin-bottom: 8px;

            .sub-title-row {
              display: flex;
              align-items: center;
              gap: 6px;

              .sub-dot {
                width: 6px;
                height: 6px;
                border-radius: 50%;
                background: var(--dash-link);
              }

              .sub-name {
                font-size: 12px;
                font-weight: 700;
                color: var(--dash-text-label);
              }
            }

            .sub-desc {
              font-size: 12px;
              color: var(--dash-text-sub);
              display: block;
              margin-top: 2px;
            }
          }

          .stocks-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
            gap: 6px;

            .stock-tile {
              background: var(--dash-metric-bg);
              border: 1px solid var(--dash-grid-border);
              border-radius: 6px;
              padding: 6px 8px;
              cursor: pointer;
              transition: all 0.2s;

              &:hover {
                border-color: var(--dash-link);
                background: var(--dash-box-hover);
                transform: translateY(-1px);
              }

              &.selected {
                border-color: var(--dash-link);
                background: var(--dash-tab-hover);
              }

              &.limit-up {
                border-color: rgba(244, 63, 94, 0.65);
                background: rgba(244, 63, 94, 0.12);
              }

              .tile-top {
                display: flex;
                align-items: center;
                justify-content: space-between;

                .stk-name {
                  font-size: 12px;
                  font-weight: 600;
                  color: var(--dash-text-label);
                }

                .stk-code {
                  font-size: 12px;
                  color: var(--dash-text-sub);
                }
              }

              .tile-mid {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-top: 4px;

                .stk-price {
                  font-size: 12px;
                  font-weight: 700;
                  color: var(--dash-number);
                }

                .stk-pct {
                  font-size: 12px;
                  font-weight: 700;
                }
              }

              .tile-bot {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-top: 4px;

                .stk-flow {
                  font-size: 12px;
                  font-weight: 600;
                }

                .limit-tag {
                  font-size: 12px;
                  height: 16px;
                  padding: 0 4px;
                  line-height: 16px;
                }
              }
            }
          }
        }
      }
    }

    /* 泳道之间的传导箭头 */
    .flow-arrow-separator {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      width: 32px;
      flex-shrink: 0;

      .arrow-line {
        flex: 1;
        width: 1px;
        border-left: 1px dashed var(--dash-grid-border);
      }

      .arrow-bubble {
        display: flex;
        flex-direction: column;
        align-items: center;
        background: var(--dash-box-bg);
        border: 1px solid var(--dash-grid-border);
        padding: 6px 3px;
        border-radius: 14px;
        color: var(--dash-text-sub);
        font-size: 12px;

        .flow-text {
          font-size: 12px;
          writing-mode: vertical-rl;
          margin-top: 4px;
          letter-spacing: 2px;
        }
      }
    }
  }
}

/* 拓扑网络视图 */
.topology-graph-view {
  flex: 1;
  background: var(--dash-metric-bg);
  border-radius: 10px;
  border: 1px solid var(--dash-panel-border-color);
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  position: relative;

  .canvas-header-ctrl {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 8px 16px;
    border-bottom: 1px solid var(--dash-grid-border);
    background: var(--dash-box-bg);

    .ctrl-group {
      display: flex;
      align-items: center;
      gap: 6px;

      .ctrl-label {
        font-size: 12px;
        color: var(--dash-text-sub);
      }
    }
  }

  .echarts-container {
    flex: 1;
    width: 100%;
    min-height: 520px;
  }
}

/* 右侧详情抽屉 */
.chain-detail-panel {
  background: var(--dash-metric-bg);
  border-left: 1px solid var(--dash-panel-border-color);
  transition: width 0.3s;
  overflow-y: auto;

  &.collapsed {
    border-left: none;
  }

  .detail-inner {
    padding: 16px;

    .detail-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      .stock-title-row {
        display: flex;
        align-items: center;
        gap: 8px;

        h3 {
          margin: 0;
          font-size: 16px;
          font-weight: 700;
          color: var(--dash-text-label);
        }

        .stk-code-badge {
          font-size: 12px;
          color: var(--dash-text-code);
          background: var(--dash-tab-bg);
          padding: 2px 6px;
          border-radius: 4px;
        }
      }

      .detail-close {
        cursor: pointer;
        color: var(--dash-text-sub);
        &:hover { color: var(--dash-text-label); }
      }
    }

    .stock-quick-metrics {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      margin-bottom: 16px;

      .metric-box {
        background: var(--dash-box-bg);
        border: 1px solid var(--dash-grid-border);
        border-radius: 6px;
        padding: 8px;
        text-align: center;

        .lbl {
          font-size: 12px;
          color: var(--dash-text-sub);
          margin-bottom: 2px;
        }

        .val {
          font-size: 13px;
          font-weight: 700;
          color: var(--dash-number);
        }
      }
    }

    .panel-section {
      margin-bottom: 16px;

      .sec-title-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 8px;

        .sec-title {
          font-size: 13px;
          font-weight: 700;
          color: var(--dash-text-label);
          margin-bottom: 0;
        }

        .ai-source-badge {
          font-size: 12px;
          color: #a78bfa;
          background: rgba(139, 92, 246, 0.14);
          border: 1px solid rgba(139, 92, 246, 0.35);
          padding: 1px 6px;
          border-radius: 4px;
          font-weight: 600;

          &.quant {
            color: var(--dash-link);
            background: rgba(56, 189, 248, 0.14);
            border-color: var(--dash-grid-border-accent);
          }
        }
      }

      .sec-title {
        font-size: 13px;
        font-weight: 700;
        color: var(--dash-text-label);
        margin-bottom: 8px;
      }

      .insight-loading {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 16px;
        color: #818cf8;
        font-size: 12px;
        background: rgba(99, 102, 241, 0.12);
        border-radius: 6px;
        border: 1px dashed rgba(129, 140, 248, 0.4);
      }

      .info-cell {
        display: flex;
        justify-content: space-between;
        padding: 6px 0;
        border-bottom: 1px dashed var(--dash-grid-border);
        font-size: 12px;

        .c-lbl {
          color: var(--dash-text-sub);
        }

        .c-val {
          font-weight: 600;
          color: var(--dash-text-label);

          &.highlight {
            color: var(--dash-link);
          }
        }
      }

      .ai-logic-card {
        background: var(--dash-box-bg);
        border: 1px solid var(--dash-grid-border);
        border-radius: 6px;
        padding: 10px;

        .logic-row {
          margin-bottom: 10px;
          &:last-child { margin-bottom: 0; }

          .l-tag {
            font-size: 12px;
            font-weight: 700;
            padding: 2px 6px;
            border-radius: 3px;

            &.tag-bottleneck {
              color: #f59e0b;
              background: rgba(245, 158, 11, 0.15);
            }

            &.tag-business {
              color: #10b981;
              background: rgba(16, 185, 129, 0.15);
            }

            &.tag-capital {
              color: #f43f5e;
              background: rgba(244, 63, 94, 0.15);
            }

            &.tag-risk {
              color: #fb923c;
              background: rgba(251, 146, 60, 0.15);
            }
          }

          .l-desc {
            margin: 4px 0 0 0;
            font-size: 12px;
            color: var(--dash-ai-text);
            line-height: 1.5;
          }
        }
      }
    }

    .report-loading {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 10px;
      padding: 30px 0;
      color: var(--dash-text-sub);
      font-size: 12px;
    }

    .report-content {
      font-size: 12px;
      line-height: 1.6;
      color: var(--dash-ai-text);

      :deep(h3), :deep(h4) {
        margin: 10px 0 4px 0;
        color: var(--dash-text-label);
      }

      :deep(p) {
        margin: 0 0 8px 0;
      }
    }

    .report-empty {
      text-align: center;
      padding: 24px 0;
      color: var(--dash-text-sub);
      font-size: 12px;
    }
  }

  .detail-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    padding: 20px;
  }
}

/* 通用涨跌颜色 */
.text-up {
  color: #f43f5e !important;
}

.text-down {
  color: #10b981 !important;
}

.text-neutral {
  color: var(--dash-text-sub) !important;
}
</style>
