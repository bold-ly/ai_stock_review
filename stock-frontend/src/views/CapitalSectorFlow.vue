<template>
  <div class="sector-flow-page">
    <div class="control-bar">
      <div class="control-pill date-pill">
        <span class="muted">基准日</span>
        <strong>{{ query.baseDate }}</strong>
        <el-icon><Calendar /></el-icon>
      </div>

      <div class="control-pill draw-pill">
        <span class="muted">拉取</span>
        <strong>{{ query.pullCount }}</strong>
        <el-button size="small" type="danger" round @click="confirmPull">确认</el-button>
      </div>

      <el-segmented v-model="query.window" :options="windowOptions" class="window-switch" />

      <div class="metric-switch">
        <button
          :class="{ active: query.metric === 'daily' }"
          @click="query.metric = 'daily'"
        >
          基准日净额
        </button>
        <button
          :class="{ active: query.metric === 'sum' }"
          @click="query.metric = 'sum'"
        >
          近5日累计
        </button>
        <span class="badge">1</span>
      </div>

      <el-button class="soft-btn" round @click="goLatest">回到最新</el-button>
      <el-button class="soft-btn" round :icon="Refresh" @click="refreshPage">刷新</el-button>
    </div>

    <section class="summary-grid">
      <article class="summary-card">
        <div class="icon-wrap blue">
          <el-icon><TrendCharts /></el-icon>
        </div>
        <div>
          <div class="summary-label">净流入 / 净流出</div>
          <div class="summary-value">{{ summary.inCount }} / {{ summary.outCount }}</div>
          <div class="summary-note">持平 {{ summary.flatCount }} 家</div>
        </div>
      </article>

      <article class="summary-card">
        <div class="icon-wrap cyan">
          <el-icon><Money /></el-icon>
        </div>
        <div>
          <div class="summary-label">板块净额合计（万）</div>
          <div class="summary-value fall">{{ fmtNumber(summary.netTotal) }}</div>
          <div class="summary-note down">↓ 较上一交易日 {{ fmtNumber(summary.netDelta) }} 万</div>
        </div>
      </article>

      <article class="summary-card">
        <div class="icon-wrap amber">
          <el-icon><Aim /></el-icon>
        </div>
        <div>
          <div class="summary-label">TOP3 资金集中度</div>
          <div class="summary-value">{{ summary.concentration }}%</div>
          <div class="summary-note">头部板块吸金效应</div>
        </div>
      </article>

      <article class="summary-card">
        <div class="icon-wrap rose">
          <el-icon><Connection /></el-icon>
        </div>
        <div>
          <div class="summary-label">偏强主线(粗筛)</div>
          <div class="summary-value">{{ summary.strongLines }}条</div>
        </div>
      </article>
    </section>

    <section class="main-grid">
      <article class="panel flip-panel">
        <div class="panel-header">
          <div>
            <strong>资金翻转</strong>
            <span> · 基准日净额</span>
          </div>
          <span class="date-range">{{ mockData.flipRange }}</span>
        </div>

        <div class="flip-section">
          <div class="flip-title red"><span></span>空转多</div>
          <div class="tag-grid">
            <div v-for="item in mockData.turnPositive" :key="item.name" class="flow-tag">
              {{ item.name }} <b class="rise">+{{ item.value }}</b>
            </div>
          </div>
        </div>

        <div class="flip-section">
          <div class="flip-title green"><span></span>多转空</div>
          <div class="tag-grid">
            <div v-for="item in mockData.turnNegative" :key="item.name" class="flow-tag">
              {{ item.name }} <b class="fall">{{ item.value }}</b>
            </div>
          </div>
        </div>
      </article>

      <article class="panel rank-panel">
        <div class="rank-head">
          <div class="rank-title red"><span></span>净流入 TOP（万）</div>
          <span class="rank-base">（基准日 {{ mockData.rankBaseDate }}）</span>
          <div class="rank-title green"><span></span>净流出TOP（万）</div>
        </div>

        <div class="dual-rank">
          <div class="rank-list">
            <div v-for="item in mockData.inflowTop" :key="item.name" class="rank-row">
              <span class="rank-name">{{ item.name }}</span>
              <div class="bar-track left">
                <div class="bar red-bar" :style="{ width: barWidth(item.value) }"></div>
              </div>
              <span class="rank-num">{{ item.value }}</span>
            </div>
          </div>

          <div class="rank-list">
            <div v-for="item in mockData.outflowTop" :key="item.name" class="rank-row out">
              <span class="rank-num">{{ item.value }}</span>
              <div class="bar-track right">
                <div class="bar green-bar" :style="{ width: barWidth(item.value) }"></div>
              </div>
              <span class="rank-name">{{ item.name }}</span>
            </div>
          </div>
        </div>
      </article>
    </section>

    <section class="bottom-grid">
      <article class="panel acceleration-panel">
        <h3>资金环比加速变动（今日较昨日）</h3>
        <div class="acceleration-columns">
          <div>
            <div class="mini-heading red"><span></span>净流入（万）</div>
            <div v-for="item in mockData.acceleratingIn" :key="item.name" class="mini-row">
              <span>{{ item.name }}</span>
              <b class="rise">+{{ fmtNumber(item.value) }}</b>
            </div>
          </div>
          <div>
            <div class="mini-heading green"><span></span>净流出（万）</div>
            <div v-for="item in mockData.acceleratingOut" :key="item.name" class="mini-row">
              <span>{{ item.name }}</span>
              <b class="fall">{{ fmtNumber(item.value) }}</b>
            </div>
          </div>
        </div>
      </article>

      <article class="panel line-panel">
        <div class="panel-header compact">
          <h3>核心板块净额（5个交易日）</h3>
          <div class="legend-list">
            <span v-for="item in lineLegend" :key="item.name">
              <i :style="{ background: item.color }"></i>{{ item.name }}
            </span>
          </div>
        </div>
        <div ref="lineChartRef" class="line-chart"></div>
      </article>

      <article class="panel window-panel">
        <h3>窗口累计净额 TOP（近 5 日求和）</h3>
        <div class="window-card-grid">
          <div
            v-for="(item, index) in mockData.windowTop"
            :key="item.name"
            class="window-card"
          >
            <span class="window-rank">{{ index + 1 }}</span>
            <div class="window-main">
              <div class="window-name">{{ item.name }}</div>
              <div class="window-leader">领涨：{{ item.leader }}</div>
            </div>
            <strong :class="item.value >= 0 ? 'rise' : 'fall'">
              {{ item.value >= 0 ? '+' : '' }}{{ fmtNumber(item.value) }}
            </strong>
          </div>
        </div>
      </article>
    </section>

    <section class="detail-panel">
      <div class="detail-tabs">
        <button
          v-for="tab in detailTabs"
          :key="tab.value"
          :class="{ active: activeDetailTab === tab.value }"
          @click="activeDetailTab = tab.value"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="detail-toolbar">
        <div class="detail-filter">
          <button
            v-for="filter in detailFilters"
            :key="filter.value"
            :class="{ active: activeDetailFilter === filter.value }"
            @click="activeDetailFilter = filter.value"
          >
            {{ filter.label }}
          </button>
        </div>
        <div class="detail-date">基准日 {{ query.baseDate }}</div>
        <div class="threshold-note">异动阈值 |日环比| ≈ 200 万（动态）</div>
        <button class="setting-btn" aria-label="表格设置">
          <el-icon><Setting /></el-icon>
        </button>
      </div>

      <div class="detail-table-wrap">
        <table class="detail-table">
          <thead>
            <tr>
              <th class="col-rank">排名</th>
              <th>板块名称</th>
              <th>领涨股票</th>
              <th>净额（万）</th>
              <th>日环比（万）</th>
              <th>领涨股%</th>
              <th>行业涨跌%</th>
              <th>近5日累计（万）</th>
              <th>连红/绿</th>
              <th>流入/流出（万）</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in filteredSectorRows" :key="`${row.name}-${index}`">
              <td class="rank-cell">
                <span>{{ index + 1 }}</span>
                <span class="rank-delta" :class="rankDeltaClass(row.rankDelta)">
                  {{ formatRankDelta(row.rankDelta) }}
                </span>
              </td>
              <td class="sector-cell">
                <strong>{{ row.name }}</strong>
                <small>{{ row.code }}</small>
              </td>
              <td>{{ row.leader }}</td>
              <td :class="valueClass(row.net)">{{ fmtSigned(row.net) }}</td>
              <td :class="valueClass(row.dayDelta)">{{ fmtSigned(row.dayDelta) }}</td>
              <td :class="valueClass(row.leaderPct)">{{ fmtSigned(row.leaderPct, 2) }}</td>
              <td :class="valueClass(row.industryPct)">{{ fmtSigned(row.industryPct, 2) }}</td>
              <td :class="valueClass(row.fiveDaySum)">{{ fmtSigned(row.fiveDaySum) }}</td>
              <td>
                <span class="streak-pill" :class="row.streakType">{{ row.streak }}</span>
              </td>
              <td>
                <span class="rise">{{ fmtNumber(row.inflow) }}</span>
                <span class="slash"> / </span>
                <span class="fall">{{ fmtNumber(row.outflow) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Aim, Calendar, Connection, Money, Refresh, Setting, TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getCapitalSectorFlow } from '@/api/capital'

const query = reactive({
  baseDate: '2026-04-17',
  pullCount: 10,
  window: '近5日',
  metric: 'daily',
})

const windowOptions = ['近5日', '近10日', '近15日']
const activeDetailTab = ref('all')
const activeDetailFilter = ref('all')

const detailTabs = [
  { label: '全板块明细', value: 'all' },
  { label: '涨停板块资金流向', value: 'limitUp' },
]

const detailFilters = [
  { label: '全部', value: 'all' },
  { label: '净流入', value: 'in' },
  { label: '净流出', value: 'out' },
  { label: '异动', value: 'abnormal' },
]

const mockData = reactive({
  summary: {
    inCount: 28,
    outCount: 348,
    flatCount: 11,
    netTotal: -22195,
    netDelta: -20279,
    concentration: 36.1,
    strongLines: 1,
  },
  flipRange: '（2026-04-14 → 2026-04-15）',
  rankBaseDate: '2026-04-16',
  turnPositive: [
    { name: '仿制药一致性评价', value: 25 },
    { name: '医药电商', value: 33 },
    { name: '流感', value: 21 },
    { name: '创新药', value: 41 },
    { name: '阿尔茨海默症概念', value: 4 },
    { name: '生物疫苗', value: 7 },
    { name: '厦门强科苗概念', value: 11 },
    { name: '毛皮医疗', value: 3 },
    { name: '肝炎概念', value: 11 },
    { name: '注册制次新股', value: 7 },
    { name: '猴痘概念', value: 8 },
    { name: '云游戏', value: 7 },
    { name: '厦门强科苗概念', value: 11 },
    { name: '毛皮医疗', value: 3 },
    { name: '肝炎概念', value: 11 },
  ],
  turnNegative: [
    { name: '仿制药一致性评价', value: -25 },
    { name: '医药电商', value: -33 },
    { name: '流感', value: -21 },
    { name: '创新药', value: -41 },
    { name: '医药', value: -33 },
    { name: '流感', value: -21 },
    { name: '创新', value: -41 },
    { name: '仿制药一致性评价', value: -25 },
    { name: '医药电商', value: -33 },
    { name: '流感', value: -21 },
    { name: '创新药', value: -41 },
    { name: '仿制药一致性评价', value: -25 },
    { name: '医药电商', value: -33 },
    { name: '流感', value: -21 },
    { name: '创新药', value: -41 },
  ],
  inflowTop: [
    { name: '特斯拉概念', value: 140 },
    { name: 'AI应用', value: 157 },
    { name: 'AI智能体', value: 158 },
    { name: '储能', value: 164 },
    { name: '锂电池概念', value: 178 },
    { name: '算力租赁', value: 183 },
    { name: '扶持券学(CPO)', value: 188 },
    { name: '2025年报预增', value: 194 },
    { name: '东数西算(算力)', value: 195 },
    { name: 'DeepSeek概念', value: 198 },
    { name: '机器人概念', value: 203 },
    { name: '新能源汽车', value: 206 },
    { name: '人民币贬值受益', value: 210 },
    { name: '芯片概念', value: 221 },
    { name: '5G', value: 226 },
    { name: '华为概念', value: 238 },
    { name: '人工智能', value: 248 },
    { name: '数据中心', value: 259 },
    { name: '深股通', value: 278 },
    { name: '融资融券', value: 298 },
  ],
  outflowTop: [
    { name: '特斯拉概念', value: -140 },
    { name: 'AI应用', value: -157 },
    { name: 'AI智能体', value: -158 },
    { name: '储能', value: -164 },
    { name: '锂电池概念', value: -178 },
    { name: '算力租赁', value: -183 },
    { name: '扶持券学(CPO)', value: -188 },
    { name: '2025年报预增', value: -194 },
    { name: '东数西算(算力)', value: -195 },
    { name: 'DeepSeek概念', value: -198 },
    { name: '机器人概念', value: -203 },
    { name: '新能源汽车', value: -206 },
    { name: '人民币贬值受益', value: -210 },
    { name: '芯片概念', value: -221 },
    { name: '5G', value: -226 },
    { name: '华为概念', value: -238 },
    { name: '人工智能', value: -248 },
    { name: '数据中心', value: -259 },
    { name: '深股通', value: -278 },
    { name: '融资融券', value: -298 },
  ],
  acceleratingIn: [
    { name: '融资融券', value: 1585 },
    { name: '深股通', value: 1298 },
    { name: '数据中心', value: 946 },
    { name: '人工智能', value: 831 },
    { name: '华为概念', value: 702 },
    { name: '人民币贬值受益', value: 763 },
    { name: '机器人概念', value: 280 },
    { name: '锂电池概念', value: 212 },
    { name: '储能', value: 507 },
    { name: '2025年报预增', value: 447 },
    { name: '沪股通', value: 443 },
    { name: '共封接光学(CPO)', value: 412 },
    { name: 'DeepSeek概念', value: 401 },
    { name: '国企改革', value: 367 },
  ],
  acceleratingOut: [
    { name: '融资融券', value: -1585 },
    { name: '深股通', value: -1298 },
    { name: '数据中心', value: -946 },
    { name: '人工智能', value: -831 },
    { name: '华为概念', value: -702 },
    { name: '人民币贬值受益', value: -763 },
    { name: '机器人概念', value: -280 },
    { name: '锂电池概念', value: -212 },
    { name: '储能', value: -507 },
    { name: '2025年报预增', value: -447 },
    { name: '沪股通', value: -443 },
    { name: '共封接光学(CPO)', value: -412 },
    { name: 'DeepSeek概念', value: -401 },
    { name: '国企改革', value: -367 },
  ],
  windowTop: [
    { name: '芯片概念', leader: '利尔达', value: 509 },
    { name: '数据中心', leader: '大普微', value: 482 },
    { name: '汽车电子', leader: '利尔达', value: 361 },
    { name: '共封接光学(CPO)', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
    { name: '液冷服务器', leader: '利尔达', value: 361 },
  ],
  lineDates: ['04-11', '04-14', '04-15', '04-16', '04-17'],
  lineSeries: [
    { name: '融资融券', color: '#d91b3c', data: [180, 230, 195, 360, 428] },
    { name: '深股通', color: '#61a60e', data: [120, 148, 186, 220, 300] },
    { name: '数据中心', color: '#086788', data: [-70, 40, 110, 190, 259] },
    { name: '华为概念', color: '#f59e1b', data: [88, 130, 155, 190, 238] },
  ],
  sectorRows: [
    { name: '共封接光学(CPO)', code: '886033.TI', leader: '优迅股份', net: 264, dayDelta: 76, leaderPct: 20, industryPct: 3.76, fiveDaySum: 238, streak: '2红', streakType: 'red', inflow: 1765, outflow: 1501, rankDelta: 293, type: 'in', isLimitUp: true, abnormal: true },
    { name: '液冷服务器', code: '886066.TI', leader: '利尔达', net: 361, dayDelta: 135, leaderPct: 12.48, industryPct: 2.97, fiveDaySum: 509, streak: '4红', streakType: 'red', inflow: 1420, outflow: 1059, rankDelta: 186, type: 'in', isLimitUp: true, abnormal: true },
    { name: '数据中心', code: '885467.TI', leader: '大普微', net: 482, dayDelta: 337, leaderPct: 15.62, industryPct: 4.18, fiveDaySum: 482, streak: '3红', streakType: 'red', inflow: 1988, outflow: 1506, rankDelta: -125, type: 'in', isLimitUp: false, abnormal: true },
    { name: '汽车电子', code: '885598.TI', leader: '利尔达', net: 361, dayDelta: 135, leaderPct: 8.84, industryPct: 2.2, fiveDaySum: 361, streak: '2红', streakType: 'red', inflow: 1295, outflow: 934, rankDelta: 0, type: 'in', isLimitUp: true, abnormal: false },
    { name: '人工智能', code: '885728.TI', leader: '华策影视', net: 248, dayDelta: 91, leaderPct: 6.12, industryPct: 1.76, fiveDaySum: 657, streak: '1绿', streakType: 'green', inflow: 1187, outflow: 939, rankDelta: 74, type: 'in', isLimitUp: false, abnormal: false },
    { name: '华为概念', code: '885806.TI', leader: '赛力斯', net: 238, dayDelta: 64, leaderPct: 4.93, industryPct: 1.55, fiveDaySum: 512, streak: '2红', streakType: 'red', inflow: 1090, outflow: 852, rankDelta: 51, type: 'in', isLimitUp: false, abnormal: false },
    { name: '医药电商', code: '885742.TI', leader: '第一医药', net: -330, dayDelta: -128, leaderPct: -4.21, industryPct: -1.42, fiveDaySum: -1508, streak: '3绿', streakType: 'green', inflow: 778, outflow: 1108, rankDelta: -88, type: 'out', isLimitUp: false, abnormal: true },
    { name: '创新药', code: '885520.TI', leader: '康弘药业', net: -410, dayDelta: -207, leaderPct: -5.15, industryPct: -2.13, fiveDaySum: -1290, streak: '2绿', streakType: 'green', inflow: 895, outflow: 1305, rankDelta: -144, type: 'out', isLimitUp: false, abnormal: true },
    { name: '流感', code: '885736.TI', leader: '鲁抗医药', net: -210, dayDelta: -76, leaderPct: -2.52, industryPct: -0.88, fiveDaySum: -522, streak: '1绿', streakType: 'green', inflow: 642, outflow: 852, rankDelta: 12, type: 'out', isLimitUp: false, abnormal: false },
    { name: '机器人概念', code: '885517.TI', leader: '卧龙电驱', net: 203, dayDelta: 54, leaderPct: 7.23, industryPct: 1.39, fiveDaySum: 3184, streak: '5红', streakType: 'red', inflow: 1331, outflow: 1128, rankDelta: 99, type: 'in', isLimitUp: true, abnormal: false },
  ],
})

const summary = computed(() => mockData.summary)

const lineLegend = computed(() => mockData.lineSeries.map(({ name, color }) => ({ name, color })))
const filteredSectorRows = computed(() => {
  let rows = mockData.sectorRows
  if (activeDetailTab.value === 'limitUp') {
    rows = rows.filter(row => row.isLimitUp)
  }
  if (activeDetailFilter.value === 'in') {
    rows = rows.filter(row => row.type === 'in')
  } else if (activeDetailFilter.value === 'out') {
    rows = rows.filter(row => row.type === 'out')
  } else if (activeDetailFilter.value === 'abnormal') {
    rows = rows.filter(row => row.abnormal)
  }
  return rows
})

const lineChartRef = ref(null)
let lineChart = null

function fmtNumber(value) {
  return Number(value || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 1,
  })
}

function fmtSigned(value, digits = 1) {
  const num = Number(value || 0)
  const formatted = num.toLocaleString('zh-CN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${num > 0 ? '+' : ''}${formatted}`
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}

function rankDeltaClass(value) {
  if (Number(value) > 0) return 'up'
  if (Number(value) < 0) return 'down'
  return 'flat'
}

function formatRankDelta(value) {
  const num = Number(value || 0)
  if (num > 0) return `↑${num}`
  if (num < 0) return `↓${Math.abs(num)}`
  return '—'
}

function barWidth(value) {
  const max = Math.max(...mockData.inflowTop.map(item => Math.abs(item.value)))
  return `${Math.max(8, Math.round((Math.abs(value) / max) * 100))}%`
}

function readPayloadField(source, camelKey, snakeKey = '') {
  return source?.[camelKey] ?? (snakeKey ? source?.[snakeKey] : undefined)
}

function normalizeSectorFlowPayload(payload) {
  if (!payload || typeof payload !== 'object') return null

  const source = payload.data && typeof payload.data === 'object' ? payload.data : payload
  const nextData = {}
  const sourceQuery = source.query || {}
  const nextQuery = {
    baseDate: readPayloadField(sourceQuery, 'baseDate', 'base_date') ?? readPayloadField(source, 'baseDate', 'base_date'),
    pullCount: readPayloadField(sourceQuery, 'pullCount', 'pull_count') ?? readPayloadField(source, 'pullCount', 'pull_count'),
    window: readPayloadField(sourceQuery, 'window'),
    metric: readPayloadField(sourceQuery, 'metric'),
  }
  Object.keys(nextQuery).forEach(key => nextQuery[key] === undefined && delete nextQuery[key])
  if (Object.keys(nextQuery).length) nextData.query = nextQuery

  const summaryPayload = readPayloadField(source, 'summary')
  if (summaryPayload && typeof summaryPayload === 'object') {
    nextData.summary = summaryPayload
  }

  const textFields = [
    ['flipRange', 'flip_range'],
    ['rankBaseDate', 'rank_base_date'],
  ]
  textFields.forEach(([camelKey, snakeKey]) => {
    const value = readPayloadField(source, camelKey, snakeKey)
    if (value !== undefined && value !== null && value !== '') nextData[camelKey] = value
  })

  const listFields = [
    ['turnPositive', 'turn_positive'],
    ['turnNegative', 'turn_negative'],
    ['inflowTop', 'inflow_top'],
    ['outflowTop', 'outflow_top'],
    ['acceleratingIn', 'accelerating_in'],
    ['acceleratingOut', 'accelerating_out'],
    ['windowTop', 'window_top'],
    ['lineDates', 'line_dates'],
    ['lineSeries', 'line_series'],
    ['sectorRows', 'sector_rows'],
  ]
  listFields.forEach(([camelKey, snakeKey]) => {
    const value = readPayloadField(source, camelKey, snakeKey)
    if (Array.isArray(value) && value.length) nextData[camelKey] = value
  })

  return Object.keys(nextData).length ? nextData : null
}

function applySectorFlowData(data) {
  if (data.query) Object.assign(query, data.query)
  if (data.summary) Object.assign(mockData.summary, data.summary)

  const fields = [
    'flipRange',
    'rankBaseDate',
    'turnPositive',
    'turnNegative',
    'inflowTop',
    'outflowTop',
    'acceleratingIn',
    'acceleratingOut',
    'windowTop',
    'lineDates',
    'lineSeries',
    'sectorRows',
  ]
  fields.forEach(field => {
    if (data[field] !== undefined) mockData[field] = data[field]
  })
}

async function loadSectorFlowData(extraParams = {}) {
  try {
    const payload = await getCapitalSectorFlow({
      base_date: query.baseDate,
      window: query.window,
      metric: query.metric,
      ...extraParams,
    })
    const normalized = normalizeSectorFlowPayload(payload)
    if (!normalized) return false

    applySectorFlowData(normalized)
    await nextTick()
    renderLineChart()
    return true
  } catch (error) {
    console.debug('[sector flow fallback]', error?.message || error)
    return false
  }
}

async function confirmPull() {
  const loaded = await loadSectorFlowData({
    refresh: true,
    pull_count: query.pullCount,
  })
  ElMessage.success(loaded ? '已拉取接口数据' : '已使用模拟数据更新')
}

function goLatest() {
  query.baseDate = '2026-04-17'
  ElMessage.success('已回到最新基准日')
}

async function refreshPage() {
  const loaded = await loadSectorFlowData({ refresh: true })
  ElMessage.success(loaded ? '接口数据已刷新' : '模拟数据已刷新')
  if (!loaded) renderLineChart()
}

function renderLineChart() {
  if (!lineChartRef.value) return
  lineChart = lineChart || echarts.init(lineChartRef.value)
  lineChart.setOption({
    grid: { left: 44, right: 22, top: 22, bottom: 28 },
    tooltip: {
      trigger: 'axis',
      valueFormatter: value => `${value} 万`,
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: mockData.lineDates,
      axisLine: { lineStyle: { color: '#dfe5ef' } },
      axisTick: { show: false },
      axisLabel: { color: '#8a97ad', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#8a97ad', fontSize: 11 },
      splitLine: { lineStyle: { color: '#eef2f7' } },
    },
    series: mockData.lineSeries.map(item => ({
      name: item.name,
      type: 'line',
      smooth: true,
      showSymbol: false,
      lineStyle: { width: 3, color: item.color },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0,
          y: 0,
          x2: 0,
          y2: 1,
          colorStops: [
            { offset: 0, color: `${item.color}26` },
            { offset: 1, color: `${item.color}00` },
          ],
        },
      },
      data: item.data,
    })),
  })
}

function resizeCharts() {
  lineChart?.resize()
}

onMounted(async () => {
  await nextTick()
  renderLineChart()
  loadSectorFlowData()
  window.addEventListener('resize', resizeCharts)
})

onActivated(() => {
  nextTick(() => resizeCharts())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  lineChart?.dispose()
  lineChart = null
})
</script>

<style scoped>
.sector-flow-page {
  min-height: 100%;
  padding: 18px;
  background: #f2f5fa;
  color: #0f172a;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.control-bar {
  display: grid;
  grid-template-columns: 250px 205px 340px 286px 132px 112px;
  gap: 14px;
  align-items: center;
  margin-bottom: 14px;
}

.control-pill,
.metric-switch,
.soft-btn {
  height: 40px;
  border-radius: 20px;
  background: #ffffff;
  border: none;
  box-shadow: 0 8px 20px rgba(42, 56, 89, 0.06);
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 0 20px;
}

.date-pill strong {
  min-width: 86px;
}

.draw-pill {
  justify-content: space-between;
}

.muted,
.summary-label,
.summary-note {
  color: #8090b3;
  font-size: 13px;
}

.window-switch {
  height: 40px;
  padding: 6px 14px;
  border-radius: 20px;
  background: #ffffff;
  box-shadow: 0 8px 20px rgba(42, 56, 89, 0.06);
}

.window-switch :deep(.el-segmented__item) {
  min-width: 94px;
  height: 28px;
  border-radius: 9px;
}

.window-switch :deep(.el-segmented__item-selected) {
  background: #e84d57;
}

.window-switch :deep(.el-segmented__item-selected .el-segmented__item-label) {
  color: #ffffff;
  font-weight: 700;
}

.metric-switch {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: center;
  padding: 5px;
}

.metric-switch button {
  height: 30px;
  border: none;
  border-radius: 16px;
  background: transparent;
  color: #111827;
  font-weight: 700;
  cursor: pointer;
}

.metric-switch button.active {
  color: #e2434d;
  background: #f2f5fa;
  box-shadow: inset 0 0 0 2px #e8edf5;
}

.metric-switch .badge {
  position: absolute;
  right: 10px;
  top: -4px;
  min-width: 15px;
  height: 15px;
  padding: 0 4px;
  border-radius: 4px;
  background: #ff9f0a;
  color: #fff;
  font-size: 11px;
  line-height: 15px;
  text-align: center;
}

.soft-btn {
  color: #111827;
  font-weight: 700;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 28px;
  margin-bottom: 18px;
}

.summary-card,
.panel {
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.02);
}

