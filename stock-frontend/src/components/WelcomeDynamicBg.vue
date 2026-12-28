<template>
  <!-- 固定全屏 Canvas 动态背景层 -->
  <div class="welcome-bg-root" :class="{ 'is-tech': isTech }">
    <canvas ref="canvasRef" class="welcome-bg-canvas" aria-hidden="true"></canvas>
  </div>

  <!-- 右下角轻量设置控制台（默认收起） -->
  <div class="welcome-bg-console" :class="{ 'is-tech': isTech }">
    <transition name="console-pop">
      <div v-if="consoleOpen" class="console-panel" role="dialog" aria-label="动态背景与交互设置">
        <div class="console-header">
          <div class="console-title-wrap">
            <span class="console-dot"></span>
            <span class="console-title">动态背景设置</span>
          </div>
          <span class="console-meta">{{ isTech ? '科技风' : '简约风' }} · 交互</span>
        </div>

        <!-- 视觉风格预设 -->
        <div class="console-group">
          <div class="console-label">视觉风格预设</div>
          <div class="seg-grid seg-2">
            <button
              v-for="item in modeOptions"
              :key="item.id"
              type="button"
              class="seg-btn"
              :class="{ active: config.mode === item.id }"
              @click="config.mode = item.id"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <!-- 粒子物理交互模式 -->
        <div class="console-group">
          <div class="console-label">
            粒子物理交互 <span class="console-hint">(点击/长按脉冲)</span>
          </div>
          <div class="seg-grid seg-3">
            <button
              v-for="item in interactOptions"
              :key="item.id"
              type="button"
              class="seg-btn"
              :class="{ active: config.interactMode === item.id }"
              @click="config.interactMode = item.id"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <!-- 动态元素图层开关 -->
        <div class="console-group">
          <div class="console-label">动态元素图层</div>
          <div class="layer-chips">
            <button
              v-for="item in layerOptions"
              :key="item.id"
              type="button"
              class="layer-chip"
              :class="{ active: config.layers[item.id] }"
              @click="toggleLayer(item.id)"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <!-- 滑块参数：密度 / 速度 / 强度 -->
        <div class="console-sliders">
          <label class="slider-row">
            <div class="slider-head">
              <span>粒子密度</span>
              <span class="slider-val">{{ Math.round(config.density * 100) }}%</span>
            </div>
            <input
              v-model.number="config.density"
              type="range"
              min="0.4"
              max="1.8"
              step="0.1"
              class="console-range"
              @input="handleDensityChange"
            />
          </label>
          <label class="slider-row">
            <div class="slider-head">
              <span>动效速度</span>
              <span class="slider-val">{{ config.speed.toFixed(1) }}x</span>
            </div>
            <input
              v-model.number="config.speed"
              type="range"
              min="0.2"
              max="2.5"
              step="0.1"
              class="console-range"
            />
          </label>
          <label class="slider-row">
            <div class="slider-head">
              <span>视觉强度</span>
              <span class="slider-val">{{ Math.round(config.intensity * 100) }}%</span>
            </div>
            <input
              v-model.number="config.intensity"
              type="range"
              min="0.3"
              max="1.6"
              step="0.05"
              class="console-range"
            />
          </label>
        </div>

        <div class="console-actions">
          <button type="button" class="action-pulse-btn" @click="triggerCenterPulse(1.65)">
            释放全屏脉冲
          </button>
          <button type="button" class="action-reset-btn" @click="resetConfig">
            恢复默认
          </button>
        </div>

        <div v-if="reducedMotion" class="console-reduced-tip">
          已检测到减少动态效果偏好，当前保持静态渲染。
        </div>
      </div>
    </transition>

    <button
      type="button"
      class="console-trigger"
      :aria-expanded="consoleOpen"
      @click="consoleOpen = !consoleOpen"
    >
      <svg class="trigger-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
      </svg>
      <span>{{ consoleOpen ? '收起背景设置' : '背景设置' }}</span>
    </button>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import { useTheme } from '@/composables/useTheme'
import { APP_FONT_FAMILY } from '@/utils/echartsFont'

const STORAGE_KEY = 'welcome-bg-config-v1'

const DEFAULT_CONFIG = {
  mode: 'tech',
  interactMode: 'attract',
  layers: {
    particles: true,
    curves: true,
    klines: true,
    tags: true,
    grid: true,
    autoPulse: true
  },
  density: 1.0,
  speed: 1.0,
  intensity: 1.0
}

const modeOptions = [
  { id: 'tech', label: '科技律动' },
  { id: 'minimal', label: '极简流光' },
  { id: 'quant', label: '量化脉动' },
  { id: 'bull', label: '热力牛市' }
]

const interactOptions = [
  { id: 'attract', label: '磁吸连线' },
  { id: 'repel', label: '力场排斥' },
  { id: 'vortex', label: '漩涡引力' }
]

const layerOptions = [
  { id: 'particles', label: '粒子星图' },
  { id: 'curves', label: '走势曲线' },
  { id: 'klines', label: '量能柱' },
  { id: 'tags', label: '能力浮标' },
  { id: 'grid', label: '量化网格' },
  { id: 'autoPulse', label: '自动脉冲' }
]

// 仅使用无数字的产品能力关键词，避免虚构行情数据
const MICRO_TAG_TEMPLATES = [
  { text: 'AI新闻分析', type: 'primary' },
  { text: '板块资金流向', type: 'up' },
  { text: '情绪周期', type: 'accent' },
  { text: '连板梯队', type: 'down' },
  { text: '游资动向', type: 'primary' },
  { text: '题材轮动', type: 'accent' },
  { text: '主力追踪', type: 'up' },
  { text: '当日热点', type: 'down' }
]

const AURORA_BLOBS = [
  { x: 0.16, y: 0.2, r: 0.46, phase: 0.0 },
  { x: 0.84, y: 0.24, r: 0.44, phase: 1.9 },
  { x: 0.52, y: 0.78, r: 0.48, phase: 3.7 },
  { x: 0.22, y: 0.82, r: 0.36, phase: 5.1 }
]

