<template>
  <div class="industry-panorama-page" v-loading="loading">
    <!-- 顶部指挥栏 -->
    <header class="ip-top-bar">
      <div class="ip-brand">
        <div class="ip-title-row">
          <h1 class="ip-title">行业全景 · A股全市场行业热力与纵深投研台</h1>
          <el-tag v-if="isMockData" size="small" type="warning" effect="plain">原型样例数据</el-tag>
          <el-tag v-else-if="updatedAt" size="small" type="info" effect="plain">更新: {{ updatedAt }}</el-tag>
        </div>
        <p class="ip-subtitle">
          覆盖同花顺全市场 90 个一级标准行业，实时追踪行业涨跌、主力净流、官方指数走势与成分股估值
        </p>
      </div>

      <div class="ip-actions">
        <el-input
          v-model="searchKeyword"
          size="small"
          clearable
          placeholder="搜索行业或标的（如 半导体 / 白酒）"
          class="ip-search-input"
        />
        <el-button size="small" type="primary" @click="loadOverview(true)" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新全景
        </el-button>
      </div>
    </header>

    <!-- 上半区：A股全量行业热力矩阵（可折叠） -->
    <section class="ip-panel">
      <div class="ip-panel-head">
        <div>
          <div class="panel-title">
            <span>🇨🇳 A股全量行业热力矩阵（{{ sortedASectors.length }} 个）</span>
            <span class="match-badge">当前选中：{{ selectedId }}</span>
            <span class="num-rise" style="font-size: 12px;">涨 {{ upCount }}</span>
            <span class="num-fall" style="font-size: 12px;">跌 {{ downCount }}</span>
          </div>
          <div class="panel-sub">
            点击任意行业卡片，在下方展开同花顺官方指数走势、主力资金流与关联上市公司估值明细
          </div>
        </div>
        <div class="ip-actions">
          <div class="seg-group">
            <button
              class="seg-btn"
              :class="{ active: matrixSort === 'pct' }"
              @click="matrixSort = 'pct'"
            >
              按涨跌幅
            </button>
            <button
              class="seg-btn"
              :class="{ active: matrixSort === 'flow' }"
              @click="matrixSort = 'flow'"
            >
              按主力净流
            </button>
          </div>
          <el-button size="small" @click="showAllMatrix = !showAllMatrix" v-if="!matrixCollapsed && sortedASectors.length > 20">
            {{ showAllMatrix ? '仅看前 20' : `展开全部 (${sortedASectors.length})` }}
          </el-button>
          <el-button size="small" @click="matrixCollapsed = !matrixCollapsed">
            {{ matrixCollapsed ? '展开矩阵' : '收起矩阵' }}
          </el-button>
        </div>
      </div>

      <div v-show="!matrixCollapsed" class="tile-grid">
        <div
          v-for="item in visibleMatrixSectors"
          :key="item.id"
          class="sector-tile"
          :class="[
            item.pct >= 0 ? 'up' : 'down',
            { active: item.id === selectedId }
          ]"
          @click="selectSector(item.id)"
        >
          <div class="tile-top">
            <span class="tile-name">{{ item.name }}</span>
            <span :class="item.pct >= 0 ? 'num-rise' : 'num-fall'">
              {{ item.pct >= 0 ? '+' : '' }}{{ item.pct.toFixed(2) }}%
            </span>
          </div>
          <div class="tile-bot">
            <span>主力净流</span>
            <span :class="item.flow >= 0 ? 'num-rise' : 'num-fall'">
              {{ item.flow >= 0 ? '+' : '' }}{{ item.flow }}亿
            </span>
          </div>
        </div>
      </div>
    </section>

    <!-- 下半区：左树右纵深投研区 -->
    <section class="ip-workbench">
      <!-- 左侧全量行业导航 -->
      <aside class="ip-tree-sidebar">
        <div class="tree-head">全部行业导航（{{ sortedASectors.length }}）</div>
        <div class="tree-groups">
          <div
            v-for="sec in sortedASectors"
            :key="sec.id"
            class="tree-node"
            :class="{ active: sec.id === selectedId }"
            @click="selectSector(sec.id)"
          >
            <span>{{ sec.name }}</span>
            <span :class="sec.pct >= 0 ? 'num-rise' : 'num-fall'">
              {{ sec.pct >= 0 ? '+' : '' }}{{ sec.pct.toFixed(2) }}%
            </span>
          </div>
        </div>
      </aside>

      <!-- 右侧纵深内容区 -->
      <div class="ip-research-main" v-loading="detailLoading">
        <!-- 走势与每日明细 -->
        <div class="ip-panel" v-if="sectorDetail">
          <div class="ip-panel-head">
            <div>
              <div class="panel-title">
                <span>{{ sectorDetail.title }}</span>
              </div>
              <div class="panel-sub">融合板块指数走势、主力资金流与细分板块拆解</div>
            </div>
          </div>

          <!-- 子板块胶囊筛选 -->
          <div class="sub-sector-pills">
            <button
              v-for="sub in sectorDetail.subSectors"
              :key="sub.name"
              class="sub-pill"
              :class="{ active: activeSubSector === sub.name }"
              @click="activeSubSector = sub.name"
            >
              <span>{{ sub.name }}</span>
              <strong :class="sub.pct >= 0 ? 'num-rise' : 'num-fall'">
                {{ sub.pct >= 0 ? '+' : '' }}{{ sub.pct.toFixed(2) }}%
              </strong>
            </button>
          </div>

          <div class="trend-split">
            <div ref="chartRef" class="ip-chart-box"></div>
            <div class="ip-table-wrap">
              <table class="ip-table">
                <thead>
                  <tr>
                    <th class="left">日期</th>
                    <th>板块指数</th>
                    <th>涨跌幅</th>
                    <th>主力净流(亿)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="h in sectorDetail.history" :key="h.date">
                    <td class="left"><strong>{{ h.date.slice(5) }}</strong></td>
                    <td>{{ h.idx }}</td>
                    <td :class="h.pct >= 0 ? 'num-rise' : 'num-fall'">
                      {{ h.pct >= 0 ? '+' : '' }}{{ h.pct }}%
                    </td>
                    <td :class="h.flow >= 0 ? 'num-rise' : 'num-fall'">
                      {{ h.flow >= 0 ? '+' : '' }}{{ h.flow }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- 关联上市公司与估值涨幅明细 -->
        <div class="ip-panel" v-if="sectorDetail">
          <div class="ip-panel-head">
            <div>
              <div class="panel-title">关联上市公司与估值涨幅明细（{{ sortedStocks.length }} 只）</div>
              <div class="panel-sub">
                展示 PE(TTM) / PB(MRQ) / 流通市值(亿) / 近一周% / 近一月% / 所属细分与主力净流入（点击代码或名称打开个股诊断）
              </div>
            </div>
          </div>

          <div class="ip-table-wrap tall">
            <table class="ip-table">
              <thead>
                <tr>
                  <th class="left">代码 / 名称</th>
                  <th class="left">所属细分</th>
                  <th
                    v-for="col in STOCK_NUMERIC_COLS"
                    :key="col.key"
                    class="sortable"
                    @click="toggleSort(col.key)"
                  >
                    {{ col.label }}
                    <span v-if="sortKey === col.key">{{ sortAsc ? '↑' : '↓' }}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stk in sortedStocks" :key="stk.code">
                  <td class="left">
                    <button class="stock-link-btn" @click="openStockDiag(stk)">
                      {{ stk.name }}
                      <span class="stk-code">{{ stk.code }}</span>
                    </button>
                  </td>
                  <td class="left">{{ stk.sub }}</td>
                  <td>{{ stk.price.toFixed(2) }}</td>
                  <td :class="stk.pct >= 0 ? 'num-rise' : 'num-fall'">
                    {{ stk.pct >= 0 ? '+' : '' }}{{ stk.pct.toFixed(2) }}%
                  </td>
                  <td>{{ stk.pe !== null && stk.pe !== undefined ? stk.pe.toFixed(2) : '--' }}</td>
                  <td>{{ stk.pb !== null && stk.pb !== undefined ? stk.pb.toFixed(2) : '--' }}</td>
                  <td>{{ stk.mv.toFixed(2) }}</td>
                  <td :class="stk.w1 >= 0 ? 'num-rise' : 'num-fall'">
                    {{ stk.w1 >= 0 ? '+' : '' }}{{ stk.w1.toFixed(2) }}%
                  </td>
                  <td :class="stk.m1 >= 0 ? 'num-rise' : 'num-fall'">
                    {{ stk.m1 >= 0 ? '+' : '' }}{{ stk.m1.toFixed(2) }}%
                  </td>
                  <td :class="stk.flow >= 0 ? 'num-rise' : 'num-fall'">
                    {{ stk.flow >= 0 ? '+' : '' }}{{ stk.flow }}万
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- 系统已有个股诊断抽屉联动 -->
    <StockDiagnosisDrawer
      v-model="diagVisible"
      :stockCode="diagStock.code"
      :stockName="diagStock.name"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import StockDiagnosisDrawer from '@/components/StockDiagnosisDrawer.vue'
import { getIndustryPanoramaOverview, getIndustryPanoramaDetail } from '@/api/industryPanorama'

const STOCK_NUMERIC_COLS = [
  { key: 'price', label: '现价' },
  { key: 'pct', label: '今日涨幅' },
  { key: 'pe', label: 'PE(TTM)' },
  { key: 'pb', label: 'PB(MRQ)' },
  { key: 'mv', label: '流通市值(亿)' },
  { key: 'w1', label: '近一周%' },
  { key: 'm1', label: '近一月%' },
  { key: 'flow', label: '主力净流入' }
]

const loading = ref(false)
const detailLoading = ref(false)
const isMockData = ref(true)
const updatedAt = ref('')
const searchKeyword = ref('')

const aSectors = ref([])
const matrixSort = ref('pct')
const showAllMatrix = ref(false)
const matrixCollapsed = ref(false)

const selectedId = ref('半导体')
const sectorDetail = ref(null)
const activeSubSector = ref('全部')

const sortKey = ref('pct')
const sortAsc = ref(false)

const diagVisible = ref(false)
const diagStock = ref({ code: '', name: '' })

const chartRef = ref(null)
let chartInstance = null
let themeObserver = null

const sortedASectors = computed(() => {
  const q = searchKeyword.value.trim().toLowerCase()
  const filtered = q
    ? aSectors.value.filter(s => s.name.toLowerCase().includes(q) || (s.leader && s.leader.toLowerCase().includes(q)))
    : aSectors.value
  return [...filtered].sort((a, b) => (b[matrixSort.value] ?? 0) - (a[matrixSort.value] ?? 0))
})

const visibleMatrixSectors = computed(() => {
  return showAllMatrix.value ? sortedASectors.value : sortedASectors.value.slice(0, 20)
})

const upCount = computed(() => sortedASectors.value.filter(x => x.pct > 0).length)
const downCount = computed(() => sortedASectors.value.filter(x => x.pct < 0).length)

const sortedStocks = computed(() => {
  if (!sectorDetail.value?.stocks) return []
  const list = sectorDetail.value.stocks.filter(stk => {
    const matchSub = activeSubSector.value === '全部' || stk.sub === activeSubSector.value
    const q = searchKeyword.value.trim().toLowerCase()
    const matchSearch = !q || stk.name.toLowerCase().includes(q) || stk.code.toLowerCase().includes(q) || stk.sub.toLowerCase().includes(q)
    return matchSub && matchSearch
  })
  return [...list].sort((a, b) => {
    const va = a[sortKey.value] ?? -999999
    const vb = b[sortKey.value] ?? -999999
    return sortAsc.value ? va - vb : vb - va
  })
})

function toggleSort(key) {
  if (sortKey.value === key) {
    sortAsc.value = !sortAsc.value
  } else {
    sortKey.value = key
    sortAsc.value = false
  }
}

function openStockDiag(stk) {
  diagStock.value = { code: stk.code, name: stk.name }
  diagVisible.value = true
}

async function selectSector(sectorId) {
  selectedId.value = sectorId
  activeSubSector.value = '全部'
  await loadDetail(sectorId)
}

function readCssVar(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

function renderChart() {
  if (!chartRef.value || !sectorDetail.value?.history?.length) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const ordered = [...sectorDetail.value.history].reverse()
  const dates = ordered.map(h => h.date.slice(5))

  const textSub = readCssVar('--dash-text-sub', '#64748b')
  const gridLine = readCssVar('--dash-table-border', 'rgba(148,163,184,0.2)')
  const tooltipBg = readCssVar('--dash-metric-bg', '#1e293b')
  const tooltipText = readCssVar('--dash-text-label', '#f1f5f9')
  const tooltipBorder = readCssVar('--dash-grid-border', '#334155')

  const series = [
    {
      name: '板块指数',
      type: 'line',
      yAxisIndex: 0,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 2.5, color: '#38bdf8' },
      itemStyle: { color: '#38bdf8' },
      areaStyle: { color: 'rgba(56, 189, 248, 0.12)' },
      data: ordered.map(h => h.idx)
    },
    {
      name: '主力净流(亿)',
      type: 'bar',
      yAxisIndex: 1,
      barMaxWidth: 18,
      data: ordered.map(h => ({
        value: h.flow,
        itemStyle: {
          color: h.flow >= 0 ? '#f43f5e' : '#10b981',
          borderRadius: h.flow >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3]
        }
      }))
    }
  ]

  const yAxis = [
    {
      type: 'value',
      scale: true,
      name: '板块指数',
      nameTextStyle: { color: textSub, fontSize: 11 },
      axisLabel: { color: textSub, fontSize: 11 },
      splitLine: { lineStyle: { color: gridLine, type: 'dashed' } }
    },
    {
      type: 'value',
      name: '主力(亿)',
      nameTextStyle: { color: textSub, fontSize: 11 },
      axisLabel: { color: textSub, fontSize: 11 },
      splitLine: { show: false }
    }
  ]

  chartInstance.setOption(
    {
      tooltip: {
        trigger: 'axis',
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        textStyle: { color: tooltipText, fontSize: 12 }
      },
      legend: {
        top: 0,
        textStyle: { color: textSub, fontSize: 11 }
      },
      grid: { left: 52, right: 48, top: 36, bottom: 26 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { color: textSub, fontSize: 11 },
        axisLine: { lineStyle: { color: gridLine } }
      },
      yAxis,
      series
    },
    true
  )
}

