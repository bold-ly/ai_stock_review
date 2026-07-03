<template>
  <div class="overview-bar">
    <!-- 左侧：日期 + 新闻数 -->
    <div class="overview-left">
      <div class="date-block">
        <div class="date-label">分析日期</div>
        <div class="date-value">{{ marketProfile?.analysisDate || '-' }}</div>
      </div>
      <div class="divider-v"></div>
      <div class="count-block">
        <div class="count-label">新闻数量</div>
        <div class="count-value">
          <span ref="countRef" class="count-num">{{ animatedCount }}</span>
          <span class="count-unit">篇</span>
        </div>
        <div class="count-change" :class="changeClass">{{ changeLabel }}</div>
      </div>
      <div class="divider-v"></div>
      <!-- 情绪综合指数 -->
      <div class="sentiment-block">
        <div class="sentiment-header">
          <span class="sentiment-label">市场情绪指数</span>
          <span class="sentiment-level" :class="levelClass">{{ sentimentIndex?.level || '-' }}</span>
          <span v-if="sentimentIndex?.trend" class="trend-tag" :class="trendClass">
            <span class="trend-arrow">{{ trendArrow }}</span>{{ sentimentIndex.trend }}
          </span>
        </div>
        <div class="sentiment-progress-wrap">
          <div class="sentiment-progress">
            <div
              class="progress-fill"
              :style="{ width: progressWidth, background: progressGradient }"
            ></div>
          </div>
          <span class="progress-score">{{ sentimentIndex?.score ?? '-' }}</span>
        </div>
        <div class="sentiment-breakdown">
          <span class="break-pos">积极 {{ sentimentIndex?.positivePct ?? 0 }}%</span>
          <span class="break-neu">中性 {{ sentimentIndex?.neutralPct ?? 0 }}%</span>
          <span class="break-neg">消极 {{ sentimentIndex?.negativePct ?? 0 }}%</span>
        </div>
      </div>
    </div>

    <!-- 右侧：AI 研判 + 风险 -->
    <div class="overview-right">
      <div class="ai-conclusion-card">
        <div class="ai-card-header">
          <span class="ai-icon">AI</span>
          <span class="ai-title">AI 研判结论</span>
        </div>
        <p class="ai-text">{{ marketProfile?.conclusion || '暂无分析结论' }}</p>
      </div>
      <div class="risk-card">
        <div class="risk-header">
          <span class="risk-icon">⚡</span>
          <span class="risk-title">风险提示</span>
        </div>
        <p class="risk-text">{{ marketProfile?.riskNote || '暂无风险提示' }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'

const props = defineProps({
  marketProfile: { type: Object, default: null },
  sentimentIndex: { type: Object, default: null },
})

const countRef = ref(null)
const animatedCount = ref(0)

const levelClass = computed(() => {
  const level = props.sentimentIndex?.level
  if (!level) return ''
  if (level.includes('积极')) return 'level-positive'
  if (level.includes('谨慎')) return 'level-cautious'
  return 'level-neutral'
})

const trendClass = computed(() => {
  const t = props.sentimentIndex?.trend
  if (t === '上升') return 'trend-up'
  if (t === '下降') return 'trend-down'
  return 'trend-flat'
})

const trendArrow = computed(() => {
  const t = props.sentimentIndex?.trend
  if (t === '上升') return '▲'
  if (t === '下降') return '▼'
  return '→'
})

const changeLabel = computed(() => {
  const pct = props.marketProfile?.newsCountChangePct
  const diff = props.marketProfile?.newsCountChange
  if (pct == null) {
    if (diff == null) return '较昨日 --'
    if (diff > 0) return `较昨日 +${diff}篇`
    if (diff < 0) return `较昨日 ${diff}篇`
    return '较昨日 持平'
  }
  if (pct > 0) return `较昨日 +${pct}%`
  if (pct < 0) return `较昨日 ${pct}%`
  return '较昨日 持平'
})

const changeClass = computed(() => {
  const pct = props.marketProfile?.newsCountChangePct
  const diff = props.marketProfile?.newsCountChange
  const value = pct ?? diff
  if (value > 0) return 'change-up'
  if (value < 0) return 'change-down'
  return 'change-flat'
})

const progressWidth = computed(() => {
  return Math.min(100, Math.max(0, props.sentimentIndex?.score ?? 0)) + '%'
})

const progressGradient = computed(() => {
  const score = props.sentimentIndex?.score ?? 50
  if (score >= 60) return 'linear-gradient(90deg, #67C23A, #409EFF)'
  if (score >= 40) return 'linear-gradient(90deg, #E6A23C, #67C23A)'
  return 'linear-gradient(90deg, #F56C6C, #E6A23C)'
})

function animateNumber(target) {
  const start = animatedCount.value
  const diff = target - start
  if (diff === 0) return
  const duration = 800
  const startTime = performance.now()
  function step(ts) {
    const elapsed = ts - startTime
    const progress = Math.min(elapsed / duration, 1)
    const eased = 1 - Math.pow(1 - progress, 3)
    animatedCount.value = Math.round(start + diff * eased)
    if (progress < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

watch(() => props.marketProfile?.newsCount, (val) => {
  if (val != null) animateNumber(val)
})

onMounted(() => {
  if (props.marketProfile?.newsCount) {
    animatedCount.value = props.marketProfile.newsCount
  }
})
</script>

<style scoped>
.overview-bar {
  display: flex;
  align-items: stretch;
  gap: 16px;
  background: var(--card-bg-color);
  border-radius: 10px;
  padding: 20px 24px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.04);
  margin-bottom: 16px;
  border: 1px solid var(--border-color-lighter);
}

/* ====== 左侧 ====== */
.overview-left {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 24px;
  min-width: 0;
}

.date-block, .count-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex-shrink: 0;
}

.date-label, .count-label {
  font-size: 13px;
  color: var(--text-color-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.date-value {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-color-primary);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.count-value {
  display: flex;
  align-items: baseline;
  gap: 2px;
}

.count-num {
  font-size: 36px;
  font-weight: 800;
  color: var(--dash-number);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  line-height: 1;
}

.count-unit {
  font-size: 15px;
  color: var(--text-color-secondary);
}

.count-change {
  font-size: 14px;
  font-weight: 600;
  line-height: 1;
}

.change-up {
  color: #18a058;
}

.change-down {
  color: #d93026;
}

.change-flat {
  color: #909399;
}

.divider-v {
  width: 1px;
  height: 48px;
  background: var(--border-color-light);
  flex-shrink: 0;
}

/* 情绪指数 */
.sentiment-block {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.sentiment-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sentiment-label {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.sentiment-level {
  font-size: 14px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}

.level-positive {
  background: rgba(103, 194, 58, 0.12);
  color: #67C23A;
}

.level-neutral {
  background: rgba(144, 147, 153, 0.12);
  color: #909399;
}

.level-cautious {
  background: rgba(245, 108, 108, 0.12);
  color: #F56C6C;
}

.trend-tag {
  font-size: 13px;
  padding: 2px 6px;
  border-radius: 4px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.trend-up {
  background: rgba(103, 194, 58, 0.1);
  color: #67C23A;
}

.trend-down {
  background: rgba(245, 108, 108, 0.1);
  color: #F56C6C;
}

.trend-flat {
  background: rgba(144, 147, 153, 0.1);
  color: #909399;
}

.trend-arrow {
  font-size: 12px;
}

.sentiment-progress-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
}

.sentiment-progress {
  flex: 1;
  height: 8px;
  background: var(--dash-box-bg);
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
}

.progress-fill::after {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3));
  border-radius: 4px;
}

.progress-score {
  font-size: 26px;
  font-weight: 800;
  color: var(--dash-number);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  min-width: 36px;
  text-align: right;
}

.sentiment-breakdown {
  display: flex;
  gap: 16px;
  font-size: 13px;
}

.break-pos { color: #e8422d; }
.break-neu { color: #909399; }
.break-neg { color: #2E9E44; }

/* ====== 右侧 ====== */
.overview-right {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
  width: 440px;
}

.ai-conclusion-card {
  flex: 1;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  position: relative;
  overflow: hidden;
}

.ai-conclusion-card::before {
  content: '';
  position: absolute;
  top: -50%;
  right: -30%;
  width: 120px;
  height: 120px;
  background: rgba(255,255,255,0.05);
  border-radius: 50%;
}

.ai-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ai-icon {
  width: 24px;
  height: 24px;
  border-radius: 5px;
  background: rgba(255,255,255,0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 800;
  color: #fff;
  letter-spacing: -0.5px;
}

.ai-title {
  font-size: 15px;
  font-weight: 700;
  color: #fff;
}

.ai-text {
  font-size: 14px;
  color: rgba(255,255,255,0.9);
  line-height: 1.6;
  margin: 0;
}

.risk-card {
  width: 170px;
  background: var(--news-risk-bg);
  border: 1px solid rgba(245, 108, 108, 0.15);
  border-radius: 8px;
  padding: 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.risk-header {
  display: flex;
  align-items: center;
  gap: 6px;
}

.risk-icon {
  font-size: 16px;
}

.risk-title {
  font-size: 15px;
  font-weight: 700;
  color: #e8422d;
}

.risk-text {
  font-size: 13px;
  color: var(--text-color-regular);
  line-height: 1.6;
  margin: 0;
}

/* ====== Responsive ====== */
@media (max-width: 1400px) {
  .overview-bar {
    flex-direction: column;
    gap: 12px;
  }
  .overview-right {
    width: 100%;
  }
}

@media (max-width: 768px) {
  .overview-left {
    flex-wrap: wrap;
    gap: 12px;
  }
  .divider-v { display: none; }
  .overview-right {
    flex-direction: column;
  }
  .risk-card {
    width: 100%;
  }
}
</style>
