<template>
  <span
    class="wb-icon"
    :class="[`tone-${resolvedTone}`, { 'has-badge': badge }]"
    :style="{ '--wb-icon-size': `${size}px` }"
    aria-hidden="true"
  >
    <!-- 价格异动：折线上升 -->
    <svg v-if="name === 'price'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <polyline points="3 17 9 11 13 15 21 7" />
      <polyline points="15 7 21 7 21 13" />
    </svg>

    <!-- 成交量异动：柱状放量 -->
    <svg v-else-if="name === 'volume'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="13" width="4" height="8" rx="1" />
      <rect x="10" y="8" width="4" height="13" rx="1" />
      <rect x="17" y="4" width="4" height="17" rx="1" />
    </svg>

    <!-- 涨停异动：闪电 -->
    <svg v-else-if="name === 'limit_up'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <polygon points="13 2 4 14 11 14 10 22 20 10 13 10 13 2" />
    </svg>

    <!-- 资金异动 / 资金行为：货币圆徽 -->
    <svg v-else-if="name === 'capital' || name === 'capital_flow'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M9 8l3 4 3-4" />
      <line x1="8.5" y1="12.5" x2="15.5" y2="12.5" />
      <line x1="8.5" y1="15.5" x2="15.5" y2="15.5" />
      <line x1="12" y1="12" x2="12" y2="18" />
    </svg>

    <!-- 消息驱动 / 新闻公告：新闻文档 -->
    <svg v-else-if="name === 'news' || name === 'news_doc'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5z" />
      <line x1="8" y1="8" x2="14" y2="8" />
      <line x1="8" y1="12" x2="14" y2="12" />
      <line x1="8" y1="16" x2="11" y2="16" />
    </svg>

    <!-- 竞价异动：时钟 -->
    <svg v-else-if="name === 'auction'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="9" />
      <polyline points="12 7 12 12 15.5 14" />
    </svg>

    <!-- 触发原因：灯泡 -->
    <svg v-else-if="name === 'trigger'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M9 18h6" />
      <path d="M10 21h4" />
      <path d="M12 3a6 6 0 0 0-3.8 10.6c.7.6 1.2 1.4 1.3 2.4h5c.1-1 .6-1.8 1.3-2.4A6 6 0 0 0 12 3z" />
    </svg>

    <!-- 可信度：盾牌对勾 -->
    <svg v-else-if="name === 'credibility'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 3l7 3v6c0 4.5-3 7.8-7 9-4-1.2-7-4.5-7-9V6l7-3z" />
      <polyline points="9 12 11.2 14.2 15.5 9.8" />
    </svg>

    <!-- 算力：服务器/算力芯片 -->
    <svg v-else-if="name === 'compute'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="4" y="4" width="16" height="6" rx="1.5" />
      <rect x="4" y="14" width="16" height="6" rx="1.5" />
      <circle cx="8" cy="7" r="1" fill="currentColor" />
      <circle cx="8" cy="17" r="1" fill="currentColor" />
      <line x1="12" y1="7" x2="16" y2="7" />
      <line x1="12" y1="17" x2="16" y2="17" />
    </svg>

    <!-- CPO / 光模块：链路节点 -->
    <svg v-else-if="name === 'cpo'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.2 1.2" />
      <path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.2-1.2" />
    </svg>

    <!-- 半导体：微芯片 -->
    <svg v-else-if="name === 'chip'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="7" y="7" width="10" height="10" rx="1.5" />
      <rect x="10" y="10" width="4" height="4" />
      <line x1="9" y1="3" x2="9" y2="7" />
      <line x1="15" y1="3" x2="15" y2="7" />
      <line x1="9" y1="17" x2="9" y2="21" />
      <line x1="15" y1="17" x2="15" y2="21" />
      <line x1="3" y1="9" x2="7" y2="9" />
      <line x1="3" y1="15" x2="7" y2="15" />
      <line x1="17" y1="9" x2="21" y2="9" />
      <line x1="17" y1="15" x2="21" y2="15" />
    </svg>

    <!-- 储能 / 锂电：电池 -->
    <svg v-else-if="name === 'battery'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="7" width="16" height="10" rx="2" />
      <line x1="21" y1="10" x2="21" y2="14" />
      <path d="M11 9.5L8.5 12.5H12L10.5 14.5" />
    </svg>

    <!-- 医药：医疗十字 -->
    <svg v-else-if="name === 'medical'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="3" width="18" height="18" rx="4" />
      <line x1="12" y1="8" x2="12" y2="16" />
      <line x1="8" y1="12" x2="16" y2="12" />
    </svg>

    <!-- AI 机器人头 -->
    <svg v-else-if="name === 'ai_bot'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="4" y="7" width="16" height="12" rx="3" />
      <line x1="12" y1="3" x2="12" y2="7" />
      <circle cx="12" cy="3" r="1" fill="currentColor" />
      <circle cx="9" cy="13" r="1.2" fill="currentColor" />
      <circle cx="15" cy="13" r="1.2" fill="currentColor" />
    </svg>

    <!-- 事件总结：清单文档 -->
    <svg v-else-if="name === 'summary'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="5" y="3" width="14" height="18" rx="2" />
      <line x1="9" y1="8" x2="15" y2="8" />
      <line x1="9" y1="12" x2="15" y2="12" />
      <line x1="9" y1="16" x2="13" y2="16" />
    </svg>

    <!-- 核心驱动：柱状+趋势 -->
    <svg v-else-if="name === 'driver'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <line x1="5" y1="19" x2="5" y2="14" />
      <line x1="10" y1="19" x2="10" y2="10" />
      <line x1="15" y1="19" x2="15" y2="12" />
      <line x1="20" y1="19" x2="20" y2="6" />
    </svg>

    <!-- 风险提示：三角警告 -->
    <svg v-else-if="name === 'risk'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 3L2.5 19.5h19L12 3z" />
      <line x1="12" y1="9.5" x2="12" y2="13.5" />
      <circle cx="12" cy="16.5" r="0.8" fill="currentColor" />
    </svg>

    <!-- 操作观察：靶心 -->
    <svg v-else-if="name === 'ops'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="4.5" />
      <circle cx="12" cy="12" r="1.2" fill="currentColor" />
    </svg>

    <!-- AI 星芒 -->
    <svg v-else-if="name === 'sparkle'" viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 2l2.1 6.4L20.5 10.5l-6.4 2.1L12 19l-2.1-6.4L3.5 10.5l6.4-2.1L12 2z" />
      <path d="M19 15l.9 2.6 2.6.9-2.6.9L19 22l-.9-2.6-2.6-.9 2.6-.9L19 15z" opacity="0.85" />
    </svg>

    <!-- 默认板块图标 -->
    <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <polygon points="12 3 21 8 12 13 3 8 12 3" />
      <polyline points="3 13 12 18 21 13" />
    </svg>
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
  tone: { type: String, default: '' },
  size: { type: Number, default: 16 },
  badge: { type: Boolean, default: false },
})

