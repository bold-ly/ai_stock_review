<template>
  <div class="news-analysis-container">
    <el-card class="analysis-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <el-icon><ChatDotRound /></el-icon>
          <span class="card-title">AI新闻分析</span>
        </div>
      </template>

      <div class="coming-soon">
        <el-icon class="coming-soon-icon"><MagicStick /></el-icon>
        <h3>AI新闻分析</h3>
        <p>基于大模型的智能新闻分析功能开发中，将支持新闻摘要、情感分析、热点追踪等能力...</p>
        <el-button type="primary" @click="goBack">返回首页</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { ChatDotRound, MagicStick } from '@element-plus/icons-vue'

const router = useRouter()

const goBack = () => {
  router.push('/')
}
</script>

<style scoped>
.news-analysis-container {
  padding: 24px;
  min-height: 100vh;
  background-color: #f5f7fa;
}

.analysis-card {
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
