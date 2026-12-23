<template>
  <div class="top-metrics-container" aria-label="核心市场指标">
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
        <div class="breadth-bar" aria-hidden="true">
          <span class="breadth-seg is-up" :style="{ width: breadthRatio.up + '%' }"></span>
          <span class="breadth-seg is-flat" :style="{ width: breadthRatio.flat + '%' }"></span>
          <span class="breadth-seg is-down" :style="{ width: breadthRatio.down + '%' }"></span>
        </div>
        <div class="card-footer-row">
          <span>平 {{ distData.flatCount }} · 总 {{ distData.totalCount }}</span>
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
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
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
const breadthRatio = computed(() => {
  const up = Math.max(0, Number(distData.value.upCount || 0))
  const down = Math.max(0, Number(distData.value.downCount || 0))
  const flat = Math.max(0, Number(distData.value.flatCount || 0))
  const sum = up + down + flat
  if (!sum) return { up: 33.3, flat: 33.4, down: 33.3 }
  const upPct = (up / sum) * 100
  const downPct = (down / sum) * 100
  const flatPct = Math.max(0, 100 - upPct - downPct)
  return { up: upPct, flat: flatPct, down: downPct }
})

// 成交额数据
const volData = ref({ totalVolume: 0, volumeChange: 0, volumeChangePct: 0, yesterdayVolume: 0 })

// 主力资金
const fundsData = ref({ mainNet: 0, northNet: 0 })

// 涨停/最高板
const limitData = ref({ maxBoardCount: 0, maxBoardStock: '', limitUpCount: 0, bombRate: 0 })

// 市场情绪
const sentimentData = ref({ score: 60, phase: '中性区', summary: '短线情绪平稳' })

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
  margin-bottom: 20px;
  position: relative;
}

.top-metrics-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 10px;
  width: 100%;
}

.metric-card {
  min-width: 0;
  box-sizing: border-box;
  background: var(--dash-metric-bg, var(--card-bg-color));
  border: 1px solid var(--dash-metric-border, var(--border-color-light));
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 86px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
  position: relative;
  overflow: hidden;
}

.metric-card:hover {
  border-color: var(--dash-grid-border-accent);
  box-shadow: var(--dash-panel-shadow);
}

/* 标题行 */
.card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-title {
  font-size: 12px;
  color: var(--dash-text-sub);
  font-weight: 600;
}

/* 主数值行 */
.card-main-val {
  font-size: clamp(15px, 1.1vw, 18px);
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
  margin: 3px 0 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-main-val .unit {
  font-size: 11px;
  font-weight: 500;
  margin-left: 2px;
}

.ratio-val {
  font-size: clamp(14px, 1vw, 16.5px);
}

.breadth-bar {
  display: flex;
  width: 100%;
  height: 4px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--dash-box-bg);
  margin: 3px 0 2px;
}

.breadth-seg {
  height: 100%;
  transition: width 0.3s ease;
}

.breadth-seg.is-up {
  background: var(--color-rise);
}

.breadth-seg.is-flat {
  background: var(--color-neutral);
  opacity: 0.45;
}

.breadth-seg.is-down {
  background: var(--color-fall);
}

/* 次级指标行 */
.card-sub-row {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* 底部辅助行 */
.card-footer-row {
  font-size: 11px;
  color: var(--dash-text-sub);
  opacity: 0.88;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}

/* 颜色样式 */
.text-red {
  color: var(--color-rise);
}

.text-green {
  color: var(--color-fall);
}

.text-cyan {
  color: var(--el-color-primary);
}

.text-orange {
  color: #f59e0b;
}

.text-gold {
  color: #f59e0b;
}

.text-gold-sub {
  color: #d97706;
}

:global(html.dark) .text-gold-sub {
  color: #fbbf24;
}

.text-neutral {
  color: var(--dash-text-sub);
}

.text-divider {
  color: var(--dash-text-sub);
  opacity: 0.55;
  margin: 0 2px;
}

/* 高标标签 */
.high-tag {
  font-size: 10px;
  color: #d97706;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.35);
  padding: 0 4px;
  border-radius: 3px;
  margin-left: 4px;
}

:global(html.dark) .high-tag {
  color: #fbbf24;
}

.stock-name-tag {
  font-weight: 700;
  color: var(--text-color-primary);
}

@media (max-width: 1320px) {
  .top-metrics-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .top-metrics-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
