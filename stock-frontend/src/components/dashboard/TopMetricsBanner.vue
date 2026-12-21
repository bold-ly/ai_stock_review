<template>
  <div class="top-metrics-container">
    <button class="metrics-scroll-button metrics-scroll-left" type="button" aria-label="向左查看市场指标" @click="scrollMetrics(-1)">
      ‹
    </button>
    <div ref="metricsScrollRef" class="top-metrics-scroll" tabindex="0" aria-label="市场指标，可手动左右滑动">
      <div class="top-metrics-grid">
      <!-- 1. 上证指数 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">上证指数</span>
        </div>
        <div class="card-main-val" :class="getChangeClass(shIndex.change)">
          {{ formatNumber(shIndex.current) }}
        </div>
        <div class="card-sub-row" :class="getChangeClass(shIndex.change)">
          <span>{{ formatSign(shIndex.change) }}</span>
          <span>{{ formatPercent(shIndex.changePercent) }}</span>
        </div>
        <div class="card-footer-row">
          <span>昨收 {{ formatNumber(shIndex.preClose) }}</span>
        </div>
      </div>

      <!-- 2. 深证成指 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">深证成指</span>
        </div>
        <div class="card-main-val" :class="getChangeClass(szIndex.change)">
          {{ formatNumber(szIndex.current) }}
        </div>
        <div class="card-sub-row" :class="getChangeClass(szIndex.change)">
          <span>{{ formatSign(szIndex.change) }}</span>
          <span>{{ formatPercent(szIndex.changePercent) }}</span>
        </div>
        <div class="card-footer-row">
          <span>昨收 {{ formatNumber(szIndex.preClose) }}</span>
        </div>
      </div>

      <!-- 3. 创业板指 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">创业板指</span>
        </div>
        <div class="card-main-val" :class="getChangeClass(cybIndex.change)">
          {{ formatNumber(cybIndex.current) }}
        </div>
        <div class="card-sub-row" :class="getChangeClass(cybIndex.change)">
          <span>{{ formatSign(cybIndex.change) }}</span>
          <span>{{ formatPercent(cybIndex.changePercent) }}</span>
        </div>
        <div class="card-footer-row">
          <span>昨收 {{ formatNumber(cybIndex.preClose) }}</span>
        </div>
      </div>

      <!-- 4. 涨跌家数 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">涨跌家数</span>
        </div>
        <div class="card-main-val ratio-val">
          <span class="text-red">{{ distData.upCount }}</span>
          <span class="text-divider">/</span>
          <span class="text-green">{{ distData.downCount }}</span>
        </div>
        <div class="card-sub-row">
          <span class="text-red">涨 {{ distData.upCount }}</span>
          <span class="text-divider">|</span>
          <span class="text-green">跌 {{ distData.downCount }}</span>
        </div>
        <div class="card-footer-row">
          <span>平 {{ distData.flatCount }} 总 {{ distData.totalCount }}</span>
        </div>
      </div>

      <!-- 5. 两市成交额 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">两市成交额</span>
        </div>
        <div class="card-main-val text-cyan">
          {{ formatVolume(volData.totalVolume) }}<span class="unit">亿</span>
        </div>
        <div class="card-sub-row" :class="getChangeClass(volData.volumeChange)">
          <span>{{ formatVolChange(volData.volumeChange) }}</span>
          <span>{{ formatPercent(volData.volumeChangePct) }}</span>
        </div>
        <div class="card-footer-row">
          <span>较昨 {{ formatVolume(volData.yesterdayVolume) }}亿</span>
        </div>
      </div>

      <!-- 6. 主力资金 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">主力资金</span>
        </div>
        <div class="card-main-val" :class="getChangeClass(fundsData.mainNet)">
          {{ formatFunds(fundsData.mainNet) }}<span class="unit">亿</span>
        </div>
        <div class="card-sub-row" :class="getChangeClass(fundsData.mainNet)">
          <span>{{ Number(fundsData.mainNet) >= 0 ? '↑ 净流入' : '↓ 净流出' }}</span>
        </div>
        <div class="card-footer-row">
          <span>主力大单博弈</span>
        </div>
      </div>

      <!-- 7. 涨停连板 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">市场最高板</span>
        </div>
        <div class="card-main-val text-orange">
          {{ limitData.maxBoardCount ? limitData.maxBoardCount + '连板' : '--' }}
        </div>
        <div class="card-sub-row">
          <span class="stock-name-tag">{{ limitData.maxBoardStock || '--' }}</span>
          <span class="high-tag" v-if="limitData.maxBoardCount >= 3">高标</span>
        </div>
        <div class="card-footer-row">
          <span>涨停 {{ limitData.limitUpCount }} | 炸板 {{ limitData.bombRate.toFixed(1) }}%</span>
        </div>
      </div>

      <!-- 8. 市场情绪 -->
      <div class="metric-card">
        <div class="card-title-row">
          <span class="card-title">市场情绪</span>
        </div>
        <div class="card-main-val text-gold">
          {{ sentimentData.score }} <span class="unit">℃</span>
        </div>
        <div class="card-sub-row text-gold-sub">
          <span>{{ sentimentData.phase }}</span>
        </div>
        <div class="card-footer-row">
          <span>{{ sentimentData.summary }}</span>
        </div>
      </div>
      </div>
    </div>
    <button class="metrics-scroll-button metrics-scroll-right" type="button" aria-label="向右查看市场指标" @click="scrollMetrics(1)">
      ›
    </button>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getIntradayData, getIntradayDataFromDB } from '@/api/intraday'