const THEME_PALETTES = {
  minimal: {
    tech: {
      blobs: ['rgba(147, 197, 253, 0.34)', 'rgba(165, 243, 252, 0.30)', 'rgba(199, 210, 254, 0.28)', 'rgba(253, 230, 138, 0.14)'],
      primary: '43, 127, 255',
      secondary: '6, 182, 212',
      accent: '249, 115, 22',
      up: '239, 68, 68',
      down: '16, 185, 129'
    },
    minimal: {
      blobs: ['rgba(186, 230, 253, 0.36)', 'rgba(224, 242, 254, 0.35)', 'rgba(219, 234, 254, 0.32)', 'rgba(207, 250, 254, 0.25)'],
      primary: '59, 130, 246',
      secondary: '14, 165, 233',
      accent: '99, 102, 241',
      up: '59, 130, 246',
      down: '6, 182, 212'
    },
    quant: {
      blobs: ['rgba(147, 197, 253, 0.28)', 'rgba(165, 243, 252, 0.28)', 'rgba(167, 243, 208, 0.22)', 'rgba(199, 210, 254, 0.25)'],
      primary: '37, 99, 235',
      secondary: '16, 185, 129',
      accent: '6, 182, 212',
      up: '239, 68, 68',
      down: '16, 185, 129'
    },
    bull: {
      blobs: ['rgba(254, 215, 170, 0.32)', 'rgba(254, 202, 202, 0.28)', 'rgba(191, 219, 254, 0.30)', 'rgba(253, 230, 138, 0.28)'],
      primary: '249, 115, 22',
      secondary: '239, 68, 68',
      accent: '43, 127, 255',
      up: '239, 68, 68',
      down: '249, 115, 22'
    }
  },
  tech: {
    tech: {
      blobs: ['rgba(29, 78, 216, 0.26)', 'rgba(8, 145, 178, 0.22)', 'rgba(67, 56, 202, 0.20)', 'rgba(14, 165, 233, 0.16)'],
      primary: '56, 189, 248',
      secondary: '34, 211, 238',
      accent: '251, 146, 60',
      up: '248, 113, 113',
      down: '52, 211, 153'
    },
    minimal: {
      blobs: ['rgba(30, 64, 175, 0.24)', 'rgba(14, 116, 144, 0.20)', 'rgba(30, 58, 138, 0.22)', 'rgba(56, 189, 248, 0.12)'],
      primary: '96, 165, 250',
      secondary: '56, 189, 248',
      accent: '129, 140, 248',
      up: '96, 165, 250',
      down: '34, 211, 238'
    },
    quant: {
      blobs: ['rgba(15, 118, 110, 0.22)', 'rgba(29, 78, 216, 0.22)', 'rgba(6, 95, 70, 0.20)', 'rgba(30, 64, 175, 0.20)'],
      primary: '34, 211, 238',
      secondary: '52, 211, 153',
      accent: '56, 189, 248',
      up: '248, 113, 113',
      down: '52, 211, 153'
    },
    bull: {
      blobs: ['rgba(194, 65, 12, 0.22)', 'rgba(185, 28, 28, 0.20)', 'rgba(29, 78, 216, 0.22)', 'rgba(217, 119, 6, 0.18)'],
      primary: '251, 146, 60',
      secondary: '248, 113, 113',
      accent: '56, 189, 248',
      up: '248, 113, 113',
      down: '251, 146, 60'
    }
  }
}

function loadConfig() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return structuredClone(DEFAULT_CONFIG)
    const parsed = JSON.parse(raw)
    const mode = modeOptions.some((o) => o.id === parsed?.mode) ? parsed.mode : DEFAULT_CONFIG.mode
    const interactMode = interactOptions.some((o) => o.id === parsed?.interactMode)
      ? parsed.interactMode
      : DEFAULT_CONFIG.interactMode
    const layers = { ...DEFAULT_CONFIG.layers }
    if (parsed?.layers && typeof parsed.layers === 'object') {
      Object.keys(layers).forEach((k) => {
        if (typeof parsed.layers[k] === 'boolean') layers[k] = parsed.layers[k]
      })
    }
    const clamp = (val, min, max, fallback) => {
      const n = Number(val)
      if (!Number.isFinite(n)) return fallback
      return Math.min(max, Math.max(min, n))
    }
    return {
      mode,
      interactMode,
      layers,
      density: clamp(parsed?.density, 0.4, 1.8, DEFAULT_CONFIG.density),
      speed: clamp(parsed?.speed, 0.2, 2.5, DEFAULT_CONFIG.speed),
      intensity: clamp(parsed?.intensity, 0.3, 1.6, DEFAULT_CONFIG.intensity)
    }
  } catch {
    return structuredClone(DEFAULT_CONFIG)
  }
}

function saveConfig(cfg) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(cfg))
  } catch {
    // ignore storage errors
  }
}

const { currentTheme } = useTheme()
const isTech = computed(() => currentTheme.value === 'tech')
const consoleOpen = ref(false)
const canvasRef = ref(null)
const reducedMotion = ref(false)
const config = reactive(loadConfig())

// Canvas 运行时状态
let ctx = null
let width = 0
let height = 0
let dpr = 1
let time = 0
let rafId = 0
let ambientPulseTimer = 0
let isDestroyed = false
let isPageHidden = false
let motionMediaQuery = null

const mouse = {
  x: -9999,
  y: -9999,
  targetX: -9999,
  targetY: -9999,
  prevX: -9999,
  prevY: -9999,
  normX: 0,
  normY: 0,
  active: false,
  pressing: false,
  pressStart: 0,
  charge: 0
}

let particles = []
let dataPackets = []
let volumeBars = []
let microTags = []
let ripples = []
let trailSparks = []
let burstSparks = []

function getCurrentPalette() {
  const themeKey = isTech.value ? 'tech' : 'minimal'
  return THEME_PALETTES[themeKey][config.mode] || THEME_PALETTES.tech.tech
}

function initParticles() {
  if (width <= 0 || height <= 0) return
  const baseCount = Math.floor(Math.max(42, Math.min(130, (width * height) / 18500)))
  const count = Math.max(24, Math.floor(baseCount * config.density))
  particles = []
  dataPackets = []
  for (let i = 0; i < count; i++) {
    const z = 0.45 + Math.random() * 0.9
    particles.push({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.55 * z,
      vy: (Math.random() - 0.5) * 0.55 * z,
      r: (1.3 + Math.random() * 1.9) * z,
      z,
      phase: Math.random() * Math.PI * 2,
      colorType: i % 5 === 0 ? 'accent' : (i % 2 === 0 ? 'primary' : 'secondary')
    })
  }
}

function initVolumeBars() {
  if (width <= 0) return
  const step = 14
  const count = Math.ceil(width / step) + 2
  volumeBars = []
  for (let i = 0; i < count; i++) {
    const baseH = 12 + Math.random() * 28
    volumeBars.push({
      x: i * step,
      baseH,
      currentH: baseH,
      phase: i * 0.28,
      isUp: Math.random() > 0.42
    })
  }
}

