<template>
  <div class="leader-echelon-view">
    <EchelonMatrix />
    <DailyEchelon />
  </div>
</template>

<script setup>
import EchelonMatrix from '@/components/leaderEchelon/EchelonMatrix.vue'
import DailyEchelon from '@/components/leaderEchelon/DailyEchelon.vue'
</script>

<style scoped>
.leader-echelon-view {
  padding: 20px;
  background-color: var(--page-bg-color);
  min-height: calc(100vh - 60px);
}
</style>
