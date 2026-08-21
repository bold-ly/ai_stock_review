<template>
  <div class="hot-money-lhb-page">
    <div class="content-wrapper">
      <!-- Left Sidebar -->
      <div class="sidebar-wrapper">
        <HotMoneySidebar @select="handleSidebarSelect" />
      </div>
      
      <!-- Right Detail area -->
      <div class="detail-wrapper">
        <HotMoneyDetail :currentDate="selection.date" :currentName="selection.name" :currentYybCode="selection.yybCode" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import HotMoneySidebar from '@/components/capital/HotMoneySidebar.vue'
import HotMoneyDetail from '@/components/capital/HotMoneyDetail.vue'

const selection = ref({
  date: '',
  name: '',
  yybCode: ''
})

const handleSidebarSelect = (payload) => {
  selection.value = payload
}
</script>

<style scoped>
.hot-money-lhb-page {
  flex: 1;
  display: flex;
  min-height: 0;
  box-sizing: border-box;
  padding: 16px;
}

.full-lock {
  width: 100%;
  height: 100%;
}

.content-wrapper {
  display: flex;
  width: 100%;
  height: 100%;
  gap: 16px;
}

.sidebar-wrapper {
  width: 280px;
  flex-shrink: 0;
  height: 100%;
  position: relative;
}

.detail-wrapper {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
}
</style>