function initMicroTags() {
  if (width <= 0 || height <= 0) return
  const count = Math.min(MICRO_TAG_TEMPLATES.length, width < 640 ? 4 : 7)
  microTags = []
  for (let i = 0; i < count; i++) {
    const tpl = MICRO_TAG_TEMPLATES[i]
    microTags.push({
      text: tpl.text,
      type: tpl.type,
      x: ((i + 0.5) / count) * width + (Math.random() - 0.5) * 80,
      y: height * (0.16 + Math.random() * 0.68),
      vx: (Math.random() > 0.5 ? 1 : -1) * (0.18 + Math.random() * 0.22),
      vy: (Math.random() - 0.5) * 0.14,
      phase: Math.random() * Math.PI * 2
    })
  }
}

function resizeCanvas() {
  const canvas = canvasRef.value
  if (!canvas) return
  width = window.innerWidth
  height = window.innerHeight
  if (width <= 0 || height <= 0) return

  dpr = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = Math.floor(width * dpr)
  canvas.height = Math.floor(height * dpr)
  if (!ctx) ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  initParticles()
  initVolumeBars()
  initMicroTags()
  if (reducedMotion.value) renderFrame(false)
}

function spawnRadarPulse(x, y, power = 1.0, { isAmbient = false } = {}) {
  if (reducedMotion.value || width <= 0 || height <= 0) return
  const pal = getCurrentPalette()
  const maxR = Math.max(width, height) * (0.28 + 0.14 * power)
  const alphaScale = isAmbient ? 0.85 : 1.0

  ripples.push({
    x,
    y,
    r: 6,
    maxR,
    speed: (isAmbient ? 3.8 : 4.8) * power,
    alpha: Math.min(0.85, 0.52 * power * alphaScale),
    color: pal.primary,
    lineWidth: isAmbient ? 1.8 : 2.2
  })
  ripples.push({
    x,
    y,
    r: 2,
    maxR: maxR * 0.72,
    speed: (isAmbient ? 2.7 : 3.4) * power,
    alpha: Math.min(0.75, 0.42 * power * alphaScale),
    color: pal.secondary,
    lineWidth: isAmbient ? 1.2 : 1.4
  })

  const sparkCount = Math.min(36, Math.floor((isAmbient ? 9 : 14) * power))
  for (let i = 0; i < sparkCount; i++) {
    const ang = (Math.PI * 2 * i) / sparkCount + (Math.random() - 0.5) * 0.35
    const spd = ((isAmbient ? 1.8 : 2.2) + Math.random() * (isAmbient ? 3.2 : 4.5)) * power
    burstSparks.push({
      x,
      y,
      vx: Math.cos(ang) * spd,
      vy: Math.sin(ang) * spd,
      r: (isAmbient ? 1.2 : 1.4) + Math.random() * (isAmbient ? 1.6 : 2.1),
      alpha: isAmbient ? 0.72 : 0.9,
      color: i % 3 === 0 ? pal.accent : (i % 2 === 0 ? pal.primary : pal.secondary)
    })
  }

  const pushRadius = 260 * power
  const forceScale = isAmbient ? 2.8 : 4.2
  particles.forEach((p) => {
    const dx = p.x - x
    const dy = p.y - y
    const dist = Math.hypot(dx, dy)
    if (dist > 1 && dist < pushRadius) {
      const force = (1 - dist / pushRadius) * forceScale * power
      p.vx += (dx / dist) * force
      p.vy += (dy / dist) * force
    }
  })
}

function isAmbientZone(x, y) {
  const margin = Math.min(56, Math.min(width, height) * 0.08)
  if (x < margin || x > width - margin || y < margin || y > height - margin) return false
  // 避开中心登录卡片区域，优先在四周外围或边缘触发
  const inCenterX = x > width * 0.28 && x < width * 0.72
  const inCenterY = y > height * 0.22 && y < height * 0.78
  return !(inCenterX && inCenterY)
}

function pickAmbientPulseOrigin() {
  if (config.layers.particles && particles.length > 0) {
    const candidates = particles.filter((p) => isAmbientZone(p.x, p.y))
    if (candidates.length > 0) {
      const anchor = candidates[Math.floor(Math.random() * candidates.length)]
      return { x: anchor.x, y: anchor.y }
    }
  }
  const margin = Math.min(64, Math.min(width, height) * 0.1)
  const edge = Math.floor(Math.random() * 4)
  if (edge === 0) return { x: margin + Math.random() * Math.max(10, width * 0.24 - margin), y: margin + Math.random() * Math.max(10, height - margin * 2) }
  if (edge === 1) return { x: width * 0.76 + Math.random() * Math.max(10, width * 0.24 - margin), y: margin + Math.random() * Math.max(10, height - margin * 2) }
  if (edge === 2) return { x: margin + Math.random() * Math.max(10, width - margin * 2), y: margin + Math.random() * Math.max(10, height * 0.2 - margin) }
  return { x: margin + Math.random() * Math.max(10, width - margin * 2), y: height * 0.8 + Math.random() * Math.max(10, height * 0.2 - margin) }
}

function clearAmbientPulseTimer() {
  if (ambientPulseTimer) {
    window.clearTimeout(ambientPulseTimer)
    ambientPulseTimer = 0
  }
}

function scheduleNextAmbientPulse(initial = false) {
  clearAmbientPulseTimer()
  if (isDestroyed || isPageHidden || reducedMotion.value || !config.layers.autoPulse) return
  const delay = initial
    ? 900 + Math.random() * 900
    : 2200 + Math.random() * 2000
  ambientPulseTimer = window.setTimeout(() => {
    ambientPulseTimer = 0
    if (isDestroyed || isPageHidden || reducedMotion.value || !config.layers.autoPulse) return
    if (width > 0 && height > 0 && ripples.length < 10) {
      const origin = pickAmbientPulseOrigin()
      const power = 0.65 + Math.random() * 0.4
      spawnRadarPulse(origin.x, origin.y, power, { isAmbient: true })
    }
    scheduleNextAmbientPulse(false)
  }, delay)
}

function triggerCenterPulse(power = 1.65) {
  if (width > 0 && height > 0) {
    spawnRadarPulse(width * 0.5, height * 0.45, power)
  }
}

