<template>
  <div class="member-center-page custom-container" v-loading="loading">
    <div class="page-header">
      <h2>我的会员中心</h2>
    </div>

    <!-- 用户信息卡片 (顶部) -->
    <div class="user-info-card">
      <div class="left-section">
        <div class="user-profile">
          <div class="avatar">
            <el-icon :size="32"><UserFilled /></el-icon>
          </div>
          <div class="user-base-info">
            <div class="phone">{{ userInfo.phone }}</div>
            <div class="vip-status">
              <span class="vip-badge" :class="userInfo.vipName ? userInfo.vipName.toLowerCase() : ''">
                <el-icon><Trophy /></el-icon> {{ userInfo.vipName }}
              </span>
              <span class="status-text">{{ userInfo.statusText }}</span>
            </div>
          </div>
          <el-button type="primary" class="upgrade-btn">立即成为会员</el-button>
        </div>

        <div class="info-list">
          <div class="info-item">
            <el-icon color="#409EFF"><Trophy /></el-icon>
            <span class="label">会员等级：</span>
            <span class="val">{{ userInfo.userLevel }}</span>
          </div>
          <div class="info-item">
            <el-icon color="#409EFF"><Calendar /></el-icon>
            <span class="label">会员有效期：</span>
            <span class="val">{{ userInfo.validity }}</span>
          </div>
          <div class="info-item">
            <el-icon color="#409EFF"><Message /></el-icon>
            <span class="label">邮箱：</span>
            <span class="val">{{ userInfo.email }}</span>
          </div>
          <div class="info-item">
            <el-icon color="#409EFF"><Clock /></el-icon>
            <span class="label">注册时间：</span>
            <span class="val">{{ userInfo.registerTime }}</span>
          </div>
        </div>
      </div>

      <div class="right-section">
        <div class="rights-header">
          <h3>当前会员权益</h3>
          <div class="history-link">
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
          <el-icon color="#e6a23c"><Bell /></el-icon>
          <span class="hint-text">升级会员后可解锁：实时行情、无限次查看、游资龙虎榜、板块轮动、情绪周期、AI智能选股等全部功能</span>
        </div>
      </div>
    </div>

    <!-- 方案选择区 -->
    <div class="plans-section">
      <h3 class="section-title">选择适合您的会员方案</h3>
      
      <div class="plans-grid">
        <PlanCard 
          v-for="plan in plans" 
          :key="plan.id" 
          :plan="plan" 
          @buy="handleBuy"
        />
      </div>
    </div>

    <!-- 支付弹窗 -->
    <PaymentModal 
      v-model="paymentVisible" 
      :plans="plans" 
      :initialPlanId="selectedPlanId"
      :userInfo="userInfo"
    />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { UserFilled, Trophy, Calendar, Message, Clock, InfoFilled, Bell } from '@element-plus/icons-vue'
import PlanCard from '@/components/Member/PlanCard.vue'
import PaymentModal from '@/components/Member/PaymentModal.vue'
import { getUserMemberInfo, getMemberPlans } from '@/api/member'

const loading = ref(true)
const userInfo = ref({})
const plans = ref([])

const paymentVisible = ref(false)
const selectedPlanId = ref('')

onMounted(async () => {
  try {
    const [userRes, planRes] = await Promise.all([
      getUserMemberInfo(),
      getMemberPlans()
    ])
    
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
        currentRights: data.current_rights
      }
    }
    
    if (planRes.success) {
      plans.value = planRes.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
})

const handleBuy = (plan) => {
  selectedPlanId.value = plan.id
  paymentVisible.value = true
}
</script>

<style scoped>
.member-center-page {
  padding: 24px;
  background-color: var(--page-bg-color);
  min-height: 100%;
}

.page-header h2 {
  font-size: 24px;
  color: var(--text-color-primary);
  margin-bottom: 24px;
  font-weight: bold;
}

.user-info-card {
  display: flex;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  padding: 30px;
  gap: 40px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  margin-bottom: 40px;
}

.left-section {
  flex: 0 0 400px;
}

.user-profile {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 30px;
}

.avatar {
  width: 64px;
  height: 64px;
  background: #c0c4cc;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}

.user-base-info {
  flex: 1;
}

.phone {
  font-size: 20px;
  font-weight: bold;
  color: var(--text-color-primary);
  margin-bottom: 8px;
}

.status-text {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.upgrade-btn {
  border-radius: 20px;
  padding: 8px 24px;
}

.info-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-left: 10px;
}

.info-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 14px;
}

.vip-status {
  display: flex;
  align-items: center;
  gap: 10px;
}

.vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #c0c4cc;
  color: #fff;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: bold;
}

.info-item .label {
  color: var(--text-color-secondary);
  width: 100px;
}

.info-item .val {
  color: var(--text-color-primary);
  font-weight: 500;
}

.right-section {
  flex: 1;
  background: var(--dash-box-bg);
  border-radius: 12px;
  padding: 24px;
  border: 1px solid var(--border-color-lighter);
}

.rights-header h3 {
  font-size: 24px;
  font-weight: bold;
  background: linear-gradient(180deg, #7eb8ff, #409eff);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.history-link {
  font-size: 13px;
  color: #409eff;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
}

.rights-grid {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
}

.right-box {
  flex: 1;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.box-title {
  font-size: 12px;
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.box-val {
  font-size: 15px;
  color: var(--text-color-primary);
  font-weight: bold;
}

.section-title {
  text-align: center;
  font-size: 24px;
  color: var(--text-color-primary);
  margin-bottom: 40px;
  font-weight: bold;
}
.rights-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.rights-hint {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 13px;
  color: #409eff;
  line-height: 1.5;
}

.plans-section {
  margin-top: 40px;
}

.plans-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 24px;
  align-items: stretch;
}
</style>
