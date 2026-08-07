<template>
  <div class="hot-stock-ranking">
    <div class="list-header">
      <span class="header-title">同花顺用户最关注的股票</span>
      <div class="header-time">
        <span class="time-btn" :class="{ active: activeType === 'hour' }" @click="switchType('hour')">1小时</span>
        <span class="time-btn" :class="{ active: activeType === 'day' }" @click="switchType('day')">24小时</span>
      </div>
    </div>
    
    <div v-if="!dataList || dataList.length === 0" class="empty-state">
      <el-empty description="该日期暂无热股数据" />
    </div>
    <div v-else class="stock-list" v-loading="loading">
      <div class="stock-item" v-for="(item, index) in dataList" :key="index">
        <div class="item-main">
          <div class="item-left">
            <div class="rank-box" :class="{ 'top-3': item.rank <= 3 }">{{ item.rank }}</div>
            <div class="stock-info">
              <div class="name-row" @click="goToHotDetail(item)" style="cursor: pointer;">
                <span class="stock-name">{{ item.name }}</span>
                <span class="change-rate" :class="getChangeClass(item.change_rate)">{{ item.change_rate }}</span>
                <span class="heat-value">{{ item.heat }} <el-icon><ArrowRight /></el-icon></span>
              </div>
              <div class="tags-row">
                <span 
                  class="tag" 
                  v-for="(tag, tIdx) in item.tags" 
                  :key="tIdx"
                  :class="{ 'tag-red': tag.includes('板') || tag.includes('涨停') || tag.includes('涨') }"
                >
                  <el-icon v-if="tag.includes('涨停')"><Opportunity /></el-icon>
                  {{ tag }}
                </span>
              </div>
            </div>
          </div>
        </div>
        
        <div class="item-reason" v-if="item.reason" :title="item.reason">
          {{ item.reason }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { ArrowRight, Opportunity } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const props = defineProps({
  date: {
    type: String,
    default: ''
  }
})
import request from '@/utils/request'

const loading = ref(false)
const dataList = ref([])
const activeType = ref('hour')

const getChangeClass = (val) => {
  if (!val) return ''
  const strVal = String(val)
  if (strVal.startsWith('+')) return 'is-up'
  if (strVal.startsWith('-')) return 'is-down'
  return ''
}

const formatChangeRate = (val) => {
  if (val === undefined || val === null) return ''
  const num = parseFloat(val)
  if (num > 0) return `+${num.toFixed(2)}%`
  return `${num.toFixed(2)}%`
}

const fetchHotStocks = async () => {
  loading.value = true
  try {
    const params = { type: activeType.value, limit: 50 }
    if (props.date) {
      params.date = props.date
    }
    const res = await request.get('/api/v1/hot/ths/stocks', {
      params
    })
    if (res && res.success) {
      dataList.value = res.data.map(item => {
        return {
          rank: item.rank,
          name: item.name,
          code: item.code, // include code for jumping
          tags: item.tags || [],
          reason: item.reason,
          change_rate: formatChangeRate(item.change_rate),
          heat: item.heat ? `${item.heat}万热度` : ''
        }
      })
    } else {
      ElMessage.error(res?.message || '获取同花顺热点股票失败')
    }
  } catch (error) {
    console.error('Fetch error:', error)
    ElMessage.error('获取同花顺热点股票失败')
  } finally {
    loading.value = false
  }
}

const getMarketCode = (code) => {
  if (!code) return 33
  // 60开头的主板，688开头的科创板
  if (code.startsWith('60') || code.startsWith('688')) return 17
  // 00开头的深市主板，30开头的创业板
  if (code.startsWith('00') || code.startsWith('30')) return 33
  // 8开头、4开头、83/43等为北交所/新三板等
  if (code.startsWith('8') || code.startsWith('4') || code.startsWith('83') || code.startsWith('43')) return 151
  return 33 // 默认深市
}

const goToHotDetail = (item) => {
  if (!item.name || !item.code) return
  const marketCode = getMarketCode(item.code)
  const encodedName = encodeURIComponent(item.name)
  const targetUrl = `https://ms.10jqka.com.cn/thsHotDetail/?name=${encodedName}&code=${item.code}&marketCode=${marketCode}`
  window.open(targetUrl, '_blank')
}

const switchType = (type) => {
  if (activeType.value === type) return
  activeType.value = type
  fetchHotStocks()
}

onMounted(() => {
  fetchHotStocks()
})

watch(() => props.date, () => {
  fetchHotStocks()
})

defineExpose({
  fetchHotStocks
})
</script>

<style scoped>
.hot-stock-ranking {
  border-radius: 8px;
  padding: 15px 20px;
}

.list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.header-title {
  font-size: 14px;
  color: var(--text-secondary);
}

.header-time {
  display: flex;
  gap: 15px;
  font-size: 13px;
}

.time-btn {
  cursor: pointer;
  color: var(--text-secondary);
}

.time-btn.active {
  font-weight: bold;
  color: var(--text-primary);
}

.stock-list {
  display: flex;
  flex-direction: column;
}

.stock-item {
  padding: 16px 0;
  border-bottom: 1px dashed var(--border-color-lighter);
}

.stock-item:last-child {
  border-bottom: none;
}

.item-main {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 8px;
}

.item-left {
  display: flex;
  width: 100%;
}

.rank-box {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: var(--fill-color-light);
  color: var(--text-regular);
  font-size: 14px;
  font-weight: bold;
  border-radius: 4px;
  margin-right: 12px;
  margin-top: 2px;
}

.rank-box.top-3 {
  background-color: #f56c6c;
  color: #fff;
}

.stock-info {
  flex: 1;
}

.name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.stock-name {
  font-size: 18px;
  font-weight: bold;
  color: var(--text-primary);
  width: 150px;
}

.change-rate {
  font-size: 18px;
  font-weight: bold;
  flex: 1;
  text-align: center;
}

.heat-value {
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 2px;
  cursor: pointer;
}

.is-up {
  color: #f56c6c;
}

.is-down {
  color: #67c23a;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag {
  font-size: 12px;
  padding: 1px 6px;
  border: 1px solid var(--border-color);
  color: var(--text-regular);
  border-radius: 2px;
  display: flex;
  align-items: center;
  gap: 2px;
}

.tag-red {
  color: #f56c6c;
  border-color: #f56c6c;
  background-color: rgba(245, 108, 108, 0.05);
}

.item-reason {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
  margin-top: 8px;
  padding-left: 36px;
  text-align: justify;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