function drawAurora(intensity, pal) {
  if (!ctx || width <= 0 || height <= 0) return
  const dark = isTech.value
  const minDim = Math.min(width, height)
  const maxDim = Math.max(width, height)

  AURORA_BLOBS.forEach((b, idx) => {
    const driftX = Math.sin(time * 0.008 + b.phase) * 0.06
    const driftY = Math.cos(time * 0.007 + b.phase * 1.2) * 0.05
    const px = (b.x + driftX) * width + mouse.normX * (22 + idx * 7)
    const py = (b.y + driftY) * height + mouse.normY * (16 + idx * 6)
    const rawRadius = (b.r * maxDim + Math.sin(time * 0.01 + b.phase) * 28) * (config.mode === 'minimal' ? 1.15 : 1.0)
    const safeRadius = Math.max(1, rawRadius, minDim * 0.3)

    ctx.save()
    ctx.globalAlpha = Math.min(1, (dark ? 1.0 : 0.9) * intensity)
    const grad = ctx.createRadialGradient(px, py, 0, px, py, safeRadius)
    grad.addColorStop(0, pal.blobs[idx % pal.blobs.length])
    grad.addColorStop(1, dark ? 'rgba(6, 13, 27, 0)' : 'rgba(255, 255, 255, 0)')
    ctx.fillStyle = grad
    ctx.beginPath()
    ctx.arc(px, py, safeRadius, 0, Math.PI * 2)
    ctx.fill()
    ctx.restore()
  })
}

function drawGrid(intensity, pal) {
  if (!ctx || !config.layers.grid) return
  const dark = isTech.value
  const spacing = config.mode === 'quant' ? 44 : 56
  const offsetX = ((mouse.normX * 12) % spacing + spacing) % spacing
  const offsetY = ((mouse.normY * 12) % spacing + spacing) % spacing
  const baseLineAlpha = (config.mode === 'quant' ? (dark ? 0.085 : 0.068) : (dark ? 0.055 : 0.042)) * intensity

  ctx.save()
  ctx.strokeStyle = `rgba(${pal.primary}, ${baseLineAlpha})`
  ctx.lineWidth = 1
  ctx.beginPath()
  for (let x = offsetX; x < width; x += spacing) {
    ctx.moveTo(x, 0)
    ctx.lineTo(x, height)
  }
  for (let y = offsetY; y < height; y += spacing) {
    ctx.moveTo(0, y)
    ctx.lineTo(width, y)
  }
  ctx.stroke()

  if (mouse.active || ripples.length > 0) {
    const glowRadius = 170
    for (let x = offsetX; x < width; x += spacing) {
      for (let y = offsetY; y < height; y += spacing) {
        let glow = 0
        if (mouse.active) {
          const d = Math.hypot(x - mouse.x, y - mouse.y)
          if (d < glowRadius) {
            glow = Math.max(glow, Math.pow(1 - d / glowRadius, 1.8))
          }
        }
        for (let i = 0; i < ripples.length; i++) {
          const rp = ripples[i]
          const d = Math.abs(Math.hypot(x - rp.x, y - rp.y) - rp.r)
          if (d < 28) {
            glow = Math.max(glow, (1 - d / 28) * rp.alpha * 1.4)
          }
        }
        if (glow > 0.08) {
          ctx.fillStyle = `rgba(${pal.secondary}, ${Math.min(0.75, glow * 0.55 * intensity)})`
          ctx.fillRect(x - 1.5, y - 1.5, 3, 3)
        }
      }
    }
  }
  ctx.restore()
}

function drawVolumeBars(intensity, pal, animateState) {
  if (!ctx || !config.layers.klines || config.mode === 'minimal') return
  const dark = isTech.value
  ctx.save()
  volumeBars.forEach((bar) => {
    let highlight = 0
    if (animateState) {
      const wave = Math.sin(time * 0.032 + bar.phase) * 9 + Math.cos(time * 0.019 - bar.phase * 0.7) * 5
      let targetH = Math.max(6, bar.baseH + wave)
      if (mouse.active) {
        const dx = Math.abs(bar.x - mouse.x)
        if (dx < 160) {
          highlight = Math.pow(1 - dx / 160, 1.8)
          targetH += highlight * 56
        }
      }
      bar.currentH += (targetH - bar.currentH) * 0.14
    }

    const rgb = bar.isUp ? pal.up : pal.down
    const alpha = Math.min(0.45, ((dark ? 0.11 : 0.085) + highlight * 0.28) * intensity)
    const grad = ctx.createLinearGradient(0, height - bar.currentH, 0, height)
    grad.addColorStop(0, `rgba(${rgb}, ${alpha})`)
    grad.addColorStop(1, `rgba(${rgb}, ${alpha * 0.12})`)
    ctx.fillStyle = grad
    ctx.fillRect(bar.x, height - bar.currentH, 6, bar.currentH)

    if (highlight > 0.15) {
      ctx.fillStyle = `rgba(${pal.secondary}, ${Math.min(0.85, highlight * 0.65 * intensity)})`
      ctx.fillRect(bar.x, height - bar.currentH - 2, 6, 2)
    }
  })
  ctx.restore()
}

function calcCurveY(baseRatio, x, freq, amp, phaseOffset) {
  let y =
    height * baseRatio +
    Math.sin(x * freq + time * 0.012 + phaseOffset) * amp +
    Math.cos(x * (freq * 2.3) - time * 0.016 + phaseOffset) * (amp * 0.4) +
    mouse.normY * 18

  if (mouse.active) {
    const dx = x - mouse.x
    const dy = y - mouse.y
    const dist = Math.hypot(dx, dy)
    if (dist < 180) {
      const pull = Math.pow(1 - dist / 180, 2) * 30
      y += mouse.y > y ? pull : -pull
    }
  }
  return y
}

