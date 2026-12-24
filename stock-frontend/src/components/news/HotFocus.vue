<template>
  <div class="hot-focus">
    <!-- 行业板块热度 -->
    <div class="focus-section">
      <div class="section-title">
        <span class="title-dot dot-industry"></span>行业板块热度
      </div>
      <div class="tag-cloud">
        <span
          v-for="item in data?.hotIndustries"
          :key="item.name"
          class="focus-tag tag-industry"
          :style="{ '--heat': Math.min(1, (item.mentions || 0) / 60) }"
        >
          <span class="tag-name">{{ item.name }}</span>
          <span v-if="item.mentions" class="tag-heat">提及{{ item.mentions }}</span>
        </span>
        <span v-if="!data?.hotIndustries?.length" class="no-data">暂无数据</span>
      </div>
    </div>

    <!-- 概念主题 -->
    <div class="focus-section">
      <div class="section-title">
        <span class="title-dot dot-concept"></span>概念主题
      </div>
      <div class="tag-cloud">
        <span
          v-for="item in data?.conceptThemes"
          :key="item.name"
          class="focus-tag tag-concept"
          :class="{ 'trend-up-tag': item.trend === 'up' }"
        >
          <span class="tag-name">{{ item.name }}</span>
          <span v-if="item.trend === 'up'" class="tag-arrow-up">▲</span>
          <span v-if="item.mentions" class="tag-heat">提及{{ item.mentions }}</span>
        </span>
        <span v-if="!data?.conceptThemes?.length" class="no-data">暂无数据</span>
      </div>
    </div>

    <!-- 风格板块 -->
    <div class="focus-section">
      <div class="section-title">
        <span class="title-dot dot-style"></span>风格板块
      </div>
      <div class="tag-cloud">
        <span
          v-for="item in data?.styleSectors"
          :key="item.name"
          class="focus-tag tag-style"
        >
          <span class="tag-name">{{ item.name }}</span>
          <span v-if="item.performance" class="tag-perf" :class="item.performance >= 0 ? 'perf-up' : 'perf-down'">
            {{ item.performance >= 0 ? '+' : '' }}{{ item.performance }}%
          </span>
        </span>
        <span v-if="!data?.styleSectors?.length" class="no-data">暂无数据</span>
      </div>
    </div>

    <!-- 风险标签 -->
    <div class="focus-section">
      <div class="section-title">
        <span class="title-dot dot-risk"></span>风险标识
      </div>
      <div class="tag-cloud">
        <span
          v-for="item in data?.riskTags"
          :key="item.name"
          class="focus-tag tag-risk"
          :class="'risk-' + item.level"
        >
          <span class="tag-name">{{ item.name }}</span>
        </span>
        <span v-if="!data?.riskTags?.length" class="no-data">暂无数据</span>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  data: { type: Object, default: null },
})
</script>

<style scoped>
.hot-focus {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0;
}

.focus-section {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 16px;
  min-width: 0;
}

.focus-section:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 8px;
  right: 0;
  bottom: 8px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  z-index: 2;
  pointer-events: none;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--dash-label);
  font-weight: 600;
  color: var(--text-color-primary);
}

.title-dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex-shrink: 0;
}

.dot-industry { background: #409EFF; }
.dot-concept { background: #764ba2; }
.dot-style   { background: #67C23A; }
.dot-risk     { background: #F56C6C; }

.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.focus-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 14px;
  border-radius: 16px;
  font-size: var(--dash-content-sm);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid transparent;
}

.focus-tag:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.12);
}

/* 行业标签 */
.tag-industry {
  background: rgba(64, 158, 255, calc(0.06 + var(--heat, 0) * 0.12));
  border-color: rgba(64, 158, 255, calc(0.15 + var(--heat, 0) * 0.3));
  color: #2475d0;
}
.tag-industry:hover {
  border-color: #409EFF;
  box-shadow: 0 4px 14px rgba(64, 158, 255, 0.25);
}

/* 概念标签 */
.tag-concept {
  background: rgba(118, 75, 162, 0.08);
  border-color: rgba(118, 75, 162, 0.18);
  color: #764ba2;
}
.tag-concept:hover {
  border-color: #764ba2;
  box-shadow: 0 4px 14px rgba(118, 75, 162, 0.25);
}
.tag-concept.trend-up-tag {
  background: rgba(118, 75, 162, 0.12);
}
.tag-arrow-up {
  font-size: 11px;
  color: #e8422d;
}

/* 风格标签 */
.tag-style {
  background: rgba(103, 194, 58, 0.08);
  border-color: rgba(103, 194, 58, 0.18);
  color: #529b2e;
}
.tag-style:hover {
  border-color: #67C23A;
  box-shadow: 0 4px 14px rgba(103, 194, 58, 0.25);
}

/* 风险标签 */
.tag-risk {
  background: rgba(245, 108, 108, 0.07);
  border-color: rgba(245, 108, 108, 0.18);
  color: #d94848;
}
.tag-risk:hover {
  border-color: #F56C6C;
  box-shadow: 0 4px 14px rgba(245, 108, 108, 0.2);
}
.risk-info {
  background: rgba(230, 162, 60, 0.08);
  border-color: rgba(230, 162, 60, 0.18);
  color: #b8821e;
}

.tag-heat {
  font-size: var(--dash-content-sm);
  opacity: 0.85;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--dash-text-code);
}

.tag-perf {
  font-size: var(--dash-content-sm);
  font-weight: 600;
}
.perf-up { color: #e8422d; }
.perf-down { color: #2E9E44; }

.no-data {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
}

@media (max-width: 1100px) {
  .hot-focus {
    grid-template-columns: repeat(2, 1fr);
  }
  .focus-section:nth-child(2n)::after {
    display: none;
  }
  .focus-section:nth-child(-n + 2)::before {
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
  .focus-section:nth-child(n + 3)::before {
    display: none;
  }
}

@media (max-width: 600px) {
  .hot-focus {
    grid-template-columns: 1fr;
  }
  .focus-section::after,
  .focus-section::before {
    display: none !important;
  }
  .focus-section:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}
</style>
