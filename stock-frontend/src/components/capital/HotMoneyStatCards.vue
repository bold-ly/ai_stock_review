<template>
  <div class="stats-cards-wrapper">
    <el-card v-for="(item, index) in stats" :key="index" class="stat-card" shadow="hover">
      <div class="stat-title">{{ item.title }}</div>
      <div class="stat-value" :style="{ color: item.color || 'inherit' }">
        {{ item.value }}
      </div>
    </el-card>
  </div>
</template>

<script setup>
defineProps({
  stats: {
    type: Array,
    required: true,
    default: () => []
  }
})
</script>

<style scoped>
.stats-cards-wrapper {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  flex: 1;
  text-align: center;
  border-radius: 8px;
}

.stat-title {
  font-size: 14px;
  color: #606266;
  margin-bottom: 12px;
}

.stat-value {
  font-size: 24px;
  font-weight: bold;
}
</style>