function drawCurves(intensity, pal) {
  if (!ctx || !config.layers.curves) return
  const configs = [
    { ratio: 0.56, freq: 0.0022, amp: 34, phase: 0.0, rgb: pal.primary, width: 1.9, alpha: 0.30, fill: true },
    { ratio: 0.64, freq: 0.0027, amp: 26, phase: 1.8, rgb: pal.secondary, width: 1.4, alpha: 0.22, fill: false },
    { ratio: 0.44, freq: 0.0018, amp: 24, phase: 3.4, rgb: pal.accent, width: 1.1, alpha: 0.16, fill: false }
  ]

  ctx.save()
  configs.forEach((cfg, idx) => {
    if (config.mode === 'minimal' && idx > 0) return
    ctx.beginPath()
    const step = 12
    for (let x = 0; x <= width + step; x += step) {
      const y = calcCurveY(cfg.ratio, x, cfg.freq, cfg.amp, cfg.phase)
      if (x === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    }
    ctx.strokeStyle = `rgba(${cfg.rgb}, ${Math.min(0.65, cfg.alpha * intensity)})`
    ctx.lineWidth = cfg.width
    ctx.stroke()

    if (cfg.fill) {
      ctx.lineTo(width + step, height)
      ctx.lineTo(0, height)
      ctx.closePath()
      const grad = ctx.createLinearGradient(0, height * 0.4, 0, height)
      grad.addColorStop(0, `rgba(${cfg.rgb}, ${0.09 * intensity})`)
      grad.addColorStop(1, `rgba(${cfg.rgb}, 0)`)
      ctx.fillStyle = grad
      ctx.fill()
    }

    if (mouse.active && idx < 2) {
      const trackX = Math.max(0, Math.min(width, mouse.x))
      const trackY = calcCurveY(cfg.ratio, trackX, cfg.freq, cfg.amp, cfg.phase)
      const distToCurve = Math.abs(trackY - mouse.y)
      if (distToCurve < 160) {
        const glow = 1 - distToCurve / 160
        ctx.fillStyle = `rgba(${cfg.rgb}, ${Math.min(0.95, (0.35 + glow * 0.6) * intensity)})`
        ctx.beginPath()
        ctx.arc(trackX, trackY, 3 + glow * 2.5, 0, Math.PI * 2)
        ctx.fill()

        ctx.strokeStyle = `rgba(${cfg.rgb}, ${glow * 0.35 * intensity})`
        ctx.lineWidth = 1.5
        ctx.beginPath()
        ctx.arc(trackX, trackY, 7 + glow * 6, 0, Math.PI * 2)
        ctx.stroke()
      }
    }
  })
  ctx.restore()
}

function drawParticles(intensity, pal, animateState) {
  if (!ctx || !config.layers.particles) return
  const interactRadius = mouse.pressing ? 250 : 195
  const linkDist = config.mode === 'quant' ? 140 : 125

  if (animateState) {
    particles.forEach((p) => {
      if (mouse.active) {
        const dx = mouse.x - p.x
        const dy = mouse.y - p.y
        const dist = Math.hypot(dx, dy)
        if (dist < interactRadius && dist > 1) {
          const factor = 1 - dist / interactRadius
          if (mouse.pressing) {
            p.vx += ((dx / dist) * 0.45 - (dy / dist) * 0.16) * factor
            p.vy += ((dy / dist) * 0.45 + (dx / dist) * 0.16) * factor
          } else if (config.interactMode === 'attract') {
            p.vx += (dx / dist) * factor * 0.15
            p.vy += (dy / dist) * factor * 0.15
          } else if (config.interactMode === 'repel') {
            p.vx -= (dx / dist) * factor * 0.45
            p.vy -= (dy / dist) * factor * 0.45
          } else if (config.interactMode === 'vortex') {
            p.vx += ((-dy / dist) * 0.34 + (dx / dist) * 0.08) * factor
            p.vy += ((dx / dist) * 0.34 + (dy / dist) * 0.08) * factor
          }
        }
      }

      p.vx += Math.sin(time * 0.015 + p.phase) * 0.008
      p.vy += Math.cos(time * 0.013 + p.phase) * 0.008
      p.vx *= 0.968
      p.vy *= 0.968
      p.x += p.vx * config.speed
      p.y += p.vy * config.speed

      if (p.x < -20) p.x = width + 20
      if (p.x > width + 20) p.x = -20
      if (p.y < -20) p.y = height + 20
      if (p.y > height + 20) p.y = -20
    })
  }

  ctx.save()
  for (let i = 0; i < particles.length; i++) {
    const a = particles[i]
    const ax = a.x + mouse.normX * 16 * a.z
    const ay = a.y + mouse.normY * 16 * a.z

    for (let j = i + 1; j < particles.length; j++) {
      const b = particles[j]
      const dist = Math.hypot(a.x - b.x, a.y - b.y)
      if (dist < linkDist) {
        const bx = b.x + mouse.normX * 16 * b.z
        const by = b.y + mouse.normY * 16 * b.z
        const alpha = (1 - dist / linkDist) * 0.24 * intensity
        ctx.strokeStyle = `rgba(${pal.primary}, ${alpha})`
        ctx.lineWidth = 0.9
        ctx.beginPath()
        ctx.moveTo(ax, ay)
        ctx.lineTo(bx, by)
        ctx.stroke()

        if (animateState && dataPackets.length < 18 && Math.random() < 0.0006) {
          dataPackets.push({
            a,
            b,
            t: 0,
            speed: 0.018 + Math.random() * 0.02,
            color: pal.secondary
          })
        }
      }
    }

    if (mouse.active && (config.interactMode === 'attract' || mouse.pressing)) {
      const md = Math.hypot(ax - mouse.x, ay - mouse.y)
      if (md < interactRadius) {
        const ma = (1 - md / interactRadius) * (mouse.pressing ? 0.52 : 0.36) * intensity
        ctx.strokeStyle = `rgba(${pal.secondary}, ${ma})`
        ctx.lineWidth = mouse.pressing ? 1.3 : 1.0
        ctx.beginPath()
        ctx.moveTo(ax, ay)
        ctx.lineTo(mouse.x, mouse.y)
        ctx.stroke()
      }
    }

    const rgb = a.colorType === 'accent' ? pal.accent : (a.colorType === 'primary' ? pal.primary : pal.secondary)
    const pulse = 0.8 + Math.sin(time * 0.05 + a.phase) * 0.2
    ctx.fillStyle = `rgba(${rgb}, ${Math.min(0.9, 0.58 * pulse * intensity)})`
    ctx.beginPath()
    ctx.arc(ax, ay, a.r, 0, Math.PI * 2)
    ctx.fill()
  }

  if (animateState) {
    for (let i = dataPackets.length - 1; i >= 0; i--) {
      const pk = dataPackets[i]
      pk.t += pk.speed * config.speed
      if (pk.t >= 1) {
        dataPackets.splice(i, 1)
        continue
      }
      const ax = pk.a.x + mouse.normX * 16 * pk.a.z
      const ay = pk.a.y + mouse.normY * 16 * pk.a.z
      const bx = pk.b.x + mouse.normX * 16 * pk.b.z
      const by = pk.b.y + mouse.normY * 16 * pk.b.z
      const px = ax + (bx - ax) * pk.t
      const py = ay + (by - ay) * pk.t
      ctx.fillStyle = `rgba(${pk.color}, ${Math.min(0.95, 0.85 * intensity)})`
      ctx.beginPath()
      ctx.arc(px, py, 2.2, 0, Math.PI * 2)
      ctx.fill()
    }
  }
  ctx.restore()
}

function drawMicroTags(intensity, pal, animateState) {
  if (!ctx || !config.layers.tags || config.mode === 'minimal') return
  const dark = isTech.value
  ctx.save()
  ctx.font = `500 12px ${APP_FONT_FAMILY}`
  ctx.textBaseline = 'middle'

  microTags.forEach((tag) => {
    if (animateState) {
      tag.x += tag.vx * config.speed
      tag.y += (tag.vy + Math.sin(time * 0.02 + tag.phase) * 0.14) * config.speed
      if (tag.x < -160) tag.x = width + 20
      if (tag.x > width + 20) tag.x = -160
      if (tag.y < 80) tag.y = height - 80
      if (tag.y > height - 80) tag.y = 80
    }

    let px = tag.x + mouse.normX * 14
    let py = tag.y + mouse.normY * 14
    let hoverGlow = 0

    if (mouse.active) {
      const dx = px + 48 - mouse.x
      const dy = py - mouse.y
      const dist = Math.hypot(dx, dy)
      if (dist < 150) {
        hoverGlow = 1 - dist / 150
        px += (dx / (dist || 1)) * hoverGlow * 14
        py += (dy / (dist || 1)) * hoverGlow * 14
      }
    }

    const rgb = tag.type === 'up'
      ? pal.up
      : (tag.type === 'down' ? pal.down : (tag.type === 'accent' ? pal.accent : pal.primary))
    const textW = ctx.measureText(tag.text).width
    const boxW = textW + 30
    const boxH = 26
    const baseAlpha = Math.min(0.92, ((dark ? 0.30 : 0.26) + hoverGlow * 0.58) * intensity)

    ctx.fillStyle = dark
      ? `rgba(11, 22, 42, ${baseAlpha * 0.82})`
      : `rgba(255, 255, 255, ${baseAlpha * 0.8})`
    ctx.strokeStyle = `rgba(${rgb}, ${baseAlpha * (dark ? 0.52 : 0.45)})`
    ctx.lineWidth = 1
    ctx.beginPath()
    if (ctx.roundRect) ctx.roundRect(px, py - boxH / 2, boxW, boxH, 13)
    else ctx.rect(px, py - boxH / 2, boxW, boxH)
    ctx.fill()
    ctx.stroke()

    ctx.fillStyle = `rgba(${rgb}, ${Math.min(1, baseAlpha + 0.2)})`
    ctx.beginPath()
    ctx.arc(px + 10, py, 2.5, 0, Math.PI * 2)
    ctx.fill()

    ctx.fillStyle = dark
      ? `rgba(226, 232, 240, ${Math.min(0.95, baseAlpha + 0.16)})`
      : `rgba(30, 41, 59, ${Math.min(0.9, baseAlpha + 0.12)})`
    ctx.fillText(tag.text, px + 18, py + 0.5)
  })
  ctx.restore()
}

function drawEffects(intensity, pal) {
  if (!ctx) return
  ctx.save()

  for (let i = ripples.length - 1; i >= 0; i--) {
    const rp = ripples[i]
    rp.r += rp.speed * config.speed
    rp.alpha *= 0.962
    if (rp.alpha < 0.015 || rp.r > rp.maxR) {
      ripples.splice(i, 1)
      continue
    }
    ctx.strokeStyle = `rgba(${rp.color}, ${Math.min(0.9, rp.alpha * intensity)})`
    ctx.lineWidth = rp.lineWidth
    ctx.beginPath()
    ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2)
    ctx.stroke()
  }

  for (let i = burstSparks.length - 1; i >= 0; i--) {
    const sp = burstSparks[i]
    sp.x += sp.vx * config.speed
    sp.y += sp.vy * config.speed
    sp.vx *= 0.95
    sp.vy *= 0.95
    sp.alpha *= 0.94
    if (sp.alpha < 0.02) {
      burstSparks.splice(i, 1)
      continue
    }
    ctx.fillStyle = `rgba(${sp.color}, ${Math.min(1, sp.alpha * intensity)})`
    ctx.beginPath()
    ctx.arc(sp.x, sp.y, sp.r, 0, Math.PI * 2)
    ctx.fill()
  }

  for (let i = trailSparks.length - 1; i >= 0; i--) {
    const tr = trailSparks[i]
    tr.x += tr.vx
    tr.y += tr.vy
    tr.alpha *= 0.92
    tr.r *= 0.97
    if (tr.alpha < 0.02) {
      trailSparks.splice(i, 1)
      continue
    }
    ctx.fillStyle = `rgba(${tr.color}, ${Math.min(0.9, tr.alpha * intensity)})`
    ctx.beginPath()
    ctx.arc(tr.x, tr.y, tr.r, 0, Math.PI * 2)
    ctx.fill()
  }

  if (mouse.pressing && mouse.active) {
    mouse.charge = Math.min(1, (performance.now() - mouse.pressStart) / 900)
    const ringR = 16 + mouse.charge * 46
    ctx.strokeStyle = `rgba(${pal.secondary}, ${0.35 + mouse.charge * 0.5})`
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.arc(mouse.x, mouse.y, ringR, 0, Math.PI * 2 * mouse.charge)
    ctx.stroke()

    ctx.fillStyle = `rgba(${pal.primary}, ${0.12 + mouse.charge * 0.18})`
    ctx.beginPath()
    ctx.arc(mouse.x, mouse.y, ringR * 0.6, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
}

function renderFrame(animateState = true) {
  if (!ctx || width <= 0 || height <= 0) return
  if (animateState) {
    time += config.speed
    if (mouse.active) {
      mouse.x += (mouse.targetX - mouse.x) * 0.14
      mouse.y += (mouse.targetY - mouse.y) * 0.14
      mouse.normX += ((mouse.targetX / width - 0.5) * 2 - mouse.normX) * 0.06
      mouse.normY += ((mouse.targetY / height - 0.5) * 2 - mouse.normY) * 0.06
    } else {
      mouse.normX *= 0.96
      mouse.normY *= 0.96
    }
  }

  const pal = getCurrentPalette()
  ctx.clearRect(0, 0, width, height)
  drawAurora(config.intensity, pal)
  drawGrid(config.intensity, pal)
  drawVolumeBars(config.intensity, pal, animateState)
  drawCurves(config.intensity, pal)
  drawParticles(config.intensity, pal, animateState)
  drawMicroTags(config.intensity, pal, animateState)
  if (animateState) drawEffects(config.intensity, pal)
}

function loop() {
  if (isDestroyed || isPageHidden || reducedMotion.value) {
    rafId = 0
    return
  }
  renderFrame(true)
  rafId = window.requestAnimationFrame(loop)
}

function startLoop() {
  if (isDestroyed || isPageHidden || reducedMotion.value || rafId) return
  rafId = window.requestAnimationFrame(loop)
}

function stopLoop() {
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
}

function shouldIgnorePulseTarget(target) {
  if (!target || typeof target.closest !== 'function') return true
  return Boolean(
    target.closest(
      '.welcome-bg-console, .auth-card, .feature-card, .mini-dashboard-card, .el-dialog, .el-overlay, .welcome-header, button, a, input, textarea, select, label'
    )
  )
}

function handleMouseMove(e) {
  if (reducedMotion.value) return
  if (!mouse.active) {
    mouse.x = e.clientX
    mouse.y = e.clientY
  }
  mouse.targetX = e.clientX
  mouse.targetY = e.clientY
  mouse.active = true

  const speed = Math.hypot(e.clientX - mouse.prevX, e.clientY - mouse.prevY)
  if (speed > 7 && trailSparks.length < 45) {
    const pal = getCurrentPalette()
    trailSparks.push({
      x: e.clientX + (Math.random() - 0.5) * 6,
      y: e.clientY + (Math.random() - 0.5) * 6,
      vx: (Math.random() - 0.5) * 0.9,
      vy: (Math.random() - 0.5) * 0.9,
      r: 1.5 + Math.random() * 1.8,
      alpha: 0.72,
      color: Math.random() > 0.5 ? pal.secondary : pal.primary
    })
  }
  mouse.prevX = e.clientX
  mouse.prevY = e.clientY
}

function handleMouseLeave() {
  mouse.active = false
  mouse.pressing = false
}

function handleMouseDown(e) {
  if (reducedMotion.value || e.button !== 0 || shouldIgnorePulseTarget(e.target)) return
  mouse.pressing = true
  mouse.pressStart = performance.now()
  mouse.charge = 0
}

function handleMouseUp(e) {
  if (!mouse.pressing) return
  const holdMs = performance.now() - mouse.pressStart
  mouse.pressing = false
  const power = holdMs > 260 ? Math.min(2.1, 1.15 + holdMs / 850) : 1.0
  spawnRadarPulse(e.clientX, e.clientY, power)
  mouse.charge = 0
}

function handleTouchStart(e) {
  if (reducedMotion.value || shouldIgnorePulseTarget(e.target) || !e.touches.length) return
  const touch = e.touches[0]
  mouse.active = true
  mouse.x = mouse.targetX = touch.clientX
  mouse.y = mouse.targetY = touch.clientY
  spawnRadarPulse(touch.clientX, touch.clientY, 1.0)
}

function handleTouchMove(e) {
  if (reducedMotion.value || !e.touches.length) return
  const touch = e.touches[0]
  mouse.targetX = touch.clientX
  mouse.targetY = touch.clientY
}

function handleTouchEnd() {
  mouse.active = false
}

function handleVisibilityChange() {
  isPageHidden = document.hidden
  if (isPageHidden) {
    mouse.active = false
    mouse.pressing = false
    clearAmbientPulseTimer()
    stopLoop()
  } else if (reducedMotion.value) {
    renderFrame(false)
  } else {
    startLoop()
    scheduleNextAmbientPulse(true)
  }
}

function handleReducedMotionChange(e) {
  reducedMotion.value = Boolean(e.matches)
  if (reducedMotion.value) {
    clearAmbientPulseTimer()
    stopLoop()
    ripples = []
    burstSparks = []
    trailSparks = []
    mouse.active = false
    mouse.pressing = false
    renderFrame(false)
  } else {
    startLoop()
    scheduleNextAmbientPulse(true)
  }
}

function toggleLayer(id) {
  config.layers[id] = !config.layers[id]
}

function handleDensityChange() {
  initParticles()
  if (reducedMotion.value) renderFrame(false)
}

function resetConfig() {
  config.mode = DEFAULT_CONFIG.mode
  config.interactMode = DEFAULT_CONFIG.interactMode
  Object.keys(DEFAULT_CONFIG.layers).forEach((k) => {
    config.layers[k] = DEFAULT_CONFIG.layers[k]
  })
  config.density = DEFAULT_CONFIG.density
  config.speed = DEFAULT_CONFIG.speed
  config.intensity = DEFAULT_CONFIG.intensity
  initParticles()
  if (reducedMotion.value) renderFrame(false)
  else triggerCenterPulse(1.1)
}

watch(
  config,
  (val) => {
    saveConfig(val)
    if (reducedMotion.value) renderFrame(false)
  },
  { deep: true }
)

watch(isTech, () => {
  if (reducedMotion.value) renderFrame(false)
  else triggerCenterPulse(1.15)
})

watch(
  () => config.layers.autoPulse,
  (enabled) => {
    if (enabled) scheduleNextAmbientPulse(true)
    else clearAmbientPulseTimer()
  }
)

onMounted(() => {
  if (typeof window.matchMedia === 'function') {
    motionMediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
    reducedMotion.value = motionMediaQuery.matches
    if (motionMediaQuery.addEventListener) {
      motionMediaQuery.addEventListener('change', handleReducedMotionChange)
    } else if (motionMediaQuery.addListener) {
      motionMediaQuery.addListener(handleReducedMotionChange)
    }
  }

  resizeCanvas()
  window.addEventListener('resize', resizeCanvas)
  window.addEventListener('mousemove', handleMouseMove)
  window.addEventListener('mouseleave', handleMouseLeave)
  window.addEventListener('mousedown', handleMouseDown)
  window.addEventListener('mouseup', handleMouseUp)
  window.addEventListener('touchstart', handleTouchStart, { passive: true })
  window.addEventListener('touchmove', handleTouchMove, { passive: true })
  window.addEventListener('touchend', handleTouchEnd)
  document.addEventListener('visibilitychange', handleVisibilityChange)

  if (reducedMotion.value) {
    renderFrame(false)
  } else {
    startLoop()
    scheduleNextAmbientPulse(true)
  }
})

onUnmounted(() => {
  isDestroyed = true
  clearAmbientPulseTimer()
  stopLoop()
  window.removeEventListener('resize', resizeCanvas)
  window.removeEventListener('mousemove', handleMouseMove)
  window.removeEventListener('mouseleave', handleMouseLeave)
  window.removeEventListener('mousedown', handleMouseDown)
  window.removeEventListener('mouseup', handleMouseUp)
  window.removeEventListener('touchstart', handleTouchStart)
  window.removeEventListener('touchmove', handleTouchMove)
  window.removeEventListener('touchend', handleTouchEnd)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  if (motionMediaQuery) {
    if (motionMediaQuery.removeEventListener) {
      motionMediaQuery.removeEventListener('change', handleReducedMotionChange)
    } else if (motionMediaQuery.removeListener) {
      motionMediaQuery.removeListener(handleReducedMotionChange)
    }
  }
})
</script>

<style scoped lang="scss">
.welcome-bg-root {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background: linear-gradient(135deg, #eaf2ff 0%, #f4f8ff 48%, #ffffff 100%);
  transition: background 0.45s ease;

  &.is-tech {
    background: radial-gradient(circle at 20% 18%, #0e2444 0%, #091529 48%, #060d1a 100%);
  }
}

.welcome-bg-canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.welcome-bg-console {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 60;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  font-family: var(--font-family-sans);
}

.console-panel {
  width: 320px;
  max-width: calc(100vw - 32px);
  max-height: 76vh;
  overflow-y: auto;
  padding: 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(203, 213, 225, 0.9);
  box-shadow: 0 20px 45px -12px rgba(15, 23, 42, 0.16), 0 4px 16px -4px rgba(37, 99, 235, 0.08);
  color: #1e293b;
}

.console-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid rgba(226, 232, 240, 0.9);
}

.console-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.console-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.18);
}

.console-title {
  font-size: 13px;
  font-weight: 700;
}

.console-meta {
  font-size: 12px;
  color: #64748b;
}

.console-group {
  margin-bottom: 12px;
}

.console-label {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
  margin-bottom: 6px;
}

.console-hint {
  font-weight: 400;
  color: #64748b;
}

.seg-grid {
  display: grid;
  gap: 6px;
  padding: 4px;
  border-radius: 12px;
  background: rgba(241, 245, 249, 0.9);

  &.seg-2 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  &.seg-3 {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

.seg-btn {
  border: 1px solid transparent;
  background: transparent;
  color: #475569;
  border-radius: 8px;
  padding: 6px 8px;
  font-size: 12px;
  font-weight: 500;
  font-family: var(--font-family-sans);
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    color: #0f172a;
  }

  &.active {
    background: #ffffff;
    color: #2563eb;
    font-weight: 600;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
  }
}

.layer-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.layer-chip {
  padding: 5px 10px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 500;
  font-family: var(--font-family-sans);
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #64748b;
  cursor: pointer;
  text-decoration: line-through;
  transition: all 0.2s ease;

  &.active {
    background: #eff6ff;
    color: #2563eb;
    border-color: #bfdbfe;
    text-decoration: none;
  }
}

.console-sliders {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}

.slider-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
  cursor: pointer;
}

.slider-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: #475569;
}

