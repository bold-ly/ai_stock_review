<template>
  <div class="anomaly-monitor-container">
    <el-card class="monitor-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <el-icon><Warning /></el-icon>
          <span class="card-title">严重异动监控</span>
        </div>
      </template>

      <div class="coming-soon">
        <el-icon class="coming-soon-icon"><AlarmClock /></el-icon>
        <h3>严重异动监控</h3>
        <p>严重异动监控功能开发中，将实时监控涨跌停、天地板、地天板、放量异动等异常行情...</p>
        <el-button type="primary" @click="goBack">返回首页</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { Warning, AlarmClock } from '@element-plus/icons-vue'

const router = useRouter()

const goBack = () => {
  router.push('/')
}
</script>

<style scoped>
.anomaly-monitor-container {
  padding: 24px;
  min-height: 100vh;
  background-color: #f5f7fa;
}

.monitor-card {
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
