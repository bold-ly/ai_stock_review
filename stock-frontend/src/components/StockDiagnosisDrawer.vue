<template>
  <el-drawer
    v-model="drawerVisible"
    :with-header="false"
    size="560px"
    destroy-on-close
    class="stock-diagnosis-drawer"
  >
    <div v-loading="loading" class="diag-container">
      <!-- ① 顶部行情头 -->
      <div class="diag-header">
        <div class="diag-title-block">
          <div class="diag-name-row">
            <span class="diag-name">{{ detail.name || stockName || '--' }}</span>
            <span class="diag-code">{{ detail.code || stockCode }}</span>
            <el-tag v-if="detail.boardTag" type="danger" size="small" effect="light">
              {{ detail.boardTag }}
            </el-tag>
          </div>
          <div class="diag-price-row">
            <span class="diag-price" :class="changeClass">{{ detail.price ? detail.price.toFixed(2) : '--' }}</span>
            <span class="diag-change" :class="changeClass">{{ formatPct(detail.changePct) }}</span>
            <span class="diag-meta">成交额 {{ detail.turnover || '--' }} · 换手 {{ detail.turnoverRate || '--' }}</span>
          </div>
        </div>
        <div class="diag-actions">
          <el-button
            v-if="detail.inWatchlist"
            size="small"
            type="warning"
            plain
            @click="handleRemove"
          >
            ★ 移出自选
          </el-button>
          <el-button
            v-else
            size="small"
            type="primary"
            plain
            @click="handleAdd"
          >
            ☆ 加自选
          </el-button>
          <el-button size="small" @click="drawerVisible = false">关闭</el-button>
        </div>
      </div>

      <!-- ② 题材梯队与异动红线 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">② 所属题材与异动红线</span>
          <a :href="getEastMoneyUrl(detail.code || stockCode)" target="_blank" class="em-link">
            前往东方财富查看完整 K 线 ↗
          </a>
        </div>
        <div class="concept-list">
          <el-tag
            v-for="c in (detail.concepts || [])"
            :key="c"
            size="small"
            effect="plain"
            class="concept-tag"
          >
            {{ c }}
          </el-tag>
          <span v-if="!detail.concepts?.length" class="empty-hint">暂无关联概念标签</span>
        </div>
        <div v-if="detail.anomaly" class="anomaly-box" :class="`level-${detail.anomaly.level}`">
          <div class="anomaly-title">{{ detail.anomaly.title }}</div>
          <div class="anomaly-desc">{{ detail.anomaly.desc }}</div>
        </div>
      </div>

      <!-- ③ 近 10 日龙虎榜游资明细 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">③ 近 10 日龙虎榜明细</span>
          <span class="section-sub">
            {{ detail.lhb?.length ? `共上榜 ${detail.lhb.length} 次` : '近 10 日无上榜记录' }}
          </span>
        </div>
        <el-table
          v-if="detail.lhb?.length"
          :data="detail.lhb"
          size="small"
          border
          stripe
          max-height="220"
        >
          <el-table-column prop="tradeDate" label="日期" width="96" align="center" />
          <el-table-column prop="reason" label="上榜原因" min-width="160" show-overflow-tooltip />
          <el-table-column label="净买额" width="100" align="right">
            <template #default="{ row }">
              <span :class="row.netBuyAmount >= 0 ? 'val-rise' : 'val-fall'">
                {{ formatWan(row.netBuyAmount) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <div v-else class="empty-hint">近 10 个交易日未登上龙虎榜</div>
      </div>

      <!-- ④ AI 一键大白话体检 -->
      <div class="diag-section">
        <div class="section-head">
          <div>
            <div class="section-title">④ AI 一键大白话体检</div>
            <div class="section-sub">结合主线题材、龙虎榜资金与异动规则给出通俗解读</div>
          </div>
          <el-button
            type="primary"
            size="small"
            :loading="aiLoading"
            @click="handleAiDiagnosis"
          >
            {{ aiResult ? '↻ 重新体检' : '✨ 开始 AI 体检' }}
          </el-button>
        </div>
        <div class="ai-box">
          <template v-if="aiResult">
            <div class="ai-text">{{ aiResult.summary }}</div>
            <div class="ai-meta">
              生成时间：{{ aiResult.generatedAt }}{{ aiResult.fromCache ? '（命中缓存，不扣配额）' : '' }}
            </div>
          </template>
          <div v-else class="empty-hint">
            点击右上角「开始 AI 体检」，即可获得通俗易懂的个股核心看点与风险提示。
          </div>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getEastMoneyUrl } from '@/utils/stockUtils'
import {
  getStockDiagnosis,
  runStockAiDiagnosis,
  addWatchlist,
  removeWatchlist,
} from '@/api/watchlist'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  stockCode: { type: String, default: '' },
  stockName: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'watchlist-changed'])

