<template>
  <div 
    class="limit-up-card" 
    :class="[`status-${status}`]"
    @click="$emit('click', stock)"
    @dblclick="$emit('open-detail', stock)"
  >
    <div class="card-header">
      <div class="title-left">
        <span class="rank-circle">{{ stock.rank }}</span>
        <span
          class="stock-name stock-detail-trigger"
          title="点击查看个股详情"
          @click.stop="$emit('open-detail', stock)"
        >{{ stock.name }}</span>
      </div>
      <div class="board-tag">{{ stock.tag }}</div>
    </div>
    
    <div class="card-row text-muted">
      <span
        class="stock-code stock-detail-trigger"
        title="点击查看个股详情"
        @click.stop="$emit('open-detail', stock)"
      >{{ stock.code }}</span>
      <span class="limit-time">{{ stock.limitTime }}</span>
    </div>
    
    <div class="card-row price-row">
      <span class="price">¥{{ stock.price }}</span>
      <span class="change">{{ stock.change }}</span>
    </div>
    
    <div class="card-row info-row text-muted">
      <span class="info-item">封单: <span class="val">{{ stock.sealAmount }}</span></span>
      <span class="info-item">换手: <span class="val">{{ stock.turnover }}</span></span>
    </div>
    
    <div class="card-row info-row text-muted">
      <span class="info-item">净额: <span class="val-red">{{ stock.netAmount }}</span></span>
      <span class="info-item">基因: <span class="val">{{ stock.gene }}</span></span>
    </div>
    
    <div class="card-footer">
      <div class="sector-tag">
        {{ (stock.sectors || []).join(' ') }}
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  stock: {
    type: Object,
    required: true,
    default: () => ({})
  },
  status: {
    type: String,
    default: 'normal' // 'normal', 'highlighted', 'dimmed'
  }
})

defineEmits(['click', 'open-detail'])
</script>

<style scoped>
.limit-up-card {
  background: var(--card-bg-color);
  border-radius: 8px;
  border: 2px solid var(--dash-grid-border);
  padding: 14px;
  margin-bottom: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.limit-up-card:hover {
  border-color: var(--dash-grid-border-accent);
  box-shadow: 0 4px 14px rgba(59, 113, 255, 0.15);
  transform: translateY(-1px);
}

.status-highlighted {
  border: 2px solid #e6a23c;
  box-shadow: 0 2px 8px rgba(230, 162, 60, 0.25);
  opacity: 1;
}

.status-dimmed {
  opacity: 0.35;
  border: 2px solid var(--dash-grid-border);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.title-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.rank-circle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 2px solid #e6a23c;
  color: #e6a23c;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.stock-name {
  font-size: calc(var(--dash-content) + 3px);
  font-weight: 700;
  color: #b87333;
}

.stock-detail-trigger {
  cursor: pointer;
}

.stock-detail-trigger:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.board-tag {
  background-color: #e6a23c;
  color: #fff;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.card-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  font-size: var(--dash-content);
  font-weight: 600;
}

.stock-code {
  color: var(--text-color-primary);
  font-weight: 600;
}

.text-muted {
  color: var(--dash-text-label);
  font-weight: 600;
}

.limit-time {
  color: #e6a23c;
  font-weight: 700;
}

.price-row {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: #f56c6c;
  margin-bottom: 8px;
}

.info-row {
  font-size: var(--dash-content-sm);
}

.val {
  color: var(--text-color-primary);
  font-weight: 700;
}

.val-red {
  color: #f56c6c;
  font-weight: 700;
}

.card-footer {
  margin-top: 10px;
}

.sector-tag {
  background-color: #e6a23c;
  color: #fff;
  text-align: center;
  padding: 6px 0;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  line-height: 1.5;
}
</style>
