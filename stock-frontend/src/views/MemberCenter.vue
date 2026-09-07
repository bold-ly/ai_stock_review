<template>
  <div class="member-center-page" v-loading="loading">
    <header class="page-header">
      <h1 class="page-title">我的会员中心</h1>
    </header>

    <section class="user-info-card data-panel">
      <div class="left-section">
        <div class="user-profile">
          <div class="profile-main">
          <div class="avatar">
            <el-icon :size="36"><UserFilled /></el-icon>
          </div>
          <div class="user-base-info">
            <div class="phone">{{ userInfo.phone }}</div>
            <div class="vip-status">
              <span class="vip-badge" :class="userInfo.vipName ? userInfo.vipName.toLowerCase() : ''">
                <el-icon><Trophy /></el-icon> {{ userInfo.vipName }}
              </span>
              <span class="status-text">
                {{ userInfo.isTrialing ? `剩 ${Math.max(1, Math.ceil((new Date(userInfo.trialExpireAt.replace(/-/g, '/')) - new Date()) / 86400000))} 天` : userInfo.statusText }}
              </span>
            </div>
          </div>
          </div>
          <el-button type="primary" class="upgrade-btn" @click="openDefaultPlan">立即成为会员</el-button>
        </div>

        <div class="info-list">
          <div class="info-item">
            <el-icon class="info-icon"><Trophy /></el-icon>
            <span class="label">会员等级：</span>
            <span class="val">{{ userInfo.userLevel }}</span>
          </div>
          <div class="info-item">
            <el-icon class="info-icon"><Calendar /></el-icon>
            <span class="label">会员有效期：</span>
            <span class="val">{{ userInfo.validity }}</span>
          </div>
          <div class="info-item">
            <el-icon class="info-icon"><Message /></el-icon>
            <span class="label">邮箱：</span>
            <span class="val">{{ userInfo.email }}</span>
          </div>
          <div class="info-item">
            <el-icon class="info-icon"><Clock /></el-icon>
            <span class="label">注册时间：</span>
            <span class="val">{{ userInfo.registerTime }}</span>
          </div>
        </div>
      </div>

      <div class="right-section">
        <div class="rights-header">
          <h3 class="rights-title">当前会员权益</h3>
          <div class="history-link" @click="handleHistoryClick" style="cursor: pointer;">
            <el-icon><InfoFilled /></el-icon> 购买记录
          </div>
        </div>

        <div class="rights-grid">
          <div class="right-box">
            <div class="box-title">可查看页面</div>
            <div class="box-val">{{ userInfo.currentRights?.pages }}</div>
          </div>
          <div class="right-box">
            <div class="box-title">实时行情</div>
            <div class="box-val">{{ userInfo.currentRights?.market }}</div>
          </div>
        </div>

        <div class="rights-hint">
          <el-icon class="hint-icon"><Bell /></el-icon>
          <span class="hint-text">升级会员后可解锁：实时行情、无限次查看、游资龙虎榜、板块轮动、情绪周期、AI智能选股等全部功能</span>
        </div>
      </div>
    </section>

    <section class="plans-panel">
      <div class="plans-header">
        <h2 class="section-title">选择适合您的会员方案</h2>
      </div>

      <div class="plans-grid">
        <PlanCard
          v-for="plan in plans"
          :key="plan.id"
          :plan="plan"
          @buy="handleBuy"
        />
      </div>
    </section>

    <el-dialog v-model="cdkVisible" title="兑换会员卡密" width="400px" class="cdk-dialog">
      <div class="cdk-content">
        <p class="cdk-hint">请输入您在淘宝购买的16位兑换码：</p>
        <el-input 
          v-model="cdkCode" 
          placeholder="请输入兑换码" 
          size="large"
          clearable 
          @keyup.enter="submitCdk"
        />
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="cdkVisible = false">取消</el-button>
          <el-button type="primary" @click="submitCdk">立即兑换</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { UserFilled, Trophy, Calendar, Message, Clock, InfoFilled, Bell } from '@element-plus/icons-vue'
import PlanCard from '@/components/Member/PlanCard.vue'
import { getUserMemberInfo, getMemberPlans } from '@/api/member'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '@/utils/request'
import { useUserStore } from '@/stores/user'

const loading = ref(true)
const userInfo = ref({})
const plans = ref([])
const userStore = useUserStore()

const cdkVisible = ref(false)
const cdkCode = ref('')

const fetchUserInfo = async () => {
  const userRes = await getUserMemberInfo()
  if (userRes.success) {
    const data = userRes.data
    userInfo.value = {
      phone: data.phone,
      vipName: data.vip_name,
      statusText: data.status_text,
      userLevel: data.user_level,
      validity: data.validity,
      email: data.email,
      registerTime: data.register_time,
      currentRights: data.current_rights,
    }
    // Update local user info
    const current = userStore.userInfo
    if(current) {
      userStore.setUserInfo({...current, vip_level: data.vip_level, vip_expire_at: data.validity})
    }
  }
}

