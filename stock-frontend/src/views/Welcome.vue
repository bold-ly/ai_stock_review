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
        <!-- <el-button link class="text-btn">帮助中心</el-button> -->
        <!-- <el-button link class="text-btn">关于我们</el-button> -->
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
                  <!-- <el-button link type="primary" class="forgot-pwd">忘记密码？</el-button> -->
                </div>

                <el-button type="primary" size="large" class="submit-btn" native-type="submit">
                  登录
                </el-button>
              </el-form>

              <div class="auth-agreement">
                <!-- 登录即表示同意《用户协议》和《隐私政策》 -->
              </div>
            </div>

            <!-- Register View -->
            <div v-if="activePanel === 'register'" class="auth-view">
              <h2 class="auth-title">创建账号</h2>
              
              <div class="auth-tabs">
                <div class="auth-tab" @click="showLoginPanel('login')">登录</div>
                <div class="auth-tab active">注册</div>
              </div>

              <el-form ref="registerFormRef" :model="registerForm" :rules="registerRules" class="auth-form" @submit.prevent="handleRegister">
                <div class="form-label">手机号</div>
                <el-form-item prop="phone">
                  <el-input v-model="registerForm.phone" placeholder="请输入手机号" size="large" />
                </el-form-item>
                
                <div class="form-label">邮箱</div>
                <el-form-item prop="email">
                  <el-input v-model="registerForm.email" placeholder="请输入邮箱" size="large" />
                </el-form-item>

                <div class="form-label">密码 (6~20位)</div>
                <el-form-item prop="password">
                  <el-input
                    v-model="registerForm.password"
                    type="password"
                    placeholder="请输入密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div class="form-label">确认密码 (6~20位)</div>
                <el-form-item prop="confirmPassword">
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
                <!-- 登录即表示同意《用户协议》和《隐私政策》 -->
              </div>
            </div>

          </div>
        </div>
      </transition>
    </main>

    <!-- ICP & Beian Footer -->
    <footer class="welcome-footer">
      <div class="footer-content">
        <a href="https://beian.mps.gov.cn/#/query/webSearch?code=44030002014639" rel="noreferrer" target="_blank" class="beian-link">
          <img src="@/assets/police_beian.png" alt="公安备案图标" class="police-icon" />
          <span>粤公网安备44030002014639号</span>
        </a>
      </div>
    </footer>

    <!-- Preview Modal -->
    <el-dialog
      v-model="previewVisible"
      :title="currentPreview?.title"
      width="800px"
      class="preview-dialog"
      destroy-on-close
    >
      <div class="preview-content-actual">
        <div class="preview-scroll-container">
          <!-- 当日热点特殊处理：展示两个组件 -->
          <template v-if="currentPreview?.title === '当日热点'">
            <div class="compound-preview">
              <PopularityRank :is-preview="true" class="preview-scale" />
              <div class="compound-divider"></div>
              <HotDayExpectation :is-preview="true" class="preview-scale" />
            </div>
          </template>
          <!-- 其他单个组件 -->
          <template v-else-if="currentPreviewComponent">
            <component :is="currentPreviewComponent" :is-preview="true" class="preview-scale" />
          </template>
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
import { ref, reactive, defineAsyncComponent, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { TrendCharts, Close } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { login as loginApi, register as registerApi } from '@/api/auth'

const NewsAnalysis = defineAsyncComponent(() => import('./NewsAnalysis.vue'))
const CapitalSectorFlow = defineAsyncComponent(() => import('./CapitalSectorFlow.vue'))
const Dashboard = defineAsyncComponent(() => import('./Dashboard.vue'))
const ThemeConcept = defineAsyncComponent(() => import('./ThemeConcept.vue'))
const SentimentCycle = defineAsyncComponent(() => import('./SentimentCycle.vue'))
const LeaderLimitUp = defineAsyncComponent(() => import('./LeaderLimitUp.vue'))
const CapitalHotMoneyDirection = defineAsyncComponent(() => import('./CapitalHotMoneyDirection.vue'))
const DragonTigerList = defineAsyncComponent(() => import('./DragonTigerList.vue'))
const PopularityRank = defineAsyncComponent(() => import('./PopularityRank.vue'))
const HotDayExpectation = defineAsyncComponent(() => import('./HotDayExpectation.vue'))

const componentMap = {
  'AI新闻分析': NewsAnalysis,
  '板块资金': CapitalSectorFlow,
  '系统总览': Dashboard,
  '概念题材': ThemeConcept,
  '情绪周期': SentimentCycle,
  '涨停复盘': LeaderLimitUp,
  '游资动向': CapitalHotMoneyDirection,
  '龙虎榜': DragonTigerList,
}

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
const activePanel = ref('login') // null, 'login', 'register'

const showLoginPanel = (type) => {
  activePanel.value = type
}

const closePanel = () => {
  activePanel.value = null
}

// Login Form
const loginForm = reactive({
  username: '',
  password: '',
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
const registerFormRef = ref(null)
const registerForm = reactive({
  phone: '',
  email: '',
  password: '',
  confirmPassword: '',
  inviteCode: ''
})

const validatePhoneOrEmail = (rule, value, callback) => {
  if (!registerForm.phone && !registerForm.email) {
    callback(new Error('手机号或邮箱至少填写一项'))
  } else {
    // 触发另一个字段的校验，以消除错误提示
    if (registerForm.phone && rule.field === 'email') {
      registerFormRef.value?.validateField('phone', () => {})
    }
    if (registerForm.email && rule.field === 'phone') {
      registerFormRef.value?.validateField('email', () => {})
    }
    callback()
  }
}

const registerRules = reactive({
  phone: [
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
    { validator: validatePhoneOrEmail, trigger: 'blur' }
  ],
  email: [
    { type: 'email', message: '请输入正确的邮箱格式', trigger: 'blur' },
    { validator: validatePhoneOrEmail, trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度需在6~20位之间', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: (rule, value, callback) => {
        if (value !== registerForm.password) {
          callback(new Error('两次输入密码不一致'))
        } else {
          callback()
        }
      }, trigger: 'blur' 
    }
  ]
})

const registerLoading = ref(false)

const handleRegister = async () => {
  if (!registerFormRef.value) return
  
  await registerFormRef.value.validate(async (valid) => {
    if (valid) {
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
  })
}

// Preview Modal State
const previewVisible = ref(false)

watch(previewVisible, (newVal) => {
  window.__PREVIEW_MODE__ = newVal
}, { flush: 'sync' })
const currentPreview = ref(null)

const currentPreviewComponent = computed(() => {
  if (!currentPreview.value) return null
  return componentMap[currentPreview.value.title] || null
})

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

/* Preview Actual Component Styles */
.preview-content-actual {
  display: flex;
  flex-direction: column;
  height: 70vh; /* Fixed height for the modal content */
  background: #f0f2f5;
  border-radius: 8px;
  overflow: hidden;

  .preview-scroll-container {
    flex: 1;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 16px;
    
    /* Optional: scale down the component slightly if it's too large */
    .preview-scale {
      transform-origin: top center;
      zoom: 0.9;
      pointer-events: none; /* Disable interaction in preview mode */
    }

    .compound-preview {
      display: flex;
      flex-direction: column;
      gap: 20px;
      
      .compound-divider {
        height: 2px;
        background: #dcdfe6;
        margin: 10px 0;
      }
    }
  }

  .mock-footer {
    display: flex;
    justify-content: flex-end;
    gap: 16px;
    padding: 16px 24px;
    background: #ffffff;
    border-top: 1px solid #ebeef5;
    flex-shrink: 0;
  }
}

:deep(.preview-dialog) {
  border-radius: 12px;
  overflow: hidden;
  .el-dialog__header {
    margin-right: 0;
    padding: 20px 24px;
    border-bottom: 1px solid #ebeef5;
  }
  .el-dialog__body {
    padding: 0;
  }
}

/* Footer Styles */
.welcome-footer {
  width: 100%;
  padding: 20px 0;
  text-align: center;
  flex-shrink: 0;
}

.footer-content {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: #909399;

  .divider {
    color: #dcdfe6;
  }

  .beian-link {
    color: #909399;
    text-decoration: none;
    transition: color 0.3s;
    display: inline-flex;
    align-items: center;
    gap: 4px;

    .police-icon {
      width: 16px;
      height: 16px;
    }

    &:hover {
      color: #409eff;
    }
  }
}
</style>