const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const loading = ref(false)
const aiLoading = ref(false)
const detail = ref({})
const aiResult = ref(null)

const changeClass = computed(() => {
  const v = Number(detail.value?.changePct || 0)
  if (v > 0) return 'val-rise'
  if (v < 0) return 'val-fall'
  return ''
})

function formatPct(val) {
  if (val === undefined || val === null) return '--'
  const n = Number(val)
  return `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`
}

function formatWan(val) {
  const n = Number(val || 0) / 10000
  return `${n >= 0 ? '+' : ''}${n.toFixed(0)}万`
}

async function fetchDetail() {
  if (!props.stockCode) return
  loading.value = true
  aiResult.value = null
  try {
    const res = await getStockDiagnosis(props.stockCode)
    if (res && res.success) {
      detail.value = res.data || {}
    }
  } catch (e) {
    ElMessage.warning('加载个股诊断失败')
  } finally {
    loading.value = false
  }
}

async function handleAiDiagnosis() {
  if (!props.stockCode) return
  aiLoading.value = true
  try {
    const res = await runStockAiDiagnosis(props.stockCode)
    if (res && res.success) {
      aiResult.value = res.data
    }
  } catch (e) {
    // request.js 已提示错误信息（如配额上限）
  } finally {
    aiLoading.value = false
  }
}

async function handleAdd() {
  const code = detail.value.code || props.stockCode
  const name = detail.value.name || props.stockName
  const res = await addWatchlist({ code, name, group_name: '主线核心' })
  if (res && res.success) {
    ElMessage.success('已加入自选')
    detail.value.inWatchlist = true
    emit('watchlist-changed')
  }
}

async function handleRemove() {
  const code = detail.value.code || props.stockCode
  const res = await removeWatchlist(code)
  if (res && res.success) {
    ElMessage.success('已移出自选')
    detail.value.inWatchlist = false
    emit('watchlist-changed')
  }
}

watch(
  () => [props.modelValue, props.stockCode],
  ([visible, code]) => {
    if (visible && code) {
      fetchDetail()
    }
  }
)
</script>

<style scoped>
.diag-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.diag-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.diag-name-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.diag-name {
  font-size: 18px;
  font-weight: 700;
}
.diag-code {
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-secondary);
}
.diag-price-row {
  margin-top: 8px;
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.diag-price {
  font-size: 22px;
  font-weight: 700;
}
.diag-change {
  font-size: 14px;
  font-weight: 600;
}
.diag-meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.diag-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.diag-section {
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.section-title {
  font-size: 13px;
  font-weight: 600;
}
.section-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.em-link {
  font-size: 12px;
  color: var(--el-color-primary);
  text-decoration: none;
}
.em-link:hover {
  text-decoration: underline;
}
.concept-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.anomaly-box {
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.5;
}
.anomaly-box.level-safe {
  background: rgba(16, 185, 129, 0.1);
  color: #10b981;
}
.anomaly-box.level-warn {
  background: rgba(245, 158, 11, 0.1);
  color: #f59e0b;
}
.anomaly-box.level-danger {
  background: rgba(239, 68, 68, 0.12);
  color: #ef4444;
}
.anomaly-title {
  font-weight: 600;
}
.ai-box {
  background: var(--el-fill-color-light);
  border-radius: 8px;
  padding: 12px;
  font-size: 13px;
  line-height: 1.65;
}
.ai-text {
  white-space: pre-wrap;
}
.ai-meta {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.empty-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.val-rise {
  color: #ef4444;
  font-weight: 600;
}
.val-fall {
  color: #10b981;
  font-weight: 600;
}
</style>
