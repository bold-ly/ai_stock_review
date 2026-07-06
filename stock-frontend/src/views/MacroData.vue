<template>
  <div class="macro-dashboard-container">
    <div class="page-header">
      <div class="header-content">
        <div class="title-wrap">
          <div class="page-icon-wrap">
            <el-icon class="page-icon"><Connection /></el-icon>
          </div>
          <h1 class="page-title">宏观数据看板</h1>
        </div>
        <div class="page-desc">洞悉全球经济动态，把握市场投资先机</div>
        <div class="update-time">
          <el-icon><Calendar /></el-icon> 数据更新时间: {{ updateTime }}
        </div>
      </div>
      <div class="header-actions">
        <el-button @click="refreshData"><el-icon><Refresh /></el-icon> 刷新数据</el-button>
        <el-button type="primary"><el-icon><Download /></el-icon> 导出数据</el-button>
      </div>
    </div>

    <el-main class="dashboard-main">
      <el-row :gutter="20" class="macro-row">
        <el-col :span="24">
          <MacroInsightsCard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :span="24">
          <CoreIndicatorsCard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :xs="24" :lg="12" class="col-flex">
          <DxyCard @show-detail="handleShowDetail" />
          <ExchangeRateCard @show-detail="handleShowDetail" />
        </el-col>
        <el-col :xs="24" :lg="12" class="col-flex">
          <ChinaStockIndicesCard @show-detail="handleShowDetail" />
          <CommoditiesCard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :xs="24" :lg="8">
          <FundPositionCard @show-detail="handleShowDetail" />
        </el-col>
        <el-col :xs="24" :lg="8">
          <AveragePBCard @show-detail="handleShowDetail" />
        </el-col>
        <el-col :xs="24" :lg="8">
          <AveragePECard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :span="24">
          <ChinaEconomyCard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>
    </el-main>

    <MacroPopup v-model:visible="popupVisible" :data="popupData" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Connection, Calendar, Refresh, Download } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import MacroInsightsCard from '@/components/macro/MacroInsightsCard.vue'
import CoreIndicatorsCard from '@/components/macro/CoreIndicatorsCard.vue'
import ChinaStockIndicesCard from '@/components/macro/ChinaStockIndicesCard.vue'
import CommoditiesCard from '@/components/macro/CommoditiesCard.vue'
import ChinaEconomyCard from '@/components/macro/ChinaEconomyCard.vue'
import DxyCard from '@/components/macro/DxyCard.vue'
import ExchangeRateCard from '@/components/macro/ExchangeRateCard.vue'
import FundPositionCard from '@/components/macro/FundPositionCard.vue'
import AveragePBCard from '@/components/macro/AveragePBCard.vue'
import AveragePECard from '@/components/macro/AveragePECard.vue'
import MacroPopup from '@/components/macro/MacroPopup.vue'

const updateTime = ref('2026-06-16 09:30:00')
const popupVisible = ref(false)
const popupData = ref({})

const handleShowDetail = (data) => {
  popupData.value = data || {}
  popupVisible.value = true
}

const refreshData = () => {
  const now = new Date()
  updateTime.value = now.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  }).replace(/\//g, '-')
  ElMessage.success('数据刷新成功')
}

onMounted(() => {
  // Initialization logic
})
</script>

<style scoped>
.macro-dashboard-container {
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

.page-header {
  padding: 28px 32px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: var(--macro-header-bg);
}

.page-icon-wrap {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: linear-gradient(135deg, #00e599 0%, #00c77d 100%);
  display: flex;
  justify-content: center;
  align-items: center;
  margin-right: 14px;
  color: #fff;
  box-shadow: 0 2px 8px rgba(0, 229, 153, 0.35);
}

.page-icon {
  font-size: 22px;
}

.page-title {
  margin: 0;
  /* 字号由 macro-theme.scss 统一 */
}

.page-desc,
.update-time {
  /* 字号与颜色由 macro-theme.scss 统一 */
}

.header-actions {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
}

.dashboard-main {
  padding: 20px 24px 24px;
  background-color: var(--page-bg-color);
}

.macro-row {
  margin-bottom: 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
}
.macro-row:last-child {
  margin-bottom: 0;
}
.macro-row > .el-col {
  display: flex;
  flex-direction: column;
}
.macro-row > .el-col.col-flex {
  gap: 20px;
}
.macro-row > .el-col > * {
  flex: 1;
  height: 100%;
}
.macro-row > .el-col > .el-card.macro-card {
  display: flex;
  flex-direction: column;
}
.macro-row > .el-col > .el-card.macro-card > :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* Add uniform hover effect to all cards */
.macro-dashboard-container :deep(.el-card) {
  transition: all 0.3s ease-in-out;
}

.macro-dashboard-container :deep(.el-card:hover) {
  box-shadow: var(--dash-panel-shadow) !important;
  transform: translateY(-2px);
}

.header-content {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.title-wrap {
  display: flex;
  align-items: center;
}

.update-time {
  display: flex;
  align-items: center;
  gap: 6px;
}
</style>
