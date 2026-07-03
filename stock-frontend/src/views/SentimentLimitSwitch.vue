<template>
  <div class="sentiment-limit-switch-page custom-container">
    <!-- Top Configuration Panel -->
    <div class="top-panel filter-card" ref="filterCardRef">
      <div class="filter-row">
        <div class="filter-item">
          <span class="label text-muted">截止交易日</span>
          <el-date-picker
            v-model="endDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="w-130"
            @change="fetchData"
          />
        </div>
        
        <div class="filter-item">
          <span class="label text-muted">交易日数量</span>
          <el-select v-model="days" class="w-100" @change="fetchData">
            <el-option label="10日" value="10" />
            <el-option label="20日" value="20" />
            <el-option label="30日" value="30" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="label text-muted">地叠线系数 Top N</span>
          <el-select v-model="topN" class="w-100" @change="fetchData">
            <el-option label="TOP3" value="3" />
            <el-option label="TOP5" value="5" />
            <el-option label="TOP10" value="10" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="label text-muted">Top 原因统计窗口</span>
          <el-select v-model="window" class="w-100" @change="fetchData">
            <el-option label="1天" value="1" />
            <el-option label="3天" value="3" />
            <el-option label="5天" value="5" />
          </el-select>
        </div>

        <el-button type="primary" @click="fetchData" class="refresh-btn">
          <el-icon class="mr-1"><Refresh /></el-icon> 刷新
        </el-button>
      </div>

      <div class="info-alert mt-4">
        <el-alert type="info" :closable="false" :show-icon="false" class="custom-alert">
          <div class="text-sm alert-body">
            <span class="text-muted">(K=当前区间未尾连续K个交易日，用于排名 Top N 涨停原因；与地叠线默认一致，未开启随末日平移)</span><br/>
            区间内两日创出新高日 90日；地叠 Top 取未 10日排名前 12 个涨停原因。昨日涨停今均不含前一首板(仅前一日连板>=2的涨停榜当日涨跌幅)；一进二/二进三：昨日首板->今日二板，昨日二板->今日三板(按连板字殿) 占昨日对应梯度比例。非投资建议。
          </div>
        </el-alert>
      </div>
    </div>

    <!-- Charts and Tables -->
    <div v-loading="loading">
      
      <!-- Chart 1: 市场情绪与涨跌停结构 -->
      <div class="chart-card mt-4">
        <div class="card-header">
          <div class="title font-bold">市场情绪与涨跌停结构</div>
        </div>
        <div class="chart-wrapper" style="height: 400px;">
          <LimitUpStructureChart :data="apiData.structure" />
        </div>
      </div>

      <!-- Chart 2: 昨日涨停今日表现 & 连板晋级率 -->
      <div class="chart-card mt-4">
        <div class="card-header">
          <div class="title font-bold">昨日涨停今日表现 & 连板晋级率</div>
          <div class="subtitle text-muted text-xs ml-2">系统：前一日连板>=2(不含前一首板)在当日的日K平均涨跌幅；青/橙线：昨日首板->今日二板，昨日二板->今日三板占比。区间首日无对应日。</div>
          <div class="flex-spacer"></div>
        </div>
        <div class="chart-wrapper" style="height: 350px;">
          <LimitUpPromotionChart :data="apiData.promotion" />
        </div>
      </div>

      <!-- Chart 3: 涨停原因维度涨停家数 -->
      <div class="chart-card mt-4">
        <div class="card-header">
          <div class="title font-bold">涨停原因维度涨停家数 <span class="text-muted text-xs font-normal">（区间末 {{ window }}日排名 · Top 12 · 末交易日 {{ endDate }}）</span></div>
        </div>
        <div class="chart-wrapper" style="height: 350px;">
          <LimitUpReasonCountChart :data="apiData.reasonCount" />
        </div>
      </div>

      <!-- Chart 4: 涨停原因成交额占比（堆叠 %） -->
      <div class="chart-card mt-4">
        <div class="card-header">
          <div class="title font-bold">涨停原因成交额占比（堆叠 %） <span class="text-muted text-xs font-normal">占比为近似：单股量=流通市值x换手率/100，分母为当日全部涨停股该量之和，仅看题材间相对强弱；在合计过亿仪在真实成交额刻时刻展示</span></div>
        </div>
        <div class="chart-wrapper" style="height: 350px;">
          <LimitUpReasonRatioChart :data="apiData.reasonRatio" />
        </div>
      </div>

      <!-- Chart 5: 龙虎榜净额与机构净额偏向 -->
      <div class="chart-card mt-4">
        <div class="card-header">
          <div class="title font-bold">龙虎榜净额与机构净额偏向 <span class="text-muted text-xs font-normal">(柱状按涨停原因归因；紫线为机构净额偏向：优先席位类型/买卖方性质等字段)</span></div>
          <div class="flex-spacer"></div>
        </div>
        <div class="chart-wrapper" style="height: 350px;">
          <DragonTigerBiasChart :data="apiData.dragonTiger" />
        </div>
      </div>

      <!-- Table 6: 切换节点列表 -->
      <div class="chart-card mt-4 mb-4">
        <div class="card-header border-bottom mb-2 pb-2">
          <div class="title font-bold">切换节点列表 <span class="text-muted text-xs font-normal">(展开看具体题材与指标)</span></div>
        </div>
        <SwitchingNodeList :data="apiData.switchingNodes" />
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getLimitSwitchData } from '@/api/sentimentLimitSwitch'

