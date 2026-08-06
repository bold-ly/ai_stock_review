<template>
  <el-dialog
    :model-value="visible"
    @update:model-value="$emit('update:visible', $event)"
    :title="data?.title || '详情'"
    width="800px"
    class="hot-tomorrow-modal"
    destroy-on-close
    append-to-body
  >
    <div class="modal-body">
      <el-tabs v-model="activeTab" class="custom-tabs">
        <el-tab-pane label="新闻" name="news">
          <div class="news-content-wrapper">
            <div class="news-meta">
              <span>{{ data?.time || '--' }}</span>
              <span class="meta-divider"></span>
              <span>{{ data?.source || '--' }}</span>
              <span class="meta-divider"></span>
              <span>热度 {{ data?.heat || 0 }}万</span>
            </div>
            
            <div class="news-body">
              <p v-for="(paragraph, index) in formattedContent" :key="index">
                {{ paragraph }}
              </p>
            </div>
            
            <div v-if="data?.stock_list && data.stock_list.length > 0" class="related-stocks-section">
              <div class="section-title">
                <el-icon><DataLine /></el-icon> 关联个股
              </div>
              <div class="stock-cards">
                <div v-for="(stock, idx) in data.stock_list" :key="idx" class="stock-card">
                  <div class="stock-info">
                    <span class="stock-name">{{ stock.name }}</span>
                    <span class="stock-code">{{ stock.StockID }}</span>
                  </div>
                  <div 
                    class="stock-rise"
                    :class="stock.RiseRange > 0 ? 'is-up' : (stock.RiseRange < 0 ? 'is-down' : '')"
                  >
                    {{ stock.RiseRange > 0 ? '+' : '' }}{{ stock.RiseRange }}%
                  </div>
                </div>
              </div>
            </div>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="投票" name="vote">
          <div class="vote-placeholder">
            <el-empty description="暂无投票数据，预留模块" :image-size="100"></el-empty>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { DataLine } from '@element-plus/icons-vue'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  data: {
    type: Object,
    default: () => ({})
  }
})

defineEmits(['update:visible'])

const activeTab = ref('news')

// 重置 tab 状态
watch(() => props.visible, (val) => {
  if (val) {
    activeTab.value = 'news'
  }
})

// 处理多段落内容换行
const formattedContent = computed(() => {
  if (!props.data?.content) return []
  return props.data.content.split('\n').filter(p => p.trim() !== '')
})
</script>

<style scoped>
.modal-body {
  padding: 0 10px;
}

/* Tab 样式微调，使其更贴近原型 */
.custom-tabs :deep(.el-tabs__header) {
  margin-bottom: 20px;
}

.custom-tabs :deep(.el-tabs__item) {
  font-size: 15px;
  font-weight: 500;
}

.news-content-wrapper {
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 15px;
}

/* 自定义滚动条 */
.news-content-wrapper::-webkit-scrollbar {
  width: 6px;
}
.news-content-wrapper::-webkit-scrollbar-thumb {
  background-color: var(--border-color);
  border-radius: 4px;
}

.news-meta {
  display: flex;
  align-items: center;
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 20px;
}

.meta-divider {
  display: inline-block;
  width: 1px;
  height: 12px;
  background-color: var(--border-color);
  margin: 0 10px;
}

.news-body {
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-primary);
  text-align: justify;
}

.news-body p {
  margin-bottom: 12px;
}

.related-stocks-section {
  margin-top: 25px;
  padding-top: 20px;
  border-top: 1px dashed var(--border-color);
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: bold;
  color: var(--text-primary);
  margin-bottom: 15px;
}

.stock-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.stock-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 220px;
  padding: 12px 15px;
  background-color: var(--bg-color-page);
  border-radius: 8px;
  border: 1px solid var(--border-color-lighter);
  transition: all 0.3s;
}

.stock-card:hover {
  border-color: var(--primary-color);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.stock-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.stock-name {
  font-size: 14px;
  font-weight: bold;
  color: var(--text-primary);
}

.stock-code {
  font-size: 12px;
  color: var(--text-secondary);
}

.stock-rise {
  font-size: 15px;
  font-weight: bold;
}

.is-up {
  color: var(--danger-color, #f56c6c);
}

.is-down {
  color: var(--success-color, #67c23a);
}

.vote-placeholder {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 300px;
}
</style>

<style>
/* 全局样式覆盖 Element Plus 弹窗标题 */
.hot-tomorrow-modal .el-dialog__title {
  font-weight: bold;
  font-size: 18px;
  line-height: 1.5;
}
.hot-tomorrow-modal .el-dialog__header {
  padding-bottom: 15px;
  border-bottom: 1px solid var(--border-color-lighter);
  margin-right: 0;
}
.hot-tomorrow-modal .el-dialog__body {
  padding-top: 10px;
}
</style>
