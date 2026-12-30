<template>
  <div class="market-analysis-page" v-loading="loading">
    <!-- 顶部指挥栏 -->
    <header class="ma-top-bar">
      <div class="ma-brand">
        <div class="ma-title-row">
          <h1 class="ma-title">市场分析 · 情绪连板与资金8态指挥舱</h1>
          <el-tag v-if="isMockData" size="small" type="warning" effect="plain">原型样例数据</el-tag>
          <el-tag v-else-if="fund8Date" size="small" type="info" effect="plain">8态数据日: {{ fund8Date }}</el-tag>
        </div>
        <p class="ma-subtitle">
          全量 17 项市场情绪连板指标 + 龙虎榜席位「加仓 / 新进 / 转买 / 回补 / 减仓 / 转卖 / 续卖 / 离场」8 态攻防行为
        </p>
      </div>

      <div class="ma-ticker-strip" v-if="latestRow">
        <span class="ticker-badge">最新盘面</span>
        <span class="ticker-item">涨停 <strong class="num-rise">{{ latestRow.limitUp }}</strong></span>
        <span class="ticker-item">炸板 <strong class="num-warn">{{ latestRow.broken }}</strong></span>
        <span class="ticker-item">跌停 <strong class="num-fall">{{ latestRow.limitDown }}</strong></span>
        <span class="ticker-item">炸板率 <strong class="num-warn">{{ latestRow.brokenRate }}%</strong></span>
        <span class="ticker-item">高度 <strong class="num-rise">{{ latestRow.maxBoard }}板</strong></span>
        <span class="ticker-item">
          资金净进攻<template v-if="latestFund8Row?.date">({{ latestFund8Row.date.slice(5) }})</template>
          <strong :class="latestFund8.netAmt >= 0 ? 'num-rise' : 'num-fall'">
            {{ latestFund8.netAmt >= 0 ? '+' : '' }}{{ latestFund8.netAmt }}亿 ({{ latestFund8.attackRatio }}%)
          </strong>
        </span>
      </div>

      <div class="ma-actions">
        <el-button size="small" type="primary" @click="loadData(true)" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新数据
        </el-button>
      </div>
    </header>

    <!-- 5 个核心 KPI 卡片 -->
    <section class="ma-kpi-grid" v-if="latestRow">
      <div class="ma-kpi-card">
        <div class="kpi-label">
          <span>最新涨停数</span>
          <span class="kpi-tag">情绪核心</span>
        </div>
        <div class="kpi-val num-rise">{{ latestRow.limitUp }}</div>
        <div class="kpi-sub">
          <span>
            较上日
            <strong :class="(latestRow.limitUp - (prevRow?.limitUp ?? latestRow.limitUp)) >= 0 ? 'num-rise' : 'num-fall'">
              {{ diffText(latestRow.limitUp - (prevRow?.limitUp ?? latestRow.limitUp)) }}
            </strong>
          </span>
          <span>连板 <strong class="num-rise">{{ latestRow.consecutive }}</strong> · 晋级 <strong class="num-rise">{{ latestRow.promotion }}</strong></span>
        </div>
      </div>

      <div class="ma-kpi-card">
        <div class="kpi-label">
          <span>最新跌停数</span>
          <span class="kpi-tag">风险水位</span>
        </div>
        <div class="kpi-val num-fall">{{ latestRow.limitDown }}</div>
        <div class="kpi-sub">
          <span>
            较上日
            <strong :class="(latestRow.limitDown - (prevRow?.limitDown ?? latestRow.limitDown)) <= 0 ? 'num-fall' : 'num-warn'">
              {{ diffText(latestRow.limitDown - (prevRow?.limitDown ?? latestRow.limitDown)) }}
            </strong>
          </span>
          <span :class="latestRow.limitDown <= 10 ? '' : 'num-warn'">{{ latestRow.limitDown <= 10 ? '市场恐慌收敛' : '注意亏钱效应' }}</span>
        </div>
      </div>

      <div class="ma-kpi-card">
        <div class="kpi-label">
          <span>平均涨停（近{{ rows.length }}日）</span>
          <span class="kpi-tag">均值锚点</span>
        </div>
        <div class="kpi-val num-rise">{{ avgMetrics.limitUp }} 个</div>
        <div class="kpi-sub">
          <span>连板率均值 <strong class="num-rise">{{ avgMetrics.consecutiveRate }}%</strong></span>
          <span>炸板率均值 <strong class="num-warn">{{ avgMetrics.brokenRate }}%</strong></span>
        </div>
      </div>

      <div class="ma-kpi-card">
        <div class="kpi-label">
          <span>平均成交额（近{{ rows.length }}日）</span>
          <span class="kpi-tag">量能中枢</span>
        </div>
        <div class="kpi-val num-cyan">{{ avgMetrics.amount.toLocaleString() }} 亿</div>
        <div class="kpi-sub">
          <span>当日 {{ latestRow.marketAmount.toLocaleString() }} 亿</span>
          <span><strong class="num-rise">涨 {{ latestRow.riseCount }}</strong> / <strong class="num-fall">跌 {{ latestRow.fallCount }}</strong></span>
        </div>
      </div>

      <div class="ma-kpi-card highlight">
        <div class="kpi-label">
          <span>资金8态净进攻度<template v-if="latestFund8Row?.date">（{{ latestFund8Row.date }}）</template></span>
          <span class="kpi-tag accent">
            {{ latestFund8Row?.date === latestRow?.date && latestFund8Row?.hasFund8 ? '今日已出榜' : '今日盘后更新' }}
          </span>
        </div>
        <div class="kpi-val" :class="latestFund8.netAmt >= 0 ? 'num-rise' : 'num-fall'">
          {{ latestFund8.netAmt >= 0 ? '+' : '' }}{{ latestFund8.netAmt }} 亿
        </div>
        <div class="kpi-sub">
          <span>进攻 {{ latestFund8.attackCount }} 席 ({{ latestFund8.attackRatio }}%)</span>
          <span>撤退 {{ latestFund8.retreatCount }} 席 ({{ (100 - latestFund8.attackRatio).toFixed(1) }}%)</span>
        </div>
      </div>
    </section>

    <!-- 中部交互可视化区 -->
    <section class="ma-viz-grid">
      <!-- 左侧：情绪连板 × 资金8态联动图 -->
      <div class="ma-panel">
        <div class="ma-panel-head">
          <div>
            <div class="panel-title">情绪连板 × 资金8态行为联动趋势</div>
            <div class="panel-sub">上方折线追踪涨停家数，下方堆叠柱对比「进攻态 vs 撤退态」，点击柱子联动右侧单日分布</div>
          </div>
          <div class="seg-group">
            <button
              class="seg-btn"
              :class="{ active: chartUnit === 'count' }"
              @click="chartUnit = 'count'"
            >
              家数/席位数
            </button>
            <button
              class="seg-btn"
              :class="{ active: chartUnit === 'amount' }"
              @click="chartUnit = 'amount'"
            >
              净额(亿元)
            </button>
          </div>
        </div>
        <div ref="chartRef" class="ma-chart-box"></div>
      </div>

      <!-- 右侧：单日资金8态攻防分布 + 最高标卡片 -->
      <div class="ma-panel" v-if="selectedRow">
        <div class="ma-panel-head">
          <div>
            <div class="panel-title">单日资金8态攻防分布 · {{ selectedRow.date }}</div>
            <div class="panel-sub">点击左侧趋势图或下方明细任意行可实时切换日期</div>
          </div>
          <span
            v-if="!selectedRow.hasFund8"
            class="mood-pill muted"
            title="交易所龙虎榜于盘后 17:30 左右公布"
          >
            待出榜（盘后更新）
          </span>
          <span v-else class="mood-pill" :class="selectedFund8.netAmt >= 0 ? 'rise' : 'fall'">
            {{ selectedFund8.netAmt >= 0 ? '进攻占优' : '撤退占优' }}
          </span>
        </div>

        <div class="state-summary-bar">
          <div class="state-attack-seg" :style="{ width: `${selectedFund8.attackRatio}%` }"></div>
          <div class="state-retreat-seg" :style="{ width: `${100 - selectedFund8.attackRatio}%` }"></div>
        </div>

        <div class="state-columns">
          <div class="state-group-box">
            <div class="state-group-title num-rise">
              <span>做多进攻态</span>
              <span>{{ selectedFund8.attackCount }} 席 / +{{ selectedFund8.attackAmt }}亿</span>
            </div>
            <div v-for="st in ATTACK_STATES" :key="st.key" class="state-row">
              <div class="state-row-top">
                <span class="state-name" :title="st.desc">{{ st.label }}</span>
                <span class="state-num">
                  {{ selectedRow[st.key]?.c || 0 }}席 / +{{ (selectedRow[st.key]?.a || 0).toFixed(1) }}亿
                </span>
              </div>
              <div class="state-bar-bg">
                <div
                  class="state-bar-fill"
                  :style="{
                    width: `${calcStatePercent(selectedRow[st.key]?.c || 0)}%`,
                    backgroundColor: st.color
                  }"
                ></div>
              </div>
            </div>
          </div>

          <div class="state-group-box">
            <div class="state-group-title num-fall">
              <span>派发撤退态</span>
              <span>{{ selectedFund8.retreatCount }} 席 / {{ selectedFund8.retreatAmt }}亿</span>
            </div>
            <div v-for="st in RETREAT_STATES" :key="st.key" class="state-row">
              <div class="state-row-top">
                <span class="state-name" :title="st.desc">{{ st.label }}</span>
                <span class="state-num">
                  {{ selectedRow[st.key]?.c || 0 }}席 / {{ (selectedRow[st.key]?.a || 0).toFixed(1) }}亿
                </span>
              </div>
              <div class="state-bar-bg">
                <div
                  class="state-bar-fill"
                  :style="{
                    width: `${calcStatePercent(selectedRow[st.key]?.c || 0)}%`,
                    backgroundColor: st.color
                  }"
                ></div>
              </div>
            </div>
          </div>
        </div>

        <div class="leader-mini-card">
          <div class="leader-info">
            <div class="leader-stocks">
              <span class="leader-badge">{{ selectedRow.maxBoard }}板 · 最高连板股</span>
              <template v-for="(stk, idx) in selectedRow.topStocks" :key="stk.code || stk.name">
                <span class="wb-stock-cell">
                  <button
                    class="stock-link-btn"
                    @click="openStockDiag(stk, selectedRow.topStocks)"
                    title="点击查看个股详情"
                  >
                    {{ stk.name }}
                  </button>
                  <button
                    v-if="stk.code"
                    type="button"
                    class="wb-star-inline"
                    :class="{ starred: watchlistStore.has(stk.code) }"
                    :title="watchlistStore.has(stk.code) ? '移出自选' : '加入自选'"
                    @click.stop="toggleStockWatchlist(stk)"
                  >
                    {{ watchlistStore.has(stk.code) ? '★' : '☆' }}
                  </button>
                </span>
                <span v-if="idx < selectedRow.topStocks.length - 1" class="leader-sep">、</span>
              </template>
            </div>
            <div class="leader-meta">
              市场涨幅 {{ selectedRow.marketChange >= 0 ? '+' : '' }}{{ selectedRow.marketChange }}% ·
              上涨 {{ selectedRow.riseCount }} / 下跌 {{ selectedRow.fallCount }} ·
              20CM板 {{ selectedRow.cm20Board }}板
            </div>
          </div>
          <el-button size="small" plain @click="openDayDrawer(selectedRow)">
            查看当日下钻 →
          </el-button>
        </div>
      </div>
    </section>

    <!-- 底部多视图数据矩阵 -->
    <section class="ma-panel">
      <div class="ma-panel-head">
        <div class="ma-toolbar">
          <div class="panel-title">每日市场全景与资金行为明细</div>
          <el-tag size="small" type="info" effect="plain">
            注：龙虎榜盘后公布，盘中未出榜日资金8态显示「待出榜」
          </el-tag>
          <div class="seg-group">
            <button
              v-for="tab in COL_GROUPS"
              :key="tab.key"
              class="seg-btn"
              :class="{ active: colGroup === tab.key }"
              @click="colGroup = tab.key"
            >
              {{ tab.label }}
            </button>
          </div>
        </div>

        <div class="ma-toolbar">
          <el-input
            v-model="searchKeyword"
            size="small"
            clearable
            placeholder="按日期或最高连板股过滤（如 12-08 / 中科）"
            class="ma-search-input"
          />
          <div class="seg-group">
            <button
              class="seg-btn"
              :class="{ active: viewMode === 'table' }"
              @click="viewMode = 'table'"
            >
              全景矩阵表
            </button>
            <button
              class="seg-btn"
              :class="{ active: viewMode === 'cards' }"
              @click="viewMode = 'cards'"
            >
              战报卡片流
            </button>
          </div>
        </div>
      </div>

      <!-- 矩阵表格视图 -->
      <div v-show="viewMode === 'table'" class="ma-table-wrap">
        <table class="ma-table">
          <thead>
            <tr>
              <th
                v-for="col in visibleColumns"
                :key="col.key"
                :class="[col.align || 'right', { sortable: col.sortable !== false }]"
                @click="col.sortable !== false && toggleSort(col.key)"
              >
                {{ col.label }}
                <span v-if="sortKey === col.key" class="sort-arrow">
                  {{ sortOrder === 'asc' ? '↑' : '↓' }}
                </span>
              </th>
              <th class="center">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in filteredSortedRows"
              :key="row.date"
              :class="{ selected: selectedDate === row.date }"
              @click="selectedDate = row.date"
            >
              <td v-for="col in visibleColumns" :key="col.key" :class="col.align || 'right'">
                <template v-if="col.key === 'date'">
                  <strong>{{ row.date }}</strong>
                </template>
                <template v-else-if="col.key === 'topStock'">
                  <div class="table-stock-links" @click.stop>
                    <button
                      v-for="(stk, idx) in row.topStocks"
                      :key="stk.code || stk.name"
                      class="stock-link-btn"
                      @click="openStockDiag(stk, row.topStocks)"
                    >
                      {{ stk.name }}<span v-if="idx < row.topStocks.length - 1">、</span>
                    </button>
                  </div>
                </template>
                <template v-else-if="col.type === 'fund8State'">
                  <span v-if="!row.hasFund8" class="num-muted" title="龙虎榜盘后 17:30 左右公布">待出榜</span>
                  <span v-else :class="col.isAttack ? 'num-rise' : 'num-fall'">
                    {{ row[col.key]?.c || 0 }}席 / {{ col.isAttack ? '+' : '' }}{{ (row[col.key]?.a || 0).toFixed(1) }}亿
                  </span>
                </template>
                <template v-else-if="col.key === 'netAttackAmt'">
                  <span v-if="!row.hasFund8" class="num-muted" title="龙虎榜盘后 17:30 左右公布">待出榜</span>
                  <span v-else :class="calcFund8Summary(row).netAmt >= 0 ? 'num-rise' : 'num-fall'">
                    {{ calcFund8Summary(row).netAmt >= 0 ? '+' : '' }}{{ calcFund8Summary(row).netAmt }}亿
                  </span>
                </template>
                <template v-else-if="col.key === 'marketChange'">
                  <span :class="row.marketChange >= 0 ? 'num-rise' : 'num-fall'">
                    {{ row.marketChange >= 0 ? '+' : '' }}{{ row.marketChange }}%
                  </span>
                </template>
                <template v-else>
                  <span :class="getCellClass(row, col)">{{ formatCell(row, col) }}</span>
                </template>
              </td>
              <td class="center" @click.stop>
                <el-button link type="primary" size="small" @click="openDayDrawer(row)">下钻</el-button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 战报卡片流视图 -->
      <div v-show="viewMode === 'cards'" class="ma-cards-flow">
        <div
          v-for="row in filteredSortedRows"
          :key="row.date"
          class="day-card"
          :class="{ selected: selectedDate === row.date }"
          @click="selectedDate = row.date"
        >
          <div class="day-card-head">
            <span>{{ row.date }}</span>
            <span v-if="!row.hasFund8" class="mood-pill muted">龙虎榜待出榜</span>
            <span v-else class="mood-pill" :class="calcFund8Summary(row).netAmt >= 0 ? 'rise' : 'fall'">
              净进攻 {{ calcFund8Summary(row).netAmt >= 0 ? '+' : '' }}{{ calcFund8Summary(row).netAmt }}亿
            </span>
          </div>
          <div class="day-card-grid">
            <div class="dc-item"><span>涨停/跌停</span><strong class="num-rise">{{ row.limitUp }} / {{ row.limitDown }}</strong></div>
            <div class="dc-item"><span>连板/高度</span><strong>{{ row.consecutive }} / {{ row.maxBoard }}板</strong></div>
            <div class="dc-item"><span>炸板率</span><strong>{{ row.brokenRate }}%</strong></div>
            <div class="dc-item"><span>市场涨跌</span><strong :class="row.marketChange >= 0 ? 'num-rise' : 'num-fall'">{{ row.marketChange >= 0 ? '+' : '' }}{{ row.marketChange }}%</strong></div>
            <div class="dc-item"><span>成交额</span><strong>{{ row.marketAmount }}亿</strong></div>
            <div class="dc-item">
              <span>进攻席占比</span>
              <strong v-if="!row.hasFund8" class="num-muted">待出榜</strong>
              <strong v-else>{{ calcFund8Summary(row).attackRatio }}%</strong>
            </div>
          </div>
          <div class="day-card-foot" @click.stop>
            <div class="day-card-leader">
              最高连板股：
              <button
                v-for="(stk, idx) in row.topStocks"
                :key="stk.code || stk.name"
                class="stock-link-btn"
                @click="openStockDiag(stk)"
              >
                {{ stk.name }}<span v-if="idx < row.topStocks.length - 1">、</span>
              </button>
            </div>
            <el-button link type="primary" size="small" @click="openDayDrawer(row)">复盘下钻 →</el-button>
          </div>
        </div>
      </div>
    </section>

    <!-- 单日市场复盘下钻抽屉 -->
    <el-drawer
      v-model="dayDrawerVisible"
      :title="dayDrawerRow ? `${dayDrawerRow.date} 市场复盘下钻` : '市场复盘下钻'"
      :size="dayDrawerSize"
      :class="{ 'is-resizing-drawer': isDayDrawerResizing }"
      destroy-on-close
    >
      <DrawerResizeHandle
        side="right"
        :active="isDayDrawerResizing"
        :value="dayDrawerWidth"
        :min="dayDrawerMinWidth"
        :max="dayDrawerMaxWidth"
        label="拖拽调整市场复盘侧栏宽度"
        @resize-start="startDayDrawerResize"
        @reset="resetDayDrawerWidth"
        @keydown="handleDayDrawerResizeKeydown"
      />
      <template v-if="dayDrawerRow">
        <div class="drawer-section-title">全量市场情绪指标</div>
        <div class="drawer-kv-grid">
          <div class="drawer-kv-box"><label>涨停家数</label><strong class="num-rise">{{ dayDrawerRow.limitUp }}</strong></div>
          <div class="drawer-kv-box"><label>跌停家数</label><strong class="num-fall">{{ dayDrawerRow.limitDown }}</strong></div>
          <div class="drawer-kv-box"><label>连板家数</label><strong>{{ dayDrawerRow.consecutive }}</strong></div>
          <div class="drawer-kv-box"><label>最高连板</label><strong class="num-rise">{{ dayDrawerRow.maxBoard }}板</strong></div>
          <div class="drawer-kv-box"><label>炸板数</label><strong>{{ dayDrawerRow.broken }}</strong></div>
          <div class="drawer-kv-box"><label>一字板数</label><strong>{{ dayDrawerRow.yizi }}</strong></div>
          <div class="drawer-kv-box"><label>晋级数</label><strong>{{ dayDrawerRow.promotion }}</strong></div>
          <div class="drawer-kv-box"><label>连板率</label><strong>{{ dayDrawerRow.consecutiveRate }}%</strong></div>
          <div class="drawer-kv-box"><label>炸板率</label><strong>{{ dayDrawerRow.brokenRate }}%</strong></div>
          <div class="drawer-kv-box"><label>20CM涨停</label><strong>{{ dayDrawerRow.cm20Count }}</strong></div>
          <div class="drawer-kv-box"><label>20CM连板</label><strong>{{ dayDrawerRow.cm20Board }}</strong></div>
          <div class="drawer-kv-box"><label>全市场涨跌</label><strong :class="dayDrawerRow.marketChange >= 0 ? 'num-rise' : 'num-fall'">{{ dayDrawerRow.marketChange >= 0 ? '+' : '' }}{{ dayDrawerRow.marketChange }}%</strong></div>
          <div class="drawer-kv-box"><label>上涨家数</label><strong class="num-rise">{{ dayDrawerRow.riseCount }}</strong></div>
          <div class="drawer-kv-box"><label>下跌家数</label><strong class="num-fall">{{ dayDrawerRow.fallCount }}</strong></div>
          <div class="drawer-kv-box"><label>两市成交额</label><strong>{{ dayDrawerRow.marketAmount }}亿</strong></div>
        </div>

        <div class="drawer-section-title" style="margin-top: 18px;">当日最高连板股（点击打开个股详情）</div>
        <div class="drawer-leader-box">
          <button
            v-for="stk in dayDrawerRow.topStocks"
            :key="stk.code || stk.name"
            class="drawer-stock-chip"
            @click="openStockDiag(stk)"
          >
            {{ stk.name }} <span v-if="stk.code">({{ stk.code }})</span> →
          </button>
        </div>

        <div class="drawer-section-title" style="margin-top: 18px;">
          资金 8 态详细拆解（席位数 / 净额）
          <span v-if="!dayDrawerRow.hasFund8" class="num-muted" style="font-size: 12px; font-weight: 400;">
            · 龙虎榜盘后公布，暂未出榜
          </span>
        </div>
        <div class="state-columns">
          <div class="state-group-box">
            <div class="state-group-title num-rise">
              <span>做多进攻态</span>
              <span>{{ calcFund8Summary(dayDrawerRow).attackCount }}席</span>
            </div>
            <div v-for="st in ATTACK_STATES" :key="st.key" class="drawer-state-line">
              <span>{{ st.label }}</span>
              <span class="num-rise">{{ dayDrawerRow[st.key]?.c || 0 }}席 / +{{ (dayDrawerRow[st.key]?.a || 0).toFixed(1) }}亿</span>
            </div>
          </div>
          <div class="state-group-box">
            <div class="state-group-title num-fall">
              <span>派发撤退态</span>
              <span>{{ calcFund8Summary(dayDrawerRow).retreatCount }}席</span>
            </div>
            <div v-for="st in RETREAT_STATES" :key="st.key" class="drawer-state-line">
              <span>{{ st.label }}</span>
              <span class="num-fall">{{ dayDrawerRow[st.key]?.c || 0 }}席 / {{ (dayDrawerRow[st.key]?.a || 0).toFixed(1) }}亿</span>
            </div>
          </div>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, watch, inject, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useWatchlistStore } from '@/stores/watchlist'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: dayDrawerWidth,
  drawerSize: dayDrawerSize,
  isResizing: isDayDrawerResizing,
  minWidth: dayDrawerMinWidth,
  maxWidth: dayDrawerMaxWidth,
  startResize: startDayDrawerResize,
  resetWidth: resetDayDrawerWidth,
  handleResizeKeydown: handleDayDrawerResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_market_analysis',
  defaultWidth: 540,
  minWidth: 420,
  maxWidth: 1080,
  side: 'right',
})
import {
  ATTACK_STATES,
  RETREAT_STATES,
  calcFund8Summary,
  getMarketAnalysisOverview
} from '@/api/marketAnalysis'