import LimitUpStructureChart from '@/components/sentiment/LimitUpStructureChart.vue'
import LimitUpPromotionChart from '@/components/sentiment/LimitUpPromotionChart.vue'
import LimitUpReasonCountChart from '@/components/sentiment/LimitUpReasonCountChart.vue'
import LimitUpReasonRatioChart from '@/components/sentiment/LimitUpReasonRatioChart.vue'
import DragonTigerBiasChart from '@/components/sentiment/DragonTigerBiasChart.vue'
import SwitchingNodeList from '@/components/sentiment/SwitchingNodeList.vue'

const today = new Date()
const endDate = ref(`${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`)
const days = ref('30')
const topN = ref('5')
const window = ref('1')

const loading = ref(false)
const apiData = ref({
  structure: {},
  promotion: {},
  reasonCount: {},
  reasonRatio: {},
  dragonTiger: {},
  switchingNodes: []
})

const fetchData = async () => {
  loading.value = true
  try {
    const params = {
      endDate: endDate.value,
      days: parseInt(days.value),
      topN: parseInt(topN.value),
      window: parseInt(window.value)
    }
    const res = await getLimitSwitchData(params)
    if (res.code === 200) {
      apiData.value = res.data
    }
  } catch (error) {
    console.error('Failed to fetch Limit Switch Data:', error)
  } finally {
    loading.value = false
  }
}

const filterCardRef = ref(null)
const isFilterFixed = ref(false)
const filterTop = ref(0)
const filterWidth = ref('auto')
let scrollContainer = null

// ── 筛选栏固顶：监听父级滚动容器的滚动 ──
const onScroll = () => {
  if (!filterCardRef.value || !scrollContainer) return
  const card = filterCardRef.value
  const containerRect = scrollContainer.getBoundingClientRect()
  if (containerRect.top < 0) {
    if (!isFilterFixed.value) {
      isFilterFixed.value = true
      filterTop.value = containerRect.top + 4 // 与容器顶部保持 4px
      filterWidth.value = scrollContainer.clientWidth - 32 + 'px' // 减去 padding
      // 填充占位元素，防止内容跳变
      card.style.width = card.offsetWidth + 'px'
    }
    card.style.position = 'fixed'
    card.style.top = filterTop.value + 'px'
    card.style.width = filterWidth.value
    card.style.zIndex = '999'
  } else {
    if (isFilterFixed.value) {
      isFilterFixed.value = false
      card.style.position = ''
      card.style.top = ''
      card.style.width = ''
      card.style.zIndex = ''
    }
  }
}

onMounted(() => {
  fetchData()
  // 定位到父级滚动容器 .layout-content
  scrollContainer = filterCardRef.value?.closest('.layout-content') || null
  if (scrollContainer) {
    scrollContainer.addEventListener('scroll', onScroll, { passive: true })
  }
})

onBeforeUnmount(() => {
  if (scrollContainer) {
    scrollContainer.removeEventListener('scroll', onScroll)
  }
})
</script>

<style scoped lang="scss">
.sentiment-limit-switch-page {
  padding: 16px;
  background-color: var(--page-bg-color);
  min-height: 100vh;
}

.filter-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
  transition: box-shadow 0.2s;

  &.is-fixed {
    box-shadow: 0 4px 16px rgba(0,0,0,0.1);
    border-bottom: 1px solid var(--border-color-lighter);
  }

  .filter-row {
    display: flex;
    align-items: center;
    gap: 16px;
    flex-wrap: wrap;
  }

  .filter-item {
    display: flex;
    align-items: center;
    background-color: var(--dash-tab-bg);
    border: 1px solid var(--border-color-lighter);
    padding: 4px 12px;
    border-radius: 4px;

    .label {
      margin-right: 8px;
      font-size: 14px;
      color: var(--text-color-regular);
    }
  }

  .refresh-btn {
    margin-left: 16px;
  }
}

.chart-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);

  .card-header {
    display: flex;
    align-items: baseline;
    margin-bottom: 12px;
    flex-wrap: wrap;
    gap: 4px;
    
    &.border-bottom {
      border-bottom: 1px solid var(--border-color-lighter);
    }

    .title {
      font-size: 16px;
      color: var(--text-color-primary);
    }
  }

  .chart-wrapper {
    width: 100%;
    min-height: 300px;
  }
}

.custom-alert {
  background-color: var(--dash-box-bg) !important;
  border: 1px solid var(--border-color-lighter) !important;
}

.custom-alert :deep(.el-alert__content) {
  color: var(--text-color-regular);
  padding: 0;
}

.alert-body {
  color: var(--text-color-regular);
  line-height: 1.6;
}

.w-130 { width: 130px; }
.w-100 { width: 100px; }
.mt-4 { margin-top: 16px; }
.mb-4 { margin-bottom: 16px; }
.mb-2 { margin-bottom: 8px; }
.pb-2 { padding-bottom: 8px; }
.mr-1 { margin-right: 4px; }
.ml-2 { margin-left: 8px; }
.text-muted { color: var(--text-color-secondary); }
.text-red { color: #f56c6c; }
.text-sm { font-size: 13px; line-height: 1.5; color: var(--text-color-regular); }
.text-xs { font-size: 12px; }
.font-bold { font-weight: bold; color: var(--text-color-primary); }
.font-normal { font-weight: normal; }
.flex-spacer { flex: 1; }
</style>
