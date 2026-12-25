<template>
  <div class="ls-charts-container">
    <div
      v-for="group in groups"
      :key="group.key"
      class="ls-panel"
    >
      <div class="ls-panel-head">
        <div class="ls-panel-title-wrap">
          <span class="ls-panel-title">{{ group.title }}</span>
          <span class="ls-panel-hint num">{{ periodText }} · {{ group.totalCount }} 个板块</span>
        </div>
        <span class="ls-panel-net num" :class="directionClass(group.netTotal)">
          板块净额 {{ formatAmountYi(group.netTotal) }} 亿
        </span>
      </div>
      <div class="ls-panel-body">
        <div class="ls-summary">
          <span>按绝对值取 TOP {{ group.items.length }} · 红净买入 / 绿净卖出</span>
          <span>单位：亿元</span>
        </div>
        <div class="ls-axis-head"><span>净卖出 ←</span><span>0</span><span>→ 净买入</span></div>
        <div v-if="group.items.length" class="ls-bars">
          <button
            v-for="item in group.items"
            :key="item.name"
            type="button"
            class="ls-bar-row"
            :class="{ selected: selectedSector === item.name }"
            :title="`${item.name}：${formatAmountYi(item.value)} 亿`"
            @click="emit('select-sector', selectedSector === item.name ? '' : item.name)"
          >
            <span class="ls-bar-name">{{ item.name }}</span>
            <span class="ls-bar-track">
              <span
                class="ls-bar-fill"
                :class="item.value >= 0 ? 'rise' : 'fall'"
                :style="barStyle(item.value, group.maxAbs)"
              ></span>
            </span>
            <span class="ls-bar-val num" :class="directionClass(item.value)">{{ formatAmountYi(item.value) }}亿</span>
          </button>
        </div>
        <div v-else class="ls-empty">{{ loading ? '正在同步板块数据...' : '暂无板块分布数据' }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import {
  calcNetTotal,
  directionClass,
  formatAmountYi,
  normalizeChartData,
  topBarItems,
} from '@/utils/listedStat'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ instTotal: 0, hotTotal: 0, instData: [], hotData: [] }),
  },
  loading: {
    type: Boolean,
    default: false,
  },
  periodText: {
    type: String,
    default: '近5日',
  },
  selectedSector: {
    type: String,
    default: '',
  },
})
const emit = defineEmits(['select-sector'])

const chart = computed(() => normalizeChartData(props.data))
const groups = computed(() => [
  {
    key: 'inst',
    title: '机构净买入 · 板块分布',
    items: topBarItems(chart.value.instData, 8),
    netTotal: calcNetTotal(chart.value.instData),
    totalCount: chart.value.instData.length,
    maxAbs: Math.max(...topBarItems(chart.value.instData, 8).map(item => Math.abs(item.value)), 0.01),
  },
  {
    key: 'hot',
    title: '游资净买入 · 板块分布',
    items: topBarItems(chart.value.hotData, 8),
    netTotal: calcNetTotal(chart.value.hotData),
    totalCount: chart.value.hotData.length,
    maxAbs: Math.max(...topBarItems(chart.value.hotData, 8).map(item => Math.abs(item.value)), 0.01),
  },
])

function barStyle(value, maxAbs) {
  const width = Math.max(2, Math.round(Math.abs(value) / maxAbs * 50))
  return { left: `${value >= 0 ? 50 : 50 - width}%`, width: `${width}%` }
}
</script>

<style scoped lang="scss">
.ls-charts-container { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.ls-panel { border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel); overflow: hidden; }
.ls-panel-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
  padding: 10px 14px; border-bottom: 1px solid var(--nc-border-soft);
}
.ls-panel-title-wrap { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ls-panel-title { font-size: 14px; font-weight: 600; color: var(--nc-text); }
.ls-panel-hint { font-size: 11px; color: var(--nc-muted); }
.ls-panel-net { font-size: 11px; color: var(--nc-muted); }
.ls-panel-net.rise { color: var(--nc-rise); }
.ls-panel-net.fall { color: var(--nc-fall); }
.ls-panel-body { padding: 10px 14px 12px; }
.ls-summary { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 11px; color: var(--nc-sub); margin-bottom: 8px; }
.ls-axis-head { display: flex; justify-content: space-between; font-size: 10px; color: var(--nc-sub); padding: 0 4px 4px; }
.ls-bars { display: flex; flex-direction: column; gap: 2px; }
.ls-bar-row {
  display: grid; grid-template-columns: 92px minmax(0, 1fr) 70px; gap: 8px; align-items: center;
  padding: 4px; border: none; border-radius: 4px; background: transparent; text-align: left;
}
.ls-bar-row:hover { background: var(--nc-hover); }
.ls-bar-row.selected { background: var(--nc-link-bg); }
.ls-bar-name { font-size: 11px; color: var(--nc-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ls-bar-track { position: relative; height: 14px; border-left: 1px solid var(--nc-border); }
.ls-bar-track::before { content: ''; position: absolute; left: 50%; top: 0; bottom: 0; width: 1px; background: var(--nc-border); }
.ls-bar-fill { position: absolute; top: 2px; height: 10px; border-radius: 2px; }
.ls-bar-fill.rise { background: var(--nc-rise); }
.ls-bar-fill.fall { background: var(--nc-fall); }
.ls-bar-val { font-size: 11px; text-align: right; white-space: nowrap; }
.ls-bar-val.rise { color: var(--nc-rise); }
.ls-bar-val.fall { color: var(--nc-fall); }
.ls-bar-val.flat { color: var(--nc-muted); }
.ls-empty { padding: 24px 12px; text-align: center; font-size: 12px; color: var(--nc-sub); }
@media (max-width: 720px) {
  .ls-bar-row { grid-template-columns: 76px minmax(0, 1fr) 62px; }
}
</style>