.summary-card {
  min-height: 150px;
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 24px 28px;
}

.icon-wrap {
  width: 86px;
  height: 86px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  font-size: 42px;
}

.icon-wrap.blue {
  color: #1688ed;
  background: #e7f4fb;
}

.icon-wrap.cyan {
  color: #ffffff;
  background: #d9fbf4;
}

.icon-wrap.cyan .el-icon {
  width: 50px;
  height: 50px;
  border-radius: 50%;
  background: #12b9df;
  display: grid;
  place-items: center;
  font-size: 30px;
}

.icon-wrap.amber {
  color: #f2ad32;
  background: #fffbea;
}

.icon-wrap.rose {
  color: #ef8b9a;
  background: #fde4e9;
}

.summary-value {
  margin: 12px 0 8px;
  color: #111827;
  font-size: 24px;
  font-weight: 800;
  line-height: 1;
  letter-spacing: 0;
}

.summary-value.fall,
.fall {
  color: #008760;
}

.rise {
  color: #d91b3c;
}

.neutral {
  color: #8792a8;
}

.down {
  color: #008760;
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(480px, 1.08fr) minmax(560px, 1fr);
  gap: 30px;
  margin-bottom: 20px;
}

.panel {
  padding: 18px 24px;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  color: #111827;
}

