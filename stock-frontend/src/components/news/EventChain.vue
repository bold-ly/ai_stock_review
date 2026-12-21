<template>
  <div class="event-chain">
    <!-- 左侧：事件链时间线 -->
    <div class="timeline-col">
      <div class="col-title">
        <span class="col-title-icon">⏱</span>事件链
      </div>
      <div class="timeline">
        <div
          v-for="(evt, i) in data?.events"
          :key="i"
          class="timeline-node"
          :class="'impact-' + evt.impact"
        >
          <div class="node-dot" :class="'dot-' + evt.level"></div>
          <div class="node-card">
            <div class="node-time">{{ evt.time }}</div>
            <div class="node-title">{{ evt.title }}</div>
          </div>
        </div>
        <div v-if="!data?.events?.length" class="no-data">暂无事件数据</div>
      </div>
    </div>

    <!-- 右侧：逻辑推演 -->
    <div class="deduction-col">
      <div class="col-title">
        <span class="col-title-icon">◈</span>逻辑推演
      </div>

      <!-- 三层推演卡片 -->
      <div class="deduction-grid">
        <div
          v-for="level in ['macro', 'meso', 'micro']"
          :key="level"
          class="deduction-card"
          :class="'card-' + level"
        >
          <div class="card-level-tag" :class="'tag-' + level">
            {{ data?.deduction?.[level]?.title || level }}
          </div>
          <div class="card-subtitle">{{ data?.deduction?.[level]?.subtitle || '' }}</div>
          <p class="card-content">{{ data?.deduction?.[level]?.content || '' }}</p>
          <div class="card-indicators" v-if="data?.deduction?.[level]?.indicators">
            <div
              v-for="ind in data.deduction[level].indicators"
              :key="ind.label"
              class="indicator-row"
            >
              <span class="ind-label">{{ ind.label }}</span>
              <span class="ind-value">{{ ind.value }}</span>
              <span class="ind-trend" :class="'trend-' + ind.trend">
                {{ ind.trend === 'up' ? '▲' : ind.trend === 'down' ? '▼' : '→' }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- 配置方向 + 规避领域 -->
      <div class="allocation-row">
        <div class="alloc-card alloc-green">
          <div class="alloc-header">
            <span class="alloc-icon">✓</span>
            <span class="alloc-title">{{ data?.allocation?.title || '潜在配置方向' }}</span>
          </div>
          <div class="alloc-tags">
            <span v-for="item in data?.allocation?.items" :key="item" class="alloc-tag tag-green">
              {{ item }}
            </span>
          </div>
        </div>
        <div class="alloc-card alloc-red">
          <div class="alloc-header">
            <span class="alloc-icon">✕</span>
            <span class="alloc-title">{{ data?.riskAvoidance?.title || '重点规避领域' }}</span>
          </div>
          <div class="alloc-tags">
            <span v-for="item in data?.riskAvoidance?.items" :key="item" class="alloc-tag tag-red">
              {{ item }}
            </span>
          </div>
        </div>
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
.event-chain {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 0;
}

/* ====== Timeline Column ====== */
.timeline-col {
  position: relative;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-right: 20px;
}

.timeline-col::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.col-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--dash-label);
  font-weight: 700;
  color: var(--text-color-primary);
}

.col-title-icon {
  font-size: var(--dash-content);
}

