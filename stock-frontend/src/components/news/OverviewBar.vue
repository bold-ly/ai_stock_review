<template>
  <div class="overview-content">
    <div class="overview-grid">
      <div class="count-block">
        <div class="count-label">新闻数量</div>
        <div class="count-value">
          <span ref="countRef" class="count-num">{{ animatedCount }}</span>
          <span class="count-unit">篇</span>
        </div>
        <div class="count-change" :class="changeClass">{{ changeLabel }}</div>
      </div>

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

      <div class="ai-conclusion-card">
        <div class="ai-card-header">
          <span class="ai-icon">AI</span>
          <span class="ai-title">AI 研判结论</span>
        </div>
        <p class="ai-text">{{ displayConclusion || '暂无分析结论' }}<span v-if="typingConclusion" class="cursor-blink">|</span></p>
        <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
      </div>

      <div class="risk-card">
        <div class="risk-header">
          <span class="risk-icon">⚡</span>
          <span class="risk-title">风险提示</span>
        </div>
        <p class="risk-text">{{ displayRiskNote || '暂无风险提示' }}<span v-if="typingRiskNote" class="cursor-blink">|</span></p>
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
}, { immediate: true })

const displayConclusion = ref('')
const displayRiskNote = ref('')
const typingConclusion = ref(false)
const typingRiskNote = ref(false)

function typeWriterEffect(targetRef, typingRef, text, speed = 30) {
  targetRef.value = ''
  if (!text) return
  typingRef.value = true
  let i = 0
  
  function type() {
    if (i < text.length) {
      targetRef.value += text.charAt(i)
      i++
      setTimeout(type, Math.random() * speed + speed)
    } else {
      typingRef.value = false
    }
  }
  type()
}

watch(() => props.marketProfile, (val) => {
  if (val?.conclusion) {
    typeWriterEffect(displayConclusion, typingConclusion, val.conclusion, 30)
  }
  if (val?.riskNote) {
    setTimeout(() => {
      typeWriterEffect(displayRiskNote, typingRiskNote, val.riskNote, 30)
    }, val?.conclusion ? val.conclusion.length * 40 + 300 : 0)
  }
}, { immediate: true })

onMounted(() => {
  if (props.marketProfile?.newsCount) {
    animatedCount.value = props.marketProfile.newsCount
  }
})
</script>

<style scoped>
.overview-content {
  width: 100%;
}

.overview-grid {
  display: grid;
  grid-template-columns: auto 1fr minmax(180px, 1.1fr) 170px;
  align-items: stretch;
}

.overview-grid > * {
  position: relative;
  padding: 18px 20px;
  min-width: 0;
}

.overview-grid > *:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

/* 新闻数量 */
.count-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex-shrink: 0;
  justify-content: center;
}

.count-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
  letter-spacing: 0.5px;
}

.count-value {
  display: flex;
  align-items: baseline;
  gap: 2px;
}

.count-num {
  font-size: var(--dash-number-stat);
  font-weight: 800;
  color: var(--dash-number);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.count-unit {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
}

.count-change {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  line-height: 1;
}

.change-up { color: #18a058; }
.change-down { color: #d93026; }
.change-flat { color: var(--dash-text-sub); }

/* 情绪指数 */
.sentiment-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  justify-content: center;
}

.sentiment-header {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.sentiment-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
}

.sentiment-level {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}

.level-positive {
  background: rgba(103, 194, 58, 0.12);
  color: #67C23A;
}

.level-neutral {
  background: rgba(64, 158, 255, 0.1);
  color: var(--dash-text-sub);
}

.level-cautious {
  background: rgba(245, 108, 108, 0.12);
  color: #F56C6C;
}

.trend-tag {
  font-size: var(--dash-content-sm);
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
  background: rgba(64, 158, 255, 0.08);
  color: var(--dash-text-sub);
}

.trend-arrow {
  font-size: var(--dash-content-sm);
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
  font-size: var(--dash-number-stat);
  font-weight: 800;
  color: var(--dash-number);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  min-width: 36px;
  text-align: right;
}

.sentiment-breakdown {
  display: flex;
  gap: 16px;
  font-size: var(--dash-content-sm);
}

.break-pos { color: #e8422d; }
.break-neu { color: var(--dash-text-sub); }
.break-neg { color: #2E9E44; }

/* AI 研判 */
.ai-conclusion-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 0;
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
  font-size: var(--dash-content-sm);
  font-weight: 800;
  color: #fff;
  letter-spacing: -0.5px;
}

.ai-title {
  font-size: var(--dash-label);
  font-weight: 700;
  color: #fff;
}

.ai-disclaimer {
  font-size: 12px;
  line-height: 1.4;
  color: rgba(255, 255, 255, 0.78);
  margin-top: 2px;
}

.ai-text {
  font-size: var(--dash-content);
  color: rgba(255,255,255,0.9);
  line-height: 1.6;
  margin: 0;
}

/* 风险提示 */
.risk-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  justify-content: center;
  background: var(--news-risk-bg);
}

.risk-header {
  display: flex;
  align-items: center;
  gap: 6px;
}

.risk-icon {
  font-size: var(--dash-content);
}

.risk-title {
  font-size: var(--dash-label);
  font-weight: 700;
  color: #e8422d;
}

.risk-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  line-height: 1.6;
  margin: 0;
}

/* ====== Responsive ====== */
@media (max-width: 1400px) {
  .overview-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .sentiment-block {
    grid-column: span 1;
  }
  .ai-conclusion-card {
    grid-column: span 1;
  }
  .count-block::after,
  .sentiment-block::after {
    display: block;
  }
  .sentiment-block:nth-child(2n)::after {
    display: none;
  }
  .count-block:nth-child(-n + 2)::before,
  .sentiment-block:nth-child(-n + 2)::before {
    content: '';
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 0;
    height: 3px;
    background: var(--dash-grid-h-line);
    border-radius: 2px;
    pointer-events: none;
  }
  .ai-conclusion-card::before,
  .risk-card::before {
    display: none;
  }
}

.cursor-blink {
  animation: blink 1s step-end infinite;
  font-weight: bold;
  color: #409EFF;
  margin-left: 2px;
}
@keyframes blink {
  50% { opacity: 0; }
}

@media (max-width: 900px) {
  .overview-grid {
    grid-template-columns: 1fr 1fr;
  }
  .sentiment-block {
    grid-column: 1 / -1;
  }
  .sentiment-block::after {
    display: block;
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 0;
    width: auto;
    height: 3px;
    background: var(--dash-grid-h-line);
  }
}

@media (max-width: 600px) {
  .overview-grid {
    grid-template-columns: 1fr;
  }
  .overview-grid > *::after {
    top: auto !important;
    left: 12px !important;
    right: 12px !important;
    bottom: 0 !important;
    width: auto !important;
    height: 3px !important;
    background: var(--dash-grid-h-line) !important;
  }
  .overview-grid > *:last-child::after {
    display: none;
  }
  .sentiment-block,
  .ai-conclusion-card {
    grid-column: 1;
  }
}
</style>