const COL_GROUPS = [
  { key: 'all', label: '全部字段 (25列)' },
  { key: 'sentiment', label: '情绪与连板' },
  { key: 'fund8', label: '资金8态明细' },
  { key: 'market', label: '大盘量价' }
]

const ALL_COLUMNS = [
  { key: 'date', label: '日期', align: 'left', groups: ['all', 'sentiment', 'fund8', 'market'] },
  { key: 'limitUp', label: '涨停数', groups: ['all', 'sentiment'] },
  { key: 'limitDown', label: '跌停数', groups: ['all', 'sentiment'] },
  { key: 'consecutive', label: '连板数', groups: ['all', 'sentiment'] },
  { key: 'maxBoard', label: '高度(板)', groups: ['all', 'sentiment'] },
  { key: 'broken', label: '炸板数', groups: ['all', 'sentiment'] },
  { key: 'yizi', label: '一字板', groups: ['all', 'sentiment'] },
  { key: 'promotion', label: '晋级数', groups: ['all', 'sentiment'] },
  { key: 'consecutiveRate', label: '连板率', suffix: '%', groups: ['all', 'sentiment'] },
  { key: 'brokenRate', label: '炸板率', suffix: '%', groups: ['all', 'sentiment'] },
  { key: 'cm20Count', label: '20CM涨停', groups: ['all', 'sentiment'] },
  { key: 'cm20Board', label: '20CM连板', groups: ['all', 'sentiment'] },
  { key: 'topStock', label: '最高连板股', align: 'center', sortable: false, groups: ['all', 'sentiment'] },
  { key: 'addPos', label: '加仓', type: 'fund8State', isAttack: true, groups: ['all', 'fund8'] },
  { key: 'newIn', label: '新进', type: 'fund8State', isAttack: true, groups: ['all', 'fund8'] },
  { key: 'turnBuy', label: '转买', type: 'fund8State', isAttack: true, groups: ['all', 'fund8'] },
  { key: 'cover', label: '回补', type: 'fund8State', isAttack: true, groups: ['all', 'fund8'] },
  { key: 'reducePos', label: '减仓', type: 'fund8State', isAttack: false, groups: ['all', 'fund8'] },
  { key: 'turnSell', label: '转卖', type: 'fund8State', isAttack: false, groups: ['all', 'fund8'] },
  { key: 'contSell', label: '续卖', type: 'fund8State', isAttack: false, groups: ['all', 'fund8'] },
  { key: 'exit', label: '离场', type: 'fund8State', isAttack: false, groups: ['all', 'fund8'] },
  { key: 'netAttackAmt', label: '净进攻额', groups: ['all', 'fund8'] },
  { key: 'marketChange', label: '市场涨幅', groups: ['all', 'market'] },
  { key: 'riseCount', label: '上涨家数', groups: ['all', 'market'] },
  { key: 'fallCount', label: '下跌家数', groups: ['all', 'market'] },
  { key: 'marketAmount', label: '成交额(亿)', groups: ['all', 'market'] }
]

