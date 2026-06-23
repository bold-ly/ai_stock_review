<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><Box /></el-icon>
          <span class="header-title">大宗商品</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详细</span>
      </div>
    </template>

    <div class="commodities-container">
      <div 
        v-for="(item, index) in commodities" 
        :key="index" 
        class="commodity-item"
        @click="handleCommodityClick(item)"
      >
        <div class="commodity-icon-wrap">
          <el-icon class="commodity-icon" :style="{ color: item.iconColor }">
            <component :is="item.icon" />
          </el-icon>
        </div>
        <div class="commodity-name">{{ item.name }}</div>
        <div class="commodity-value">{{ item.value }}</div>
        <div class="commodity-change" :class="item.change > 0 ? 'up' : 'down'">
          <el-icon><CaretTop v-if="item.change > 0" /><CaretBottom v-else /></el-icon>
          {{ Math.abs(item.change) }}%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { Box, Medal, WarningFilled, Promotion, CaretTop, CaretBottom } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'commodity',
    title: '大宗商品详情',
    icon: 'Box'
  })
}

const handleCommodityClick = (item) => {
  // Extract pure name without unit, e.g. "黄金(美元/盎司)" -> "黄金"
  const pureName = item.name.split('(')[0]
  emit('show-detail', {
    type: 'commodity',
    title: `${pureName}详情`,
    icon: 'Box'
  })
}

// Since there is no specific icon for oil barrel or copper block in element-plus, 
// using approximations or generic icons colored appropriately.
const commodities = ref([
  {
    name: '黄金(美元/盎司)',
    value: '2,385',
    change: 0.45,
    icon: 'Medal',
    iconColor: '#e6a23c'
  },
  {
    name: '原油(美元/桶)',
    value: '78.45',
    change: -0.32,
    icon: 'WarningFilled', // Can use DeleteFilled or something else, but WarningFilled looks like a drop or cylinder if small... using mostly for color
    iconColor: '#f56c6c'
  },
  {
    name: '铜(美元/吨)',
    value: '9,852',
    change: 0.18,
    icon: 'Promotion',
    iconColor: '#e6a23c'
  }
])
</script>

<style scoped>
.macro-card {
  margin-bottom: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  }

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 13px;
  color: #409eff;
  cursor: pointer;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.header-icon {
  margin-right: 8px;
  color: #e6a23c;
  font-size: 18px;
}

.commodities-container {
  display: flex;
  gap: 16px;
  flex: 1;
  align-items: stretch;
}

.commodity-item {
  flex: 1;
  background-color: #f8f9fb;
  border-radius: 8px;
  padding: 20px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: pointer;
}

.commodity-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.commodity-icon-wrap {
  margin-bottom: 12px;
}

.commodity-icon {
  font-size: 32px;
}

.commodity-name {
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}

.commodity-value {
  font-size: 18px;
  font-weight: bold;
  font-family: Arial, sans-serif;
  margin-bottom: 4px;
}

.commodity-change {
  font-size: 12px;
  display: flex;
  align-items: center;
  font-weight: bold;
}

.up {
  color: #f56c6c;
}

.down {
  color: #67c23a;
}
</style>
