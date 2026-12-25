<template>
  <div class="ls-table-panel">
    <div class="ls-panel-head">
      <div class="ls-title-wrap">
        <span class="ls-panel-title">上榜频次明细</span>
        <span class="ls-panel-hint num">{{ periodText }} · {{ filtered.total }} 条</span>
      </div>
      <div class="ls-tools">
        <input
          v-model="keyword"
          class="ls-input"
          type="text"
          placeholder="搜索代码 / 名称 / 板块"
        />
        <select
          class="ls-select"
          :value="selectedSector"
          aria-label="板块筛选"
          @change="onSectorChange"
        >
          <option value="">全部板块</option>
          <option v-for="item in sectors" :key="item" :value="item">{{ item }}</option>
        </select>
        <select v-model="sortKey" class="ls-select" aria-label="排序字段">
          <option value="listCount">按上榜次数</option>
          <option value="lhbNetAmount">按龙虎榜净买额</option>
          <option value="instNetAmount">按机构净买入</option>
          <option value="hotNetAmount">按游资净买入</option>
        </select>
      </div>
    </div>

    <div class="ls-table-wrap">
      <table class="ls-table">
        <thead>
          <tr>
            <th>代码</th>
            <th>名称</th>
            <th>板块</th>
            <th class="num">上榜次数</th>
            <th class="num">机构 买/卖<small>（次）</small></th>
            <th class="num">游资 买/卖<small>（次）</small></th>
            <th class="num">龙虎榜净买额<small>（万元）</small></th>
            <th class="num">机构净买入<small>（万元）</small></th>
            <th class="num">游资净买入<small>（万元）</small></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in filtered.rows" :key="row.id ?? row.stockCode">
            <td class="num">
              <button
                type="button"
                class="ls-code ls-code-btn"
                :title="`查看 ${row.stockName} 个股诊断`"
                @click="openRowDiagnosis(row)"
              >{{ row.stockCode }}</button>
            </td>
            <td>
              <button
                type="button"
                class="ls-stock-name"
                :title="`查看 ${row.stockName} 个股诊断`"
                @click="openRowDiagnosis(row)"
              >{{ row.stockName }}</button>
            </td>
            <td><span class="ls-sector" :title="row.sector">{{ row.sector || '--' }}</span></td>
            <td class="num num">{{ row.listCount }}</td>
            <td class="num">
              <span class="rise">{{ row.instBuyCount }}</span><span class="muted"> / </span><span class="fall">{{ row.instSellCount }}</span>
            </td>
            <td class="num">
              <span class="rise">{{ row.hotBuyCount }}</span><span class="muted"> / </span><span class="fall">{{ row.hotSellCount }}</span>
            </td>
            <td class="num amount" :class="directionClass(row.lhbNetAmount)">{{ formatAmountWan(row.lhbNetAmount) }}</td>
            <td class="num amount" :class="directionClass(row.instNetAmount)">{{ formatAmountWan(row.instNetAmount) }}</td>
            <td class="num amount" :class="directionClass(row.hotNetAmount)">{{ formatAmountWan(row.hotNetAmount) }}</td>
          </tr>
          <tr v-if="!filtered.rows.length">
            <td colspan="9" class="ls-empty">{{ loading ? '正在同步上榜明细...' : '暂无符合条件的记录' }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="ls-pager">
      <span>共 {{ filtered.total }} 条 · 金额单位：万元</span>
      <div class="ls-pager-right">
        <div class="ls-pager-btns">
          <button type="button" :disabled="filtered.page <= 1" @click="goPage(filtered.page - 1)">‹</button>
          <button
            v-for="p in pagerPages"
            :key="p"
            type="button"
            :class="{ active: p === filtered.page }"
            @click="goPage(p)"
          >{{ p }}</button>
          <button type="button" :disabled="filtered.page >= filtered.pages" @click="goPage(filtered.page + 1)">›</button>
        </div>
        <label class="ls-jump">
          跳至
          <input
            class="ls-jump-input num"
            type="number"
            min="1"
            :max="filtered.pages"
            :value="filtered.page"
            aria-label="跳转页码"
            @change="onJumpChange"
            @keyup.enter="$event.target.blur()"
          />
          / {{ filtered.pages }} 页
        </label>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, ref, watch } from 'vue'
import {
  directionClass,
  filterAndSortList,
  formatAmountWan,
  sectorOptions,
} from '@/utils/listedStat'

const props = defineProps({
  data: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  periodText: { type: String, default: '近5日' },
  selectedSector: { type: String, default: '' },
})
const emit = defineEmits(['update:selectedSector'])
const openStockDiagnosis = inject('openStockDiagnosis', null)

const keyword = ref('')
const sortKey = ref('listCount')
const page = ref(1)
const PAGE_SIZE = 20

const sectors = computed(() => sectorOptions(props.data))
const filtered = computed(() => filterAndSortList(props.data, {
  keyword: keyword.value,
  sector: props.selectedSector,
  sortKey: sortKey.value,
  page: page.value,
  pageSize: PAGE_SIZE,
}))
const pagerPages = computed(() => {
  const { page: current, pages } = filtered.value
  const start = Math.max(1, current - 2)
  const end = Math.min(pages, start + 4)
  return Array.from({ length: Math.max(0, end - start + 1) }, (_, i) => start + i)
})

