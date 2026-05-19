<template>
  <div class="placeholder-page">
    <div class="placeholder-card">
      <div class="placeholder-icon">
        <el-icon :size="64"><Tools /></el-icon>
      </div>
      <h2 class="placeholder-title">{{ pageTitle }}</h2>
      <p class="placeholder-desc">该模块正在建设中，敬请期待...</p>
      <div class="placeholder-info">
        <span class="info-label">所属分类：</span>
        <el-tag size="small" type="info">{{ category }}</el-tag>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Tools } from '@element-plus/icons-vue'

const route = useRoute()

const pageTitle = computed(() => route.meta?.title || '未知页面')
const category = computed(() => route.meta?.category || '其他')
</script>

<style scoped>
.placeholder-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 120px);
  padding: 40px;
}

.placeholder-card {
  text-align: center;
  background: #fff;
  border-radius: 12px;
  padding: 60px 80px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
  max-width: 500px;
  width: 100%;
}

.placeholder-icon {
  color: #c0c4cc;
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