async function loadOverview(force = false) {
  loading.value = true
  try {
    const res = await getIndustryPanoramaOverview({ forceRefresh: force })
    const data = res?.data || {}
    isMockData.value = Boolean(data.isMock)
    updatedAt.value = data.updatedAt || ''
    aSectors.value = data.aSectors || []
    if (aSectors.value.length && !aSectors.value.some(s => s.id === selectedId.value)) {
      selectedId.value = aSectors.value[0].id
    }
    await loadDetail(selectedId.value, force)
  } catch (err) {
    ElMessage.error(err?.message || '加载行业全景概览失败')
  } finally {
    loading.value = false
  }
}

async function loadDetail(sectorId, force = false) {
  detailLoading.value = true
  try {
    const res = await getIndustryPanoramaDetail(sectorId, force)
    sectorDetail.value = res?.data || null
    await nextTick()
    renderChart()
  } catch (err) {
    ElMessage.error(err?.message || '加载行业纵深详情失败')
  } finally {
    detailLoading.value = false
  }
}

function handleResize() {
  chartInstance?.resize()
}

onMounted(() => {
  loadOverview()
  window.addEventListener('resize', handleResize)
  themeObserver = new MutationObserver(() => renderChart())
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme', 'class']
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  themeObserver?.disconnect()
  chartInstance?.dispose()
})
</script>

