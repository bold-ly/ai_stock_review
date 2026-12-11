<template>
  <a href="javascript:void(0)" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" class="stock-card stock-link" :class="`card-${stock.type}`" style="text-decoration: none; color: inherit; display: block; cursor: pointer;">
    <div class="card-header">
      <div class="stock-info">
        <span class="stock-name">{{ stock.name }}</span>
        <span class="stock-code">{{ stock.code }}</span>
      </div>
      <div class="limit-time">
        首封时间: {{ stock.firstLimitTime }}
      </div>
    </div>
    
    <div class="card-body">
      <div class="info-grid">
        <div class="grid-header reason-header">涨停原因</div>
        <div class="grid-header info-header">涨停信息</div>
        <div class="grid-content reason-content" :class="{ 'reason-empty': !hasReason }">
          {{ hasReason ? stock.reason : '暂无原因' }}
        </div>
        <div class="grid-content info-content" :title="stock.info">{{ stock.info }}</div>
      </div>
      <div class="analysis-box">
        <div class="analysis-label">涨停分析</div>
        <div class="analysis-text" :title="analysisText">
          {{ analysisText }}
        </div>
        <div class="analysis-stats">{{ descText }}</div>
      </div>
    </div>

    <div class="card-footer">
      <div class="board-tag" :class="`tag-${stock.type}`">
        <el-icon v-if="stock.type === 'first'" class="tag-icon"><StarFilled /></el-icon>
        <el-icon v-else-if="stock.type === 'second'" class="tag-icon"><Medal /></el-icon>
        <el-icon v-else class="tag-icon"><Lightning /></el-icon>
        {{ stock.boards }}连板
      </div>
      <div class="tag-text">
        {{ stock.tag }}
      </div>
    </div>
  </a>
</template>

<script setup>
import { computed, inject } from 'vue'
import { StarFilled, Medal, Lightning } from '@element-plus/icons-vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  stock: {
    type: Object,
    required: true,
    default: () => ({})
  }
})

const hasReason = computed(() => {
  const r = props.stock.reason
  return !!r && r !== '--' && r !== '暂无原因' && r.trim() !== ''
})

// 涨停分析：优先使用后端 F10 公司简介，无则回退为占位文案
const analysisText = computed(() => {
  const a = props.stock.analysis
  return a && a.trim() ? a.trim() : '暂无涨停分析'
})

// 封板资金（元）+ 换手率（%）格式化为底部摘要
const descText = computed(() => {
  const seal = Number(props.stock.sealAmount) || 0
  const turnover = Number(props.stock.turnoverRate) || 0

  const parts = []
  if (seal > 0) {
    if (seal >= 1e8) {
      parts.push(`封板资金 ${(seal / 1e8).toFixed(2)} 亿`)
    } else if (seal >= 1e4) {
      parts.push(`封板资金 ${(seal / 1e4).toFixed(0)} 万`)
    } else {
      parts.push(`封板资金 ${seal.toFixed(0)} 元`)
    }
  }
  if (turnover > 0) {
    parts.push(`换手 ${turnover.toFixed(2)}%`)
  }
  return parts.length ? parts.join(' · ') : '--'
})
</script>

<style scoped>
.stock-card {
  background: var(--card-bg-color);
  border-radius: 8px;
  border: 2px solid var(--dash-grid-border);
  padding: 14px;
  margin-bottom: 12px;
  box-shadow: 0 2px 8px rgba(59, 113, 255, 0.08);
  transition: all 0.3s;
}

.stock-card:hover {
  border-color: var(--dash-grid-border-accent);
  box-shadow: 0 4px 14px rgba(59, 113, 255, 0.15);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.stock-name {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--dash-link);
}

.stock-code {
  font-size: var(--dash-content);
  color: var(--dash-link);
  font-weight: 600;
  opacity: 0.9;
}

.limit-time {
  font-size: var(--dash-content-sm);
  color: #67c23a;
  font-weight: 600;
}

.card-body {
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 12px;
  background: var(--dash-box-bg);
}

.info-grid {
  display: grid;
  grid-template-columns: 90px 1fr;
  grid-template-rows: auto auto;
  border-bottom: 1px dashed var(--dash-link);
}

.grid-header {
  padding: 8px 10px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  text-align: center;
  border-right: 1px solid var(--dash-grid-border);
  border-bottom: 1px solid var(--dash-grid-border);
}

.reason-header {
  background-color: rgba(245, 108, 108, 0.12);
  color: #f56c6c;
}

.info-header {
  background-color: rgba(64, 158, 255, 0.12);
  color: #409eff;
  border-right: none;
}

.grid-content {
  padding: 10px;
  font-size: var(--dash-content);
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--card-bg-color);
}

.reason-content {
  color: #f56c6c;
  border-right: 1px solid var(--dash-grid-border);
}

.reason-content.reason-empty {
  color: var(--dash-text-label);
  font-style: italic;
}

.info-content {
  color: var(--text-color-primary);
  justify-content: center;
  text-align: center;
  word-break: break-all;
}

.analysis-box {
  padding: 10px 12px;
  background-color: var(--dash-box-bg);
  border-top: 1px dashed var(--dash-link);
}

.analysis-label {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: #e6a23c;
  margin-bottom: 6px;
}

.analysis-text {
  font-size: var(--dash-content-sm);
  color: var(--text-color-primary);
  font-weight: 600;
  line-height: 1.7;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.analysis-stats {
  margin-top: 8px;
  font-size: var(--dash-content-sm);
  color: #e6a23c;
  font-weight: 700;
  line-height: 1.5;
}

.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 10px;
}

.board-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 4px;
  font-size: var(--dash-content);
  font-weight: 700;
}

.tag-icon {
  font-size: calc(var(--dash-content-sm) + 2px);
}

.tag-first {
  background-color: rgba(230, 162, 60, 0.15);
  color: #e6a23c;
  border: 1px solid rgba(230, 162, 60, 0.35);
}

.tag-second {
  background-color: var(--dash-tab-bg);
  color: var(--text-color-primary);
  border: 1px solid var(--dash-grid-border);
}

.tag-highest300 {
  background-color: rgba(103, 194, 58, 0.15);
  color: #67c23a;
  border: 1px solid rgba(103, 194, 58, 0.35);
}

.tag-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}
</style>