onMounted(async () => {
  try {
    const planRes = await getMemberPlans()
    if (planRes.success) {
      plans.value = planRes.data
    }
    await fetchUserInfo()
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
})

const handleBuy = (plan) => {
  if (!plan?.id) return
  ElMessageBox.confirm(
    '请前往淘宝店铺搜索“开宝乐”购买对应的VIP卡密，获取卡密后点击兑换即可。',
    '提示',
    {
      confirmButtonText: '去兑换卡密',
      cancelButtonText: '取消',
      type: 'info',
    }
  ).then(() => {
    cdkVisible.value = true
  }).catch(() => {
    // 捕获取消动作，防止出现 Unhandled Promise Rejection 全局报错
  })
}

function openDefaultPlan() {
  const recommend = plans.value.find(p => p.isRecommend)
  const target = recommend || plans.value[0]
  if (target) handleBuy(target)
}

const handleHistoryClick = () => {
  ElMessage.info('目前购买采用淘宝发货模式，请在淘宝订单查看购买记录')
}

const submitCdk = async () => {
  if (!cdkCode.value.trim()) {
    return ElMessage.warning('请输入卡密')
  }
  try {
    const res = await request.post('/api/v1/auth/redeem-cdk', { code: cdkCode.value.trim() })
    if (res.success) {
      ElMessage.success(res.message)
      cdkVisible.value = false
      cdkCode.value = ''
      await fetchUserInfo()
    } else {
      ElMessage.error(res.message)
    }
  } catch(e) {
    ElMessage.error(e.response?.data?.detail || '兑换失败')
  }
}
</script>

<style scoped>
.member-center-page {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px;
  background-color: var(--page-bg-color);
  min-height: 100%;
}

.page-header {
  padding: 14px 18px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
}

.user-info-card {
  display: flex;
  align-items: stretch;
  gap: 0;
  min-width: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.left-section {
  flex: 0 0 480px;
  min-width: 0;
  padding: 24px 26px;
  border-right: 1px dashed var(--dash-link);
}

.user-profile {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 16px;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px dashed var(--dash-link);
}

.profile-main {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
}

.avatar {
  width: 68px;
  height: 68px;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-link);
  flex-shrink: 0;
}

.user-base-info {
  flex: 1;
  min-width: 0;
}

.phone {
  font-size: calc(var(--dash-content) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 8px;
}

.vip-status {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  padding: 4px 12px;
  border-radius: 6px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.vip-badge.svip {
  background: rgba(107, 82, 174, 0.15);
  border-color: rgba(107, 82, 174, 0.4);
  color: #9b7fd4;
}

.status-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.upgrade-btn {
  align-self: flex-start;
  border-radius: 20px;
  height: 42px;
  padding: 0 22px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.info-list {
  display: flex;
  flex-direction: column;
}

.info-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  font-size: var(--dash-content);
  padding: 14px 0;
  border-bottom: 1px dashed var(--dash-link);
}

.info-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.info-icon {
  color: var(--dash-link);
  font-size: calc(var(--dash-content) + 2px);
  flex-shrink: 0;
}

.info-item .label {
  color: var(--dash-text-label);
  font-weight: 600;
  width: 112px;
  flex-shrink: 0;
  line-height: 1.5;
}

.info-item .val {
  flex: 1;
  min-width: 0;
  color: var(--text-color-primary);
  font-weight: 700;
  line-height: 1.5;
  word-break: break-all;
}

.right-section {
  flex: 1;
  min-width: 0;
  padding: 24px 26px;
  background: var(--card-bg-color);
}

.rights-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.rights-title {
  margin: 0;
  font-size: calc(var(--dash-card-title) + 2px);
  font-weight: 700;
  color: var(--dash-link);
}

.history-link {
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  font-weight: 700;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
}

.rights-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.right-box {
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 18px 20px;
  transition: border-color 0.3s ease;
}

.right-box:hover {
  border-color: var(--dash-grid-border-accent);
}

.box-title {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-bottom: 10px;
}

.box-val {
  font-size: calc(var(--dash-content) + 2px);
  color: var(--text-color-primary);
  font-weight: 700;
  line-height: 1.6;
  word-break: break-word;
}

.rights-hint {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: var(--dash-content-sm);
  line-height: 1.7;
  padding: 14px 16px;
  border: 1px dashed var(--dash-link);
  border-radius: 8px;
  background: var(--dash-box-bg);
}

.hint-icon {
  color: #e6a23c;
  font-size: calc(var(--dash-content) + 2px);
  flex-shrink: 0;
  margin-top: 2px;
}

.hint-text {
  color: var(--dash-link);
  font-weight: 600;
}

.plans-panel {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.plans-header {
  padding: 18px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.section-title {
  margin: 0;
  text-align: center;
  font-size: calc(var(--dash-card-title) + 4px);
  color: var(--text-color-primary);
  font-weight: 700;
}

.plans-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
  align-items: stretch;
  padding: 22px;
}

@media (max-width: 1200px) {
  .user-info-card {
    flex-direction: column;
  }

  .left-section {
    flex: none;
    border-right: none;
    border-bottom: 1px dashed var(--dash-link);
  }

  .plans-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .member-center-page {
    padding: 12px;
  }

  .user-profile {
    gap: 12px;
  }

  .profile-main {
    width: 100%;
  }

  .plans-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
