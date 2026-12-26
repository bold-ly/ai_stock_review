<template>
  <div class="sidebar-container">
    <div class="sidebar-header">
      <div class="date-refresh-row">
        <el-date-picker
          v-model="queryDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker date-picker-small"
          :clearable="false"
        />
        <el-button @click="handleRefresh" plain class="refresh-btn">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
      <div class="search-row">
        <el-input
          v-model="keyword"
          placeholder="搜索游资名称..."
          clearable
          class="search-input"
        >
          <template #suffix>
            <el-icon class="el-input__icon"><Search /></el-icon>
          </template>
        </el-input>
      </div>
      <div v-if="activeStateFilter" class="filter-hint">
        <span>筛选：<b>{{ stateMetaMap[activeStateFilter]?.label || activeStateFilter }}</b></span>
        <span class="filter-count">{{ filteredList.length }} 个席位</span>
      </div>
    </div>

    <div class="list-container" v-loading="loading">
      <div
        v-for="item in filteredList"
        :key="item.yybCode || item.id"
        class="list-item"
        :class="{ 'is-active': activeKey === (item.yybCode || item.name), 'is-exit-only': item.onlyExit }"
        @click="handleSelect(item)"
      >
        <div class="item-top">
          <span class="item-name" :title="item.name">{{ item.name }}</span>
          <span
            class="item-net"
            :class="item.onlyExit ? 'is-muted' : (String(item.netBuy).startsWith('-') ? 'is-negative' : 'is-positive')"
          >
            {{ item.onlyExit ? '未上榜' : item.netBuy }}
          </span>
        </div>
        <div class="item-bottom">
          <span v-if="!item.onlyExit" class="item-detail">买入 {{ item.buyAmount }} 卖出 {{ item.sellAmount }}</span>
          <span v-else class="item-detail is-muted">前日净买 · 今日无记录</span>
          <span
            v-if="item.seatStateLabel"
            class="seat-state-badge"
            :style="{ '--st-color': item.seatStateColor }"
          >
            {{ item.seatStateLabel }}
          </span>
        </div>
        <div v-if="item.deltaText" class="item-delta-row">
          <span class="delta-label">较前日</span>
          <span class="delta-val" :class="item.deltaClass">{{ item.deltaText }}</span>
          <span
            v-if="activeStateFilter && item.matchedStateCount > 0"
            class="matched-chip"
            :style="{ '--st-color': stateMetaMap[activeStateFilter]?.color }"
          >
            {{ stateMetaMap[activeStateFilter]?.label }} {{ item.matchedStateCount }} 股
          </span>
        </div>
      </div>
      <div v-if="filteredList.length === 0 && !loading" class="empty-text">
        {{ activeStateFilter ? '当前筛选状态下暂无席位' : '暂无游资数据' }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { Refresh, Search } from '@element-plus/icons-vue'
import { getHotMoneyList } from '@/api/hotMoney'
import { ATTACK_STATES, RETREAT_STATES } from '@/api/marketAnalysis'
import { getLhbLatestDate } from '@/utils/dateDefaults'

const props = defineProps({
  fund8Data: {
    type: Object,
    default: null
  },
  activeStateFilter: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['select', 'trial', 'date-change', 'refresh'])

const stateMetaMap = Object.fromEntries(
  [...ATTACK_STATES, ...RETREAT_STATES].map((s) => [s.key, s])
)

const queryDate = ref(getLhbLatestDate())
const keyword = ref('')
const listData = ref([])
const activeKey = ref('')
const loading = ref(false)

const formatYuanDelta = (val) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return ''
  const num = Number(val)
  const sign = num > 0 ? '+' : num < 0 ? '-' : ''
  const abs = Math.abs(num)
  if (abs >= 1e8) return `${sign}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e7) return `${sign}${(abs / 1e7).toFixed(2)}千万`
  if (abs >= 1e4) return `${sign}${(abs / 1e4).toFixed(0)}万`
  return `${sign}${abs.toFixed(0)}元`
}

const mergedList = computed(() => {
  const seatsMap = props.fund8Data?.seats || {}
  const seenCodes = new Set()
  const items = listData.value.map((item) => {
    const code = String(item.yybCode || '')
    if (code) seenCodes.add(code)
    const f8 = code ? seatsMap[code] : null
    const stKey = f8?.seatState || ''
    const stMeta = stKey ? stateMetaMap[stKey] : null
    const deltaVal = f8?.delta
    const deltaClass = deltaVal > 0 ? 'is-positive' : (deltaVal < 0 ? 'is-negative' : 'is-muted')
    const matchedStateCount = props.activeStateFilter ? Number(f8?.stateCounts?.[props.activeStateFilter] || 0) : 0
    return {
      ...item,
      onlyExit: false,
      seatState: stKey,
      seatStateLabel: f8?.seatStateLabel || stMeta?.label || '',
      seatStateColor: stMeta?.color || '#64748b',
      deltaVal,
      deltaText: props.fund8Data?.hasData && f8 ? formatYuanDelta(deltaVal) : '',
      deltaClass,
      stateCounts: f8?.stateCounts || {},
      matchedStateCount
    }
  })

  // 合并「今日无记录但昨日净买入」的离场席位
  if (props.fund8Data?.hasData) {
    const exitSeats = Object.values(seatsMap)
      .filter((s) => s.onlyExit && !seenCodes.has(String(s.yybCode)))
      .sort((a, b) => Math.abs(Number(b.delta || 0)) - Math.abs(Number(a.delta || 0)))
    for (const s of exitSeats) {
      const stMeta = stateMetaMap.exit
      const matchedStateCount = props.activeStateFilter ? Number(s.stateCounts?.[props.activeStateFilter] || 0) : 0
      items.push({
        id: `exit_${s.yybCode}`,
        yybCode: String(s.yybCode),
        name: s.yybName || String(s.yybCode),
        netBuy: '0.00',
        buyAmount: '0.00',
        sellAmount: '0.00',
        onlyExit: true,
        seatState: 'exit',
        seatStateLabel: stMeta?.label || '离场',
        seatStateColor: stMeta?.color || '#64748b',
        deltaVal: s.delta,
        deltaText: formatYuanDelta(s.delta),
        deltaClass: 'is-negative',
        stateCounts: s.stateCounts || {},
        matchedStateCount
      })
    }
  }

  return items
})

const filteredList = computed(() => {
  const kw = keyword.value.trim()
  return mergedList.value.filter((item) => {
    if (kw && !item.name.includes(kw)) return false
    if (props.activeStateFilter) {
      return Number(item.stateCounts?.[props.activeStateFilter] || 0) > 0
    }
    return true
  })
})

const handleSelect = (item) => {
  activeKey.value = item.yybCode || item.name
  emit('select', {
    date: queryDate.value,
    name: item.name,
    yybCode: item.yybCode,
    onlyExit: Boolean(item.onlyExit)
  })
}

const fetchList = async () => {
  loading.value = true
  try {
    const res = await getHotMoneyList({ date: queryDate.value })
    if (res.success) {
      emit('trial', !!res.is_trial)
      listData.value = res.data || []
      if (filteredList.value.length > 0 && !activeKey.value) {
        handleSelect(filteredList.value[0])
      }
    }
  } catch (error) {
    console.error('Failed to fetch hot money list', error)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => {
  fetchList()
  emit('refresh', queryDate.value)
  if (activeKey.value) {
    const activeItem = mergedList.value.find((item) => (item.yybCode || item.name) === activeKey.value)
    if (activeItem) {
      handleSelect(activeItem)
    }
  }
}

// 筛选条件变化后，如果当前选中席位不在结果内，自动切换到首项
watch([() => props.activeStateFilter, keyword], () => {
  const visible = filteredList.value
  if (visible.length === 0) return
  if (!visible.some((item) => (item.yybCode || item.name) === activeKey.value)) {
    handleSelect(visible[0])
  }
})

watch(queryDate, (val) => {
  activeKey.value = ''
  emit('date-change', val)
  fetchList()
})

onMounted(() => {
  emit('date-change', queryDate.value)
  fetchList()
})
</script>

<style scoped>
.sidebar-container {
  display: flex;
  flex-direction: column;
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  right: 0;
  background-color: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  border-radius: 8px;
  box-shadow: var(--dash-panel-shadow, 0 4px 20px rgba(0, 0, 0, 0.25));
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid var(--border-color-light, var(--el-border-color-lighter));
}

.date-refresh-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.date-picker-small {
  flex: 1;
}

.refresh-btn {
  padding: 8px 12px;
}

.search-input {
  width: 100%;
}

.filter-hint {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}

.filter-count {
  font-variant-numeric: tabular-nums;
}

.list-container {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.list-container::-webkit-scrollbar {
  width: 4px;
}
.list-container::-webkit-scrollbar-thumb {
  background: var(--border-color-base, rgba(56, 189, 248, 0.2));
  border-radius: 2px;
}

.list-item {
  padding: 10px 14px;
  cursor: pointer;
  border-bottom: 1px solid var(--border-color-lighter, var(--el-border-color-extra-light));
  border-left: 3px solid transparent;
  transition: all 0.2s;
  background: transparent;
}

.list-item:hover {
  background-color: var(--el-fill-color-light, rgba(0, 240, 255, 0.05));
}

.list-item.is-active {
  background: color-mix(in srgb, var(--el-color-primary, #00f0ff) 12%, transparent);
  border-left-color: var(--el-color-primary, #00f0ff);
}

.list-item.is-exit-only:not(.is-active) {
  opacity: 0.82;
}

.item-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 5px;
  font-size: 13px;
  font-weight: 600;
}

.item-name {
  color: var(--text-color-primary, var(--el-text-color-primary));
  line-height: 1.35;
  word-break: break-all;
}

.list-item.is-active .item-name {
  color: var(--el-color-primary, #00f0ff);
}

.item-net {
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.is-positive {
  color: var(--color-rise, #ff3358);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.is-negative {
  color: var(--color-fall, #00e676);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.is-muted {
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  font-weight: 500;
}

.item-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.seat-state-badge {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 3px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--st-color);
  background: color-mix(in srgb, var(--st-color) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--st-color) 35%, transparent);
}

.item-delta-row {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.delta-label {
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}

.delta-val {
  font-weight: 600;
}

.matched-chip {
  margin-left: auto;
  padding: 0 5px;
  border-radius: 3px;
  font-size: 12px;
  color: var(--st-color);
  background: color-mix(in srgb, var(--st-color) 12%, transparent);
}

.empty-text {
  padding: 36px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}
</style>
