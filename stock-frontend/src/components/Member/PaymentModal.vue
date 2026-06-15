<template>
  <el-dialog
    v-model="visible"
    width="680px"
    :show-close="true"
    class="payment-modal"
    @close="handleClose"
    align-center
  >
    <div class="modal-header">
      <div class="user-info">
        <div class="avatar">头像</div>
        <div class="user-details">
          <div class="phone">{{ userInfo?.phone || '132****9999' }}</div>
          <div class="hint">开通会员享受更多权益</div>
        </div>
      </div>
    </div>

    <!-- 自定义选项卡 -->
    <div class="custom-tabs">
      <div 
        v-for="plan in plans" 
        :key="plan.id"
        class="custom-tab"
        :class="{ 'is-active': activeTab === plan.id }"
        @click="switchTab(plan)"
      >
        <div class="tab-bg"></div>
        <span class="tab-text">{{ plan.title }}</span>
      </div>
    </div>

    <!-- 弹窗内容区 -->
    <div class="modal-body" v-if="activePlan">
      <!-- 左侧权益 -->
      <div class="benefits-panel">
        <div class="benefits-title">{{ activePlan.title }}尊享权益</div>
        <div class="benefits-list">
          <div v-for="(feature, idx) in activePlan.features" :key="idx" class="benefit-item">
            <div class="icon-wrapper">
              <el-icon v-if="idx === 0"><Monitor /></el-icon>
              <el-icon v-else-if="idx === 1"><Promotion /></el-icon>
              <el-icon v-else><Service /></el-icon>
            </div>
            <div class="benefit-text">
              <div class="main-text">{{ feature.split(':')[0] }}</div>
              <div v-if="feature.split(':')[1]" class="sub-text">{{ feature.split(':')[1] }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧支付 -->
      <div class="payment-panel">
        <!-- 支付方式切换 -->
        <div class="pay-methods">
          <div 
            class="pay-method" 
            :class="{ active: payMethod === 'alipay' }"
            @click="payMethod = 'alipay'"
          >
            <el-icon color="#1677FF" class="pay-icon"><Platform /></el-icon> 支付宝支付
          </div>
          <div 
            class="pay-method" 
            :class="{ active: payMethod === 'wechat' }"
            @click="payMethod = 'wechat'"
          >
            <el-icon color="#09B83E" class="pay-icon"><ChatDotRound /></el-icon> 微信支付
          </div>
        </div>

        <div class="pay-content">
          <!-- 二维码 -->
          <div class="qr-code-wrapper" v-loading="qrLoading">
            <img v-if="qrUrl" :src="qrUrl" alt="QR Code" class="qr-img" />
            <div class="qr-hint">打开{{ payMethod === 'alipay' ? '支付宝' : '微信' }}扫一扫</div>
          </div>

          <!-- 金额与按钮 -->
          <div class="pay-action">
            <el-button class="pay-btn" color="#f56c6c">
              <el-icon><Trophy /></el-icon> {{ activePlan.title }}会员开通
            </el-button>
            <div class="price-info">
              <span class="agree-text">同意并支付</span>
              <span class="price-currency">¥</span>
              <span class="price-amount">{{ activePlan.price }}</span>
            </div>
            <div class="terms">
              已经阅读并同意 <a>续费协议</a> | <a>会员协议</a> | <a>付费协议</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, watch, computed } from 'vue'
import { Platform, ChatDotRound, Monitor, Promotion, Service, Trophy } from '@element-plus/icons-vue'
import { createPaymentOrder } from '@/api/member'