import { getDistributionData, getDistributionDataFromDB } from '@/api/distribution'
import { getVolumeData, getVolumeDataFromDB } from '@/api/volume'
import { getLimitBoardData, getLimitBoardDataFromDB } from '@/api/limitBoard'
import { getSentimentData, getSentimentDataFromDB } from '@/api/sentiment'

// 三大指数数据
const shIndex = ref({ current: 0, change: 0, changePercent: 0, preClose: 0 })
const szIndex = ref({ current: 0, change: 0, changePercent: 0, preClose: 0 })
const cybIndex = ref({ current: 0, change: 0, changePercent: 0, preClose: 0 })

// 市场涨跌分布
const distData = ref({ upCount: 0, downCount: 0, flatCount: 0, totalCount: 0 })

// 成交额数据
const volData = ref({ totalVolume: 0, volumeChange: 0, volumeChangePct: 0, yesterdayVolume: 0 })

// 主力资金
const fundsData = ref({ mainNet: 0, northNet: 0 })

// 涨停/最高板
const limitData = ref({ maxBoardCount: 0, maxBoardStock: '', limitUpCount: 0, bombRate: 0 })

// 市场情绪
const sentimentData = ref({ score: 60, phase: '中性区', summary: '短线情绪平稳' })
const metricsScrollRef = ref(null)

const scrollMetrics = (direction = 1) => {
  const container = metricsScrollRef.value
  if (!container) return

  const card = container.querySelector('.metric-card')
  const distance = (card?.getBoundingClientRect().width || 220) + 12
  const maxScrollLeft = container.scrollWidth - container.clientWidth
  const reachedEnd = direction > 0 && container.scrollLeft >= maxScrollLeft - 4
  const reachedStart = direction < 0 && container.scrollLeft <= 4

  container.scrollTo({
    left: reachedEnd ? 0 : reachedStart ? maxScrollLeft : container.scrollLeft + direction * distance,
    behavior: 'smooth'
  })

}

// 格式化辅助方法
const formatNumber = (val) => {
  if (!val || isNaN(val)) return '0.00'
  return Number(val).toFixed(2)
}

const formatSign = (val) => {
  if (!val || isNaN(val)) return '0.00'
  const num = Number(val)
  return num > 0 ? `+${num.toFixed(2)}` : num.toFixed(2)
}

