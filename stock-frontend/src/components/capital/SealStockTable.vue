<template>
  <div
    v-if="stocks.length"
    class="seal-table-scroll"
    :style="maxHeight ? { maxHeight, overflowY: 'auto' } : undefined"
  >
    <table class="seal-table">
      <thead>
        <tr>
          <th class="sticky-col">股票 / 人气</th>
          <th class="sortable-th" @click="toggleSort('boardCount')">
            连板 · 统计{{ sortArrow('boardCount') }}
          </th>
          <th class="sortable-th" @click="toggleSort('firstTime')">
            首封 / 终封{{ sortArrow('firstTime') }}
          </th>
          <th class="sortable-th" @click="toggleSort('openTimes')">
            封板质量{{ sortArrow('openTimes') }}
          </th>
          <th class="num-col sortable-th" @click="toggleSort('sealAmount')">
            封板资金{{ sortArrow('sealAmount') }}
          </th>
          <th
            class="num-col sortable-th"
            title="封板资金 / 当日成交额"
            @click="toggleSort('sealRatio')"
          >
            封成比{{ sortArrow('sealRatio') }}
          </th>
          <th class="num-col sortable-th" @click="toggleSort('mainNetInflow')">
            主力净额{{ sortArrow('mainNetInflow') }}
          </th>
          <th class="num-col">换手率</th>
          <th v-if="showThemes">归属热点题材</th>
          <th>涨停原因 / 逻辑</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="stock in stocks"
          :key="`${rowKeyPrefix}-${stock.code}`"
          class="seal-row"
          @click.stop="handleOpenStock(stock)"
        >
          <td class="sticky-col">
            <div class="stock-cell">
              <div class="stock-name-row">
                <a
                  href="javascript:void(0)"
                  class="stock-link"
                  @click.prevent.stop="handleOpenStock(stock)"
                >
                  {{ stock.name }}
                </a>
                <span v-if="getPopRank(stock.code)" class="pop-badge num">
                  人气#{{ getPopRank(stock.code) }}
                </span>
              </div>
              <div class="stock-code num">
                {{ stock.code }} · {{ stock.industry || '--' }}
              </div>
            </div>
          </td>
          <td>
            <span class="board-badge num" :class="boardTierClass(stock.boardCount)">
              {{ stock.record || `${stock.boardCount || 1}板` }}
            </span>
            <span v-if="stock.limitStat" class="stat-sub num">{{ stock.limitStat }}</span>
          </td>
          <td class="num">
            <span>{{ formatSealTime(stock.firstTime) }}</span>
            <span
              v-if="stock.lastTime && stock.lastTime !== stock.firstTime"
              class="stat-sub"
            >
              / 终{{ formatSealTime(stock.lastTime) }}
            </span>
          </td>
          <td>
            <span v-if="Number(stock.openTimes || 0) === 0" class="seal-status clean">
              0炸稳封
            </span>
            <span v-else class="seal-status bombed num">
              炸{{ stock.openTimes }}次
            </span>
          </td>
          <td class="num-col num seal-val">
            {{ formatSealMoneyYuan(stock.sealAmount) }}
          </td>
          <td class="num-col num">
            <div class="ratio-wrap">
              <span>{{ formatRatioText(stock) }}</span>
              <span class="ratio-bar">
                <span
                  class="ratio-fill"
                  :class="ratioFillClass(stock)"
                  :style="{ width: `${ratioBarWidth(stock)}%` }"
                />
              </span>
            </div>
          </td>
          <td
            class="num-col num net-val"
            :class="netDirectionClass(stock.mainNetInflow)"
          >
            {{ formatSealMoneyYuan(stock.mainNetInflow, true) }}
          </td>
          <td class="num-col num">
            {{ formatTurnover(stock) }}
          </td>
          <td v-if="showThemes">
            <span
              v-for="themeName in stock.themes || []"
              :key="themeName"
              class="theme-chip"
            >
              {{ themeName }}
            </span>
          </td>
          <td class="reason-cell" :title="stock.logic || stock.reason || ''">
            <div class="reason-clamp">{{ stock.reason || stock.logic || '--' }}</div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <div v-else class="seal-empty-inner">
    <slot name="empty">当前筛选条件下暂无匹配的封板标的</slot>
  </div>
</template>

<script setup>
import {
  calcSealRatio,
  formatSealMoneyYuan,
  formatSealTime,
} from '@/utils/sealFundUtils'

const props = defineProps({
  stocks: { type: Array, default: () => [] },
  popMap: { type: Object, default: () => ({}) },
  sortBy: { type: String, default: 'sealAmount_desc' },
  showThemes: { type: Boolean, default: false },
  rowKeyPrefix: { type: String, default: 'seal' },
  maxHeight: { type: String, default: '' },
})

const emit = defineEmits(['open-stock', 'change-sort'])

function getPopRank(code) {
  const rank = props.popMap?.[String(code || '').padStart(6, '0')]?.rank
  return rank != null ? rank : null
}

function boardTierClass(count) {
  const c = Number(count || 1)
  if (c >= 3) return 'high'
  if (c === 2) return 'mid'
  return ''
}

function formatRatioText(stock) {
  const r = calcSealRatio(stock)
  return r === null ? '--' : `${r.toFixed(1)}%`
}

function ratioFillClass(stock) {
  const r = calcSealRatio(stock)
  if (r === null) return ''
  if (r >= 50) return 'strong'
  if (r < 15) return 'weak'
  return ''
}