const props = defineProps({
  modelValue: Boolean,
  plans: {
    type: Array,
    default: () => []
  },
  initialPlanId: {
    type: String,
    default: ''
  },
  userInfo: Object
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const activeTab = ref('')
const activePlan = ref(null)
const payMethod = ref('alipay')
const qrUrl = ref('')
const qrLoading = ref(false)

watch(() => props.modelValue, (newVal) => {
  if (newVal) {
    if (props.initialPlanId) {
      activeTab.value = props.initialPlanId
    } else if (props.plans.length > 0) {
      activeTab.value = props.plans[0].id
    }
    updateActivePlan()
    generateQr()
  }
})

const switchTab = (plan) => {
  if (activeTab.value === plan.id) return
  activeTab.value = plan.id
  updateActivePlan()
  generateQr()
}

const updateActivePlan = () => {
  activePlan.value = props.plans.find(p => p.id === activeTab.value)
}

const generateQr = async () => {
  qrLoading.value = true
  try {
    const res = await createPaymentOrder(activeTab.value, payMethod.value)
    if (res.code === 200) {
      qrUrl.value = res.data.qrCodeUrl
    }
  } catch (e) {
    console.error(e)
  } finally {
    qrLoading.value = false
  }
}

watch(payMethod, () => {
  generateQr()
})

const handleClose = () => {
  visible.value = false
  qrUrl.value = ''
}
</script>

<style scoped>
:deep(.el-dialog.payment-modal) {
  border-radius: 16px;
  overflow: hidden;
  padding: 0;
}

:deep(.el-dialog__header) {
  display: none; /* 隐藏默认头部，使用自定义头部 */
}

:deep(.el-dialog__body) {
  padding: 0;
  background: #f5f7fa;
}

.modal-header {
  padding: 20px;
  background: #fff;
  position: relative;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 48px;
  height: 48px;
  background: #e4e7ed;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 12px;
}

.phone {
  font-size: 18px;
  font-weight: bold;
  color: #303133;
}

.hint {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

/* 自定义斜角 Tabs */
.custom-tabs {
  display: flex;
  background: #fff;
  padding: 0 20px;
  margin-top: -10px; /* 向上拉一点 */
}

.custom-tab {
  flex: 1;
  height: 40px;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 1;
}

.tab-bg {
  position: absolute;
  top: 0;
  left: -5px;
  right: -5px;
  bottom: 0;
  background: linear-gradient(to right, #f8dfbc, #f3a953);
  transform: skewX(-15deg);
  border-radius: 8px 8px 0 0;
  z-index: -1;
  transition: all 0.3s;
  opacity: 0.8;
}

.tab-text {
  font-style: italic;
  font-weight: 900;
  font-size: 16px;
  color: #fff;
  text-shadow: 1px 1px 2px rgba(0,0,0,0.2);
}

.custom-tab.is-active {
  z-index: 2;
}

.custom-tab.is-active .tab-bg {
  background: #fff;
  opacity: 1;
  transform: skewX(-15deg) scaleY(1.1);
  box-shadow: 0 -2px 10px rgba(0,0,0,0.05);
}

.custom-tab.is-active .tab-text {
  color: #d38f2a;
  text-shadow: none;
}

/* Modal Body */
.modal-body {
  display: flex;
  background: #fff;
  padding: 24px;
  gap: 24px;
}

.benefits-panel {
  flex: 0 0 220px;
  background: #fef8f0;
  border-radius: 8px;
  padding: 16px;
}

.benefits-title {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 20px;
}

.benefit-item {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.icon-wrapper {
  width: 28px;
  height: 28px;
  background: #fdf6ec;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #e6a23c;
  flex-shrink: 0;
}

.main-text {
  font-size: 13px;
  font-weight: bold;
  color: #303133;
  line-height: 1.4;
}

.sub-text {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.payment-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.pay-methods {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.pay-method {
  flex: 1;
  height: 40px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  font-size: 14px;
  color: #606266;
  transition: all 0.2s;
}

.pay-method.active {
  border-color: #409eff;
  background: #ecf5ff;
  color: #409eff;
  font-weight: bold;
}

.pay-icon {
  font-size: 18px;
}

.pay-content {
  display: flex;
  gap: 24px;
}

.qr-code-wrapper {
  flex: 0 0 120px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.qr-img {
  width: 120px;
  height: 120px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  margin-bottom: 8px;
}

.qr-hint {
  font-size: 12px;
  color: #909399;
}

.pay-action {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.pay-btn {
  width: 100%;
  height: 44px;
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 20px;
}

.price-info {
  text-align: right;
  color: #f56c6c;
  margin-bottom: 12px;
}

.agree-text {
  font-size: 14px;
  color: #606266;
  margin-right: 8px;
}

.price-currency {
  font-size: 16px;
  font-weight: bold;
}

.price-amount {
  font-size: 28px;
  font-weight: bold;
}

.terms {
  text-align: right;
  font-size: 12px;
  color: #909399;
}

.terms a {
  color: #409eff;
  cursor: pointer;
  text-decoration: none;
}
</style>
