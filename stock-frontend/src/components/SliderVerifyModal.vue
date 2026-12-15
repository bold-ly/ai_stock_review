<template>
  <el-dialog
    v-model="visible"
    title="安全验证"
    width="368px"
    :close-on-click-modal="false"
    append-to-body
    class="slider-verify-dialog"
    @closed="handleClosed"
  >
    <div class="sv-body">
      <div class="sv-canvas-wrap" :class="{ 'is-shake': shaking }" v-loading="loadingChallenge">
        <img v-if="bgImage" :src="bgImage" class="sv-bg" alt="滑块背景" draggable="false" />
        <img
          v-if="pieceImage"
          :src="pieceImage"
          class="sv-piece"
          :style="{ top: `${pieceY}px`, left: `${currentX}px`, width: `${pieceSize}px`, height: `${pieceSize}px` }"
          alt="滑块拼图"
          draggable="false"
        />
        <button type="button" class="sv-refresh-btn" title="刷新拼图" @click="loadChallenge">
          <el-icon><RefreshRight /></el-icon>
        </button>
        <div v-if="statusText" class="sv-status-banner" :class="statusType">
          {{ statusText }}
        </div>
      </div>

      <div
        ref="trackRef"
        class="sv-track"
        :class="{ 'is-dragging': dragging, 'is-success': statusType === 'success', 'is-error': statusType === 'error' }"
      >
        <div class="sv-track-fill" :style="{ width: `${currentX + 20}px` }" />
        <span v-if="!dragging && currentX === 0" class="sv-track-tip">向右拖动滑块完成拼图</span>
        <div
          class="sv-thumb"
          :style="{ left: `${currentX}px` }"
          @mousedown.prevent="startDrag"
          @touchstart.prevent="startDrag"
        >
          <el-icon v-if="statusType === 'success'"><Check /></el-icon>
          <el-icon v-else><DArrowRight /></el-icon>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import { RefreshRight, DArrowRight, Check } from '@element-plus/icons-vue'
import { getSliderCaptcha, verifySliderCaptcha } from '@/api/auth'

const visible = ref(false)
const loadingChallenge = ref(false)
const sliderId = ref('')
const bgImage = ref('')
const pieceImage = ref('')
const pieceY = ref(40)
const pieceSize = ref(48)
const maxSlideX = ref(272)

const currentX = ref(0)
const dragging = ref(false)
const shaking = ref(false)
const statusText = ref('')
const statusType = ref('') // 'success' | 'error' | ''

let startClientX = 0
let startTime = 0
let trackPoints = []
let pendingResolve = null
let pendingReject = null

const loadChallenge = async () => {
  loadingChallenge.value = true
  currentX.value = 0
  statusText.value = ''
  statusType.value = ''
  try {
    const res = await getSliderCaptcha()
    if (res?.success && res.data) {
      sliderId.value = res.data.slider_id
      bgImage.value = res.data.bg_image
      pieceImage.value = res.data.piece_image
      pieceY.value = Number(res.data.y || 40)
      pieceSize.value = Number(res.data.piece_size || 48)
      maxSlideX.value = Number(res.data.width || 320) - pieceSize.value
    }
  } catch {
    statusText.value = '加载滑块失败，请点击右上角重试'
    statusType.value = 'error'
  } finally {
    loadingChallenge.value = false
  }
}

const open = () => {
  visible.value = true
  loadChallenge()
  return new Promise((resolve, reject) => {
    pendingResolve = resolve
    pendingReject = reject
  })
}

const getClientPos = (e) => {
  if (e.touches && e.touches.length) {
    return { x: e.touches[0].clientX, y: e.touches[0].clientY }
  }
  return { x: e.clientX, y: e.clientY }
}

const onMove = (e) => {
  if (!dragging.value) return
  const pos = getClientPos(e)
  const dx = Math.max(0, Math.min(maxSlideX.value, pos.x - startClientX))
  currentX.value = dx
  if (trackPoints.length < 120) {
    trackPoints.push({
      x: Math.round(dx * 10) / 10,
      y: Math.round(pos.y),
      t: Date.now() - startTime
    })
  }
}