<style scoped lang="scss">
.industry-panorama-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 4px 2px 20px;
  color: var(--dash-text-label);
}

.num-rise {
  color: #f43f5e;
  font-weight: 700;
}

.num-fall {
  color: #10b981;
  font-weight: 700;
}

.ip-top-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 18px;
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 12px;
  box-shadow: var(--dash-panel-shadow);
}

.ip-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.ip-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.ip-subtitle {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.ip-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ip-search-input {
  width: 240px;
}

.ip-panel {
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 12px;
  padding: 16px 18px;
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ip-panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--dash-grid-border-accent);
}

.panel-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-label);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.panel-sub {
  font-size: 12px;
  color: var(--dash-text-sub);
  margin-top: 2px;
}

.match-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.14);
  color: var(--dash-link);
}

.commodity-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.14);
  color: #f59e0b;
}

/* 跨市场热力矩阵 */
.market-band {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.market-band-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 700;
}

.band-stats {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.tile-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 8px;
}

.sector-tile {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 9px 11px;
  cursor: pointer;
  transition: all 0.15s;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sector-tile.up {
  background: linear-gradient(135deg, var(--dash-box-bg), rgba(244, 63, 94, 0.08));
}

.sector-tile.down {
  background: linear-gradient(135deg, var(--dash-box-bg), rgba(16, 185, 129, 0.08));
}

.sector-tile:hover {
  border-color: var(--dash-link);
  transform: translateY(-1px);
}

.sector-tile.active {
  border-color: var(--dash-link);
  box-shadow: 0 0 0 1px var(--dash-link) inset;
  background: var(--dash-tab-hover);
}

.tile-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.tile-name {
  font-weight: 700;
  color: var(--dash-text-label);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tile-bot {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--dash-text-sub);
}

/* 下半区工作台 */
.ip-workbench {
  display: grid;
  grid-template-columns: 220px 1fr;
  gap: 16px;
  align-items: start;
}

@media (max-width: 1080px) {
  .ip-workbench {
    grid-template-columns: 1fr;
  }
}

.ip-tree-sidebar {
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 12px;
  padding: 12px;
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 760px;
  position: sticky;
  top: 14px;
}

.tree-head {
  font-size: 14px;
  font-weight: 700;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.tree-groups {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
  overflow-y: auto;
  padding-right: 4px;
}

.tree-group-title {
  font-size: 11px;
  font-weight: 700;
  color: var(--dash-text-sub);
  margin-bottom: 4px;
  padding-left: 4px;
}

.tree-node {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  transition: background 0.12s;
}

.tree-node:hover {
  background: var(--dash-box-hover);
}

.tree-node.active {
  background: var(--dash-tab-hover);
  color: var(--dash-link);
  font-weight: 700;
}

.ip-research-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.seg-group {
  display: inline-flex;
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 2px;
  gap: 2px;
}

.seg-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-sub);
  padding: 5px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.seg-btn.active {
  background: var(--dash-link);
  color: #fff;
}

.seg-btn.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.sub-sector-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.sub-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-size: 12px;
  cursor: pointer;
}

