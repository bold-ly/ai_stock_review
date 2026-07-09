<template>
  <div class="top-header">
    <div class="header-left">
      <!-- 占位，可后续添加面包屑或折叠按钮 -->
    </div>
    
    <div class="header-right">
      <ThemeSwitcher variant="header" />

      <!-- 铃铛图标 -->
      <el-badge :value="3" class="notification-badge" type="danger">
        <el-icon :size="20" class="action-icon"><Bell /></el-icon>
      </el-badge>

      <!-- 用户信息与下拉 -->
      <el-dropdown trigger="click" @command="handleCommand">
        <div class="user-info">
          <span class="phone-number">{{ displayName }}</span>
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
          <el-avatar :size="32" class="user-avatar">{{ avatarText }}</el-avatar>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="member">会员中心</el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Bell, ArrowDown } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'

const router = useRouter()
const user = ref({ username: '', phone: '' })

// 从 localStorage 读取当前用户信息
function loadUser() {
  try {
    const stored = localStorage.getItem('auth_user')
    if (stored) {
      user.value = JSON.parse(stored)
    }
  } catch {
    user.value = { username: '', phone: '' }
  }
}

const displayName = computed(() => {
  return user.value.phone || user.value.username || '未设置'
})

const avatarText = computed(() => {
  const name = user.value.username || '用'
  return name.charAt(0).toUpperCase()
})

onMounted(loadUser)

const handleCommand = (command) => {
  if (command === 'logout') {
    localStorage.removeItem('auth_token')
    localStorage.removeItem('auth_user')
    ElMessage.success('已退出登录')
    router.push('/login')
  } else if (command === 'member') {
    router.push('/member-center')
  }
}
</script>

<style scoped>
.top-header {
  height: 60px;
  background-color: var(--header-bg-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  z-index: 10;
  border-bottom: 1px solid var(--border-color-light);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.notification-badge {
  display: flex;
  align-items: center;
  cursor: pointer;
  margin-top: 4px; /* 微调铃铛位置对齐 */
}

.action-icon {
  color: var(--text-color-regular);
  transition: color 0.3s;
}

.action-icon:hover {
  color: var(--el-color-primary);
}

.user-info {
  display: flex;
  align-items: center;
  cursor: pointer;
  color: var(--text-color-primary);
  outline: none;
}

.phone-number {
  font-size: var(--font-size-base);
  margin-right: 4px;
}

.user-avatar {
  background-color: var(--el-color-primary);
  color: #fff;
  margin-left: 12px;
  font-size: var(--font-size-md);
  font-weight: 500;
}

/* 消除 dropdown 聚焦时的黑框 */
:deep(.el-tooltip__trigger:focus-visible) {
  outline: none;
}
</style>
