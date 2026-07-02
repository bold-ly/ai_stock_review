<template>
  <div class="stock-card" :class="`card-${stock.type}`">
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
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { StarFilled, Medal, Lightning } from '@element-plus/icons-vue'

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
  background: #ffffff;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  padding: 14px;
  margin-bottom: 12px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  transition: all 0.3s;
}

.stock-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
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
  font-size: 17px;
  font-weight: 700;
  color: #409eff;
}

.stock-code {
  font-size: 15px;
  color: #409eff;
  opacity: 0.8;
}

.limit-time {
  font-size: 13px;
  color: #67c23a;
  font-weight: 500;
}

.card-body {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 12px;
}

.info-grid {
  display: grid;
  grid-template-columns: 90px 1fr;
  grid-template-rows: auto auto;
  border-bottom: 1px dashed #ebeef5;
}

.grid-header {
  padding: 8px 10px;
  font-size: 13px;
  font-weight: 600;
  text-align: center;
  border-right: 1px solid #ebeef5;
  border-bottom: 1px solid #ebeef5;
}

.reason-header {
  background-color: #fef0f0;
  color: #f56c6c;
}

.info-header {
  background-color: #ecf5ff;
  color: #409eff;
  border-right: none;
}

.grid-content {
  padding: 10px;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.reason-content {
  color: #f56c6c;
  border-right: 1px solid #ebeef5;
}

.reason-content.reason-empty {
  color: #c0c4cc;
  font-style: italic;
}

.info-content {
  color: #303133;
  justify-content: center;
  text-align: center;
  word-break: break-all;
}

/* 涨停分析区块（浅米色背景，对齐原型图2） */
.analysis-box {
  padding: 10px 12px;
  background-color: #fdf6ec;
  border-top: 1px dashed #ebeef5;
}

.analysis-label {
  font-size: 13px;
  font-weight: 700;
  color: #e6a23c;
  margin-bottom: 6px;
}

.analysis-text {
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.analysis-stats {
  margin-top: 8px;
  font-size: 13px;
  color: #e6a23c;
  font-weight: 600;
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
  font-size: 14px;
  font-weight: 700;
}

.tag-icon {
  font-size: 16px;
}

/* 第一名标签颜色：黄/金色 */
.tag-first {
  background-color: #fdf6ec;
  color: #e6a23c;
  border: 1px solid #faecd8;
}

/* 第二名标签颜色：灰色 */
.tag-second {
  background-color: #f4f4f5;
  color: #909399;
  border: 1px solid #e9e9eb;
}

/* 300/688标签颜色：绿色 */
.tag-highest300 {
  background-color: #f0f9eb;
  color: #67c23a;
  border: 1px solid #e1f3d8;
}

.tag-text {
  font-size: 13px;
  color: #606266;
  font-weight: 500;
}
</style>
