<template>
  <div class="listed-stat-page">
    <section class="main-panel">
      <div class="main-grid">
        <div class="grid-col charts-col">
          <ListedStatCharts
            :data="chartData"
            :loading="loadingData"
            :period-text="periodDisplay"
          />
        </div>
        <div class="grid-col table-col">
          <ListedStatTable
            v-model:current-date="currentDate"
            v-model:period-mode="periodMode"
            :data="listData"
            :loading="loadingData"
            :period-text="periodDisplay"
            @refresh="refreshData"
          />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getListedStatCharts, getListedStatList } from '@/api/capital.js'
import ListedStatCharts from '@/components/capital/ListedStatCharts.vue'
import ListedStatTable from '@/components/capital/ListedStatTable.vue'
import { getLatestDate, getDefaultDateRange, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'
import request from '@/utils/request'

const currentDate = ref(getLatestDate())
const periodMode = ref('5')
const loadingData = ref(false)

const chartData = ref({
  instTotal: '0.00',
  hotTotal: '0.00',
  instData: [],
  hotData: []
})

const listData = ref([])

const periodDisplay = computed(() => {
  const map = { '5': '近5日', '10': '近10日', '30': '近一月' }
  return map[periodMode.value] || `近${periodMode.value}日`
})

const fetchData = async () => {
  loadingData.value = true
  try {
    const params = {
      date: currentDate.value,
      days: Number(periodMode.value)
    }

    const [chartRes, listRes] = await Promise.all([
      request.get('/api/v1/capital/listed-stat-charts', { params, _silent: true }).catch(() => null),
      request.get('/api/v1/capital/listed-stat-list', { params, _silent: true }).catch(() => null)
    ])

    if (chartRes && chartRes.success) {
      chartData.value = chartRes.data
    }
    if (listRes && listRes.success) {
      listData.value = listRes.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    loadingData.value = false
  }
}

const refreshData = () => {
  fetchData()
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.listed-stat-page {
  --listed-panel-min-height: 680px;

  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}

.main-panel {
  flex-shrink: 0;
  min-height: var(--listed-panel-min-height);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(300px, 0.9fr) minmax(0, 1.3fr);
  gap: 0;
  min-height: var(--listed-panel-min-height);
  align-items: stretch;
}

.grid-col {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: var(--listed-panel-min-height);
}

.charts-col {
  position: relative;
}

.charts-col::after {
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
  .listed-stat-page {
    --listed-panel-min-height: 560px;
  }

  .main-grid {
    grid-template-columns: 1fr;
    min-height: auto;
  }

  .grid-col {
    min-height: auto;
  }

  .charts-col::after {
    display: none;
  }

  .charts-col {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}

@media (max-width: 768px) {
  .listed-stat-page {
    padding: 12px;
    padding-bottom: 24px;
  }
}
</style>
