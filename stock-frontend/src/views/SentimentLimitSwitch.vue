<template>
  <div class="sentiment-limit-switch-page">
    <!-- 顶部筛选栏 -->
    <div class="page-header top-panel filter-card" ref="filterCardRef">
      <div class="filter-row">
        <div class="filter-item">
          <span class="filter-label">截止交易日</span>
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
          <span class="filter-label">交易日数量</span>
          <el-select v-model="days" class="w-100 days-select filter-days-select" @change="fetchData">
            <el-option label="10日" value="10" />
            <el-option label="15日" value="15" />
            <el-option label="20日" value="20" />
            <el-option label="30日" value="30" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="filter-label">地叠线系数 Top N</span>
          <el-select v-model="topN" class="w-100" @change="fetchData">
            <el-option label="TOP3" value="3" />
            <el-option label="TOP5" value="5" />
            <el-option label="TOP10" value="10" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="filter-label">Top 原因统计窗口</span>
          <el-select v-model="window" class="w-100" @change="fetchData">
            <el-option label="1天" value="1" />
            <el-option label="3天" value="3" />
            <el-option label="5天" value="5" />
          </el-select>
        </div>

        <el-button type="primary" :loading="loading" @click="() => fetchData(false)" class="refresh-btn">
          <el-icon class="mr-1"><Refresh /></el-icon> 刷新
        </el-button>
      </div>

      <div class="info-alert">
        <el-alert type="info" :closable="false" :show-icon="false" class="custom-alert">
          <div class="alert-body">
            <span class="alert-muted">(K=当前区间未尾连续K个交易日，用于排名 Top N 涨停原因；与地叠线默认一致，未开启随末日平移)</span><br/>
            区间内两日创出新高日 90日；地叠 Top 取未 10日排名前 12 个涨停原因。昨日涨停今均不含前一首板(仅前一日连板>=2的涨停榜当日涨跌幅)；一进二/二进三：昨日首板->今日二板，昨日二板->今日三板(按连板字殿) 占昨日对应梯度比例。非投资建议。
          </div>
        </el-alert>
      </div>
    </div>

    <!-- 图表与表格 -->
    <div class="charts-stack" v-loading="loading">

      <div class="data-panel chart-card">
        <div class="panel-header card-header">
          <div class="panel-title">市场情绪与涨跌停结构</div>
        </div>
        <div class="chart-wrapper chart-box">
          <LimitUpStructureChart :data="apiData.structure" />
        </div>
      </div>

      <div class="data-panel chart-card">
        <div class="panel-header card-header">
          <div class="panel-title">昨日涨停今日表现 & 连板晋级率</div>
          <div class="panel-desc">系统：前一日连板>=2(不含前一首板)在当日的日K平均涨跌幅；青/橙线：昨日首板->今日二板，昨日二板->今日三板占比。区间首日无对应日。</div>
        </div>
        <div class="chart-wrapper chart-box chart-box--sm">
          <LimitUpPromotionChart :data="apiData.promotion" />
        </div>
      </div>

      <div class="data-panel chart-card">
        <div class="panel-header card-header">
          <div class="panel-title">
            涨停原因维度涨停家数
            <span class="panel-desc inline">（区间末 {{ window }}日排名 · Top 12 · 末交易日 {{ endDate }}）</span>
          </div>
        </div>
        <div class="chart-wrapper chart-box chart-box--sm">
          <LimitUpReasonCountChart :data="apiData.reasonCount" />
        </div>
      </div>

      <div class="data-panel chart-card">
        <div class="panel-header card-header">
          <div class="panel-title">
            涨停原因成交额占比（堆叠 %）
            <span class="panel-desc inline">占比为近似：单股量=流通市值x换手率/100，分母为当日全部涨停股该量之和，仅看题材间相对强弱；在合计过亿仪在真实成交额刻时刻展示</span>
          </div>
        </div>
        <div class="chart-wrapper chart-box chart-box--sm">
          <LimitUpReasonRatioChart :data="apiData.reasonRatio" />
        </div>
      </div>

      <div class="data-panel chart-card">
        <div class="panel-header card-header">
          <div class="panel-title">
            龙虎榜净额与机构净额偏向
            <span class="panel-desc inline">(柱状按涨停原因归因；紫线为机构净额偏向：优先席位类型/买卖方性质等字段)</span>
          </div>
        </div>
        <div class="chart-wrapper chart-box chart-box--sm">
          <DragonTigerBiasChart :data="apiData.dragonTiger" />
        </div>
      </div>

      <div class="data-panel chart-card">
        <div class="panel-header card-header panel-header--table">
          <div class="panel-title">
            切换节点列表
            <span class="panel-desc inline">(展开看具体题材与指标)</span>
          </div>
        </div>
        <div class="table-box">
          <SwitchingNodeList :data="apiData.switchingNodes" />
        </div>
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
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const endDate = ref(getLatestDate())
const days = ref(String(DEFAULT_QUERY_DAYS))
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

const fetchData = async (silent = false) => {
  if (!silent) {
    loading.value = true
  }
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
    if (!silent) {
      loading.value = false
    }
  }
}

// 接入全局自动刷新调度器 (受顶栏统一控制)
useAutoRefresh('SentimentLimitSwitch', fetchData)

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
  fetchData(false)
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
  padding: 20px;
  background-color: var(--page-bg-color);
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-header.filter-card {
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  padding: 18px 22px;
  border-radius: 10px;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
  transition: box-shadow 0.2s;

  .filter-row {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
  }

  .filter-item {
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--dash-box-bg);
    border: 2px solid var(--dash-grid-border);
    padding: 6px 14px;
    border-radius: 8px;
    min-height: 44px;
  }

  .filter-label {
    font-size: var(--dash-content-sm);
    font-weight: 600;
    color: var(--dash-text-label);
    white-space: nowrap;
  }

  .refresh-btn {
    height: 42px;
    border-radius: 8px;
    font-weight: 700;
    font-size: var(--dash-content);
    padding: 0 22px;
  }
}

.info-alert {
  margin-top: 14px;
}

.custom-alert {
  background-color: var(--dash-box-bg) !important;
  border: 2px solid var(--dash-grid-border) !important;
  border-radius: 8px !important;
}

.custom-alert :deep(.el-alert__content) {
  padding: 0;
}

.alert-body {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  line-height: 1.7;
}

.alert-muted {
  color: var(--dash-text-label);
}

.charts-stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.data-panel.chart-card {
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 10px;
  padding: 0;
  overflow: hidden;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
}

.panel-header {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 10px;
  padding: 18px 22px 14px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-header--table {
  margin-bottom: 0;
}

.panel-title {
  font-size: calc(var(--dash-card-title) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
  line-height: 1.4;
}

.panel-desc {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  color: var(--dash-text-label);
  line-height: 1.6;
  flex: 1;
  min-width: 200px;

  &.inline {
    font-weight: 600;
    margin-left: 8px;
  }
}

.chart-box {
  padding: 8px 12px 16px;
}

.chart-box--sm {
  padding: 8px 12px 16px;
}

.table-box {
  padding: 0 18px 18px;
}

.chart-wrapper {
  width: 100%;
}

.w-130 { width: 140px; }
.w-100 { width: 108px; }
.mr-1 { margin-right: 4px; }
</style>
