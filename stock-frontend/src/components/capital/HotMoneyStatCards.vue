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
  margin-bottom: 16px;
}

.stat-card {
  flex: 1;
  text-align: center;
  border-radius: 8px;
  background-color: var(--card-bg-color, #fff);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
}

.stat-title {
  font-size: 13px;
  color: var(--text-color-secondary, #909399);
  margin-bottom: 8px;
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}
</style>
