<template>
  <div class="sa-secondary-view">
    <div v-if="loading" class="sa-sec-loading">
      <el-skeleton :rows="8" animated />
    </div>

    <div v-else-if="errorMsg" class="sa-sec-error">
      <el-alert :title="errorMsg" type="error" show-icon :closable="false">
        <template #default>
          <el-button size="small" type="primary" @click="$emit('retry')">重试</el-button>
        </template>
      </el-alert>
    </div>

    <!-- 热点轮动 -->
    <template v-else-if="activeTab === 'rotation'">
      <div class="sa-sec-card">
        <div class="sa-sec-header">
          <span class="sa-sec-title">当前领涨热点板块</span>
          <span class="sa-sec-sub">点击板块卡片可跳转「板块异动」工作台查看详情</span>
        </div>
        <div v-if="!data?.current_hot?.length" class="sa-sec-empty">
          <el-empty description="暂无当前热点板块数据" :image-size="64" />
        </div>
        <div v-else class="sa-hot-grid">
          <div
            v-for="item in data.current_hot"
            :key="item.sector_code || item.sector_name"
            class="sa-hot-chip"
            @click="jumpSector(item)"
          >
            <div class="sa-hot-name">{{ item.sector_name }}</div>
            <div class="sa-hot-chg" :class="pctClass(item.change_pct)">
              {{ formatPct(item.change_pct) }}
            </div>
            <div class="sa-hot-meta">
              强度 {{ item.anomaly_score ?? '--' }} · {{ formatAmount(item.turnover) }}
            </div>
          </div>
        </div>
      </div>

      <div class="sa-sec-card">
        <div class="sa-sec-header">
          <span class="sa-sec-title">近期板块轮动时间线</span>
          <span class="sa-sec-sub">按交易日展示每日强势板块</span>
        </div>
        <div v-if="!data?.timeline?.length" class="sa-sec-empty">
          <el-empty description="暂无历史板块轮动时间线数据" :image-size="64" />
        </div>
        <el-timeline v-else class="sa-timeline">
          <el-timeline-item
            v-for="day in data.timeline"
            :key="day.date"
            :timestamp="day.date"
            placement="top"
          >
            <div class="sa-day-tags">
              <el-tag
                v-for="sec in day.top_sectors || []"
                :key="`${day.date}-${sec.sector_name}`"
                class="sa-day-tag"
                effect="plain"
                @click="jumpSector(sec)"
              >
                {{ sec.sector_name }}
                <span :class="pctClass(sec.change_pct)">{{ formatPct(sec.change_pct) }}</span>
              </el-tag>
            </div>
          </el-timeline-item>
        </el-timeline>
      </div>
    </template>

    <!-- 资金流向 -->
    <template v-else-if="activeTab === 'fund_flow'">
      <div v-if="data && data.available === false" class="sa-sec-card">
        <el-empty description="暂无可用板块资金流数据（东财板块日线资金暂未入库）" :image-size="80" />
      </div>
      <div v-else class="sa-two-col">
        <div class="sa-sec-card">
          <div class="sa-sec-header">
            <span class="sa-sec-title">主力资金净流入 Top</span>
          </div>
          <el-table :data="data?.inflow_top || []" size="small" stripe @row-click="jumpSector">
            <el-table-column prop="sector_name" label="板块名称" min-width="110" />
            <el-table-column label="涨跌幅" width="90" align="right">
              <template #default="{ row }">
                <span :class="pctClass(row.change_pct)">{{ formatPct(row.change_pct) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="主力净流入" width="110" align="right">
              <template #default="{ row }">
                <span class="is-up">{{ formatFlow(row) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="sa-sec-card">
          <div class="sa-sec-header">
            <span class="sa-sec-title">主力资金净流出 Top</span>
          </div>
          <el-table :data="data?.outflow_top || []" size="small" stripe @row-click="jumpSector">
            <el-table-column prop="sector_name" label="板块名称" min-width="110" />
            <el-table-column label="涨跌幅" width="90" align="right">
              <template #default="{ row }">
                <span :class="pctClass(row.change_pct)">{{ formatPct(row.change_pct) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="主力净流出" width="110" align="right">
              <template #default="{ row }">
                <span class="is-down">{{ formatFlow(row) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </template>

    <!-- 板块排行 -->
    <template v-else-if="activeTab === 'ranking'">
      <div class="sa-sec-card">
        <div class="sa-sec-header">
          <span class="sa-sec-title">多维度板块排行榜</span>
          <div class="sa-rank-pills">
            <el-radio-group v-model="rankDim" size="small">
              <el-radio-button label="by_change">按涨跌幅</el-radio-button>
              <el-radio-button label="by_turnover">按成交额</el-radio-button>
              <el-radio-button label="by_score">按异动强度</el-radio-button>
            </el-radio-group>
          </div>
        </div>

        <el-table
          :data="rankingRows"
          size="small"
          stripe
          row-class-name="sa-pointer-row"
          @row-click="jumpSector"
        >
          <el-table-column type="index" label="#" width="52" />
          <el-table-column prop="sector_name" label="板块名称" min-width="140" />
          <el-table-column prop="sector_code" label="代码" width="95" />
          <el-table-column label="涨跌幅" width="100" align="right">
            <template #default="{ row }">
              <span :class="pctClass(row.change_pct)">{{ formatPct(row.change_pct) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="成交额" width="120" align="right">
            <template #default="{ row }">{{ formatAmount(row.turnover) }}</template>
          </el-table-column>
          <el-table-column label="异动强度" width="100" align="right">
            <template #default="{ row }">{{ row.anomaly_score ?? '--' }}</template>
          </el-table-column>
          <el-table-column prop="anomaly_type" label="异动状态" width="110" />
        </el-table>
      </div>
    </template>

    <!-- 板块事件 -->
    <template v-else-if="activeTab === 'events'">
      <div class="sa-sec-card">
        <div class="sa-sec-header">
          <span class="sa-sec-title">板块相关新闻与事件时间线</span>
          <span class="sa-sec-sub">来源于系统实时快讯库，点击标题可查看原文</span>
        </div>
        <div v-if="!data?.events?.length" class="sa-sec-empty">
          <el-empty description="暂无板块关联快讯事件" :image-size="72" />
        </div>
        <div v-else class="sa-event-list">
          <div
            v-for="(ev, idx) in data.events"
            :key="`${ev.publish_time}-${idx}`"
            class="sa-event-item"
          >
            <div class="sa-event-meta">
              <el-tag
                v-if="ev.sector_name"
                size="small"
                type="primary"
                effect="plain"
                class="sa-event-sector"
                @click="jumpSector(ev)"
              >
                {{ ev.sector_name }}
              </el-tag>
              <span class="sa-event-source">{{ ev.source || '财经快讯' }}</span>
              <span class="sa-event-time">{{ ev.publish_time || '--' }}</span>
            </div>
            <a
              v-if="ev.url"
              :href="ev.url"
              target="_blank"
              rel="noopener noreferrer"
              class="sa-event-link"
            >
              {{ ev.title }}
            </a>
            <div v-else class="sa-event-title">{{ ev.title }}</div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  activeTab: {
    type: String,
    required: true,
  },
  data: {
    type: Object,
    default: null,
  },
  loading: {
    type: Boolean,
    default: false,
  },
  errorMsg: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['select-sector', 'retry'])

const rankDim = ref('by_change')

const rankingRows = computed(() => {
  if (!props.data) return []
  return props.data[rankDim.value] || []
})

const jumpSector = (item) => {
  if (!item) return
  if (item.sector_code || item.sector_name) {
    emit('select-sector', item)
  }
}

const pctClass = (val) => {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'is-flat'
  return n > 0 ? 'is-up' : 'is-down'
}

const formatPct = (val) => {
  if (val === null || val === undefined) return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

const formatFlow = (row) => {
  if (row.main_net_inflow_wan == null) return '--'
  return formatAmount(row.main_net_inflow_wan * 1e4) + (Math.abs(row.main_net_inflow_wan) < 1 ? '元' : '')
}

const formatAmount = (val) => {
  if (val === null || val === undefined) return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  const abs = Math.abs(n)
  if (abs >= 1e8) return `${(n / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${(n / 1e4).toFixed(1)}万`
  return n.toFixed(0)
}
</script>

<style scoped>
.sa-secondary-view {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sa-sec-card {
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 16px;
}

.sa-sec-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}

.sa-sec-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-sec-sub {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-hot-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 10px;
}

.sa-hot-chip {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  background: var(--dash-surface-subtle, var(--el-fill-color-blank));
  cursor: pointer;
  transition: border-color 0.2s, transform 0.15s;
}

.sa-hot-chip:hover {
  border-color: var(--el-color-primary);
  transform: translateY(-1px);
}

.sa-hot-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
  margin-bottom: 4px;
}

.sa-hot-chg {
  font-size: 16px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  margin-bottom: 2px;
}

.sa-hot-meta {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-day-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.sa-day-tag {
  cursor: pointer;
}

.sa-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 960px) {
  .sa-two-col {
    grid-template-columns: 1fr;
  }
}

.sa-event-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sa-event-item {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
}

.sa-event-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-event-sector {
  cursor: pointer;
}

.sa-event-link {
  font-size: 14px;
  color: var(--el-color-primary);
  text-decoration: none;
  line-height: 1.5;
}

.sa-event-link:hover {
  text-decoration: underline;
}

.sa-event-title {
  font-size: 14px;
  color: var(--dash-text-primary, var(--el-text-color-primary));
  line-height: 1.5;
}

.is-up { color: #ef4444; }
.is-down { color: #10b981; }
.is-flat { color: var(--dash-text-secondary, var(--el-text-color-secondary)); }

:deep(.sa-pointer-row) {
  cursor: pointer;
}
</style>
