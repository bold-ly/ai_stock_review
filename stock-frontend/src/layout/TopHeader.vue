<template>
  <div class="top-header">
    <div class="header-left">
      <!-- 占位，可后续添加面包屑或折叠按钮 -->
    </div>
    
    <div class="header-right">
      <!-- 铃铛图标 -->
      <el-badge :value="3" class="notification-badge" type="danger">
        <el-icon :size="20" class="action-icon"><Bell /></el-icon>
      </el-badge>

      <!-- 用户信息与下拉 -->
      <el-dropdown trigger="click" @command="handleCommand">
        <div class="user-info">
          <span class="phone-number">13288889999</span>
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
          <el-avatar :size="32" class="user-avatar">某</el-avatar>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="logout">退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup>
import { Bell, ArrowDown } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

const router = useRouter()

const handleCommand = (command) => {
  if (command === 'logout') {
    // 模拟退出登录逻辑
    localStorage.removeItem('mock_token')
    ElMessage.success('已退出登录')
    router.push('/login')
  }
}
</script>

<style scoped>
.top-header {
  height: 60px;
  background-color: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  z-index: 10;
  border-bottom: 1px solid #eee;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 24px;
}

.notification-badge {
  display: flex;
  align-items: center;
  cursor: pointer;
  margin-top: 4px; /* 微调铃铛位置对齐 */
}

.action-icon {
  color: #606266;
  transition: color 0.3s;
}

.action-icon:hover {
  color: #409EFF;
}

.user-info {
  display: flex;
  align-items: center;
  cursor: pointer;
  color: #333;
  outline: none;
}

.phone-number {
  font-size: 14px;
  margin-right: 4px;
}

.user-avatar {
  background-color: #409EFF;
  color: #fff;
  margin-left: 12px;
  font-size: 16px;
  font-weight: 500;
}

/* 消除 dropdown 聚焦时的黑框 */
:deep(.el-tooltip__trigger:focus-visible) {
  outline: none;
}
</style>
