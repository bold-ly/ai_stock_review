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
  background: #ffffff;
  border-radius: 6px;
  border: 1px solid #e4e7ed;
  padding: 12px;
  margin-bottom: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  min-width: 180px;
}

.limit-up-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

/* 状态样式 */
.status-highlighted {
  border: 2px solid #e6a23c;
  box-shadow: 0 2px 8px rgba(230, 162, 60, 0.2);
  opacity: 1;
}

.status-dimmed {
  opacity: 0.4;
  border: 1px solid #ebeef5;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.title-left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.rank-circle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1px solid #e6a23c;
  color: #e6a23c;
  font-size: 10px;
  font-weight: bold;
}

.stock-name {
  font-size: 16px;
  font-weight: bold;
  color: #c97f26; /* 暗橙色/棕色 */
}

.board-tag {
  background-color: #f3a953;
  color: #fff;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: bold;
}

.card-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  font-size: 13px;
}

.stock-code {
  color: #909399;
}

.limit-time {
  color: #e6a23c;
}

.price-row {
  font-size: 15px;
  font-weight: bold;
  color: #f56c6c;
}

.info-row {
  font-size: 12px;
}

.val {
  color: #606266;
}

.val-red {
  color: #f56c6c;
}

.card-footer {
  margin-top: 10px;
}

.sector-tag {
  background-color: #f3a953;
  color: #fff;
  text-align: center;
  padding: 4px 0;
  border-radius: 4px;
  font-size: 12px;
  font-weight: bold;
}
</style>