.sub-pill.active {
  border-color: var(--dash-link);
  background: var(--dash-tab-hover);
}

.trend-split {
  display: grid;
  grid-template-columns: 1.35fr 1fr;
  gap: 14px;
}

@media (max-width: 1180px) {
  .trend-split {
    grid-template-columns: 1fr;
  }
}

.ip-chart-box {
  width: 100%;
  height: 290px;
}

.ip-table-wrap {
  width: 100%;
  max-height: 290px;
  overflow: auto;
  border: 1px solid var(--dash-grid-border);
  border-radius: 10px;
}

.ip-table-wrap.tall {
  max-height: 440px;
}

.ip-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ip-table th,
.ip-table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--dash-table-border);
  text-align: right;
}

.ip-table th.left,
.ip-table td.left {
  text-align: left;
}

.ip-table th.center,
.ip-table td.center {
  text-align: center;
}

.ip-table th {
  position: sticky;
  top: 0;
  background: var(--dash-table-bg);
  color: var(--dash-text-sub);
  font-weight: 700;
  z-index: 1;
}

.ip-table th.sortable {
  cursor: pointer;
}

.ip-table th.sortable:hover {
  color: var(--dash-link);
}

.ip-table tbody tr:hover td {
  background: var(--dash-box-hover);
}

.stock-link-btn {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12px;
  font-weight: 700;
  color: var(--dash-link);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.stock-link-btn:hover {
  text-decoration: underline;
}

.stk-code {
  font-size: 11px;
  color: var(--dash-text-sub);
  font-weight: 500;
}
</style>
