<template>
  <div class="welcome-container">
    <!-- Header -->
    <header class="welcome-header">
      <div class="logo">
        <el-icon :size="24" color="#409eff"><TrendCharts /></el-icon>
        <span class="logo-text">股市复盘系统</span>
      </div>
      <div class="header-actions">
        <el-button round class="action-btn" @click="showLoginPanel('login')">登录</el-button>
        <el-button round class="action-btn" @click="showLoginPanel('register')">注册</el-button>
        <el-button link class="text-btn">帮助中心</el-button>
        <el-button link class="text-btn">关于我们</el-button>
      </div>
    </header>

    <!-- Main Content -->
    <main class="welcome-main">
      <!-- Left Content -->
      <div class="left-content">
        <div class="badge">AI 智能驱动的股市复盘平台</div>
        <h1 class="main-title">
          让复盘更简单<br />
          让投资更<span class="highlight">智能</span>
        </h1>
        <p class="subtitle">
          集成 AI 新闻分析、板块资金流向、市场涨跌停、情绪周期等<br />
          核心功能，助力投资者精准把握市场先机，提升决策效率
        </p>

        <!-- Feature Cards -->
        <div class="feature-grid">
          <div
            v-for="(card, index) in featureCards"
            :key="index"
            class="feature-card"
            @click="openPreviewModal(card)"
          >
            <div class="card-icon">{{ card.icon }}</div>
            <div class="card-title">{{ card.title }}</div>
          </div>
        </div>

        <!-- Stats -->
        <div class="stats-container">
          <div class="stat-item">
            <div class="stat-value">50+</div>
            <div class="stat-label">核心指标</div>
          </div>
          <div class="stat-item">
            <div class="stat-value">40+</div>
            <div class="stat-label">数据追踪</div>
          </div>
          <div class="stat-item">
            <div class="stat-value">10</div>
            <div class="stat-label">分析模块</div>
          </div>
        </div>
      </div>

      <!-- Right Panel (Login / Register) -->
      <transition name="fade-slide">
        <div v-if="activePanel" class="right-panel">
          <div class="auth-card">
            <el-icon class="close-btn" @click="closePanel"><Close /></el-icon>
            
            <!-- Login View -->
            <div v-if="activePanel === 'login'" class="auth-view">
              <h2 class="auth-title">欢迎回来</h2>
              <p class="auth-subtitle">登录账号，开启智能复盘之旅</p>
              
              <div class="auth-tabs">
                <div class="auth-tab active">登录</div>
                <div class="auth-tab" @click="showLoginPanel('register')">注册</div>
              </div>

              <el-form :model="loginForm" class="auth-form" @submit.prevent="handleLogin">
                <div class="form-label">手机号/邮箱</div>
                <el-form-item>
                  <el-input v-model="loginForm.username" placeholder="请输入手机号或邮箱" size="large" />
                </el-form-item>
                
                <div class="form-label">密码</div>
                <el-form-item>
                  <el-input
                    v-model="loginForm.password"
                    type="password"
                    placeholder="请输入密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div class="form-options">
                  <el-checkbox v-model="loginForm.remember">记住我</el-checkbox>
                  <el-button link type="primary" class="forgot-pwd">忘记密码？</el-button>
                </div>

                <el-button type="primary" size="large" class="submit-btn" native-type="submit">
                  登录
                </el-button>
              </el-form>

              <div class="auth-agreement">
                登录即表示同意 <el-button link type="primary">《用户协议》</el-button> 和 <el-button link type="primary">《隐私政策》</el-button>
              </div>
            </div>

            <!-- Register View -->
            <div v-if="activePanel === 'register'" class="auth-view">
              <h2 class="auth-title">创建账号</h2>
              
              <div class="auth-tabs">
                <div class="auth-tab" @click="showLoginPanel('login')">登录</div>
                <div class="auth-tab active">注册</div>
              </div>

              <el-form :model="registerForm" class="auth-form" @submit.prevent="handleRegister">
                <div class="form-label">手机号</div>
                <el-form-item>
                  <el-input v-model="registerForm.phone" placeholder="请输入手机号" size="large" />
                </el-form-item>
                
                <div class="form-label">邮箱</div>
                <el-form-item>
                  <el-input v-model="registerForm.email" placeholder="请输入邮箱" size="large" />
                </el-form-item>

                <div class="form-label">密码 (6~20位)</div>
                <el-form-item>
                  <el-input
                    v-model="registerForm.password"
                    type="password"
                    placeholder="请输入密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div class="form-label">确认密码 (6~20位)</div>
                <el-form-item>
                  <el-input
                    v-model="registerForm.confirmPassword"
                    type="password"
                    placeholder="请确认密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div class="form-label">推荐码（选填）</div>
                <el-form-item>
                  <el-input v-model="registerForm.inviteCode" placeholder="请输入邀请码" size="large" />
                </el-form-item>

                <el-button type="primary" size="large" class="submit-btn" native-type="submit">
                  立即注册
                </el-button>
              </el-form>

              <div class="auth-agreement">
                登录即表示同意 <el-button link type="primary">《用户协议》</el-button> 和 <el-button link type="primary">《隐私政策》</el-button>
              </div>
            </div>

          </div>
        </div>
      </transition>
    </main>

    <!-- Preview Modal -->
    <el-dialog
      v-model="previewVisible"
      :title="currentPreview?.title"
      width="800px"
      class="preview-dialog"
      destroy-on-close
    >
      <div class="preview-content-mock">
        <div class="mock-header">
          <div class="mock-title">
            <span class="mock-icon">{{ currentPreview?.icon }}</span>
            {{ currentPreview?.title }}
          </div>
        </div>
        <div class="mock-body">
          <div class="mock-section">
            <div class="mock-badge">1</div>
            <div class="mock-text">
              <h4>核心事件</h4>
              <p>这里是 {{ currentPreview?.title }} 的功能预览数据展示。由于暂时没有实际截图，采用模拟排版。</p>
            </div>
          </div>
          <div class="mock-section">
            <div class="mock-badge">2</div>
            <div class="mock-text">
              <h4>数据分析</h4>
              <p>系统自动提取关键信息，通过图表和列表直观呈现。帮助您快速了解当前市场的核心动向。</p>
            </div>
          </div>
          
          <div class="mock-cards">
            <div class="mock-card">
              <span class="mock-tag">宏观预测</span>
              <p>政策/地缘: 全球资金交易逻辑的核心变量，影响市场预期。</p>
            </div>
            <div class="mock-card">
              <span class="mock-tag">中观预测</span>
              <p>板块联动效应显著: 资本流动带动相关产业链上下游波动。</p>
            </div>
          </div>
        </div>
        <div class="mock-footer">
          <el-button @click="previewVisible = false">继续浏览</el-button>
          <el-button type="primary" @click="handlePreviewRegister">立即注册解锁</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { TrendCharts, Close } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { login as loginApi, register as registerApi } from '@/api/auth'

