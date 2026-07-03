<template>
  <div 
    class="limit-up-card" 
    :class="[`status-${status}`]"
    @click="$emit('click', stock)"
  >
    <div class="card-header">
      <div class="title-left">
        <span class="rank-circle">{{ stock.rank }}</span>
        <span class="stock-name">{{ stock.name }}</span>
      </div>
      <div class="board-tag">{{ stock.tag }}</div>
    </div>
    
    <div class="card-row text-muted">
      <span class="stock-code">{{ stock.code }}</span>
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

defineEmits(['click'])
</script>

<style scoped>
.limit-up-card {
  background: var(--capital-surface-bg);
  border-radius: 8px;
  border: 1px solid var(--border-color-lighter);
  padding: 14px;
  margin-bottom: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.limit-up-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  transform: translateY(-1px);
}

/* 状态样式 */
.status-highlighted {
  border: 2px solid #e6a23c;
  box-shadow: 0 2px 8px rgba(230, 162, 60, 0.25);
  opacity: 1;
}

.status-dimmed {
  opacity: 0.35;
  border: 1px solid var(--border-color-lighter);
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
  width: 20px;
  height: 20px;
  border-radius: 50%;
  border: 2px solid #e6a23c;
  color: #e6a23c;
  font-size: 12px;
  font-weight: 700;
}

.stock-name {
  font-size: 18px;
  font-weight: 700;
  color: #b87333;
}

.board-tag {
  background-color: #e6a23c;
  color: #fff;
  padding: 3px 8px;
  border-radius: 4px;
  font-size: 13px;
  font-weight: 700;
}

.card-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  font-size: 14px;
}

.stock-code {
  color: var(--text-color-secondary);
}

.text-muted {
  color: var(--text-color-secondary);
}

.limit-time {
  color: #e6a23c;
  font-weight: 500;
}

.price-row {
  font-size: 17px;
  font-weight: 700;
  color: #f56c6c;
  margin-bottom: 8px;
}

.info-row {
  font-size: 13px;
}

.val {
  color: var(--text-color-primary);
  font-weight: 500;
}

.val-red {
  color: #f56c6c;
  font-weight: 500;
}

.card-footer {
  margin-top: 10px;
}

.sector-tag {
  background-color: #e6a23c;
  color: #fff;
  text-align: center;
  padding: 5px 0;
  border-radius: 4px;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.5;
}
</style>