.timeline {
  position: relative;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.timeline::before {
  content: '';
  position: absolute;
  left: 7px;
  top: 4px;
  bottom: 4px;
  width: 2px;
  background: linear-gradient(180deg, #409EFF 0%, #764ba2 50%, #e8eaed 100%);
  border-radius: 1px;
}

.timeline-node {
  position: relative;
  padding: 6px 0 6px 16px;
}

.node-dot {
  position: absolute;
  left: -15px;
  top: 12px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #409EFF;
  border: 2px solid var(--card-bg-color);
  box-shadow: 0 0 0 2px #409EFF;
  z-index: 1;
}

.dot-macro { background: #409EFF; box-shadow: 0 0 0 2px #409EFF; }
.dot-meso  { background: #764ba2; box-shadow: 0 0 0 2px #764ba2; }
.dot-micro { background: #E6A23C; box-shadow: 0 0 0 2px #E6A23C; }

.node-card {
  background: var(--dash-box-bg);
  border-radius: 6px;
  padding: 8px 12px;
  border: 1px solid var(--border-color-lighter);
  transition: all 0.2s;
}

.node-card:hover {
  background: var(--dash-box-hover);
  border-color: var(--dash-link);
  transform: translateX(3px);
}

.node-time {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-code);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  margin-bottom: 2px;
}

.node-title {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  line-height: 1.5;
}

.impact-positive .node-card { border-left: 2px solid #67C23A; }
.impact-negative .node-card { border-left: 2px solid #F56C6C; }
.impact-neutral .node-card  { border-left: 2px solid var(--dash-grid-border); }

/* ====== Deduction Column ====== */
.deduction-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  padding-left: 20px;
}

.deduction-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0;
}

.deduction-card {
  position: relative;
  background: var(--dash-box-bg);
  border-radius: 0;
  padding: 14px 16px;
  border: none;
  border-top: 3px solid transparent;
  transition: all 0.25s;
}

.deduction-card:not(:nth-child(3n))::after {
  content: '';
  position: absolute;
  top: 8px;
  right: 0;
  bottom: 8px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.deduction-card:hover {
  background: var(--dash-box-hover);
}

.card-macro { border-top-color: #409EFF; }
.card-meso  { border-top-color: #764ba2; }
.card-micro { border-top-color: #E6A23C; }

.card-level-tag {
  display: inline-block;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  margin-bottom: 6px;
}

.tag-macro { background: rgba(64,158,255,0.1); color: #2475d0; }
.tag-meso  { background: rgba(118,75,162,0.1); color: #764ba2; }
.tag-micro { background: rgba(230,162,60,0.1); color: #b8821e; }

.card-subtitle {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.card-content {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  line-height: 1.7;
  margin: 0 0 10px 0;
}

.card-indicators {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.indicator-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--dash-content-sm);
}

.ind-label { color: var(--dash-text-label); min-width: 48px; }
.ind-value { color: var(--text-color-primary); font-weight: 600; }
.ind-trend { font-size: var(--dash-content-sm); }
.trend-up { color: #e8422d; }
.trend-down { color: #2E9E44; }
.trend-stable { color: var(--dash-text-sub); }

/* ====== Allocation Row ====== */
.allocation-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0;
  border-top: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.alloc-card {
  position: relative;
  border-radius: 0;
  padding: 14px 16px;
  border: none;
}

.alloc-card:first-child::after {
  content: '';
  position: absolute;
  top: 8px;
  right: 0;
  bottom: 8px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.alloc-green {
  background: var(--news-alloc-green-bg);
  border-color: rgba(103, 194, 58, 0.2);
}

.alloc-red {
  background: var(--news-alloc-red-bg);
  border-color: rgba(245, 108, 108, 0.2);
}

.alloc-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.alloc-icon {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  color: #fff;
}

.alloc-green .alloc-icon { background: #67C23A; }
.alloc-red .alloc-icon { background: #F56C6C; }

.alloc-title {
  font-size: var(--dash-label);
  font-weight: 700;
  color: var(--text-color-primary);
}

.alloc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.alloc-tag {
  font-size: var(--dash-content-sm);
  padding: 3px 10px;
  border-radius: 12px;
  font-weight: 500;
}

.tag-green {
  background: rgba(103, 194, 58, 0.12);
  color: #529b2e;
}

.tag-red {
  background: rgba(245, 108, 108, 0.1);
  color: #d94848;
}

.no-data {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding: 20px;
  text-align: center;
}

/* ====== Responsive ====== */
@media (max-width: 1200px) {
  .event-chain {
    grid-template-columns: 1fr;
  }
  .timeline-col {
    padding-right: 0;
    padding-bottom: 16px;
  }
  .timeline-col::after {
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 0;
    width: auto;
    height: 3px;
    background: var(--dash-grid-h-line);
  }
  .deduction-col {
    padding-left: 0;
  }
  .deduction-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .deduction-card:nth-child(2n)::after {
    display: none;
  }
  .deduction-card:nth-child(-n + 2)::before {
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
}

@media (max-width: 768px) {
  .deduction-grid {
    grid-template-columns: 1fr;
  }
  .deduction-card::after,
  .deduction-card::before {
    display: none !important;
  }
  .deduction-card:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
  .allocation-row {
    grid-template-columns: 1fr;
  }
  .alloc-card:first-child::after {
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 0;
    width: auto;
    height: 3px;
    background: var(--dash-grid-h-line);
  }
}
</style>