const loading = ref(false)
const isMockData = ref(true)
const fund8Date = ref('')
const rows = ref([])
const selectedDate = ref('')
const chartUnit = ref('count')
const colGroup = ref('all')
const viewMode = ref('table')
const searchKeyword = ref('')
const sortKey = ref('date')
const sortOrder = ref('desc')

// 单日复盘下钻抽屉
const dayDrawerVisible = ref(false)
const dayDrawerRow = ref(null)

// 全局个股诊断抽屉联动 & 自选状态
const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()

// ECharts 实例与主题监听
const chartRef = ref(null)
let chartInstance = null
let themeObserver = null

const latestRow = computed(() => rows.value[0] || null)
const prevRow = computed(() => rows.value[1] || null)
const latestFund8Row = computed(() => rows.value.find(r => r.hasFund8) || latestRow.value)
const latestFund8 = computed(() => calcFund8Summary(latestFund8Row.value))

const selectedRow = computed(() => {
  return rows.value.find(r => r.date === selectedDate.value) || latestRow.value
})
const selectedFund8 = computed(() => calcFund8Summary(selectedRow.value))

const avgMetrics = computed(() => {
  if (!rows.value.length) return { limitUp: 0, consecutiveRate: 0, brokenRate: 0, amount: 0 }
  const n = rows.value.length
  const sum = rows.value.reduce(
    (acc, r) => ({
      limitUp: acc.limitUp + (r.limitUp || 0),
      consecutiveRate: acc.consecutiveRate + (r.consecutiveRate || 0),
      brokenRate: acc.brokenRate + (r.brokenRate || 0),
      amount: acc.amount + (r.marketAmount || 0)
    }),
    { limitUp: 0, consecutiveRate: 0, brokenRate: 0, amount: 0 }
  )
  return {
    limitUp: Math.round(sum.limitUp / n),
    consecutiveRate: (sum.consecutiveRate / n).toFixed(1),
    brokenRate: (sum.brokenRate / n).toFixed(1),
    amount: Math.round(sum.amount / n)
  }
})