watch([keyword, sortKey, () => props.selectedSector, () => props.data], () => { page.value = 1 })
watch(() => filtered.value.page, val => { page.value = val })

function goPage(val) {
  page.value = Math.min(Math.max(1, val), filtered.value.pages)
}
function onJumpChange(event) {
  const val = Number(event.target.value)
  if (Number.isFinite(val) && val >= 1) {
    goPage(Math.floor(val))
  }
  event.target.value = filtered.value.page
}
function onSectorChange(event) {
  emit('update:selectedSector', event.target.value)
}
function openRowDiagnosis(row) {
  openStockDiagnosis?.(row.stockCode, row.stockName)
}
</script>

<style scoped lang="scss">
.ls-table-panel { border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel); overflow: hidden; }
.ls-panel-head {
  display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  padding: 10px 14px; border-bottom: 1px solid var(--nc-border-soft);
}
.ls-title-wrap { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ls-panel-title { font-size: 14px; font-weight: 600; color: var(--nc-text); }
.ls-panel-hint { font-size: 11px; color: var(--nc-muted); }
.ls-tools { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.ls-input {
  height: 28px; width: 150px; padding: 0 9px; border: 1px solid var(--nc-border); border-radius: 4px;
  background: var(--nc-panel-2); color: var(--nc-text); font-size: 12px;
}
.ls-select {
  height: 28px; max-width: 140px; padding: 0 6px; border: 1px solid var(--nc-border); border-radius: 4px;
  background: var(--nc-panel-2); color: var(--nc-text); font-size: 12px;
}
.ls-input:focus, .ls-select:focus { outline: none; border-color: var(--nc-link); }
.ls-table-wrap { overflow-x: auto; width: 100%; }
.ls-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.ls-table th {
  text-align: left; font-size: 11px; font-weight: 400; color: var(--nc-sub);
  background: var(--nc-panel-2); padding: 7px 8px; border-bottom: 1px solid var(--nc-border-soft); white-space: nowrap;
}
.ls-table th small { display: block; margin-top: 1px; font-size: 10px; color: var(--nc-muted); }
.ls-table td { padding: 7px 8px; border-bottom: 1px solid var(--nc-border-soft); white-space: nowrap; }
.ls-table tbody tr:last-child td { border-bottom: none; }
.ls-table tbody tr:hover { background: var(--nc-hover); }
.ls-table .num { text-align: right; }
.ls-code { color: var(--nc-muted); font-variant-numeric: tabular-nums; }
.ls-code-btn {
  border: none; padding: 0; background: transparent; color: var(--nc-muted);
  font-family: inherit; font-size: 12px; font-variant-numeric: tabular-nums; cursor: pointer;
}
.ls-code-btn:hover { color: var(--nc-link); text-decoration: underline; }
.ls-stock-name {
  border: none; padding: 0; background: transparent; color: var(--nc-link);
  font-size: 12px; font-weight: 600; cursor: pointer;
}
.ls-stock-name:hover { text-decoration: underline; }
.ls-sector { display: block; max-width: 124px; overflow: hidden; text-overflow: ellipsis; color: var(--nc-muted); }
.muted { color: var(--nc-sub); }
.rise { color: var(--nc-rise); }
.fall { color: var(--nc-fall); }
.amount { font-weight: 600; }
.ls-empty { padding: 24px 12px; text-align: center; color: var(--nc-sub); font-size: 12px; }
.ls-pager {
  display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
  padding: 8px 14px; border-top: 1px solid var(--nc-border-soft); font-size: 11px; color: var(--nc-muted);
}
.ls-pager-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.ls-jump { display: inline-flex; align-items: center; gap: 4px; }
.ls-jump-input {
  width: 44px; height: 26px; padding: 0 4px; border: 1px solid var(--nc-border); border-radius: 4px;
  background: var(--nc-panel-2); color: var(--nc-text); font-size: 11px; text-align: center;
  font-variant-numeric: tabular-nums; appearance: textfield; -moz-appearance: textfield;
}
.ls-jump-input::-webkit-outer-spin-button,
.ls-jump-input::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.ls-jump-input:focus { outline: none; border-color: var(--nc-link); }
.ls-pager-btns { display: flex; align-items: center; gap: 6px; }
.ls-pager-btns button {
  height: 26px; min-width: 26px; padding: 0 7px; border: 1px solid var(--nc-border); border-radius: 4px;
  background: var(--nc-panel); color: var(--nc-text); font-size: 11px;
}
.ls-pager-btns button:hover:not(:disabled) { background: var(--nc-hover); }
.ls-pager-btns button:disabled { opacity: .4; cursor: default; }
.ls-pager-btns button.active { border-color: var(--nc-link); background: var(--nc-link-bg); color: var(--nc-link); font-weight: 600; }
@media (max-width: 1200px) {
  .ls-panel-head { flex-direction: column; align-items: flex-start; }
}
</style>
