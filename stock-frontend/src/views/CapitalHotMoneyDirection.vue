<template>
  <div class="hot-money-direction-page" :class="{ 'is-preview': isPreview }">
    <div class="overview-panel">
      <div v-if="!isPreview" class="overview-toolbar">
        <div class="toolbar-left">
          <span class="ctrl-label">基准日</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :clearable="false"
            class="direction-date-picker"
          />
          <span class="ctrl-label">统计天数</span>
          <el-input-number
            v-model="statDays"
            :min="1"
            :max="60"
            controls-position="right"
            class="direction-days-input dash-days-input"
          />
        </div>
        <div class="toolbar-right">
          <button
            class="header-action-btn danger"
            :disabled="loadingSectors"
            @click="refreshData"
          >
            <el-icon><Refresh /></el-icon>
            刷新数据
          </button>
          <button
            class="header-action-btn"
            :disabled="loadingSectors"
            @click="setLatest"
          >
            最新
          </button>
        </div>
      </div>
      <DirectionStatsCards :stats="statsData" />
    </div>

    <section class="main-panel">
      <div class="main-grid">
        <div class="grid-col list-col">
          <DirectionSectorTable
            :data="sectorData"
            :loading="loadingSectors"
            @select-sector="handleSectorSelect"
          />
        </div>
        <div class="grid-col detail-col">
          <DirectionDetailPanel
            :sector-name="activeSectorName"
            :detail="sectorDetail"
            :loading="loadingDetail"
          />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh } from '@element-plus/icons-vue'
import {
  getHotMoneyDirectionStats,
  getHotMoneyDirectionSectors,
  getHotMoneyDirectionSectorDetail
} from '@/api/capital.js'
import DirectionStatsCards from '@/components/capital/DirectionStatsCards.vue'
import DirectionSectorTable from '@/components/capital/DirectionSectorTable.vue'
import DirectionDetailPanel from '@/components/capital/DirectionDetailPanel.vue'
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

const currentDate = ref(getLatestDate())
const statDays = ref(DEFAULT_QUERY_DAYS)

const statsData = ref([])
const sectorData = ref([])
const activeSectorName = ref('加载中...')
const sectorDetail = ref({})

const loadingSectors = ref(false)
const loadingDetail = ref(false)

const setLatest = () => {
  currentDate.value = getLatestDate()
  refreshData()
}

const fetchStats = async () => {
  try {
    const res = await getHotMoneyDirectionStats({ date: currentDate.value, days: statDays.value })
    if (res && Array.isArray(res) && res.length === 4) {
      statsData.value = res
    }
  } catch (e) {
    console.error(e)
  }
}

const fetchSectors = async () => {
  loadingSectors.value = true
  try {
    const res = await getHotMoneyDirectionSectors({ date: currentDate.value, days: statDays.value })
    if (Array.isArray(res) && res.length > 0) {
      sectorData.value = res
      handleSectorSelect(res[0])
    } else {
      sectorData.value = []
      activeSectorName.value = '暂无数据'
      sectorDetail.value = {
        hotMoneyCount: 0,
        stockCount: 0,
        totalBuy: 0,
        totalSell: 0,
        netAmount: 0,
        buyRatio: '0.0%',
        sellRatio: '0.0%',
        list: []
      }
    }
  } catch (e) {
    console.error(e)
    sectorData.value = []
  } finally {
    loadingSectors.value = false
  }
}

const fetchSectorDetail = async (sectorName) => {
  loadingDetail.value = true
  try {
    const res = await getHotMoneyDirectionSectorDetail({
      date: currentDate.value,
      days: statDays.value,
      sector: sectorName
    })
    if (res && res.summary) {
      sectorDetail.value = {
        ...res.summary,
        list: res.list || []
      }
    } else {
      sectorDetail.value = {
        hotMoneyCount: 0,
        stockCount: 0,
        totalBuy: 0,
        totalSell: 0,
        netAmount: 0,
        buyRatio: '0.0%',
        sellRatio: '0.0%',
        list: []
      }
    }
  } catch (e) {
    console.error(e)
    sectorDetail.value = {
      hotMoneyCount: 0,
      stockCount: 0,
      totalBuy: 0,
      totalSell: 0,
      netAmount: 0,
      buyRatio: '0.0%',
      sellRatio: '0.0%',
      list: []
    }
  } finally {
    loadingDetail.value = false
  }
}

const handleSectorSelect = (row) => {
  activeSectorName.value = row.sectorName
  fetchSectorDetail(row.sectorName)
}

const refreshData = () => {
  fetchStats()
  fetchSectors()
}

onMounted(async () => {
  await refreshData()
})
</script>

<style scoped lang="scss">
.hot-money-direction-page {
  --direction-panel-min-height: 620px;

  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

.overview-panel,
.main-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.overview-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 64px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.toolbar-right {
  margin-left: auto;
}

.ctrl-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
}

.direction-date-picker {
  width: 168px;
}

.direction-days-input {
  width: 140px;
}

.direction-date-picker :deep(.el-input__wrapper),
.direction-days-input :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.direction-date-picker :deep(.el-input__inner),
.direction-date-picker :deep(input),
.direction-days-input :deep(.el-input__inner) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.header-action-btn:hover:not(:disabled) {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.header-action-btn.danger {
  border-color: #f56c6c;
  background: #f56c6c;
  color: #fff;
}

.header-action-btn.danger:hover:not(:disabled) {
  opacity: 0.9;
}

.header-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.main-panel {
  min-height: var(--direction-panel-min-height);
}

.main-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 0;
  min-height: var(--direction-panel-min-height);
  align-items: stretch;
}

.grid-col {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: var(--direction-panel-min-height);
}

.list-col {
  position: relative;
}

.list-col::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

@media (max-width: 1200px) {
  .hot-money-direction-page {
    --direction-panel-min-height: 520px;
  }

  .main-grid {
    grid-template-columns: 1fr;
    min-height: auto;
  }

  .grid-col {
    min-height: auto;
  }

  .list-col::after {
    display: none;
  }

  .list-col {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}

@media (max-width: 768px) {
  .hot-money-direction-page {
    padding: 12px;
    padding-bottom: 24px;
  }

  .overview-toolbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .toolbar-right {
    margin-left: 0;
    width: 100%;
  }
}

.hot-money-direction-page.is-preview {
  --direction-panel-min-height: auto;
  padding: 8px 12px;
  gap: 14px;
}

.hot-money-direction-page.is-preview .main-grid {
  grid-template-columns: 1fr;
  min-height: auto;
}

.hot-money-direction-page.is-preview .grid-col {
  min-height: auto;
}

.hot-money-direction-page.is-preview .list-col::after {
  display: none;
}

.hot-money-direction-page.is-preview .list-col {
  border-bottom: 3px solid var(--dash-grid-border);
}
</style>