.panel-header span,
.date-range,
.rank-base {
  color: #7282a7;
  font-size: 12px;
}

.flip-panel {
  min-height: 380px;
}

.flip-section + .flip-section {
  margin-top: 24px;
}

.flip-title,
.mini-heading,
.rank-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 700;
  margin-bottom: 12px;
}

.flip-title span,
.mini-heading span,
.rank-title span {
  width: 6px;
  height: 18px;
  border-radius: 4px;
}

.red span {
  background: #d91b3c;
}

.green span {
  background: #16875f;
}

.red {
  color: #d91b3c;
}

.green {
  color: #16875f;
}

.tag-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(92px, 1fr));
  gap: 12px;
}

.flow-tag {
  min-height: 26px;
  padding: 6px 10px;
  border-radius: 14px;
  background: #f8fafc;
  color: #263244;
  font-size: 12px;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.flow-tag b {
  font-weight: 700;
}

.rank-panel {
  min-height: 380px;
}

.rank-head {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.rank-head .green {
  justify-self: end;
}

.dual-rank {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 28px;
}

.rank-list {
  display: grid;
  gap: 4px;
}

.rank-row {
  display: grid;
  grid-template-columns: 86px 1fr 38px;
  align-items: center;
  gap: 8px;
  min-height: 14px;
  font-size: 11px;
}

.rank-row.out {
  grid-template-columns: 38px 1fr 96px;
}

.rank-name {
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rank-num {
  color: #667596;
  font-size: 10px;
  text-align: right;
}

.rank-row.out .rank-num {
  text-align: left;
}

.bar-track {
  height: 4px;
  display: flex;
  align-items: center;
}

.bar-track.left {
  justify-content: flex-end;
}

.bar-track.right {
  justify-content: flex-start;
}

.bar {
  height: 4px;
  border-radius: 999px;
}

.red-bar {
  background: #c91837;
}

.green-bar {
  background: #3e9a73;
}

.bottom-grid {
  display: grid;
  grid-template-columns: minmax(300px, 0.9fr) minmax(420px, 1.35fr) minmax(300px, 0.75fr);
  gap: 20px;
}

.bottom-grid .panel {
  min-height: 430px;
}

.acceleration-panel,
.line-panel,
.window-panel {
  display: flex;
  flex-direction: column;
}

.panel h3 {
  margin: 0 0 16px;
  color: #0f172a;
  font-size: 15px;
  line-height: 1.2;
}

.acceleration-columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 30px;
  flex: 1;
  align-content: start;
}

.mini-row {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  min-height: 23px;
  padding: 4px 0;
  border-bottom: 1px solid #eef2f7;
  color: #172033;
  font-size: 12px;
}

.compact {
  margin-bottom: 2px;
}

.legend-list {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  font-size: 12px;
}

.legend-list span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #5c6b89;
}

.legend-list i {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.line-chart {
  width: 100%;
  flex: 1;
  min-height: 340px;
  height: 340px;
}

.window-card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  flex: 1;
  align-content: start;
  max-height: 360px;
  overflow-y: auto;
  padding-right: 2px;
}

.window-card {
  position: relative;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 10px;
  min-height: 60px;
  padding: 10px 12px 9px 34px;
  border-radius: 8px;
  background: #f8fafc;
  box-shadow: inset 0 0 0 1px #f0f3f8;
}

.window-rank {
  position: absolute;
  left: 0;
  top: 0;
  height: 18px;
  min-width: 22px;
  border-radius: 6px;
  background: #ef4a61;
  color: #fff;
  font-size: 11px;
  font-weight: 800;
  line-height: 18px;
  text-align: center;
}

.window-card:nth-child(2) .window-rank {
  background: #ff9f36;
}

.window-card:nth-child(3) .window-rank {
  background: #2f6bff;
}

.window-card:nth-child(n + 4) .window-rank {
  background: #cfd5df;
}

.window-name {
  color: #172033;
  font-size: 13px;
  font-weight: 700;
}

.window-leader {
  margin-top: 4px;
  color: #8391aa;
  font-size: 11px;
}

.detail-panel {
  margin-top: 20px;
  padding: 18px 16px 28px;
  border-radius: 8px;
  background: #ffffff;
}

.detail-tabs {
  display: flex;
  align-items: center;
  gap: 42px;
  height: 36px;
  padding-left: 24px;
  border-bottom: 1px solid #e7ebf2;
}

.detail-tabs button {
  position: relative;
  height: 36px;
  border: none;
  background: transparent;
  color: #0f172a;
  font-size: 16px;
  font-weight: 800;
  cursor: pointer;
}

.detail-tabs button.active {
  color: #0089ff;
}

.detail-tabs button.active::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 3px;
  border-radius: 3px;
  background: #0089ff;
}

