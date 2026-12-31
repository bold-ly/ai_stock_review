<template>
  <div class="mini-kline-wrap" :title="tooltipText">
    <span v-if="loading && !hasBars" class="mini-kline-empty">加载中</span>
    <span v-else-if="!hasBars" class="mini-kline-empty">暂无日线</span>
    <canvas v-else ref="canvasRef" class="mini-kline-canvas" :aria-label="tooltipText"></canvas>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useTheme } from '@/composables/useTheme'
import { computeMiniKlineGeometry } from '@/utils/themeConstituentsUtils'

const props = defineProps({
  bars: {
    type: Array,
    default: null,
  },
  loading: {
    type: Boolean,
    default: false,
  },
  stockName: {
    type: String,
    default: '',
  },
})

const canvasRef = ref(null)
const { currentTheme } = useTheme()

const hasBars = computed(() => Array.isArray(props.bars) && props.bars.length > 0)

const tooltipText = computed(() => {
  if (!hasBars.value) return '暂无本地日K线数据'
  const last = props.bars[props.bars.length - 1]
  const prefix = props.stockName ? `${props.stockName} ` : ''
  return `${prefix}近 ${props.bars.length} 日线（最新 ${last.date} 收 ${Number(last.close).toFixed(2)}）`
})

function draw() {
  const canvas = canvasRef.value
  if (!canvas || !hasBars.value) return
  const width = canvas.clientWidth || 90
  const height = canvas.clientHeight || 30
  if (width < 2 || height < 2) return

  const geom = computeMiniKlineGeometry(props.bars, { width, height, padding: 3 })
  if (!geom) return

  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = Math.round(width * dpr)
  canvas.height = Math.round(height * dpr)

  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, height)

  const styles = getComputedStyle(document.documentElement)
  const riseColor = styles.getPropertyValue('--color-rise').trim() || '#e11d48'
  const fallColor = styles.getPropertyValue('--color-fall').trim() || '#059669'

  ctx.lineWidth = 1
  for (const c of geom.candles) {
    const color = c.isUp ? riseColor : fallColor
    ctx.strokeStyle = color
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.moveTo(c.wickX, c.wickTop)
    ctx.lineTo(c.wickX, c.wickBottom)
    ctx.stroke()
    ctx.fillRect(c.bodyX, c.bodyY, c.bodyW, c.bodyH)
  }
}

function handleResize() {
  if (hasBars.value) draw()
}

watch(
  [() => props.bars, currentTheme],
  () => {
    nextTick(draw)
  },
  { flush: 'post' },
)

onMounted(() => {
  nextTick(draw)
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.mini-kline-wrap {
  width: 90px;
  height: 30px;
  margin-left: auto;
  display: flex;
  align-items: center;
  justify-content: center;
}

.mini-kline-canvas {
  width: 90px;
  height: 30px;
  display: block;
}

.mini-kline-empty {
  font-size: 12px;
  color: var(--dash-text-code);
  white-space: nowrap;
}
</style>