const formatPercent = (val) => {
  if (val === undefined || val === null || isNaN(val)) return '0.00%'
  const num = Number(val)
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(2)}%`
}

const formatVolume = (val) => {
  if (!val || isNaN(val)) return '0'
  return Number(val).toFixed(0)
}

const formatVolChange = (val) => {
  if (!val || isNaN(val)) return '0亿'
  const num = Number(val)
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(0)}亿`
}

const formatFunds = (val) => {
  if (!val || isNaN(val)) return '0.0'
  let num = Number(val)
  if (Math.abs(num) > 100000) {
    num = num / 100000000
  }
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(1)}`
}

const getChangeClass = (val) => {
  const num = Number(val || 0)
  if (num > 0) return 'text-red'
  if (num < 0) return 'text-green'
  return 'text-neutral'
}

// 统一拉取所有顶部指标数据
const fetchAllMetrics = async () => {
  // 1. 获取三大指数 (000001, 399001, 399006)
  const fetchIndex = async (code, targetRef) => {
    try {
      let res = await getIntradayDataFromDB(code, { t: Date.now() }).catch(() => null)
      if (!res?.success || !res?.data?.current) {
        res = await getIntradayData(code).catch(() => null)
      }
      if (res?.data) {
        const d = res.data
        const curr = Number(d.current || 0)
        const chg = Number(d.change || 0)
        const chgPct = Number(d.changePercent || d.change_percent || 0)
        const preCls = Number(d.preClose || d.pre_close || (curr - chg))
        targetRef.value = {
          current: curr,
          change: chg,
          changePercent: chgPct,
          preClose: preCls
        }
      }
    } catch (e) {
      console.warn(`获取指数 ${code} 失败:`, e)
    }
  }

  // 2. 获取涨跌分布
  const fetchDist = async () => {
    try {
      let res = await getDistributionDataFromDB({ t: Date.now() }).catch(() => null)
      if (!res?.success || !res?.data) {
        res = await getDistributionData({ t: Date.now() }).catch(() => null)
      }
      if (res?.data) {
        const d = res.data
        const up = Number(d.totalUp ?? d.total_up ?? d.upCount ?? d.up_count ?? 0)
        const down = Number(d.totalDown ?? d.total_down ?? d.downCount ?? d.down_count ?? 0)
        const flat = Number(d.totalFlat ?? d.total_flat ?? d.flat ?? d.flatCount ?? d.flat_count ?? 0)
        const total = Number(d.totalStocks ?? d.total_stocks ?? d.totalCount ?? d.total_count ?? (up + down + flat))
        if (total > 0 || !distData.value.totalCount) {
          distData.value = {
            upCount: up,
            downCount: down,
            flatCount: flat,
            totalCount: total
          }
        }
      }
    } catch (e) {
      console.warn('获取涨跌分布失败:', e)
    }
  }

  // 3. 获取成交额与资金
  const fetchVol = async () => {
    try {
      let res = await getVolumeDataFromDB({ t: Date.now() }).catch(() => null)
      if (!res?.success || !res?.data) {
        res = await getVolumeData({ t: Date.now() }).catch(() => null)
      }
      if (res?.data) {
        const v = res.data.volumeData || res.data.volume_data || res.data
        const f = res.data.fundsData || res.data.funds_data || res.data
        const total = Number(v.totalVolume ?? v.total_volume ?? 0)
        const chg = Number(v.volumeChange ?? v.volume_change ?? 0)
        const chgPct = Number(v.volumeChangePct ?? v.volume_change_pct ?? 0)
        // 防归零保护：在已有数据时，拦截异常零值覆盖
        if (total > 0 || !volData.value.totalVolume) {
          volData.value = {
            totalVolume: total,
            volumeChange: chg,
            volumeChangePct: chgPct,
            yesterdayVolume: Number(v.yesterdayVolume ?? v.yesterday_volume ?? (total - chg))
          }
        }
        const main = Number(f.mainNet ?? f.main_net ?? 0)
        const north = Number(f.northNet ?? f.north_net ?? 0)
        // 主力资金防归零保护：有效行情且拉取到非零资金或初次加载时才更新
        if (main !== 0 || !fundsData.value.mainNet) {
          fundsData.value = {
            mainNet: main,
            northNet: north
          }
        }
      }
    } catch (e) {
      console.warn('获取成交额资金失败:', e)
    }
  }

  // 4. 获取涨停与最高板
  const fetchLimit = async () => {
    try {
      let res = await getLimitBoardDataFromDB({ t: Date.now() }).catch(() => null)
      if (!res?.success || !res?.data) {
        res = await getLimitBoardData({ t: Date.now() }).catch(() => null)
      }
      if (res?.data) {
        const d = res.data
        const maxBoard = Number(d.max_board_count ?? d.maxBoardCount ?? d.max_board_info?.board_count ?? 0)
        const limitUp = Number(d.limit_up_count ?? d.limitUpCount ?? 0)
        // 防归零保护：有效解析到涨停数据或初次加载才更新
        if (limitUp > 0 || maxBoard > 0 || !limitData.value.limitUpCount) {
          limitData.value = {
            maxBoardCount: maxBoard,
            maxBoardStock: d.max_board_stock || d.maxBoardStock || d.max_board_info?.stock_name || '',
            limitUpCount: limitUp,
            bombRate: Number(d.bomb_rate ?? d.bombRate ?? 0)
          }
        }
      }
    } catch (e) {
      console.warn('获取涨停看板失败:', e)
    }
  }

  // 5. 获取市场情绪
  const fetchSentiment = async () => {
    try {
      let res = await getSentimentDataFromDB({ t: Date.now() }).catch(() => null)
      if (!res?.success || !res?.data) {
        res = await getSentimentData({ t: Date.now() }).catch(() => null)
      }
      if (res?.data) {
        const d = res.data
        const score = Number(d.sentimentScore ?? d.sentiment_score ?? d.score ?? 60)
        let phase = '中性区'
        let summary = '短线情绪平稳'
        if (score >= 80) { phase = '极度亢奋'; summary = '赚钱效应爆发'; }
        else if (score >= 65) { phase = '强势区'; summary = '赚钱效应良好'; }
        else if (score >= 45) { phase = '平衡震荡'; summary = '多空分歧博弈'; }
        else if (score >= 30) { phase = '弱势调整'; summary = '亏钱效应显现'; }
        else { phase = '冰点极弱'; summary = '短线情绪冰点'; }

        sentimentData.value = {
          score: Math.round(score),
          phase: d.sentimentLevel || d.sentiment_level || d.sentimentPhase || d.phase || phase,
          summary: d.sentimentSummary || d.summary || summary
        }
      }
    } catch (e) {
      console.warn('获取市场情绪失败:', e)
    }
  }

  await Promise.allSettled([
    fetchIndex('000001', shIndex),
    fetchIndex('399001', szIndex),
    fetchIndex('399006', cybIndex),
    fetchDist(),
    fetchVol(),
    fetchLimit(),
    fetchSentiment()
  ])
}

onMounted(() => {
  fetchAllMetrics()
})

defineExpose({
  refreshData: fetchAllMetrics
})
</script>

<style scoped>
.top-metrics-container {
  width: 100%;
  margin-bottom: 16px;
  position: relative;
}

.top-metrics-scroll {
  width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  scroll-behavior: smooth;
  scrollbar-width: auto;
  scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
  overscroll-behavior-x: contain;
  padding-bottom: 4px;
}

.top-metrics-scroll::-webkit-scrollbar {
  height: 9px;
}

.top-metrics-scroll::-webkit-scrollbar-track {
  background: var(--scrollbar-track);
  border-radius: 999px;
}

.top-metrics-scroll::-webkit-scrollbar-thumb {
  min-width: 56px;
  background: var(--scrollbar-thumb);
  border: 2px solid var(--scrollbar-track);
  border-radius: 999px;
}

.top-metrics-scroll::-webkit-scrollbar-thumb:hover {
  background: var(--scrollbar-thumb-hover);
}

.top-metrics-scroll:focus-visible {
  outline: 1px solid var(--el-color-primary);
  outline-offset: 2px;
}

.top-metrics-grid {
  display: flex;
  gap: 12px;
  width: max-content;
  min-width: 100%;
}

.metric-card {
  flex: 0 0 clamp(210px, 14vw, 232px);
  box-sizing: border-box;
  background: var(--dash-box-bg, rgba(15, 23, 42, 0.65));
  border: 1px solid var(--dash-grid-border, rgba(0, 240, 255, 0.12));
  border-radius: 6px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 98px;
  transition: all 0.2s ease;
  position: relative;
  overflow: hidden;
}

.metrics-scroll-button {
  position: absolute;
  top: 50%;
  z-index: 2;
  width: 28px;
  height: 42px;
  padding: 0;
  transform: translateY(-50%);
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.18));
  border-radius: 6px;
  color: var(--text-color-primary, #ffffff);
  background: var(--dash-box-bg, rgba(15, 23, 42, 0.86));
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s ease, border-color 0.2s ease;
}

.top-metrics-container:hover .metrics-scroll-button,
.metrics-scroll-button:focus-visible {
  opacity: 1;
}

.metrics-scroll-button:hover {
  border-color: var(--el-color-primary);
}

.metrics-scroll-left {
  left: 6px;
}

.metrics-scroll-right {
  right: 6px;
}

.metric-card:hover {
  border-color: rgba(0, 240, 255, 0.35);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

/* 标题行 */
.card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-title {
  font-size: 13px;
  color: var(--dash-text-label, #8fa2b4);
  font-weight: 500;
}

/* 主数值行 */
.card-main-val {
  font-size: 19px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
  margin: 4px 0 2px;
  white-space: nowrap;
}

.card-main-val .unit {
  font-size: 13px;
  font-weight: normal;
  margin-left: 2px;
}

.ratio-val {
  font-size: 18px;
}

/* 次级指标行 */
.card-sub-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

/* 底部辅助行 */
.card-footer-row {
  font-size: 11px;
  color: var(--dash-text-label, #8fa2b4);
  opacity: 0.85;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* 颜色样式 */
.text-red {
  color: #ff5252;
}

.text-green {
  color: #00e599;
}

.text-cyan {
  color: #00f0ff;
}

.text-orange {
  color: #ff9900;
}

.text-gold {
  color: #ffb800;
}

.text-gold-sub {
  color: #ffd13b;
}

.text-neutral {
  color: var(--dash-text-label, #8fa2b4);
}

.text-divider {
  color: var(--dash-text-label, #8fa2b4);
  opacity: 0.6;
  margin: 0 2px;
}

/* 高标标签 */
.high-tag {
  font-size: 10px;
  color: #ff9900;
  background: rgba(255, 153, 0, 0.15);
  border: 1px solid rgba(255, 153, 0, 0.4);
  padding: 0 4px;
  border-radius: 3px;
  margin-left: 4px;
}

.stock-name-tag {
  font-weight: bold;
  color: var(--text-color-primary, #ffffff);
}

/* 简约风 Minimal Theme 适配 */
[data-theme='minimal'] .metric-card {
  background: #ffffff;
  border: 1px solid var(--border-color-lighter, #ebeef5);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

[data-theme='minimal'] .metric-card:hover {
  border-color: #dcdfe6;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

[data-theme='minimal'] .text-red {
  color: #f56c6c;
}

[data-theme='minimal'] .text-green {
  color: #67c23a;
}

[data-theme='minimal'] .text-cyan {
  color: #3b71ff;
}

[data-theme='minimal'] .text-orange {
  color: #e6a23c;
}

[data-theme='minimal'] .text-gold {
  color: #e6a23c;
}

[data-theme='minimal'] .text-gold-sub {
  color: #e6a23c;
}

[data-theme='minimal'] .stock-name-tag {
  color: #303133;
}

@media (max-width: 860px) {
  .metric-card {
    flex-basis: min(78vw, 232px);
  }
}
</style>
