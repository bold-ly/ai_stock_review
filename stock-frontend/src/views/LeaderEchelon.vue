<template>
  <div class="leader-echelon-view leader-echelon-page">
    <EchelonMatrix />
    <DailyEchelon />
  </div>
</template>

<script setup>
import EchelonMatrix from '@/components/leaderEchelon/EchelonMatrix.vue'
import DailyEchelon from '@/components/leaderEchelon/DailyEchelon.vue'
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