const maxSingleStateCount = computed(() => {
  if (!selectedRow.value) return 1
  const allKeys = [...ATTACK_STATES, ...RETREAT_STATES].map(s => s.key)
  return Math.max(1, ...allKeys.map(k => selectedRow.value[k]?.c || 0))
})

const visibleColumns = computed(() => {
  return ALL_COLUMNS.filter(col => col.groups.includes(colGroup.value))
})

const filteredSortedRows = computed(() => {
  const kw = searchKeyword.value.trim().toLowerCase()
  const filtered = kw
    ? rows.value.filter(r => r.date.toLowerCase().includes(kw) || (r.topStock || '').toLowerCase().includes(kw))
    : [...rows.value]

  return filtered.sort((a, b) => {
    const va = getSortValue(a, sortKey.value)
    const vb = getSortValue(b, sortKey.value)
    if (va === vb) return 0
    const cmp = va > vb ? 1 : -1
    return sortOrder.value === 'asc' ? cmp : -cmp
  })
})

function getSortValue(row, key) {
  if (key === 'netAttackAmt') return calcFund8Summary(row).netAmt
  const val = row[key]
  if (val && typeof val === 'object' && 'c' in val) return val.c
  return val ?? ''
}

function calcStatePercent(count) {
  return Math.min(100, Math.round((count / maxSingleStateCount.value) * 100))
}

