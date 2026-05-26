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

const useMock = ref(false)

const loading = ref(false)
const updateTime = ref('')
const cards = ref([])
const monitorPoolList = ref([])
const monitorPoolTotal = ref(0)
const radarRankList = ref([])

// === 模拟数据 ===
const mockData = {
  updateTime: '2026-05-25 09:30:00',
  cards: [
    { name: '立方数科', code: '300044', status: '临界', todayChange: 3.45, rangeDeviation: -46.70, window: '7日周期', abnormalGain: 10.13, threshold: '收盘涨幅偏离值达5.50%' },
    { name: '法尔胜', code: '000890', status: '临界', todayChange: -2.18, rangeDeviation: 23.50, window: '5日周期', abnormalGain: -5.67, threshold: '区间偏离超20%' },
    { name: '津药药业', code: '600488', status: '临界', todayChange: 1.23, rangeDeviation: -15.80, window: '10日周期', abnormalGain: 8.92, threshold: '收盘涨幅偏离值达7.00%' },
    { name: '中毅达', code: '600610', status: '临界', todayChange: 5.67, rangeDeviation: 12.30, window: '7日周期', abnormalGain: 3.45, threshold: '异动频率达3次' },
    { name: '河化股份', code: '000953', status: '临界', todayChange: -0.89, rangeDeviation: -32.10, window: '5日周期', abnormalGain: 15.20, threshold: '区间偏离超30%' },
    { name: '华钰矿业', code: '601020', status: '临界', todayChange: -3.21, rangeDeviation: 18.60, window: '10日周期', abnormalGain: -7.89, threshold: '异动频率达5次' },
    { name: '大西洋', code: '600558', status: '已触发', todayChange: 8.90, rangeDeviation: -52.40, window: '7日周期', abnormalGain: 21.30, threshold: '收盘涨幅偏离值达5.50%' },
    { name: '金牛化工', code: '600722', status: '临界', todayChange: 2.56, rangeDeviation: -8.90, window: '5日周期', abnormalGain: 4.78, threshold: '区间偏离超15%' },
  ],
  monitorPool: {
    total: 5,
    list: [
      { code: '000890', name: '法尔胜', startDate: '2026-04-08', endDate: '2026-04-21', status: '动态发布' },
      { code: '600302', name: '标准股份', startDate: '2026-04-10', endDate: '2026-04-23', status: '动态发布' },
      { code: '600468', name: '百利电气', startDate: '2026-04-12', endDate: '2026-04-25', status: '动态发布' },
      { code: '603789', name: '星光农机', startDate: '2026-04-15', endDate: '2026-04-28', status: '动态发布' },
      { code: '603949', name: '雪龙集团', startDate: '2026-04-18', endDate: '2026-05-01', status: '动态发布' },
    ],
  },
  radarRank: {
    list: [
      { rank: 1, code: '600488', name: '津药药业', gain: 9.32, price: 6.42, maxDeviation: 0.00, abnormalCount: 3 },
      { rank: 2, code: '600329', name: '天药股份', gain: 7.85, price: 5.18, maxDeviation: 0.00, abnormalCount: 2 },
      { rank: 3, code: '002099', name: '海翔药业', gain: 6.54, price: 8.93, maxDeviation: 0.00, abnormalCount: 2 },
      { rank: 4, code: '002817', name: '康惠制药', gain: 5.21, price: 12.67, maxDeviation: 0.00, abnormalCount: 1 },
      { rank: 5, code: '300254', name: '仟源医药', gain: -3.18, price: 9.35, maxDeviation: 0.00, abnormalCount: 1 },
    ],
  },
}

function formatNow() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

async function loadMockData() {
  await new Promise((resolve) => setTimeout(resolve, 400))
  cards.value = mockData.cards
  updateTime.value = mockData.updateTime
  monitorPoolList.value = mockData.monitorPool.list.slice(0, 5)
  monitorPoolTotal.value = mockData.monitorPool.total
  radarRankList.value = mockData.radarRank.list.slice(0, 5)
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
    if (useMock.value) {
      await loadMockData()
    } else {
      await loadApiData()
    }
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
  background-color: #f5f7fa;
}

/* 页面头部 */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 48px;
  margin-bottom: 16px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.update-time {
  font-size: 12px;
  color: #909399;
}

.refresh-btn {
  transition: color 0.3s;
}

.refresh-btn:hover {
  color: #409eff;
}

/* 卡片网格 */
.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.card-skeleton {
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

/* 空状态 */
.empty-state {
  margin-bottom: 24px;
}

/* 双栏表格区 */
.tables-section {
  margin-bottom: 24px;
}

.tables-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

/* 免责声明 */
.disclaimer {
  text-align: center;
  font-size: 11px;
  color: #c0c4cc;
  line-height: 1.8;
  padding-bottom: 16px;
}

/* 响应式 */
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