const router = useRouter()

// Feature Cards Data
const featureCards = ref([
  { title: 'AI新闻分析', icon: '📖' },
  { title: '板块资金', icon: '💰' },
  { title: '系统总览', icon: '📊' },
  { title: '概念题材', icon: '💡' },
  { title: '情绪周期', icon: '🌡️' },
  { title: '涨停复盘', icon: '🚀' },
  { title: '游资动向', icon: '🏆' },
  { title: '龙虎榜', icon: '🎖️' },
  { title: '当日热点', icon: '🔥' },
])

// Auth Panel State
const activePanel = ref(null) // null, 'login', 'register'

const showLoginPanel = (type) => {
  activePanel.value = type
}

const closePanel = () => {
  activePanel.value = null
}

// Login Form
const loginForm = reactive({
  username: 'admin',
  password: 'password123',
  remember: false
})

const loginLoading = ref(false)

const handleLogin = async () => {
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入账号和密码')
    return
  }
  loginLoading.value = true
  try {
    const res = await loginApi({
      username: loginForm.username,
      password: loginForm.password
    })
    if (res.success) {
      localStorage.setItem('auth_token', res.data.token.access_token)
      localStorage.setItem('auth_user', JSON.stringify(res.data.user))
      ElMessage.success('登录成功！')
      router.push('/dashboard')
    } else {
      ElMessage.error(res.message || '登录失败')
    }
  } catch (err) {
    const msg = err.response?.data?.detail || '登录失败，请检查网络连接'
    ElMessage.error(msg)
  } finally {
    loginLoading.value = false
  }
}