function diffText(delta) {
  if (delta > 0) return `+${delta}`
  return `${delta}`
}

const CELL_TONE_MAP = {
  limitUp: 'num-rise',
  consecutive: 'num-rise',
  maxBoard: 'num-rise',
  promotion: 'num-rise',
  riseCount: 'num-rise',
  limitDown: 'num-fall',
  fallCount: 'num-fall',
  broken: 'num-warn',
  brokenRate: 'num-warn'
}

function getCellClass(row, col) {
  const val = Number(row[col.key] ?? 0)
  if (CELL_TONE_MAP[col.key]) return CELL_TONE_MAP[col.key]
  if (col.key === 'cm20Count' || col.key === 'cm20Board') return val > 0 ? 'num-cyan' : ''
  if (col.key === 'yizi') return val > 0 ? 'num-rise-soft' : ''
  if (col.key === 'consecutiveRate') return val >= 30 ? 'num-rise' : ''
  return ''
}

function formatCell(row, col) {
  const val = row[col.key]
  if (val === null || val === undefined) return '--'
  return col.suffix ? `${val}${col.suffix}` : val
}

function toggleSort(key) {
  if (sortKey.value === key) {
    sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortKey.value = key
    sortOrder.value = 'desc'
  }
}

function openDayDrawer(row) {
  dayDrawerRow.value = row
  dayDrawerVisible.value = true
}

