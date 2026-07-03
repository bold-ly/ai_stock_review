<template>
  <div class="anomaly-monitor" v-loading.body="loading">
    <!-- 页面头部 -->
    <div class="page-header">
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
    </div>

    <!-- 卡片区骨架屏 -->
    <div v-if="loading && cards.length === 0" class="cards-grid">
      <div v-for="i in 8" :key="i" class="card-skeleton">
        <el-skeleton animated>
          <template #template>
            <div style="padding: 16px;">
              <div style="display: flex; justify-content: space-between; margin-bottom: 14px;">
                <el-skeleton-item variant="text" style="width: 40%;" />
                <el-skeleton-item variant="text" style="width: 15%;" />
              </div>
              <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px;">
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

    <!-- 卡片区 -->
    <div v-else class="cards-grid">
      <AnomalyCard
        v-for="card in cards"
        :key="card.code"
        :card="card"
        @click="handleCardClick(card)"
      />
    </div>

    <!-- 空数据 -->
    <div v-if="!loading && cards.length === 0" class="empty-state">
      <el-empty description="暂无监控数据" />
    </div>

    <!-- 双栏表格区 -->
    <div class="tables-section">
      <div class="tables-grid">
        <MonitorPoolTable
          :list="monitorPoolList"
          :total="monitorPoolTotal"
        />
        <AbnormalRadarTable
          :list="radarRankList"
        />
      </div>
    </div>

    <!-- 免责声明 -->
    <div class="disclaimer">
      本报告由AI辅助生成，数据来源于公开资讯整理。内容仅供参考，不构成任何投资建议。<br>
      市场有风险，投资需谨慎。请独立判断并自行承担风险。
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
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
    monitorPoolList.value = (poolRes.data.list || []).slice(0, 5)
    monitorPoolTotal.value = poolRes.data.total || 0
  }
  if (radarRes.success) {
    radarRankList.value = (radarRes.data.list || []).slice(0, 5)
  }
}

async function loadAllData() {
  loading.value = true
  try {
    await loadApiData()
  } catch (err) {
    console.error('加载严重异动监控数据失败:', err)
    ElMessage.warning('部分数据加载失败')
  } finally {
    loading.value = false
  }
}

async function refreshAll() {
  await loadAllData()
  ElMessage.success('数据已刷新')
}

function handleCardClick(card) {
  // 预留：跳转至个股详情页
  console.log('点击卡片:', card.code, card.name)
}

onMounted(() => {
  loadAllData()
})
</script>

<style scoped>
.anomaly-monitor {
  padding: 20px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  color: var(--text-color-primary);
  margin: 0;
}

.update-time {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.refresh-btn {
  border: 1px solid var(--border-color-lighter);
  background: var(--dash-tab-bg);
  transition: color 0.3s;
}

.card-skeleton {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

.disclaimer {
  text-align: center;
  font-size: 12px;
  color: var(--text-color-secondary);
  line-height: 1.8;
  padding-bottom: 16px;
}
/* 页面头部 */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.refresh-btn:hover {
  color: #409eff;
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 20px;
  margin-bottom: 28px;
}

.empty-state {
  margin-bottom: 24px;
}

.tables-section {
  margin-bottom: 24px;
}

.tables-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
@media (max-width: 1200px) {
  .cards-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 768px) {
  .cards-grid {
    grid-template-columns: 1fr;
  }

  .tables-grid {
    grid-template-columns: 1fr;
  }
}
</style>