function ratioBarWidth(stock) {
  const r = calcSealRatio(stock)
  if (r === null) return 0
  return Math.min(100, Math.max(4, Math.round(r)))
}

function netDirectionClass(val) {
  if (val === null || val === undefined || val === '') return ''
  const num = Number(val)
  if (!Number.isFinite(num) || num === 0) return ''
  return num > 0 ? 'rise' : 'fall'
}

function formatTurnover(stock) {
  if (stock?.turnoverRate != null && Number.isFinite(Number(stock.turnoverRate))) {
    return `${Number(stock.turnoverRate).toFixed(2)}%`
  }
  return stock?.turnover || '--'
}

function sortArrow(col) {
  const [curCol, curDir] = String(props.sortBy || '').split('_')
  if (curCol !== col) return ''
  return curDir === 'asc' ? ' ↑' : ' ↓'
}

function toggleSort(col) {
  const [curCol, curDir] = String(props.sortBy || '').split('_')
  const nextDir = curCol === col && curDir === 'desc' ? 'asc' : 'desc'
  emit('change-sort', `${col}_${nextDir}`)
}

function handleOpenStock(stock) {
  emit('open-stock', stock, props.stocks)
}
</script>

<style scoped lang="scss">
.seal-table-scroll {
  width: 100%;
  overflow-x: auto;
  border-top: 1px solid var(--dash-grid-divider);
}

.seal-table {
  width: 100%;
  min-width: 920px;
  border-collapse: collapse;
  font-size: 12px;
  font-family: var(--font-family-sans);

  th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--dash-table-bg);
    color: var(--dash-text-sub);
    font-weight: 600;
    font-size: 11.5px;
    text-align: left;
    padding: 7px 8px;
    border-bottom: 1px solid var(--dash-grid-divider);
    white-space: nowrap;
    user-select: none;

    &.sortable-th {
      cursor: pointer;

      &:hover {
        color: var(--dash-text-label);
      }
    }
  }

  td {
    padding: 7px 8px;
    border-bottom: 1px solid var(--dash-table-border);
    background: var(--dash-table-cell-bg);
    color: var(--dash-text-label);
    vertical-align: middle;
    white-space: nowrap;
  }

  th.num-col,
  td.num-col {
    text-align: right;
  }

  tbody tr.seal-row {
    cursor: pointer;
    transition: background-color 0.12s;

    &:hover td {
      background: var(--dash-row-hover);
    }

    &:hover td.sticky-col {
      background: var(--dash-table-sticky-hover-bg);
    }
  }

  th.sticky-col,
  td.sticky-col {
    position: sticky;
    left: 0;
    z-index: 1;
    border-right: 1px solid var(--dash-grid-divider);
  }

  th.sticky-col {
    top: 0;
    background: var(--dash-table-sticky-bg);
    z-index: 4;
  }

  td.sticky-col {
    background: var(--dash-table-sticky-cell-bg);
  }
}

.num {
  font-variant-numeric: tabular-nums;
}

.stock-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stock-name-row {
  display: flex;
  align-items: center;
  gap: 5px;
}

.stock-link {
  color: var(--dash-link);
  font-weight: 600;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

.stock-code {
  font-size: 11px;
  color: var(--dash-text-code);
}

.pop-badge {
  font-size: 10.5px;
  font-weight: 600;
  padding: 0 5px;
  border-radius: 3px;
  background: var(--seal-warn-bg);
  color: var(--seal-warn);
  border: 1px solid var(--seal-warn-border);
}

.board-badge {
  display: inline-flex;
  align-items: center;
  font-size: 11.5px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 4px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);

  &.high {
    background: var(--seal-rise-bg);
    border-color: var(--seal-rise-border);
    color: var(--seal-rise);
  }

  &.mid {
    background: var(--seal-warn-bg);
    border-color: var(--seal-warn-border);
    color: var(--seal-warn);
  }
}

.stat-sub {
  font-size: 11px;
  color: var(--dash-text-code);
  margin-left: 4px;
}

.seal-status {
  display: inline-block;
  font-size: 11.5px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;

  &.clean {
    background: var(--seal-fall-bg);
    color: var(--seal-fall);
    border: 1px solid var(--seal-fall-border);
  }

  &.bombed {
    background: var(--seal-warn-bg);
    color: var(--seal-warn);
    border: 1px solid var(--seal-warn-border);
  }
}

.seal-val {
  font-weight: 700;
}

.net-val {
  font-weight: 600;
  color: var(--dash-text-sub);

  &.rise {
    color: var(--seal-rise);
  }

  &.fall {
    color: var(--seal-fall);
  }
}

.ratio-wrap {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 70px;
}

.ratio-bar {
  width: 68px;
  height: 4px;
  border-radius: 2px;
  background: var(--seal-track-bg);
  overflow: hidden;
}

.ratio-fill {
  display: block;
  height: 100%;
  border-radius: 2px;
  background: var(--seal-accent);

  &.strong {
    background: var(--seal-rise);
  }

  &.weak {
    background: var(--seal-warn);
  }
}

.theme-chip {
  display: inline-block;
  font-size: 11px;
  padding: 1px 6px;
  margin-right: 4px;
  border-radius: 4px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
}

.reason-cell {
  max-width: 210px;
  min-width: 140px;
  white-space: normal;
  color: var(--dash-text-sub);
}

.reason-clamp {
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.seal-empty-inner {
  padding: 28px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--dash-text-sub);
}
</style>
