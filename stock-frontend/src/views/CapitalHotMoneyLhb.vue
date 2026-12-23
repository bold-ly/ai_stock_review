<template>
  <div class="hot-money-lhb-page">
    <!-- 顶部资金 8 态行为汇总筛选条（复用市场分析口径） -->
    <div class="fund8-bar" v-loading="fund8Loading">
      <div class="fund8-bar-left">
        <span class="fund8-bar-label">较前日动作</span>
        <div class="fund8-pills">
          <button
            v-for="st in allStates"
            :key="st.key"
            type="button"
            class="fund8-pill"
            :class="{ 'is-active': activeStateFilter === st.key, 'is-zero': getStateCount(st.key) === 0 }"
            :style="{ '--st-color': st.color }"
            :title="`${st.label}：${st.desc}（点击筛选席位）`"
            @click="toggleStateFilter(st.key)"
          >
            <span class="pill-label">{{ st.label }}</span>
            <span class="pill-count">{{ fund8Data?.hasData ? getStateCount(st.key) : '--' }}</span>
          </button>
        </div>
        <el-button
          v-if="activeStateFilter"
          link
          type="primary"
          size="small"
          class="clear-filter-btn"
          @click="activeStateFilter = ''"
        >
          清除筛选
        </el-button>
      </div>
      <div class="fund8-bar-meta">
        <template v-if="fund8Data?.hasData && fund8Data.prevDate">
          对比 {{ fund8Data.prevDate }}（营业部×个股口径，含今日无记录的离场席位）
        </template>
        <template v-else-if="fund8Data?.hasData">
          暂无前一日对比基准
        </template>
        <template v-else>
          暂无 {{ currentDate || '当日' }} 资金 8 态行为数据
        </template>
      </div>
    </div>

    <div class="content-wrapper">
      <!-- Left Sidebar -->
      <div class="sidebar-wrapper">
        <HotMoneySidebar
          :fund8-data="fund8Data"
          :active-state-filter="activeStateFilter"
          @select="handleSidebarSelect"
          @date-change="handleDateChange"
          @refresh="handleRefreshFund8"
        />
      </div>

      <!-- Right Detail area -->
      <div class="detail-wrapper">
        <HotMoneyDetail
          :currentDate="selection.date"
          :currentName="selection.name"
          :currentYybCode="selection.yybCode"
          :onlyExit="selection.onlyExit"
          :fund8-data="fund8Data"
          :active-state-filter="activeStateFilter"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import HotMoneySidebar from '@/components/capital/HotMoneySidebar.vue'
import HotMoneyDetail from '@/components/capital/HotMoneyDetail.vue'
import { getHotMoneyFund8Behavior } from '@/api/hotMoney'
import { ATTACK_STATES, RETREAT_STATES } from '@/api/marketAnalysis'

const allStates = [...ATTACK_STATES, ...RETREAT_STATES]

const selection = ref({
  date: '',
  name: '',
  yybCode: '',
  onlyExit: false
})

const currentDate = ref('')
const fund8Data = ref(null)
const fund8Loading = ref(false)
const activeStateFilter = ref('')

const getStateCount = (key) => {
  return Number(fund8Data.value?.summary?.[key]?.c || 0)
}

const toggleStateFilter = (key) => {
  activeStateFilter.value = activeStateFilter.value === key ? '' : key
}

const fetchFund8 = async (date, forceRefresh = false) => {
  if (!date) return
  fund8Loading.value = true
  try {
    const res = await getHotMoneyFund8Behavior({
      date,
      ...(forceRefresh ? { force_refresh: true } : {})
    })
    if (res.success && res.data) {
      fund8Data.value = res.data
    } else {
      fund8Data.value = null
    }
  } catch (error) {
    console.error('Failed to fetch hot money fund8 behavior', error)
    fund8Data.value = null
  } finally {
    fund8Loading.value = false
  }
}

const handleDateChange = (date) => {
  if (!date) return
  currentDate.value = date
  activeStateFilter.value = ''
  fetchFund8(date)
}

const handleRefreshFund8 = (date) => {
  const target = date || currentDate.value
  if (target) fetchFund8(target, true)
}

const handleSidebarSelect = (payload) => {
  selection.value = {
    date: payload?.date || '',
    name: payload?.name || '',
    yybCode: payload?.yybCode || '',
    onlyExit: Boolean(payload?.onlyExit)
  }
  if (payload?.date && payload.date !== currentDate.value) {
    currentDate.value = payload.date
    fetchFund8(payload.date)
  }
}
</script>

<style scoped>
.hot-money-lhb-page {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  box-sizing: border-box;
  padding: 16px;
  gap: 12px;
}

.fund8-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 16px;
  padding: 10px 16px;
  border-radius: 8px;
  background-color: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  box-shadow: var(--dash-panel-shadow, none);
  flex-shrink: 0;
}

.fund8-bar-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.fund8-bar-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  white-space: nowrap;
}

.fund8-pills {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.fund8-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 4px;
  font-family: var(--font-family-sans);
  font-size: 12px;
  line-height: 1.4;
  cursor: pointer;
  color: var(--st-color);
  background: color-mix(in srgb, var(--st-color) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--st-color) 32%, transparent);
  transition: all 0.2s ease;
}

.fund8-pill:hover {
  background: color-mix(in srgb, var(--st-color) 20%, transparent);
  border-color: var(--st-color);
}

.fund8-pill.is-active {
  color: #ffffff;
  background: var(--st-color);
  border-color: var(--st-color);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--st-color) 35%, transparent);
}

.fund8-pill.is-zero:not(.is-active) {
  opacity: 0.6;
}

.pill-label {
  font-weight: 600;
}

.pill-count {
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.clear-filter-btn {
  margin-left: 2px;
  font-size: 12px;
}

.fund8-bar-meta {
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  font-variant-numeric: tabular-nums;
}

.content-wrapper {
  display: flex;
  flex: 1;
  min-height: 0;
  width: 100%;
  gap: 16px;
}

.sidebar-wrapper {
  width: 310px;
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
