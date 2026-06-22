<template>
  <div class="not-found-container">
    <div class="not-found-content">
      <div class="error-code">404</div>
      <div class="error-icon">📭</div>
      <h1 class="error-title">页面不存在</h1>
      <p class="error-desc">您访问的页面不存在或已被移除，请检查网址是否正确。</p>
      <div class="error-actions">
        <el-button type="primary" size="large" @click="goHome">
          <el-icon class="mr-1"><HomeFilled /></el-icon>
          返回首页
        </el-button>
        <el-button size="large" @click="goBack">
          <el-icon class="mr-1"><Back /></el-icon>
          返回上页
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { HomeFilled, Back } from '@element-plus/icons-vue'

const router = useRouter()

const goHome = () => {
  router.push('/dashboard')
}

const goBack = () => {
  router.go(-1)
}
</script>

<style scoped>
.not-found-container {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background-color: #f5f7fa;
}

.not-found-content {
  text-align: center;
  padding: 60px 40px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.06);
  max-width: 480px;
  width: 90%;
}

.error-code {
  font-size: 96px;
  font-weight: 900;
  line-height: 1;
  color: #dcdfe6;
  letter-spacing: -4px;
  margin-bottom: 8px;
}

.error-icon {
  font-size: 48px;
  margin-bottom: 20px;
}

.error-title {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
  margin: 0 0 12px 0;
}

.error-desc {
  font-size: 14px;
  color: #909399;
  line-height: 1.6;
  margin: 0 0 36px 0;
}

.error-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}

.mr-1 {
  margin-right: 4px;
}
</style>
