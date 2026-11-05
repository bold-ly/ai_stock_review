<template>
  <div class="leader-echelon-view leader-echelon-page">
    <EchelonMatrix ref="matrixRef" />
    <DailyEchelon ref="dailyRef" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import EchelonMatrix from '@/components/leaderEchelon/EchelonMatrix.vue'
import DailyEchelon from '@/components/leaderEchelon/DailyEchelon.vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const matrixRef = ref(null)
const dailyRef = ref(null)

// 接入全局自动刷新调度器
useAutoRefresh('LeaderEchelon', async (silent = true) => {
  await Promise.allSettled([
    matrixRef.value?.fetchData ? matrixRef.value.fetchData(silent) : Promise.resolve(),
    dailyRef.value?.fetchData ? dailyRef.value.fetchData(silent) : Promise.resolve()
  ])
})
</script>

<style scoped>
.leader-echelon-page {
  flex-shrink: 0;
  min-height: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--page-bg-color);
}
</style>