.detail-toolbar {
  display: grid;
  grid-template-columns: 340px 170px 1fr 42px;
  gap: 12px;
  align-items: center;
  padding: 20px 0 14px;
}

.detail-filter {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  height: 38px;
  padding: 4px;
  border-radius: 20px;
  background: #f1f4fa;
}

.detail-filter button {
  border: none;
  border-radius: 17px;
  background: transparent;
  color: #2d3748;
  font-weight: 800;
  cursor: pointer;
}

.detail-filter button.active {
  background: #078af0;
  color: #ffffff;
  box-shadow: 0 8px 16px rgba(0, 137, 255, 0.22);
}

.detail-date {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 38px;
  border-radius: 19px;
  background: #f2f5fa;
  color: #172033;
  font-size: 13px;
}

.threshold-note {
  color: #8090b3;
  font-size: 13px;
}

.setting-btn {
  width: 38px;
  height: 38px;
  border: none;
  border-radius: 50%;
  background: #f2f5fa;
  color: #7b879a;
  font-size: 20px;
  cursor: pointer;
}

.detail-table-wrap {
  overflow-x: auto;
}

.detail-table {
  width: 100%;
  min-width: 1280px;
  border-collapse: collapse;
  table-layout: fixed;
}

.detail-table thead {
  background: #f2f5fa;
}