// Register Form
const registerForm = reactive({
  phone: '',
  email: '',
  password: '',
  confirmPassword: '',
  inviteCode: ''
})

const registerLoading = ref(false)

const handleRegister = async () => {
  if (!registerForm.phone && !registerForm.email) {
    ElMessage.warning('请输入手机号或邮箱')
    return
  }
  if (!registerForm.password || registerForm.password !== registerForm.confirmPassword) {
    ElMessage.warning('两次输入密码不一致')
    return
  }
  registerLoading.value = true
  try {
    const res = await registerApi({
      username: registerForm.phone || registerForm.email,
      phone: registerForm.phone || undefined,
      email: registerForm.email || undefined,
      password: registerForm.password,
      inviteCode: registerForm.inviteCode || undefined
    })
    if (res.success) {
      ElMessage.success('注册成功，请登录！')
      showLoginPanel('login')
    } else {
      ElMessage.error(res.message || '注册失败')
    }
  } catch (err) {
    const msg = err.response?.data?.detail || '注册失败，请检查网络连接'
    ElMessage.error(msg)
  } finally {
    registerLoading.value = false
  }
}

// Preview Modal State
const previewVisible = ref(false)
const currentPreview = ref(null)

const openPreviewModal = (card) => {
  currentPreview.value = card
  previewVisible.value = true
}

const handlePreviewRegister = () => {
  previewVisible.value = false
  showLoginPanel('register')
}
</script>

<style scoped lang="scss">
.welcome-container {
  min-height: 100vh;
  background: linear-gradient(135deg, #e3f0ff 0%, #ebf4ff 100%);
  display: flex;
  flex-direction: column;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  overflow-x: hidden;
}

.welcome-header {
  height: 64px;
  padding: 0 40px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  
  .logo {
    display: flex;
    align-items: center;
    gap: 8px;
    
    .logo-text {
      font-size: 18px;
      font-weight: 600;
      color: #333;
    }
  }

  .header-actions {
    display: flex;
    align-items: center;
    gap: 16px;

    .action-btn {
      width: 80px;
      border-color: #a0cfff;
      color: #409eff;
      &:hover {
        background-color: #ecf5ff;
      }
    }
    .text-btn {
      color: #606266;
      font-size: 14px;
      margin-left: 8px;
      &:hover {
        color: #409eff;
      }
    }
  }
}

.welcome-main {
  flex: 1;
  display: flex;
  padding: 40px 80px;
  gap: 60px;
  align-items: flex-start;
  justify-content: center;
}

.left-content {
  flex: 1;
  max-width: 700px;
  padding-top: 20px;

  .badge {
    display: inline-block;
    padding: 6px 16px;
    background-color: #d9ecff;
    color: #409eff;
    border-radius: 20px;
    font-size: 14px;
    margin-bottom: 24px;
  }

  .main-title {
    font-size: 48px;
    font-weight: 700;
    line-height: 1.3;
    color: #1f2d3d;
    margin: 0 0 24px 0;

    .highlight {
      color: #409eff;
    }
  }

  .subtitle {
    font-size: 16px;
    color: #606266;
    line-height: 1.6;
    margin-bottom: 40px;
  }

  .feature-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    margin-bottom: 48px;
    max-width: 600px;

    .feature-card {
      background: #ffffff;
      border-radius: 12px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all 0.3s ease;
      box-shadow: 0 2px 12px rgba(0, 0, 0, 0.02);

      &:hover {
        transform: translateY(-4px);
        box-shadow: 0 8px 24px rgba(64, 158, 255, 0.15);
      }

      .card-icon {
        font-size: 28px;
        margin-bottom: 12px;
      }

      .card-title {
        font-size: 14px;
        color: #303133;
        font-weight: 500;
      }
    }
  }

  .stats-container {
    display: flex;
    gap: 60px;

    .stat-item {
      .stat-value {
        font-size: 28px;
        font-weight: 600;
        color: #409eff;
        margin-bottom: 4px;
      }
      .stat-label {
        font-size: 13px;
        color: #909399;
      }
    }
  }
}

.right-panel {
  width: 440px;
  flex-shrink: 0;
}