const cleanupListeners = () => {
  window.removeEventListener('mousemove', onMove)
  window.removeEventListener('mouseup', onEnd)
  window.removeEventListener('touchmove', onMove)
  window.removeEventListener('touchend', onEnd)
}

const onEnd = async () => {
  if (!dragging.value) return
  dragging.value = false
  cleanupListeners()

  const durationMs = Date.now() - startTime
  const finalX = Math.round(currentX.value)
  if (finalX < 10) {
    currentX.value = 0
    return
  }

  try {
    const res = await verifySliderCaptcha({
      slider_id: sliderId.value,
      x: finalX,
      duration_ms: durationMs,
      track: trackPoints
    })
    if (res?.success && res.data?.pass_token) {
      statusType.value = 'success'
      statusText.value = '验证通过'
      const token = res.data.pass_token
      const resolveFn = pendingResolve
      pendingResolve = null
      pendingReject = null
      setTimeout(() => {
        visible.value = false
        resolveFn?.(token)
      }, 280)
      return
    }
  } catch (err) {
    statusType.value = 'error'
    statusText.value = err?.response?.data?.detail || '拼图未对齐，请重试'
  }

  shaking.value = true
  setTimeout(() => {
    shaking.value = false
    loadChallenge()
  }, 600)
}

const startDrag = (e) => {
  if (loadingChallenge.value || statusType.value === 'success') return
  const pos = getClientPos(e)
  dragging.value = true
  startClientX = pos.x - currentX.value
  startTime = Date.now()
  trackPoints = [{ x: 0, y: Math.round(pos.y), t: 0 }]
  statusText.value = ''
  statusType.value = ''
  window.addEventListener('mousemove', onMove)
  window.addEventListener('mouseup', onEnd)
  window.addEventListener('touchmove', onMove, { passive: false })
  window.addEventListener('touchend', onEnd)
}

const handleClosed = () => {
  cleanupListeners()
  dragging.value = false
  currentX.value = 0
  if (pendingReject) {
    const rejectFn = pendingReject
    pendingResolve = null
    pendingReject = null
    rejectFn(new Error('cancelled'))
  }
}

onUnmounted(() => {
  cleanupListeners()
})

defineExpose({ open })
</script>

<style scoped>
.sv-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  user-select: none;
}
.sv-canvas-wrap {
  position: relative;
  width: 320px;
  height: 160px;
  margin: 0 auto;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: #0f172a;
}
.sv-bg {
  width: 320px;
  height: 160px;
  display: block;
}
.sv-piece {
  position: absolute;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.45);
  pointer-events: none;
}
.sv-refresh-btn {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 1px solid rgba(148, 163, 184, 0.35);
  background: rgba(15, 23, 42, 0.72);
  color: #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.sv-refresh-btn:hover {
  background: rgba(37, 99, 235, 0.85);
}
.sv-status-banner {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 5px 10px;
  font-size: 12px;
  color: #fff;
  text-align: center;
}
.sv-status-banner.success {
  background: rgba(16, 185, 129, 0.9);
}
.sv-status-banner.error {
  background: rgba(239, 68, 68, 0.9);
}
.sv-track {
  position: relative;
  width: 320px;
  height: 40px;
  margin: 0 auto;
  border-radius: 8px;
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.sv-track-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  background: rgba(59, 130, 246, 0.16);
  pointer-events: none;
}
.sv-track.is-success .sv-track-fill {
  background: rgba(16, 185, 129, 0.22);
}
.sv-track.is-error .sv-track-fill {
  background: rgba(239, 68, 68, 0.22);
}
.sv-track-tip {
  font-size: 13px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  pointer-events: none;
}
.sv-thumb {
  position: absolute;
  top: 0;
  width: 46px;
  height: 38px;
  border-radius: 7px;
  background: var(--dash-surface-card, #ffffff);
  border: 1px solid var(--dash-border, #cbd5e1);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: grab;
  color: var(--el-color-primary);
  font-size: 16px;
}
.sv-thumb:active {
  cursor: grabbing;
}
.sv-track.is-success .sv-thumb {
  background: #10b981;
  border-color: #10b981;
  color: #ffffff;
}
.is-shake {
  animation: sv-shake 0.35s ease-in-out;
}
@keyframes sv-shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-6px); }
  75% { transform: translateX(6px); }
}
</style>
