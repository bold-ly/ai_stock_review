<template>
  <svg
    class="menu-nav-icon"
    viewBox="0 0 24 24"
    width="1em"
    height="1em"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <!-- 首页：AI 量化指挥舱 -->
    <template v-if="name === 'home'">
      <path
        class="duotone-fill"
        d="M4 10.5L12 4l8 6.5V19a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8.5z"
      />
      <path
        class="duotone-stroke"
        d="M3.5 10.5L12 3.8l8.5 6.7M5.5 9.2V19a1.5 1.5 0 0 0 1.5 1.5h10a1.5 1.5 0 0 0 1.5-1.5V9.2"
      />
      <path class="duotone-stroke" d="M8.5 16l2.3-2.5 2 1.8 2.7-3.3" />
      <circle class="duotone-accent" cx="15.5" cy="12" r="1.2" />
    </template>

    <!-- 自选：星标 K 线 -->
    <template v-else-if="name === 'watchlist'">
      <path
        class="duotone-fill"
        d="M12 3l2.6 5.3 5.9.9-4.2 4.1 1 5.8L12 16.3 6.7 19.1l1-5.8-4.2-4.1 5.9-.9L12 3z"
      />
      <path
        class="duotone-stroke"
        d="M12 3.2l2.5 5.1 5.6.8-4.1 4 1 5.6L12 16l-5 2.7 1-5.6-4.1-4 5.6-.8L12 3.2z"
      />
      <circle class="duotone-accent" cx="12" cy="11.5" r="1.3" />
    </template>

    <!-- 宏观：全球经济经纬脉搏 -->
    <template v-else-if="name === 'macro'">
      <circle class="duotone-fill" cx="12" cy="12" r="8.5" />
      <circle class="duotone-stroke" cx="12" cy="12" r="8.5" />
      <ellipse class="duotone-stroke" cx="12" cy="12" rx="3.8" ry="8.5" />
      <path class="duotone-stroke" d="M4.2 9.2h15.6M4.2 14.8h15.6" />
      <circle class="duotone-accent" cx="17.5" cy="6.5" r="1.6" />
    </template>

    <!-- 市场：全景双柱 K 线雷达 -->
    <template v-else-if="name === 'market'">
      <rect class="duotone-fill" x="4" y="10" width="4" height="9" rx="1" />
      <rect class="duotone-fill" x="10" y="6" width="4" height="13" rx="1" />
      <rect class="duotone-fill" x="16" y="12" width="4" height="7" rx="1" />
      <path class="duotone-stroke" d="M3.5 20h17M6 7.5V19M12 4v15M18 9.5V19" />
      <rect class="duotone-stroke" x="4.5" y="10.5" width="3" height="6" rx="0.8" />
      <rect class="duotone-stroke" x="10.5" y="6.5" width="3" height="8" rx="0.8" />
      <rect class="duotone-stroke" x="16.5" y="12" width="3" height="5" rx="0.8" />
    </template>

    <!-- 新闻：实时电报信号屏 -->
    <template v-else-if="name === 'news'">
      <rect class="duotone-fill" x="3.5" y="5.5" width="14" height="14" rx="2.5" />
      <path class="duotone-stroke" d="M13 5.5H6a2.5 2.5 0 0 0-2.5 2.5v9A2.5 2.5 0 0 0 6 19.5h9a2.5 2.5 0 0 0 2.5-2.5v-5" />
      <path class="duotone-stroke" d="M7 10.5h5.5M7 14h7" />
      <path class="duotone-stroke" d="M16.5 4.5a4.5 4.5 0 0 1 3 3M16.5 7.5a1.5 1.5 0 0 1 1 1" />
      <circle class="duotone-accent" cx="19.5" cy="4.5" r="1.3" />
    </template>

    <!-- 资金：多维资金流向矩阵 -->
    <template v-else-if="name === 'capital'">
      <rect class="duotone-fill" x="4" y="6" width="16" height="12" rx="3" />
      <rect class="duotone-stroke" x="3.5" y="6" width="17" height="12" rx="2.5" />
      <path class="duotone-stroke" d="M7 10h6.5l-1.8-1.8M17 14h-6.5l1.8 1.8" />
      <circle class="duotone-accent" cx="16.5" cy="10" r="1.2" />
      <circle class="duotone-accent" cx="7.5" cy="14" r="1.2" />
    </template>

    <!-- 龙虎榜：榜单席位奖杯 -->
    <template v-else-if="name === 'lhb'">
      <path class="duotone-fill" d="M7 4.5h10v5a5 5 0 0 1-10 0v-5z" />
      <path class="duotone-stroke" d="M7 4.5h10v5a5 5 0 0 1-10 0v-5z" />
      <path class="duotone-stroke" d="M7 6.5H4.5a2 2 0 0 0 2 2.5H7M17 6.5h2.5a2 2 0 0 1-2 2.5H17" />
      <path class="duotone-stroke" d="M12 14.5v3.5M8.5 19.5h7" />
      <circle class="duotone-accent" cx="12" cy="9.2" r="1.3" />
    </template>

    <!-- 国家队：稳健盾牌准星 -->
    <template v-else-if="name === 'national'">
      <path class="duotone-fill" d="M12 3.5L5 6.3v5.4c0 4.4 3 7.6 7 8.8 4-1.2 7-4.4 7-8.8V6.3L12 3.5z" />
      <path class="duotone-stroke" d="M12 3.5L5 6.3v5.4c0 4.4 3 7.6 7 8.8 4-1.2 7-4.4 7-8.8V6.3L12 3.5z" />
      <path class="duotone-stroke" d="M9 12l2 2 4-4.2" />
      <circle class="duotone-accent" cx="12" cy="7.5" r="1.1" />
    </template>

    <!-- 周期：时空周期波动环 -->
    <template v-else-if="name === 'cycle'">
      <circle class="duotone-fill" cx="12" cy="12" r="7.5" />
      <path class="duotone-stroke" d="M19.5 12a7.5 7.5 0 0 0-12.8-5.3L5 8.2M4.5 12a7.5 7.5 0 0 0 12.8 5.3L19 15.8" />
      <path class="duotone-stroke" d="M8 12.5c1-2.3 2.2-2.3 3.2 0s2.2 2.3 3.2 0 1.4-1.2 1.8-1.8" />
      <path class="duotone-stroke" d="M5 5.2v3h3M19 18.8v-3h-3" />
    </template>

    <!-- 投研：产业链拓扑图谱 -->
    <template v-else-if="name === 'research'">
      <circle class="duotone-fill" cx="12" cy="12" r="3.5" />
      <circle class="duotone-stroke" cx="12" cy="12" r="2.8" />
      <circle class="duotone-stroke" cx="5.5" cy="6.5" r="2" />
      <circle class="duotone-stroke" cx="18.5" cy="6.5" r="2" />
      <circle class="duotone-stroke" cx="12" cy="19.5" r="2" />
      <path class="duotone-stroke" d="M7.1 8l3 2.5M16.9 8l-3 2.5M12 14.8v2.7" />
      <circle class="duotone-accent" cx="12" cy="12" r="1" />
    </template>

    <!-- 题材：概念聚光叠层标签 -->
    <template v-else-if="name === 'theme'">
      <path class="duotone-fill" d="M4.5 6.5a2 2 0 0 1 2-2h7.2a2 2 0 0 1 1.4.6l4.3 4.3a2 2 0 0 1 0 2.8l-5.2 5.2a2 2 0 0 1-2.8 0L5.1 11.1a2 2 0 0 1-.6-1.4V6.5z" />
      <path class="duotone-stroke" d="M4.5 7a2 2 0 0 1 2-2h6.8a2 2 0 0 1 1.4.6l4.6 4.6a1.8 1.8 0 0 1 0 2.6l-5 5a1.8 1.8 0 0 1-2.6 0l-6.6-6.6A2 2 0 0 1 4.5 9.8V7z" />
      <path class="duotone-stroke" d="M9 19.5h8.5a2 2 0 0 0 2-2V14" />
      <circle class="duotone-accent" cx="8.8" cy="8.8" r="1.3" />
    </template>

    <!-- 情绪：冰火情绪仪表盘 -->
    <template v-else-if="name === 'sentiment'">
      <path class="duotone-fill" d="M4 15.5a8 8 0 1 1 16 0v1.5H4v-1.5z" />
      <path class="duotone-stroke" d="M4.2 16a8 8 0 1 1 15.6 0" />
      <path class="duotone-stroke" d="M12 15.5l4-4.5" />
      <circle class="duotone-accent" cx="12" cy="15.5" r="1.6" />
      <path class="duotone-stroke" d="M6.5 11.5l1.2.8M12 7.8v1.4M17.5 11.5l-1.2.8" />
    </template>

    <!-- 热点：能量脉冲火花 -->
    <template v-else-if="name === 'hot'">
      <path
        class="duotone-fill"
        d="M12.3 3.2c.6 2.8-1 4.6-2.2 5.9C8.9 10.4 8 11.7 8 13.7a4.5 4.5 0 0 0 9 0c0-2.6-1.5-4.7-2.8-6-.2 1.4-1 2.2-1.9 2.5.4-2.1.3-4.6 0-7z"
      />
      <path
        class="duotone-stroke"
        d="M12.2 3.2c.5 2.6-.9 4.4-2.3 5.8-1.5 1.5-2.6 3-2.6 5a5 5 0 0 0 10 0c0-2.8-1.6-5-3-6.4-.2 1.3-.9 2.1-1.9 2.4.4-2.1.2-4.4-.2-6.8z"
      />
      <path class="duotone-stroke" d="M10.5 15.5a2 2 0 0 0 3.7 1" />
    </template>

    <!-- 龙头：连板阶梯皇冠 -->
    <template v-else-if="name === 'leader'">
      <path class="duotone-fill" d="M4.5 17.5l1-8.5 4 3.5L12 6.5l2.5 6 4-3.5 1 8.5h-15z" />
      <path class="duotone-stroke" d="M4.5 17.5l1-8.5 4 3.5L12 6.5l2.5 6 4-3.5 1 8.5h-15z" />
      <path class="duotone-stroke" d="M5 20h14" />
      <circle class="duotone-accent" cx="12" cy="5" r="1.2" />
    </template>

    <!-- 趋势：突破通道阶梯 -->
    <template v-else-if="name === 'trend'">
      <path class="duotone-fill" d="M4 18l5.5-5.5 3.5 3.5L19.5 9v9H4z" />
      <path class="duotone-stroke" d="M4 17.5l5.5-5.5 3.5 3.2 6.5-6.7" />
      <path class="duotone-stroke" d="M15 8.5h4.5V13" />
      <path class="duotone-stroke" d="M4 11.5l5.5-5.5M4 20h16" stroke-opacity="0.45" />
    </template>

    <!-- 异动：脉冲雷达预警 -->
    <template v-else-if="name === 'abnormal'">
      <path class="duotone-fill" d="M12 3.8L3.6 18.5a1.2 1.2 0 0 0 1 1.8h14.8a1.2 1.2 0 0 0 1-1.8L12 3.8z" />
      <path class="duotone-stroke" d="M10.7 4.6L3.7 17.4a1.4 1.4 0 0 0 1.2 2.1h14.2a1.4 1.4 0 0 0 1.2-2.1L13.3 4.6a1.5 1.5 0 0 0-2.6 0z" />
      <path class="duotone-stroke" d="M12 9.5v4.3" />
      <circle class="duotone-accent" cx="12" cy="16.3" r="1.1" />
    </template>
  </svg>
</template>

<script setup>
defineProps({
  name: {
    type: String,
    required: true
  }
})
</script>

<style scoped>
.menu-nav-icon {
  display: inline-block;
  vertical-align: middle;
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), filter 0.22s ease;
}

.duotone-fill {
  fill: var(--dash-link, #3b71ff);
  opacity: 0.16;
  transition: opacity 0.22s ease;
}

.duotone-stroke {
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.duotone-accent {
  fill: var(--dash-link, #3b71ff);
  transition: transform 0.22s ease, opacity 0.22s ease;
}
</style>
