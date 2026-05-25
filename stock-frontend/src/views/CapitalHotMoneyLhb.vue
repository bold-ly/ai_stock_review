<template>
  <div class="hot-money-lhb-page">
    <!-- Left Sidebar -->
    <div class="sidebar-wrapper">
      <HotMoneySidebar @select="handleSidebarSelect" />
    </div>
    
    <!-- Right Detail area -->
    <div class="detail-wrapper">
      <HotMoneyDetail :currentDate="selection.date" :currentName="selection.name" />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import HotMoneySidebar from '@/components/capital/HotMoneySidebar.vue'
import HotMoneyDetail from '@/components/capital/HotMoneyDetail.vue'

const selection = ref({
  date: '',
  name: ''
})

const handleSidebarSelect = (payload) => {
  selection.value = payload
}
</script>

<style scoped>
.hot-money-lhb-page {
  display: flex;
  height: 100%;
  gap: 16px;
  box-sizing: border-box;
}

.sidebar-wrapper {
  width: 280px;
  flex-shrink: 0;
  height: 100%;
}

.detail-wrapper {
  flex: 1;
  min-width: 0;
  height: 100%;
  overflow-y: auto;
}
</style>