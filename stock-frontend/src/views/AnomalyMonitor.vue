<template>
  <div class="anomaly-monitor anomaly-monitor-page" v-loading.body="loading">
    <header class="page-header">
      <h1 class="page-title">严重偏离监控</h1>
      <div class="header-right">
        <span class="update-time">更新于: {{ updateTime }}</span>
        <el-button
          class="refresh-btn"
          :icon="Refresh"
          circle
          :loading="loading"
          @click="refreshAll"
        />
      </div>
    </header>

    <section class="data-panel">
      <div class="cards-section">
        <div class="section-header">
          <h2 class="section-title">监控概览</h2>
        </div>

        <div v-if="loading && cards.length === 0" class="cards-grid">
          <div v-for="i in 8" :key="i" class="card-skeleton">
            <el-skeleton animated>
              <template #template>
                <div style="padding: 14px;">
                  <div style="display: flex; justify-content: space-between; margin-bottom: 12px;">
                    <el-skeleton-item variant="text" style="width: 40%;" />
                    <el-skeleton-item variant="text" style="width: 15%;" />
                  </div>
                  <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 10px;">
                    <div v-for="j in 4" :key="j" style="text-align: center;">
                      <el-skeleton-item variant="text" style="width: 60%; margin: 0 auto 4px;" />
                      <el-skeleton-item variant="text" style="width: 80%; margin: 0 auto;" />
                    </div>
                  </div>
                  <el-skeleton-item variant="text" style="width: 50%;" />
                </div>
              </template>
            </el-skeleton>
          </div>
        </div>

        <div v-else-if="cards.length > 0" class="cards-grid">
          <AnomalyCard
            v-for="card in cards"
            :key="card.code"
            :card="card"
            @click="handleCardClick(card)"
          />
        </div>

        <div v-else class="empty-state">
          <el-empty description="暂无监控数据" />
        </div>
      </div>

      <div class="tables-grid">
        <div class="table-col">
          <MonitorPoolTable
            :list="monitorPoolList"
            :total="monitorPoolTotal"
          />
        </div>
        <div class="table-col">
          <AbnormalRadarTable :list="radarRankList" />
        </div>
      </div>

    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import AnomalyCard from '@/components/anomaly/AnomalyCard.vue'
import MonitorPoolTable from '@/components/anomaly/MonitorPoolTable.vue'
import AbnormalRadarTable from '@/components/anomaly/AbnormalRadarTable.vue'
import { getSevereMonitor, getMonitorPool, getRadarRank } from '@/api/anomaly'

const loading = ref(false)
const updateTime = ref('')
const cards = ref([])
const monitorPoolList = ref([])
const monitorPoolTotal = ref(0)
const radarRankList = ref([])

// 接入全局自动刷新调度器
useAutoRefresh('AnomalyMonitor', async (silent = true) => {
  await loadAllData(silent)
})

function formatNow() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

async function loadApiData() {
  const [cardsRes, poolRes, radarRes] = await Promise.all([
    getSevereMonitor(),
    getMonitorPool(),
    getRadarRank(),
  ])

  if (cardsRes.success) {
    cards.value = cardsRes.data.cards || []
    updateTime.value = cardsRes.data.updateTime || formatNow()
  }
  if (poolRes.success) {
    monitorPoolList.value = poolRes.data.list || []
    monitorPoolTotal.value = poolRes.data.total || monitorPoolList.value.length
  }
  if (radarRes.success) {
    radarRankList.value = (radarRes.data.list || []).slice(0, 5)
  }
}

async function loadAllData(silent = false) {
  if (!silent) loading.value = true
  try {
    await loadApiData()
  } catch (err) {
    console.error('加载严重异动监控数据失败:', err)
    if (!silent) ElMessage.warning('部分数据加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

async function refreshAll() {
  await loadAllData()
  ElMessage.success('数据已刷新')
}

function handleCardClick(card) {
  console.log('点击卡片:', card.code, card.name)
}

onMounted(() => {
  loadAllData()
})
</script>

<style scoped>
.anomaly-monitor-page {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px;
  background-color: var(--page-bg-color);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 18px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.page-title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  margin: 0;
}

.update-time {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.refresh-btn {
  width: 40px;
  height: 40px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  transition: color 0.3s, border-color 0.3s;
}

.refresh-btn:hover {
  color: var(--text-color-primary);
  border-color: var(--dash-grid-border-accent);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.data-panel {
  min-width: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.cards-section {
  padding: 16px 18px 18px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.section-header {
  margin-bottom: 14px;
}

.section-title {
  margin: 0;
  font-size: calc(var(--dash-card-title) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.card-skeleton {
  min-width: 0;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
}

.empty-state {
  padding: 24px 0 8px;
}

.tables-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  min-width: 0;
  align-items: stretch;
}

.table-col {
  min-width: 0;
}

.table-col:first-child {
  border-right: 1px dashed var(--dash-link);
}

@media (max-width: 1400px) {
  .cards-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .anomaly-monitor-page {
    padding: 12px;
  }

  .cards-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .tables-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .table-col:first-child {
    border-right: none;
    border-bottom: 1px dashed var(--dash-link);
  }
}
</style>