function openStockDiag(stk, contextList = []) {
  if (!stk?.code) {
    ElMessage.info(`暂未绑定「${stk?.name || '该个股'}」代码，待第二部分接入实时数据`)
    return
  }
  openStockDiagnosis?.(stk.code, stk.name, contextList)
}

async function toggleStockWatchlist(stk) {
  if (!stk?.code) return
  const res = await watchlistStore.toggle(stk.code, stk.name || '')
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}

function readCssVar(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

function renderChart() {
  if (!chartRef.value || !rows.value.length) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
    chartInstance.on('click', params => {
      const targetDate = params.name
      if (targetDate) selectedDate.value = targetDate
    })
  }

  const ordered = [...rows.value].reverse()
  const dates = ordered.map(r => r.date)
  const limitUps = ordered.map(r => r.limitUp)
  const attackSeries = ordered.map(r => {
    const s = calcFund8Summary(r)
    return chartUnit.value === 'count' ? s.attackCount : s.attackAmt
  })
  const retreatSeries = ordered.map(r => {
    const s = calcFund8Summary(r)
    return chartUnit.value === 'count' ? -s.retreatCount : s.retreatAmt
  })

  const textSub = readCssVar('--dash-text-sub', '#64748b')
  const gridLine = readCssVar('--dash-table-border', 'rgba(148,163,184,0.2)')
  const tooltipBg = readCssVar('--dash-metric-bg', '#1e293b')
  const tooltipText = readCssVar('--dash-text-label', '#f1f5f9')
  const tooltipBorder = readCssVar('--dash-grid-border', '#334155')

  const maxLimitUp = Math.max(20, ...limitUps)
  const leftBound = Math.ceil(maxLimitUp / 100) * 100
  const maxFundAbs = Math.max(
    10,
    ...attackSeries.map(v => Math.abs(v || 0)),
    ...retreatSeries.map(v => Math.abs(v || 0))
  )
  const fundBound = Math.ceil(maxFundAbs * 1.15)

  chartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: tooltipText, fontSize: 12 },
      formatter(params) {
        const d = params[0]?.axisValue || ''
        const unit = chartUnit.value === 'count' ? '席' : '亿'
        const lines = [`<strong>${d}</strong>`]
        params.forEach(p => {
          const val = p.seriesName === '涨停家数'
            ? `${p.value}家`
            : `${p.value < 0 && chartUnit.value === 'amount' ? '-' : ''}${Math.abs(p.value)}${unit}`
          lines.push(`${p.marker} ${p.seriesName}: <strong>${val}</strong>`)
        })
        return lines.join('<br/>')
      }
    },
    legend: {
      top: 0,
      textStyle: { color: textSub, fontSize: 12 },
      data: ['涨停家数', '进攻态(4态)', '撤退态(4态)']
    },
    grid: { left: 46, right: 50, top: 38, bottom: 26 },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { color: textSub, fontSize: 12, formatter: v => v.slice(5) },
      axisLine: { onZero: true, lineStyle: { color: gridLine } }
    },
    yAxis: [
      {
        type: 'value',
        name: '涨停(家)',
        min: -leftBound,
        max: leftBound,
        splitNumber: 6,
        nameTextStyle: { color: textSub, fontSize: 12 },
        axisLabel: {
          color: textSub,
          fontSize: 12,
          formatter: v => (v >= 0 ? v : '')
        },
        splitLine: { lineStyle: { color: gridLine, type: 'dashed' } }
      },
      {
        type: 'value',
        name: chartUnit.value === 'count' ? '席位(±)' : '净额(亿)',
        min: -fundBound,
        max: fundBound,
        splitNumber: 6,
        nameTextStyle: { color: textSub, fontSize: 12 },
        axisLabel: { color: textSub, fontSize: 12 },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '进攻态(4态)',
        type: 'bar',
        yAxisIndex: 1,
        stack: 'fund8',
        barMaxWidth: 20,
        itemStyle: { color: '#f43f5e', borderRadius: [3, 3, 0, 0] },
        data: attackSeries
      },
      {
        name: '撤退态(4态)',
        type: 'bar',
        yAxisIndex: 1,
        stack: 'fund8',
        barMaxWidth: 20,
        itemStyle: { color: '#10b981', borderRadius: [0, 0, 3, 3] },
        data: retreatSeries
      },
      {
        name: '涨停家数',
        type: 'line',
        yAxisIndex: 0,
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: '#38bdf8' },
        itemStyle: { color: '#38bdf8' },
        data: limitUps
      }
    ]
  }, true)
}

