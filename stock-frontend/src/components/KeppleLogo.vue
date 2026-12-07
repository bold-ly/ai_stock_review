<template>
  <span class="kepple-logo" :class="[`size-${size}`, `variant-${variant}`]">
    <svg
      class="kepple-mark"
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient :id="gradId" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#2563EB" />
          <stop offset="55%" stop-color="#3B71FF" />
          <stop offset="100%" stop-color="#0EA5E9" />
        </linearGradient>
      </defs>
      <rect x="1" y="1" width="34" height="34" rx="10" :fill="`url(#${gradId})`" />
      <rect
        x="1.5"
        y="1.5"
        width="33"
        height="33"
        rx="9.5"
        stroke="rgba(255,255,255,0.28)"
        stroke-width="1"
      />
      <!-- 几何 K 竖笔 -->
      <path
        d="M11.5 9.5V26.5"
        stroke="#FFFFFF"
        stroke-width="3.2"
        stroke-linecap="round"
      />
      <!-- 几何 K 上扬走势折线臂 -->
      <path
        d="M13 19.2L19.5 13.5L22.2 15.8L26.2 10.6"
        stroke="#FFFFFF"
        stroke-width="2.8"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <!-- 几何 K 下斜支撑臂 -->
      <path
        d="M16.2 16.8L24.8 26.2"
        stroke="rgba(255,255,255,0.9)"
        stroke-width="3"
        stroke-linecap="round"
      />
      <!-- 趋势高点微光节点 -->
      <circle cx="26.2" cy="10.6" r="2.1" fill="#BAE6FD" />
    </svg>
    <span v-if="showText" class="kepple-wordmark">Kepple</span>
  </span>
</template>

<script setup>
import { useId } from 'vue'

defineProps({
  size: {
    type: String,
    default: 'md',
    validator: (v) => ['sm', 'md', 'lg'].includes(v),
  },
  showText: {
    type: Boolean,
    default: true,
  },
  variant: {
    type: String,
    default: 'light',
    validator: (v) => ['light', 'dark'].includes(v),
  },
})

const gradId = `kepple-grad-${useId()}`
</script>

<style scoped>
.kepple-logo {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  user-select: none;
  line-height: 1;
}

.kepple-mark {
  display: block;
  flex-shrink: 0;
  filter: drop-shadow(0 4px 10px rgba(59, 113, 255, 0.24));
}

.kepple-wordmark {
  font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
  font-weight: 800;
  letter-spacing: -0.025em;
  color: #0f172a;
}

.variant-dark .kepple-wordmark,
:global(html.dark) .kepple-wordmark {
  color: #f8fafc;
}

.size-sm .kepple-mark {
  width: 26px;
  height: 26px;
}
.size-sm .kepple-wordmark {
  font-size: 16px;
}

.size-md .kepple-mark {
  width: 32px;
  height: 32px;
}
.size-md .kepple-wordmark {
  font-size: 19px;
}

.size-lg .kepple-mark {
  width: 40px;
  height: 40px;
}
.size-lg .kepple-wordmark {
  font-size: 24px;
}
</style>
