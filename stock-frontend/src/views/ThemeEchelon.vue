<template>
  <div class="theme-echelon-page">
    <div class="page-header">
      <h1 class="page-title">题材梯队</h1>
      <div class="header-right">
        <el-button
          class="refresh-btn"
          :icon="Refresh"
          circle
          :loading="loading"
          @click="handleRefresh"
        />
      </div>
    </div>

    <div class="page-content">
      <el-card class="content-card" shadow="never">
        <div class="placeholder-content">
          <div class="placeholder-icon">
            <el-icon :size="64"><Histogram /></el-icon>
          </div>
          <h2 class="placeholder-title">题材梯队</h2>
          <p class="placeholder-desc">该模块正在建设中，敬请期待...</p>
          <div class="placeholder-info">
            <span class="info-label">所属分类：</span>
            <el-tag size="small" type="primary">题材</el-tag>
          </div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Histogram } from '@element-plus/icons-vue'

const loading = ref(false)

function handleRefresh() {
  loading.value = true
  setTimeout(() => {
    loading.value = false
    ElMessage.success('数据已刷新')
  }, 500)
}
</script>

<style scoped>
.theme-echelon-page {
  padding: 20px;
  min-height: 100vh;
  background-color: #f5f7fa;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 48px;
  margin-bottom: 16px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.refresh-btn {
  transition: color 0.3s;
}

.refresh-btn:hover {
  color: #409eff;
}

.page-content {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 140px);
}

.content-card {
  max-width: 500px;
  width: 100%;
}

.content-card :deep(.el-card__body) {
  padding: 60px 80px;
}

.placeholder-content {
  text-align: center;
}

.placeholder-icon {
  color: #409eff;
  margin-bottom: 24px;
}

.placeholder-title {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
  margin: 0 0 12px 0;
}

.placeholder-desc {
  font-size: 14px;
  color: #909399;
  margin: 0 0 24px 0;
}

.placeholder-info {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.info-label {
  font-size: 13px;
  color: #909399;
}
</style>