function handleResize() {
  chartInstance?.resize()
}

async function loadData(forceRefresh = false) {
  loading.value = true
  try {
    const res = await getMarketAnalysisOverview({ days: 30, forceRefresh })
    const payload = res?.data || {}
    rows.value = payload.rows || []
    isMockData.value = Boolean(payload.isMock)
    fund8Date.value = payload.fund8Date || ''
    if (!selectedDate.value && rows.value.length) {
      selectedDate.value = payload.fund8Date || rows.value[0].date
    }
    await nextTick()
    renderChart()
  } catch (err) {
    ElMessage.error(err?.message || '加载市场分析数据失败')
  } finally {
    loading.value = false
  }
}

watch(chartUnit, () => renderChart())

onMounted(() => {
  loadData()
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
.market-analysis-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 4px 24px 20px;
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

.num-warn {
  color: #f59e0b;
  font-weight: 700;
}

.num-cyan {
  color: #38bdf8;
  font-weight: 700;
}

.num-rise-soft {
  color: #fb7185;
  font-weight: 600;
}

.num-muted {
  color: var(--dash-text-sub);
  font-weight: 500;
  opacity: 0.75;
}

/* 顶部指挥栏 */
.ma-top-bar {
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

.ma-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.ma-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.ma-subtitle {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.ma-ticker-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  padding: 7px 14px;
  border-radius: 999px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  font-size: 12px;
}

.ticker-badge {
  font-weight: 700;
  color: var(--dash-link);
}

.ticker-item {
  color: var(--dash-text-sub);
}

.ma-actions {
  display: flex;
  gap: 8px;
}

/* 5 个核心 KPI 卡片 */
.ma-kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 1280px) {
  .ma-kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .ma-kpi-grid {
    grid-template-columns: 1fr;
  }
}

.ma-kpi-card {
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-metric-border);
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: var(--dash-panel-shadow);
}

.ma-kpi-card.highlight {
  border-color: var(--dash-grid-border-accent);
  background: var(--dash-box-bg);
}

.kpi-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.kpi-tag {
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
}

.kpi-tag.accent {
  color: var(--dash-link);
  font-weight: 600;
}

.kpi-val {
  font-size: 24px;
  font-weight: 800;
  margin: 6px 0 4px;
  color: var(--dash-number);
}

.kpi-val.num-rise {
  color: #f43f5e;
}

.kpi-val.num-fall {
  color: #10b981;
}

.kpi-val.num-cyan {
  color: #38bdf8;
}

.kpi-sub {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

/* 中部可视化 */
.ma-viz-grid {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 16px;
}

@media (max-width: 1180px) {
  .ma-viz-grid {
    grid-template-columns: 1fr;
  }
}

.ma-panel {
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 12px;
  padding: 16px 18px;
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ma-panel-head {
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
}

.panel-sub {
  font-size: 12px;
  color: var(--dash-text-sub);
  margin-top: 2px;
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
  transition: all 0.15s;
}

.seg-btn.active {
  background: var(--dash-link);
  color: #fff;
}

.ma-chart-box {
  width: 100%;
  height: 310px;
}

.mood-pill {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.mood-pill.rise {
  background: rgba(244, 63, 94, 0.14);
  color: #f43f5e;
}

.mood-pill.fall {
  background: rgba(16, 185, 129, 0.14);
  color: #10b981;
}

.mood-pill.muted {
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
}

.state-summary-bar {
  display: flex;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--dash-tab-bg);
}

.state-attack-seg {
  background: linear-gradient(90deg, #fb7185, #f43f5e);
  transition: width 0.3s;
}

.state-retreat-seg {
  background: linear-gradient(90deg, #34d399, #059669);
  transition: width 0.3s;
}

.state-columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.state-group-box {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.state-group-title {
  font-size: 12px;
  font-weight: 700;
  display: flex;
  justify-content: space-between;
}

.state-row {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.state-row-top {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}

.state-name {
  font-weight: 600;
  color: var(--dash-text-label);
}

.state-num {
  color: var(--dash-text-sub);
  font-variant-numeric: tabular-nums;
}

.state-bar-bg {
  height: 5px;
  border-radius: 4px;
  background: rgba(148, 163, 184, 0.2);
  overflow: hidden;
}

.state-bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.3s;
}

.leader-mini-card {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.leader-stocks {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}

.leader-badge {
  font-size: 12px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 4px;
  background: rgba(244, 63, 94, 0.14);
  color: #f43f5e;
  margin-right: 4px;
}

.leader-meta {
  font-size: 12px;
  color: var(--dash-text-sub);
  margin-top: 4px;
}

.stock-link-btn {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 13px;
  font-weight: 700;
  color: var(--dash-link);
  cursor: pointer;
}

.stock-link-btn:hover {
  text-decoration: underline;
}

.leader-sep {
  color: var(--dash-text-sub);
}

/* 底部多视图数据矩阵 */
.ma-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.ma-search-input {
  width: 240px;
}

.ma-table-wrap {
  width: 100%;
  max-height: clamp(380px, 56vh, 620px);
  overflow: auto;
  border: 1px solid var(--dash-grid-border);
  border-radius: 10px;
}

.ma-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ma-table th,
.ma-table td {
  padding: 9px 10px;
  border-bottom: 1px solid var(--dash-table-border);
  text-align: right;
}

.ma-table th.left,
.ma-table td.left,
.ma-table th:first-child {
  text-align: left;
}

.ma-table th.center,
.ma-table td.center {
  text-align: center;
}

.ma-table th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--dash-table-sticky-bg, #fafafa);
  color: var(--dash-text-sub);
  font-weight: 700;
  user-select: none;
}

.ma-table th.sortable {
  cursor: pointer;
}

.ma-table th.sortable:hover {
  color: var(--dash-link);
}

.ma-table th:first-child,
.ma-table td:first-child {
  position: sticky;
  left: 0;
  background: var(--dash-table-sticky-cell-bg, #ffffff);
  z-index: 1;
  border-right: 1px solid var(--dash-grid-border);
}

.ma-table th:first-child {
  background: var(--dash-table-sticky-bg, #fafafa);
  z-index: 3;
}

.ma-table tbody tr {
  cursor: pointer;
  transition: background 0.12s;
}

.ma-table tbody tr:hover td {
  background: var(--dash-box-hover);
}

.ma-table tbody tr:hover td:first-child {
  background: var(--dash-table-sticky-hover-bg, #f0f2f5);
}

.ma-table tbody tr.selected td {
  background: var(--dash-tab-hover);
}

.ma-table tbody tr.selected td:first-child {
  background: var(--dash-table-sticky-selected-bg, #e4e7ed);
}

.table-stock-links {
  display: inline-flex;
  align-items: center;
}

/* 战报卡片流 */
.ma-cards-flow {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 12px;
}

.day-card {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 10px;
  padding: 14px;
  cursor: pointer;
  transition: all 0.15s;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.day-card:hover,
.day-card.selected {
  border-color: var(--dash-link);
}

.day-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 700;
}

.day-card-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  font-size: 12px;
}

.dc-item span {
  display: block;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.day-card-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 8px;
  border-top: 1px solid var(--dash-table-border);
  font-size: 12px;
  color: var(--dash-text-sub);
}

/* 抽屉 */
.drawer-section-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--dash-text-label);
  margin-bottom: 10px;
}

.drawer-kv-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.drawer-kv-box {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 8px 10px;
}

.drawer-kv-box label {
  display: block;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.drawer-kv-box strong {
  font-size: 14px;
  color: var(--dash-number);
}

.drawer-leader-box {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.drawer-stock-chip {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.drawer-stock-chip:hover {
  border-color: var(--dash-link);
}

.drawer-state-line {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  padding: 2px 0;
}
</style>
