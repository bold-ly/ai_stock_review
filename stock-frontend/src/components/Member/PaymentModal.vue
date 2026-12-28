<template>
  <el-dialog
    v-model="visible"
    width="700px"
    :show-close="true"
    class="payment-modal"
    append-to-body
    destroy-on-close
    @close="handleClose"
    align-center
  >
    <div class="modal-header">
      <div class="user-info">
        <div class="avatar">
          <el-avatar :size="48" :src="avatarSrc" />
        </div>
        <div class="user-details">
          <div class="phone">{{ userInfo?.phone || '132****9999' }}</div>
          <div class="hint">开通会员享受更多权益</div>
        </div>
      </div>
    </div>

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

    <div class="modal-body" v-if="activePlan">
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

      <div class="payment-panel">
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
          <div class="qr-code-wrapper" v-loading="qrLoading">
            <img v-if="qrUrl" :src="qrUrl" alt="QR Code" class="qr-img" />
            <div class="qr-hint">打开{{ payMethod === 'alipay' ? '支付宝' : '微信' }}扫一扫</div>
          </div>

          <div class="pay-action">
            <el-button class="pay-btn" color="#f56c6c" @click="handleMockPayment">
              <el-icon><Trophy /></el-icon> {{ activePlan.title }}会员开通 (模拟支付)
            </el-button>
            <div class="price-info">
              <span class="agree-text">同意并支付</span>
              <span class="price-currency">¥</span>
              <span class="price-amount">{{ activePlan.price }}</span>
            </div>
            <div class="terms">
              已经阅读并同意 
              <a style="cursor: pointer" @click="handleProtocolClick">续费协议</a> | 
              <a style="cursor: pointer" @click="handleProtocolClick">会员协议</a> | 
              <a style="cursor: pointer" @click="handleProtocolClick">付费协议</a>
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
import { ElMessage } from 'element-plus'
import { resolveUserAvatar } from '@/utils/profileCenter'

const props = defineProps({
  modelValue: Boolean,
  plans: {
    type: Array,
    default: () => [],
  },
  initialPlanId: {
    type: String,
    default: '',
  },
  userInfo: Object,
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const avatarSrc = computed(() => resolveUserAvatar(props.userInfo?.avatar))

const activeTab = ref('')
const activePlan = ref(null)
const payMethod = ref('alipay')
const qrUrl = ref('')
const qrLoading = ref(false)

watch(
  () => [props.modelValue, props.initialPlanId],
  ([open, planId]) => {
    if (!open) return
    activeTab.value = planId || props.plans[0]?.id || ''
    updateActivePlan()
    generateQr()
  },
)

const switchTab = (plan) => {
  if (activeTab.value === plan.id) return
  activeTab.value = plan.id
  updateActivePlan()
  generateQr()
}

const updateActivePlan = () => {
  activePlan.value = props.plans.find(p => String(p.id) === String(activeTab.value)) || null
}

let protocolTimer = null
const handleProtocolClick = () => {
  if (protocolTimer) clearTimeout(protocolTimer)
  protocolTimer = setTimeout(() => {
    ElMessage.info('相关协议内容正在起草中...')
  }, 300)
}

const handleMockPayment = () => {
  if (qrLoading.value) return
  ElMessage.success('模拟支付成功，会员权益已开通！')
  setTimeout(() => {
    handleClose()
  }, 1000)
}

const generateQr = async () => {
  if (!activeTab.value) return
  qrLoading.value = true
  try {
    // 模拟网络请求和扫码占位图 (Mock)
    await new Promise(resolve => setTimeout(resolve, 600))
    qrUrl.value = 'https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=MockPaymentFlow'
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
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 12px;
  overflow: hidden;
  padding: 0;
  background: var(--card-bg-color);
}

:deep(.el-dialog__header) {
  display: none;
}

:deep(.el-dialog__body) {
  padding: 0;
  background: var(--card-bg-color);
}

.modal-header {
  padding: 18px 22px;
  background: var(--card-bg-color);
  border-bottom: 1px dashed var(--dash-link);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 14px;
}

.avatar {
  width: 52px;
  height: 52px;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-link);
  overflow: hidden;
}

.phone {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-top: 4px;
}

.custom-tabs {
  display: flex;
  background: var(--card-bg-color);
  padding: 0 18px;
  border-bottom: 1px dashed var(--dash-link);
}

.custom-tab {
  flex: 1;
  height: 44px;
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
  background: linear-gradient(to right, rgba(243, 169, 83, 0.35), rgba(243, 169, 83, 0.55));
  transform: skewX(-15deg);
  border-radius: 8px 8px 0 0;
  z-index: -1;
  transition: all 0.3s;
}

.tab-text {
  font-weight: 700;
  font-size: var(--dash-content);
  color: var(--text-color-primary);
}

.custom-tab.is-active {
  z-index: 2;
}

.custom-tab.is-active .tab-bg {
  background: var(--card-bg-color);
  border: 2px solid var(--dash-grid-border-accent);
  border-bottom: none;
  transform: skewX(-15deg) scaleY(1.05);
}

.custom-tab.is-active .tab-text {
  color: var(--dash-link);
}

.modal-body {
  display: flex;
  background: var(--card-bg-color);
  padding: 22px;
  gap: 20px;
}

.benefits-panel {
  flex: 0 0 230px;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 18px;
}

.benefits-title {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 18px;
  padding-bottom: 12px;
  border-bottom: 1px dashed var(--dash-link);
}

.benefit-item {
  display: flex;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px dashed var(--dash-link);
}

.benefit-item:last-child {
  border-bottom: none;
}

.icon-wrapper {
  width: 32px;
  height: 32px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #e6a23c;
  flex-shrink: 0;
}

.main-text {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: var(--text-color-primary);
  line-height: 1.5;
}

.sub-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-top: 4px;
}

.payment-panel {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.pay-methods {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;
}

.pay-method {
  flex: 1;
  height: 44px;
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  transition: all 0.2s;
}

.pay-method.active {
  border-color: var(--dash-grid-border-accent);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  font-weight: 700;
}

.pay-icon {
  font-size: calc(var(--dash-content) + 2px);
}

.pay-content {
  display: flex;
  gap: 20px;
  padding-top: 4px;
}

.qr-code-wrapper {
  flex: 0 0 130px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.qr-img {
  width: 130px;
  height: 130px;
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  margin-bottom: 10px;
}

.qr-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  text-align: center;
}

.pay-action {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.pay-btn {
  width: 100%;
  height: 46px;
  font-size: var(--dash-content);
  font-weight: 700;
  margin-bottom: 18px;
  border-radius: 8px;
}

.price-info {
  text-align: right;
  color: #f56c6c;
  margin-bottom: 12px;
}

.agree-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-right: 8px;
}

.price-currency {
  font-size: var(--dash-content);
  font-weight: 700;
}

.price-amount {
  font-size: var(--dash-number-metric);
  font-weight: 700;
}

.terms {
  text-align: right;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.terms a {
  color: var(--dash-link);
  cursor: pointer;
  text-decoration: none;
  font-weight: 700;
}
</style>
