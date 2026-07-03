<template>
  <div class="industry-trends">
    <div
      v-for="item in data"
      :key="item.name"
      class="trend-card"
      :class="'card-' + (item.lifecycle || 'mature')"
    >
      <!-- 卡片头部 -->
      <div class="card-top">
        <div class="card-title-row">
          <span class="card-icon" :style="{ color: item.color || '#409EFF' }">◆</span>
          <span class="card-name">{{ item.name }}</span>
          <span class="lifecycle-tag" :class="'lc-' + (item.lifecycle || 'mature')">
            {{ item.lifecycleLabel || item.lifecycle }}
          </span>
        </div>
        <div class="card-tags">
          <span v-for="tag in item.tags" :key="tag" class="card-tag">{{ tag }}</span>
        </div>
      </div>

      <!-- 卡片主体 -->
      <div class="card-body">
        <div class="card-feature">
          <span class="feature-label">阶段特征</span>
          <span class="feature-text">{{ item.phaseFeature }}</span>
        </div>
        <div class="card-insight">
          <span class="insight-label">核心洞察</span>
          <p class="insight-text">{{ item.insight }}</p>
        </div>
      </div>

      <!-- 底部装饰线 -->
      <div class="card-bottom-bar" :style="{ background: item.color || '#409EFF' }"></div>
    </div>

    <div v-if="!data?.length" class="no-data">暂无产业趋势数据</div>
  </div>
</template>

<script setup>
defineProps({
  data: { type: Array, default: () => [] },
})
</script>

<style scoped>
.industry-trends {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0;
}

.trend-card {
  position: relative;
  background: var(--dash-box-bg);
  border-radius: 0;
  padding: 18px 20px 0;
  border: none;
  overflow: hidden;
  transition: background 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.trend-card:not(:nth-child(3n))::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.trend-card:hover {
  background: var(--dash-box-hover);
}

/* 生命周期颜色 */
.card-growth {
  border-top: 3px solid #409EFF;
}

.card-mature {
  border-top: 3px solid var(--dash-grid-border-accent);
}

.card-sentiment {
  border-top: 3px solid #F56C6C;
}

/* 卡片头部 */
.card-top {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.card-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-icon {
  font-size: 18px;
  flex-shrink: 0;
}

.card-name {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
}

.lifecycle-tag {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 10px;
  flex-shrink: 0;
  letter-spacing: 0.3px;
}

.lc-growth {
  background: rgba(64, 158, 255, 0.1);
  color: #2475d0;
}

.lc-mature {
  background: rgba(64, 158, 255, 0.08);
  color: var(--dash-text-sub);
}

.lc-sentiment {
  background: rgba(245, 108, 108, 0.1);
  color: #d94848;
}

.card-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.card-tag {
  font-size: var(--dash-content-sm);
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--dash-box-hover);
  color: var(--dash-text-label);
  border: 1px solid var(--dash-grid-border);
}

/* 卡片主体 */
.card-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}

.card-feature {
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: var(--dash-metric-bg);
  border-radius: 6px;
  padding: 10px 12px;
  border: 1px solid var(--dash-metric-border);
}

.feature-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  letter-spacing: 0.5px;
}

.feature-text {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 500;
  line-height: 1.5;
}

.card-insight {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.insight-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  letter-spacing: 0.5px;
}

.insight-text {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  line-height: 1.7;
  margin: 0;
}

.card-bottom-bar {
  height: 3px;
  border-radius: 0;
  margin: 0 -20px;
  opacity: 0.5;
}

.no-data {
  grid-column: 1 / -1;
  text-align: center;
  color: var(--dash-text-sub);
  font-size: var(--dash-content);
  padding: 40px;
}

/* ====== Responsive ====== */
@media (max-width: 1400px) {
  .industry-trends {
    grid-template-columns: repeat(2, 1fr);
  }
  .trend-card:nth-child(3n)::after {
    display: block;
  }
  .trend-card:nth-child(2n)::after {
    display: none;
  }
  .trend-card:nth-child(-n + 2)::before {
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
  .trend-card:nth-child(n + 3)::before {
    display: none;
  }
}

@media (max-width: 768px) {
  .industry-trends {
    grid-template-columns: 1fr;
  }
  .trend-card::after,
  .trend-card::before {
    display: none !important;
  }
  .trend-card:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}
</style>