.slider-val {
  font-weight: 600;
  color: #2563eb;
  font-variant-numeric: tabular-nums;
}

.console-range {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 5px;
  border-radius: 999px;
  background: #e2e8f0;
  outline: none;
  margin: 0;

  &::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: #2563eb;
    border: 2px solid #ffffff;
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.35);
    cursor: pointer;
  }
}

.console-actions {
  display: grid;
  grid-template-columns: 1.35fr 0.85fr;
  gap: 8px;
}

.action-pulse-btn,
.action-reset-btn {
  padding: 8px 10px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-family-sans);
  cursor: pointer;
  transition: all 0.2s ease;
}

.action-pulse-btn {
  border: 1px solid rgba(37, 99, 235, 0.25);
  background: rgba(37, 99, 235, 0.1);
  color: #2563eb;

  &:hover {
    background: rgba(37, 99, 235, 0.18);
  }
}

.action-reset-btn {
  border: 1px solid #e2e8f0;
  background: rgba(248, 250, 252, 0.9);
  color: #475569;

  &:hover {
    color: #0f172a;
    border-color: #cbd5e1;
  }
}

.console-reduced-tip {
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(245, 158, 11, 0.12);
  color: #b45309;
  font-size: 12px;
  line-height: 1.4;
}

.console-trigger {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 15px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-family-sans);
  color: #1e293b;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  border: 1px solid rgba(203, 213, 225, 0.9);
  box-shadow: 0 12px 28px -8px rgba(15, 23, 42, 0.16);
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    color: #2563eb;
    border-color: rgba(59, 130, 246, 0.45);
  }
}

