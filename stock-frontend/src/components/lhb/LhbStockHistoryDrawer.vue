<template>
  <el-drawer
    :model-value="visible"
    :size="lhbDrawerSize"
    :title="drawerTitle"
    class="lhb-history-drawer"
    :class="{ 'is-resizing-drawer': isLhbResizing }"
    destroy-on-close
    @close="$emit('update:visible', false)"
  >
    <DrawerResizeHandle
      side="right"
      :active="isLhbResizing"
      :value="lhbDrawerWidth"
      :min="lhbMinWidth"
      :max="lhbMaxWidth"
      label="拖拽调整龙虎榜历史侧栏宽度"
      @resize-start="startLhbResize"
      @reset="resetLhbWidth"
      @keydown="handleLhbResizeKeydown"
    />
    <div class="drawer-body" v-loading="loading">
      <div class="drawer-top-bar" v-if="stockCode">
        <div class="stock-ident">
          <a
            href="javascript:void(0)"
            class="stock-diag-link"
            @click.prevent.stop="openStockDiagnosis?.(stockCode, detailData?.name || stockName)"
          >
            {{ detailData?.name || stockName || stockCode }} ({{ stockCode }})
          </a>
          <span class="diag-hint">点击名称打开个股详情</span>
        </div>
        <div class="date-selector" v-if="historyList.length > 0">
          <span class="ctrl-label">历史上榜日期：</span>
          <el-select
            v-model="selectedDate"
            size="small"
            style="width: 150px"
            @change="handleDateChange"
          >
            <el-option
              v-for="item in historyList"
              :key="item.tradeDate"
              :label="`${item.tradeDate}`"
              :value="item.tradeDate"
            />
          </el-select>
        </div>
      </div>

      <el-alert
        v-if="errorMsg"
        type="error"
        :title="errorMsg"
        show-icon
        :closable="false"
        class="mb-12"
      >
        <template #default>
          <el-button size="small" type="primary" link @click="loadDetail(selectedDate)">重试</el-button>
        </template>
      </el-alert>

      <div v-if="currentRecord" class="selected-summary">
        <div class="sum-item">
          <span class="k">上榜日期</span>
          <span class="v">{{ currentRecord.tradeDate }}</span>
        </div>
        <div class="sum-item">
          <span class="k">收盘价</span>
          <span class="v">{{ formatPrice(currentRecord.closePrice) }}</span>
        </div>
        <div class="sum-item">
          <span class="k">涨跌幅</span>
          <span class="v" :class="getDirectionColorClass(currentRecord.changePct)">
            {{ formatPct(currentRecord.changePct) }}
          </span>
        </div>
        <div class="sum-item">
          <span class="k">买入额</span>
          <span class="v text-rise">{{ formatYuanAmount(currentRecord.lhbBuyAmount) }}</span>
        </div>
        <div class="sum-item">
          <span class="k">卖出额</span>
          <span class="v text-fall">{{ formatYuanAmount(currentRecord.lhbSellAmount) }}</span>
        </div>
        <div class="sum-item">
          <span class="k">净买额</span>
          <span class="v" :class="getDirectionColorClass(currentRecord.lhbNetBuyAmount)">
            {{ formatYuanAmount(currentRecord.lhbNetBuyAmount, { showPlus: true }) }}
          </span>
        </div>
        <div class="sum-reason">
          <span class="k">上榜原因：</span>
          <span class="v">{{ currentRecord.reason || '—' }}</span>
        </div>
      </div>

      <div class="seats-section">
        <h4 class="section-title rise">买入前五席位</h4>
        <el-table :data="buySeats" size="small" border empty-text="暂无买入席位明细">
          <el-table-column prop="rank" label="#" width="44" align="center" />
          <el-table-column prop="yybName" label="营业部名称" min-width="220" show-overflow-tooltip />
          <el-table-column label="买入额" width="110" align="right">
            <template #default="{ row }">
              <span class="text-rise">{{ formatYuanAmount(row.buyAmount) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="卖出额" width="105" align="right">
            <template #default="{ row }">
              <span>{{ formatYuanAmount(row.sellAmount) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="净买额" width="110" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.netAmount)">
                {{ formatYuanAmount(row.netAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="占总成交比" width="95" align="right">
            <template #default="{ row }">
              {{ formatPct(row.buyRatio, { showPlus: false }) }}
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="seats-section">
        <h4 class="section-title fall">卖出前五席位</h4>
        <el-table :data="sellSeats" size="small" border empty-text="暂无卖出席位明细">
          <el-table-column prop="rank" label="#" width="44" align="center" />
          <el-table-column prop="yybName" label="营业部名称" min-width="220" show-overflow-tooltip />
          <el-table-column label="买入额" width="105" align="right">
            <template #default="{ row }">
              <span>{{ formatYuanAmount(row.buyAmount) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="卖出额" width="110" align="right">
            <template #default="{ row }">
              <span class="text-fall">{{ formatYuanAmount(row.sellAmount) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="净买额" width="110" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.netAmount)">
                {{ formatYuanAmount(row.netAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="占总成交比" width="95" align="right">
            <template #default="{ row }">
              {{ formatPct(row.sellRatio, { showPlus: false }) }}
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="seats-section" v-if="historyList.length > 0">
        <h4 class="section-title">历史上榜日期 ({{ historyList.length }}条，点击行切换席位)</h4>
        <el-table
          :data="historyList"
          size="small"
          border
          max-height="240"
          highlight-current-row
          @row-click="(row) => handleDateChange(row.tradeDate)"
        >
          <el-table-column prop="tradeDate" label="上榜日期" width="108" />
          <el-table-column label="涨跌幅" width="88" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.changePct)">{{ formatPct(row.changePct) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="龙虎榜净买额" width="115" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.lhbNetBuyAmount)">
                {{ formatYuanAmount(row.lhbNetBuyAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="上榜原因" min-width="220" show-overflow-tooltip />
        </el-table>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, inject, ref, watch } from 'vue'
import { getLhbStockHistory } from '@/api/dragonTiger'
import { isRequestCanceled } from '@/utils/request'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: lhbDrawerWidth,
  drawerSize: lhbDrawerSize,
  isResizing: isLhbResizing,
  minWidth: lhbMinWidth,
  maxWidth: lhbMaxWidth,
  startResize: startLhbResize,
  resetWidth: resetLhbWidth,
  handleResizeKeydown: handleLhbResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_lhb_history',
  defaultWidth: 760,
  minWidth: 520,
  maxWidth: 1240,
  side: 'right',
})
import { formatPct, formatPrice, formatYuanAmount, getDirectionColorClass } from '@/utils/lhbFormatters'

const props = defineProps({
  visible: { type: Boolean, default: false },
  stockCode: { type: String, default: '' },
  stockName: { type: String, default: '' },
  initialDate: { type: String, default: '' },
})

defineEmits(['update:visible'])

const openStockDiagnosis = inject('openStockDiagnosis', null)

const loading = ref(false)
const errorMsg = ref('')
const detailData = ref(null)
const selectedDate = ref('')
let abortController = null
let requestToken = 0

const drawerTitle = computed(() => {
  const name = detailData.value?.name || props.stockName || ''
  return `龙虎榜历史与席位明细 — ${name} ${props.stockCode}`
})

const historyList = computed(() => detailData.value?.history || [])
const buySeats = computed(() => detailData.value?.buySeats || [])
const sellSeats = computed(() => detailData.value?.sellSeats || [])
const currentRecord = computed(() =>
  historyList.value.find((x) => x.tradeDate === selectedDate.value) || historyList.value[0] || null
)

async function loadDetail(dateToLoad) {
  if (!props.stockCode) return
  if (abortController) abortController.abort()
  abortController = new AbortController()
  const token = ++requestToken

  loading.value = true
  errorMsg.value = ''
  try {
    const res = await getLhbStockHistory(props.stockCode, dateToLoad || undefined, abortController.signal)
    if (token !== requestToken) return
    if (res?.success && res?.data) {
      detailData.value = res.data
      selectedDate.value = res.data.selectedDate || dateToLoad || ''
      if (res.data.status === 'error') {
        errorMsg.value = res.data.error || '加载席位明细失败'
      }
    } else {
      errorMsg.value = res?.message || '获取个股龙虎榜明细失败'
    }
  } catch (err) {
    if (isRequestCanceled(err) || token !== requestToken) return
    errorMsg.value = '加载席位明细超时或网络异常'
  } finally {
    if (token === requestToken) loading.value = false
  }
}

function handleDateChange(dt) {
  selectedDate.value = dt
  loadDetail(dt)
}

watch(
  () => [props.visible, props.stockCode, props.initialDate],
  ([vis]) => {
    if (vis && props.stockCode) {
      selectedDate.value = props.initialDate || ''
      loadDetail(props.initialDate)
    } else if (!vis && abortController) {
      abortController.abort()
    }
  },
  { immediate: true }
)
</script>

<style scoped lang="scss">
.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.drawer-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.stock-ident {
  display: flex;
  align-items: center;
  gap: 10px;
}

.stock-diag-link {
  font-size: 16px;
  font-weight: 700;
  color: var(--dash-link);
  text-decoration: none;
}

.stock-diag-link:hover {
  text-decoration: underline;
}

.diag-hint {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.selected-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.sum-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sum-reason {
  grid-column: 1 / -1;
  font-size: 12px;
  padding-top: 6px;
  border-top: 1px dashed var(--dash-grid-border);
}

.k {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.v {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.seats-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.section-title {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
  &.rise { color: var(--el-color-danger, #f56c6c); }
  &.fall { color: var(--el-color-success, #67c23a); }
}

.text-rise {
  color: var(--el-color-danger, #f56c6c);
  font-weight: 600;
}

.text-fall {
  color: var(--el-color-success, #67c23a);
  font-weight: 600;
}

.mb-12 {
  margin-bottom: 12px;
}
</style>