.auth-card {
  background: #ffffff;
  border-radius: 20px;
  padding: 40px;
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.05);
  position: relative;
  min-height: 500px;

  .close-btn {
    position: absolute;
    top: 24px;
    right: 24px;
    font-size: 20px;
    color: #909399;
    cursor: pointer;
    transition: color 0.3s;
    &:hover {
      color: #303133;
    }
  }

  .auth-title {
    font-size: 24px;
    font-weight: 600;
    color: #303133;
    margin: 0 0 8px 0;
    text-align: center;
  }

  .auth-subtitle {
    font-size: 14px;
    color: #909399;
    text-align: center;
    margin: 0 0 32px 0;
  }

  .auth-tabs {
    display: flex;
    background: #f0f2f5;
    border-radius: 8px;
    padding: 4px;
    margin-bottom: 32px;

    .auth-tab {
      flex: 1;
      text-align: center;
      padding: 10px 0;
      font-size: 15px;
      color: #606266;
      cursor: pointer;
      border-radius: 6px;
      transition: all 0.3s;

      &.active {
        background: #ffffff;
        color: #409eff;
        font-weight: 500;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
      }
    }
  }

  .auth-form {
    .form-label {
      font-size: 13px;
      color: #606266;
      margin-bottom: 8px;
    }
    
    :deep(.el-input__wrapper) {
      box-shadow: 0 0 0 1px #dcdfe6 inset;
      border-radius: 8px;
      padding: 0 16px;
      background-color: #ffffff;
      
      &.is-focus {
        box-shadow: 0 0 0 1px #409eff inset;
      }
    }

    .form-options {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 24px;
      margin-top: -8px;

      .forgot-pwd {
        font-size: 13px;
      }
    }

    .submit-btn {
      width: 100%;
      border-radius: 8px;
      font-size: 16px;
      font-weight: 500;
      height: 48px;
      margin-bottom: 20px;
    }
  }

  .auth-agreement {
    text-align: center;
    font-size: 12px;
    color: #909399;

    .el-button {
      font-size: 12px;
      padding: 0;
      height: auto;
    }
  }
}

/* Transitions */
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.4s cubic-bezier(0.25, 0.8, 0.25, 1);
}

.fade-slide-enter-from,
.fade-slide-leave-to {
  opacity: 0;
  transform: translateX(40px);
}

/* Mock Preview Modal Styles */
.preview-content-mock {
  padding: 10px;
  
  .mock-header {
    margin-bottom: 24px;
    .mock-title {
      font-size: 20px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 10px;
      .mock-icon {
        font-size: 24px;
      }
    }
  }

  .mock-body {
    .mock-section {
      display: flex;
      gap: 16px;
      margin-bottom: 24px;

      .mock-badge {
        width: 24px;
        height: 24px;
        background: #e6f1fc;
        color: #409eff;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 600;
        font-size: 14px;
        flex-shrink: 0;
      }

      .mock-text {
        h4 {
          margin: 0 0 8px 0;
          font-size: 16px;
          color: #303133;
        }
        p {
          margin: 0;
          font-size: 14px;
          color: #606266;
          line-height: 1.6;
        }
      }
    }

    .mock-cards {
      display: grid;
      grid-template-columns: 1fr;
      gap: 16px;
      background: #f8f9fa;
      padding: 20px;
      border-radius: 8px;

      .mock-card {
        background: #ffffff;
        padding: 16px;
        border-radius: 8px;
        border: 1px solid #ebeef5;

        .mock-tag {
          display: inline-block;
          padding: 2px 8px;
          background: #f4f4f5;
          color: #909399;
          font-size: 12px;
          border-radius: 4px;
          margin-bottom: 8px;
        }

        p {
          margin: 0;
          font-size: 13px;
          color: #303133;
        }
      }
    }
  }

  .mock-footer {
    display: flex;
    justify-content: flex-end;
    gap: 16px;
    margin-top: 32px;
    padding-top: 20px;
    border-top: 1px solid #ebeef5;
  }
}

:deep(.preview-dialog) {
  border-radius: 12px;
  overflow: hidden;
  .el-dialog__header {
    display: none;
  }
  .el-dialog__body {
    padding: 30px;
  }
}
</style>