.trigger-icon {
  width: 16px;
  height: 16px;
  color: #2563eb;
}

/* 科技风（深色）适配 */
.welcome-bg-console.is-tech {
  .console-panel {
    background: rgba(11, 20, 38, 0.88);
    border-color: rgba(56, 189, 248, 0.24);
    box-shadow: 0 20px 50px -12px rgba(0, 0, 0, 0.72), 0 0 24px -6px rgba(6, 182, 212, 0.16);
    color: #e2e8f0;
  }

  .console-header {
    border-bottom-color: rgba(56, 189, 248, 0.14);
  }

  .console-dot {
    background: #38bdf8;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
  }

  .console-meta,
  .console-hint {
    color: #94a3b8;
  }

  .console-label,
  .slider-head {
    color: #cbd5e1;
  }

  .seg-grid {
    background: rgba(15, 23, 42, 0.84);
  }

  .seg-btn {
    color: #94a3b8;

    &:hover {
      color: #e2e8f0;
    }

    &.active {
      background: rgba(56, 189, 248, 0.2);
      color: #7dd3fc;
      border-color: rgba(56, 189, 248, 0.35);
      box-shadow: none;
    }
  }

  .layer-chip {
    background: rgba(15, 23, 42, 0.65);
    border-color: rgba(71, 85, 105, 0.8);
    color: #64748b;

    &.active {
      background: rgba(56, 189, 248, 0.15);
      border-color: rgba(56, 189, 248, 0.38);
      color: #7dd3fc;
    }
  }

  .slider-val {
    color: #38bdf8;
  }

  .console-range {
    background: #1e293b;

    &::-webkit-slider-thumb {
      background: #38bdf8;
      border-color: #0f172a;
      box-shadow: 0 0 10px rgba(56, 189, 248, 0.65);
    }
  }

  .action-pulse-btn {
    border-color: rgba(56, 189, 248, 0.38);
    background: rgba(14, 165, 233, 0.16);
    color: #7dd3fc;

    &:hover {
      background: rgba(14, 165, 233, 0.26);
    }
  }

  .action-reset-btn {
    border-color: rgba(148, 163, 184, 0.24);
    background: rgba(15, 23, 42, 0.72);
    color: #cbd5e1;

    &:hover {
      color: #f8fafc;
      border-color: rgba(56, 189, 248, 0.42);
    }
  }

  .console-reduced-tip {
    background: rgba(245, 158, 11, 0.14);
    color: #fcd34d;
  }

  .console-trigger {
    color: #e2e8f0;
    background: rgba(11, 20, 38, 0.86);
    border-color: rgba(56, 189, 248, 0.28);
    box-shadow: 0 14px 32px -8px rgba(0, 0, 0, 0.62);

    &:hover {
      color: #7dd3fc;
      border-color: rgba(56, 189, 248, 0.55);
    }
  }

  .trigger-icon {
    color: #38bdf8;
  }
}

.console-pop-enter-active,
.console-pop-leave-active {
  transition: opacity 0.22s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
  transform-origin: bottom right;
}

.console-pop-enter-from,
.console-pop-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.96);
}

@media (max-width: 640px) {
  .welcome-bg-console {
    right: 12px;
    bottom: 12px;
  }
}
</style>
