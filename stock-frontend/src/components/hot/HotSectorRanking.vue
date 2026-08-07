<template>
  <div class="hot-sector-ranking" v-loading="loading">
    <div v-if="!dataList || dataList.length === 0" class="empty-state">
      <el-empty description="该日期暂无热门板块数据" />
    </div>
    <div v-else class="sector-list">
      <div class="sector-item" v-for="(item, index) in dataList" :key="index">
        <div class="item-main">
          
          <div class="item-left">
            <div class="rank-box" :class="{ 'top-3': item.rank <= 3 }">{{ item.rank }}</div>
            <div class="sector-info" @click="goToSectorDetail(item)" style="cursor: pointer;">
              <span class="sector-name">{{ item.name }}</span>
              <div class="tags-row">
                <span 
                  class="tag" 
                  v-for="(tag, tIdx) in item.tags" 
                  :key="tIdx"
                  :class="{ 'tag-red': tag.includes('上') || tag.includes('涨') }"
                >
                  {{ tag }}
                </span>
              </div>
            </div>
          </div>

          <div class="item-middle">
            <span class="etf-info" v-if="item.etf_info">
              <span class="etf-name">{{ item.etf_info.split(' ')[0] }}</span>
              <span class="etf-change" :class="getChangeClass(item.etf_info.split(' ')[1])">
                {{ item.etf_info.split(' ')[1] }}
              </span>
            </span>
          </div>

          <div class="item-right">
            <span class="change-rate" :class="getChangeClass(item.change_rate)">{{ item.change_rate }}</span>
            <span class="heat-value">{{ item.heat }} <el-icon><ArrowRight /></el-icon></span>
          </div>

        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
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

const fetchHotSectors = async () => {
  loading.value = true
  try {
    const params = { limit: 20 }
    if (props.date) {
      params.date = props.date
    }
    const res = await request.get('/api/v1/hot/ths/sectors', {
      params
    })
    if (res && res.success) {
      dataList.value = res.data.map(item => {
        return {
          rank: item.rank,
          name: item.name,
          code: item.code,
          tags: item.tags || [],
          etf_info: item.etf_info,
          change_rate: formatChangeRate(item.change_rate),
          heat: item.heat ? `${item.heat}万热度` : ''
        }
      })
    } else {
      ElMessage.error(res?.message || '获取同花顺热门板块失败')
    }
  } catch (error) {
    console.error('Fetch error:', error)
    ElMessage.error('获取同花顺热门板块失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchHotSectors()
})

const goToSectorDetail = (item) => {
  if (!item.code) return
  const codeStr = String(item.code).trim()
  // 同花顺的行业代码一般以 881 或 885 开头，对应的路径是 thshy
  // 概念代码（如 30xxxx）对应的路径是 gn
  const path = (codeStr.startsWith('881') || codeStr.startsWith('885')) ? 'thshy' : 'gn'
  const targetUrl = `https://q.10jqka.com.cn/${path}/detail/code/${codeStr}/`
  window.open(targetUrl, '_blank')
}

watch(() => props.date, () => {
  fetchHotSectors()
})

defineExpose({
  fetchHotSectors
})
</script>

<style scoped>
.hot-sector-ranking {
  border-radius: 8px;
  padding: 5px 20px 20px 20px;
}

.sector-list {
  display: flex;
  flex-direction: column;
}

.sector-item {
  padding: 16px 0;
  border-bottom: 1px dashed var(--border-color-lighter);
}

.sector-item:last-child {
  border-bottom: none;
}

.item-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.item-left {
  display: flex;
  align-items: center;
  flex: 1.5;
  min-width: 200px;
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
}

.rank-box.top-3 {
  background-color: #f56c6c;
  color: #fff;
}

.sector-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.sector-name {
  font-size: 16px;
  font-weight: bold;
  color: var(--text-primary);
  min-width: 90px;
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
  transform: scale(0.9);
}

.tag-red {
  color: #f56c6c;
  border-color: rgba(245, 108, 108, 0.3);
  background-color: rgba(245, 108, 108, 0.05);
}

.item-middle {
  flex: 1;
  display: flex;
  justify-content: flex-start;
}

.etf-info {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--fill-color-light);
  padding: 2px 8px;
  border-radius: 2px;
  font-size: 13px;
}

.etf-name {
  color: var(--text-regular);
}

.etf-change {
  font-weight: bold;
}

.item-right {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 150px;
  justify-content: flex-end;
  gap: 20px;
}

.change-rate {
  font-size: 18px;
  font-weight: bold;
}

.heat-value {
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 2px;
  width: 90px;
  justify-content: flex-end;
  cursor: pointer;
}

.is-up {
  color: #f56c6c;
}

.is-down {
  color: #67c23a;
}
</style>