.detail-table th {
  height: 48px;
  color: #68758f;
  font-size: 13px;
  font-weight: 800;
  text-align: left;
}

.detail-table td {
  height: 45px;
  border-bottom: 1px solid #edf1f6;
  color: #182235;
  font-size: 12px;
  vertical-align: middle;
}

.detail-table th,
.detail-table td {
  padding: 0 12px;
}

.detail-table .col-rank {
  width: 110px;
}

.rank-cell {
  display: flex;
  align-items: center;
  gap: 18px;
}

.rank-delta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 18px;
  padding: 0 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 700;
}

.rank-delta.up {
  background: #fff0f2;
  color: #ef4a61;
}

.rank-delta.down {
  background: #ebfaf2;
  color: #1a9a67;
}

.rank-delta.flat {
  background: #edf0f4;
  color: #9aa4b4;
}

.sector-cell {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.sector-cell strong {
  font-size: 12px;
  color: #172033;
}

.sector-cell small {
  color: #7f8aa1;
  font-size: 10px;
}

.streak-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 44px;
  height: 20px;
  padding: 0 10px;
  border-radius: 3px;
  color: #ffffff;
  font-weight: 800;
}

.streak-pill.red {
  background: #d9001b;
}

.streak-pill.green {
  background: #169260;
}

.slash {
  color: #9aa4b4;
}

@media (max-width: 1440px) {
  .control-bar {
    grid-template-columns: repeat(3, minmax(220px, 1fr));
  }

  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .main-grid,
  .bottom-grid,
  .detail-toolbar {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .sector-flow-page {
    padding: 12px;
  }

  .control-bar,
  .summary-grid,
  .dual-rank,
  .acceleration-columns {
    grid-template-columns: 1fr;
  }

  .summary-card {
    min-height: 120px;
    padding: 20px;
  }

  .tag-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .window-card-grid {
    grid-template-columns: 1fr;
  }

  .detail-tabs {
    gap: 24px;
    padding-left: 8px;
  }
}
</style>