const DEFAULT_TONES = {
  price: 'red',
  volume: 'blue',
  limit_up: 'orange',
  capital: 'amber',
  capital_flow: 'amber',
  news: 'purple',
  news_doc: 'purple',
  auction: 'teal',
  trigger: 'blue',
  credibility: 'green',
  compute: 'blue',
  cpo: 'indigo',
  chip: 'blue',
  battery: 'green',
  medical: 'red',
  ai_bot: 'blue',
  summary: 'blue',
  driver: 'purple',
  risk: 'red',
  ops: 'green',
  sparkle: 'white',
}

const resolvedTone = computed(() => props.tone || DEFAULT_TONES[props.name] || 'blue')
</script>

<style scoped lang="scss">
.wb-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: var(--wb-icon-size);
  height: var(--wb-icon-size);

  svg {
    width: 100%;
    height: 100%;
    display: block;
  }

  &.has-badge {
    width: calc(var(--wb-icon-size) + 12px);
    height: calc(var(--wb-icon-size) + 12px);
    padding: 6px;
    border-radius: 8px;
  }

  &.tone-blue {
    color: #2563eb;
    &.has-badge { background: rgba(37, 99, 235, 0.12); }
  }
  &.tone-indigo {
    color: #4f46e5;
    &.has-badge { background: rgba(79, 70, 229, 0.12); }
  }
  &.tone-red {
    color: #ef4444;
    &.has-badge { background: rgba(239, 68, 68, 0.12); }
  }
  &.tone-orange {
    color: #f97316;
    &.has-badge { background: rgba(249, 115, 22, 0.14); }
  }
  &.tone-amber {
    color: #d97706;
    &.has-badge { background: rgba(245, 158, 11, 0.14); }
  }
  &.tone-purple {
    color: #8b5cf6;
    &.has-badge { background: rgba(139, 92, 246, 0.12); }
  }
  &.tone-teal {
    color: #0d9488;
    &.has-badge { background: rgba(13, 148, 136, 0.12); }
  }
  &.tone-green {
    color: #10b981;
    &.has-badge { background: rgba(16, 185, 129, 0.13); }
  }
  &.tone-white {
    color: #ffffff;
  }
}

:global(html.dark) .wb-icon {
  &.tone-blue { color: #60a5fa; &.has-badge { background: rgba(59, 130, 246, 0.2); } }
  &.tone-indigo { color: #818cf8; &.has-badge { background: rgba(99, 102, 241, 0.2); } }
  &.tone-red { color: #f87171; &.has-badge { background: rgba(239, 68, 68, 0.2); } }
  &.tone-orange { color: #fb923c; &.has-badge { background: rgba(249, 115, 22, 0.2); } }
  &.tone-amber { color: #fbbf24; &.has-badge { background: rgba(245, 158, 11, 0.2); } }
  &.tone-purple { color: #a78bfa; &.has-badge { background: rgba(139, 92, 246, 0.2); } }
  &.tone-teal { color: #2dd4bf; &.has-badge { background: rgba(20, 184, 166, 0.2); } }
  &.tone-green { color: #34d399; &.has-badge { background: rgba(16, 185, 129, 0.2); } }
}
</style>
