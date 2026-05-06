<template>
  <div class="custom-container">
    <el-card class="custom-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <el-icon><Setting /></el-icon>
          <span class="card-title">自定义模块</span>
        </div>
      </template>
      
      <div class="coming-soon">
        <el-icon class="coming-soon-icon"><Tools /></el-icon>
        <h3>功能开发中</h3>
        <p>自定义模块功能正在开发中，敬请期待...</p>
        <el-button type="primary" @click="goBack">返回首页</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { Setting, Tools } from '@element-plus/icons-vue'

const router = useRouter()

const goBack = () => {
  router.push('/')
}
</script>

<style scoped>
.custom-container {
  padding: 24px;
  min-height: 100vh;
  background-color: #f5f7fa;
}

.custom-card {
  max-width: 800px;
  margin: 0 auto;
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.coming-soon {
  text-align: center;
  padding: 80px 40px;
}

.coming-soon-icon {
  font-size: 64px;
  color: #909399;
  margin-bottom: 24px;
}

.coming-soon h3 {
  font-size: 24px;
  color: #303133;
  margin-bottom: 16px;
}

.coming-soon p {
  font-size: 16px;
  color: #606266;
  margin-bottom: 32px;
}
</style>