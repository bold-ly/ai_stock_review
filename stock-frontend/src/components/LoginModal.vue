<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="min(420px, calc(100vw - 24px))"
    :close-on-click-modal="false"
    :show-close="true"
    class="login-modal"
    @closed="handleClosed"
  >
    <div class="login-container">
      <!-- 登录模式切换 Tab -->
      <div v-if="mode === 'sms' || mode === 'password'" class="mode-tabs">
        <button
          type="button"
          class="mode-tab"
          :class="{ active: mode === 'sms' }"
          @click="switchMode('sms')"
        >
          短信快捷登录
        </button>
        <button
          type="button"
          class="mode-tab"
          :class="{ active: mode === 'password' }"
          @click="switchMode('password')"
        >
          密码登录
        </button>
      </div>

      <!-- 1. 短信登录 -->
      <el-form
        v-if="mode === 'sms'"
        ref="smsFormRef"
        :model="smsForm"
        :rules="smsRules"
        @submit.prevent="submitSmsLogin"
      >
        <el-form-item prop="phone">
          <el-input
            v-model="smsForm.phone"
            placeholder="请输入手机号"
            clearable
            :prefix-icon="Phone"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="captchaCode">
          <div class="code-input-container">
            <el-input
              v-model="smsForm.captchaCode"
              placeholder="图形验证码（发短信前填写）"
              maxlength="6"
              :prefix-icon="Picture"
              size="large"
              class="code-input"
            />
            <button
              type="button"
              class="captcha-box"
              title="点击刷新图形验证码"
              @click="refreshCaptcha"
            >
              <img v-if="captchaImage" :src="captchaImage" alt="图形验证码" />
              <span v-else class="captcha-placeholder">点击获取</span>
            </button>
          </div>
        </el-form-item>

        <el-form-item prop="code">
          <div class="code-input-container">
            <el-input
              v-model="smsForm.code"
              placeholder="请输入6位短信验证码"
              maxlength="6"
              :prefix-icon="Key"
              size="large"
              class="code-input"
            />
            <el-button
              type="primary"
              plain
              size="large"
              :loading="smsSending"
              :disabled="smsSending || smsRemaining(smsForm.phone) > 0 || !isSmsPhoneValid || !smsForm.captchaCode"
              @click="handleSendSms('login', smsForm.phone, smsForm.captchaCode)"
              class="send-btn"
            >
              {{ smsRemaining(smsForm.phone) > 0 ? `${smsRemaining(smsForm.phone)}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>

        <div v-if="smsInviteSource === 'auto' && smsForm.inviteCode" class="referral-auto-banner">
          <span>已应用好友推荐码 <b class="num-text">{{ smsForm.inviteCode }}</b>（新用户注册共享 10 天体验）</span>
          <a href="javascript:void(0)" @click="clearSmsInvite">清除</a>
        </div>
        <el-form-item v-else prop="inviteCode">
          <el-input
            v-model="smsForm.inviteCode"
            placeholder="推荐码（选填，新号注册共得10天全功能体验）"
            clearable
            maxlength="20"
            size="large"
            @input="smsInviteSource = 'manual'"
          />
        </el-form-item>

        <div class="terms-row">
          <el-checkbox v-model="agreedTerms">
            <span class="terms-text">
              我已阅读并同意
              <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
              <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
              与
              <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
            </span>
          </el-checkbox>
        </div>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          native-type="submit"
        >
          登录 / 注册
        </el-button>

        <div class="login-links">
          <span class="muted-hint">未注册手机号验证后自动创建账号</span>
          <a href="javascript:void(0)" @click="switchMode('register')">账号密码注册</a>
        </div>
      </el-form>

      <!-- 2. 密码登录 -->
      <el-form
        v-else-if="mode === 'password'"
        ref="pwdFormRef"
        :model="pwdForm"
        :rules="pwdRules"
        @submit.prevent="submitPasswordLogin"
      >
        <el-form-item prop="username">
          <el-input
            v-model="pwdForm.username"
            placeholder="请输入用户名 / 手机号 / 邮箱"
            clearable
            :prefix-icon="User"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="password">
          <el-input
            v-model="pwdForm.password"
            type="password"
            show-password
            placeholder="请输入密码"
            :prefix-icon="Lock"
            size="large"
          />
        </el-form-item>

        <el-form-item v-if="requirePwdCaptcha" prop="captchaCode">
          <div class="code-input-container">
            <el-input
              v-model="pwdForm.captchaCode"
              placeholder="请输入图形验证码"
              maxlength="6"
              :prefix-icon="Picture"
              size="large"
              class="code-input"
            />
            <button
              type="button"
              class="captcha-box"
              title="点击刷新图形验证码"
              @click="refreshCaptcha"
            >
              <img v-if="captchaImage" :src="captchaImage" alt="图形验证码" />
              <span v-else class="captcha-placeholder">点击获取</span>
            </button>
          </div>
        </el-form-item>

        <div class="pwd-meta-row">
          <el-checkbox v-model="rememberMe">记住账号</el-checkbox>
          <a href="javascript:void(0)" @click="switchMode('reset')">忘记密码？</a>
        </div>

        <div class="terms-row">
          <el-checkbox v-model="agreedTerms">
            <span class="terms-text">
              我已阅读并同意
              <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
              <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
              与
              <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
            </span>
          </el-checkbox>
        </div>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          native-type="submit"
        >
          立即登录
        </el-button>

        <div class="login-links">
          <span>还没有账号？</span>
          <a href="javascript:void(0)" @click="switchMode('register')">立即注册</a>
        </div>
      </el-form>

      <!-- 3. 账号注册（强制手机+短信核验） -->
      <el-form
        v-else-if="mode === 'register'"
        ref="regFormRef"
        :model="regForm"
        :rules="regRules"
        @submit.prevent="submitRegister"
      >
        <el-form-item prop="phone">
          <el-input
            v-model="regForm.phone"
            placeholder="请输入手机号"
            clearable
            :prefix-icon="Phone"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="captchaCode">
          <div class="code-input-container">
            <el-input
              v-model="regForm.captchaCode"
              placeholder="图形验证码"
              maxlength="6"
              :prefix-icon="Picture"
              size="large"
              class="code-input"
            />
            <button
              type="button"
              class="captcha-box"
              title="点击刷新图形验证码"
              @click="refreshCaptcha"
            >
              <img v-if="captchaImage" :src="captchaImage" alt="图形验证码" />
              <span v-else class="captcha-placeholder">点击获取</span>
            </button>
          </div>
        </el-form-item>

        <el-form-item prop="smsCode">
          <div class="code-input-container">
            <el-input
              v-model="regForm.smsCode"
              placeholder="6位短信验证码"
              maxlength="6"
              :prefix-icon="Key"
              size="large"
              class="code-input"
            />
            <el-button
              type="primary"
              plain
              size="large"
              :loading="smsSending"
              :disabled="smsSending || smsRemaining(regForm.phone) > 0 || !/^1[3-9]\d{9}$/.test(regForm.phone) || !regForm.captchaCode"
              @click="handleSendSms('register', regForm.phone, regForm.captchaCode)"
              class="send-btn"
            >
              {{ smsRemaining(regForm.phone) > 0 ? `${smsRemaining(regForm.phone)}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>

        <el-form-item prop="password">
          <el-input
            v-model="regForm.password"
            type="password"
            show-password
            placeholder="设置密码（6~20位，含字母和数字）"
            :prefix-icon="Lock"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="confirmPassword">
          <el-input
            v-model="regForm.confirmPassword"
            type="password"
            show-password
            placeholder="请再次确认密码"
            :prefix-icon="Lock"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="inviteCode">
          <el-input
            v-model="regForm.inviteCode"
            @input="regInviteSource = 'manual'"
            placeholder="邀请码（选填）"
            clearable
            size="large"
          />
        </el-form-item>

        <div class="terms-row">
          <el-checkbox v-model="agreedTerms">
            <span class="terms-text">
              我已阅读并同意
              <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
              <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
              与
              <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
            </span>
          </el-checkbox>
        </div>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          native-type="submit"
        >
          完成注册
        </el-button>

        <div class="login-links">
          <a href="javascript:void(0)" @click="switchMode('sms')">返回登录</a>
        </div>
      </el-form>

      <!-- 4. 忘记密码 / 短信重置 -->
      <el-form
        v-else-if="mode === 'reset'"
        ref="resetFormRef"
        :model="resetForm"
        :rules="resetRules"
        @submit.prevent="submitResetPassword"
      >
        <el-form-item prop="phone">
          <el-input
            v-model="resetForm.phone"
            placeholder="请输入已注册手机号"
            clearable
            :prefix-icon="Phone"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="captchaCode">
          <div class="code-input-container">
            <el-input
              v-model="resetForm.captchaCode"
              placeholder="图形验证码"
              maxlength="6"
              :prefix-icon="Picture"
              size="large"
              class="code-input"
            />
            <button
              type="button"
              class="captcha-box"
              title="点击刷新图形验证码"
              @click="refreshCaptcha"
            >
              <img v-if="captchaImage" :src="captchaImage" alt="图形验证码" />
              <span v-else class="captcha-placeholder">点击获取</span>
            </button>
          </div>
        </el-form-item>

        <el-form-item prop="smsCode">
          <div class="code-input-container">
            <el-input
              v-model="resetForm.smsCode"
              placeholder="6位短信验证码"
              maxlength="6"
              :prefix-icon="Key"
              size="large"
              class="code-input"
            />
            <el-button
              type="primary"
              plain
              size="large"
              :loading="smsSending"
              :disabled="smsSending || smsRemaining(resetForm.phone) > 0 || !/^1[3-9]\d{9}$/.test(resetForm.phone) || !resetForm.captchaCode"
              @click="handleSendSms('reset_password', resetForm.phone, resetForm.captchaCode)"
              class="send-btn"
            >
              {{ smsRemaining(resetForm.phone) > 0 ? `${smsRemaining(resetForm.phone)}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>

        <el-form-item prop="newPassword">
          <el-input
            v-model="resetForm.newPassword"
            type="password"
            show-password
            placeholder="设置新密码（6~20位，含字母和数字）"
            :prefix-icon="Lock"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="confirmPassword">
          <el-input
            v-model="resetForm.confirmPassword"
            type="password"
            show-password
            placeholder="再次输入新密码"
            :prefix-icon="Lock"
            size="large"
          />
        </el-form-item>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          native-type="submit"
        >
          重置密码
        </el-button>

        <div class="login-links">
          <a href="javascript:void(0)" @click="switchMode('password')">返回密码登录</a>
        </div>
      </el-form>
    </div>

    <LegalAgreementModal ref="agreementModalRef" />
    <SliderVerifyModal ref="sliderModalRef" />
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { User, Lock, Key, Phone, Picture } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  getCaptcha,
  sendSms,
  loginBySms,
  login as loginApi,
  register as registerApi,
  resetPassword as resetPasswordApi
} from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { useSmsCooldown } from '@/composables/useSmsCooldown'
import { getStoredReferral, clearStoredReferral, isVirtualCarrierPhone, buildInvitePayload } from '@/utils/referral'
import LegalAgreementModal from '@/components/LegalAgreementModal.vue'
import SliderVerifyModal from '@/components/SliderVerifyModal.vue'

const visible = ref(false)
const mode = ref('sms') // 'sms' | 'password' | 'register' | 'reset'
const loading = ref(false)
const smsSending = ref(false)
const agreedTerms = ref(false)
const rememberMe = ref(!!localStorage.getItem('remember_username'))
const requirePwdCaptcha = ref(false)
const captchaId = ref('')
const captchaImage = ref('')

const smsFormRef = ref(null)
const pwdFormRef = ref(null)
const regFormRef = ref(null)
const resetFormRef = ref(null)
const agreementModalRef = ref(null)
const sliderModalRef = ref(null)

const userStore = useUserStore()

const smsForm = ref({ phone: '', captchaCode: '', code: '', inviteCode: '' })
const smsInviteSource = ref('manual')
const regInviteSource = ref('manual')
const pwdForm = ref({
  username: localStorage.getItem('remember_username') || '',
  password: '',
  captchaCode: ''
})
const regForm = ref({
  phone: '',
  captchaCode: '',
  smsCode: '',
  password: '',
  confirmPassword: '',
  inviteCode: ''
})
const resetForm = ref({
  phone: '',
  captchaCode: '',
  smsCode: '',
  newPassword: '',
  confirmPassword: ''
})

const dialogTitle = computed(() => {
  if (mode.value === 'register') return '注册账号'
  if (mode.value === 'reset') return '找回 / 重置密码'
  return '登录 / 注册'
})

const isSmsPhoneValid = computed(() => /^1[3-9]\d{9}$/.test(smsForm.value.phone))

const phoneRule = [
  { required: true, message: '请输入手机号', trigger: 'blur' },
  { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
  {
    validator: (_rule, val, cb) => {
      if (isVirtualCarrierPhone(val)) cb(new Error('暂不支持虚拟运营商号段，请使用常用实名手机号'))
      else cb()
    },
    trigger: 'blur'
  }
]
const passwordComplexityRules = [
  { required: true, message: '请输入密码', trigger: 'blur' },
  { min: 6, max: 20, message: '密码长度需在 6~20 位之间', trigger: 'blur' },
  { pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/, message: '密码必须同时包含字母和数字', trigger: 'blur' }
]

const smsRules = {
  phone: phoneRule,
  code: [
    { required: true, message: '请输入6位短信验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ]
}
const pwdRules = {
  username: [{ required: true, message: '请输入账号/手机号/邮箱', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  captchaCode: [{ required: true, message: '请输入图形验证码', trigger: 'blur' }]
}
const regRules = {
  phone: phoneRule,
  smsCode: [
    { required: true, message: '请输入6位短信验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ],
  password: passwordComplexityRules,
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule, val, cb) => {
        if (val !== regForm.value.password) cb(new Error('两次输入的密码不一致'))
        else cb()
      },
      trigger: 'blur'
    }
  ]
}
const resetRules = {
  phone: phoneRule,
  smsCode: [
    { required: true, message: '请输入6位短信验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ],
  newPassword: passwordComplexityRules,
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, val, cb) => {
        if (val !== resetForm.value.newPassword) cb(new Error('两次输入的密码不一致'))
        else cb()
      },
      trigger: 'blur'
    }
  ]
}

const refreshCaptcha = async () => {
  try {
    const res = await getCaptcha()
    if (res?.success && res.data) {
      captchaId.value = res.data.captcha_id
      captchaImage.value = res.data.image
    }
  } catch {
    // 静默处理
  }
}

const openAgreement = (tab) => {
  agreementModalRef.value?.open(tab)
}

const applyStoredReferral = () => {
  const stored = getStoredReferral()
  if (stored?.code) {
    if (!smsForm.value.inviteCode) {
      smsForm.value.inviteCode = stored.code
      smsInviteSource.value = 'auto'
    }
    if (!regForm.value.inviteCode) {
      regForm.value.inviteCode = stored.code
      regInviteSource.value = 'auto'
    }
  }
}

const clearSmsInvite = () => {
  smsForm.value.inviteCode = ''
  smsInviteSource.value = 'manual'
  if (regInviteSource.value === 'auto') {
    regForm.value.inviteCode = ''
    regInviteSource.value = 'manual'
  }
  clearStoredReferral()
}

const switchMode = (nextMode) => {
  mode.value = nextMode
  applyStoredReferral()
  refreshCaptcha()
}

const open = (initialMode = 'sms') => {
  mode.value = initialMode
  visible.value = true
  applyStoredReferral()
  refreshCooldown()
  refreshCaptcha()
}

const handleClosed = () => {
  smsForm.value = { phone: '', captchaCode: '', code: '', inviteCode: '' }
  smsInviteSource.value = 'manual'
  pwdForm.value.password = ''
  pwdForm.value.captchaCode = ''
  regForm.value = { phone: '', captchaCode: '', smsCode: '', password: '', confirmPassword: '', inviteCode: '' }
  regInviteSource.value = 'manual'
  resetForm.value = { phone: '', captchaCode: '', smsCode: '', newPassword: '', confirmPassword: '' }
  requirePwdCaptcha.value = false
  agreedTerms.value = false
}

const { remaining: smsRemaining, start: startCooldown, refresh: refreshCooldown } = useSmsCooldown()

const extractErrMsg = (err, fallback) => {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (detail && typeof detail.message === 'string') return detail.message
  return err?.response?.data?.message || fallback
}

const handleSendSms = async (purpose, phone, capCode) => {
  if (smsSending.value || smsRemaining(phone) > 0) return
  if (!/^1[3-9]\d{9}$/.test(phone)) {
    ElMessage.warning('请先输入正确的手机号')
    return
  }
  if (purpose !== 'reset_password' && isVirtualCarrierPhone(phone)) {
    ElMessage.warning('暂不支持虚拟运营商号段，请使用常用实名手机号')
    return
  }
  if (!captchaId.value || !capCode) {
    ElMessage.warning('请先输入图形验证码')
    return
  }
  smsSending.value = true
  try {
    const res = await sendSms({
      phone,
      purpose,
      captcha_id: captchaId.value,
      captcha_code: capCode
    })
    if (res?.success) {
      ElMessage.success(res.message || '验证码已发送')
      startCooldown(phone)
      refreshCaptcha()
    }
  } catch (err) {
    const msg = extractErrMsg(err, '发送验证码失败')
    if (msg.includes('频繁')) {
      startCooldown(phone)
    }
    ElMessage.error(msg)
    refreshCaptcha()
  } finally {
    smsSending.value = false
  }
}

const ensureTermsAgreed = () => {
  if (!agreedTerms.value) {
    ElMessage.warning('请先阅读并勾选同意《用户服务协议》《隐私政策》与《投研风险提示》')
    return false
  }
  return true
}

const submitSmsLogin = async () => {
  if (!smsFormRef.value || !ensureTermsAgreed()) return
  await smsFormRef.value.validate(async (valid) => {
    if (!valid) return
    let sliderToken = ''
    try {
      sliderToken = await sliderModalRef.value?.open()
    } catch {
      return
    }
    loading.value = true
    try {
      const res = await loginBySms({
        phone: smsForm.value.phone,
        code: smsForm.value.code,
        slider_pass_token: sliderToken,
        ...buildInvitePayload(smsForm.value.inviteCode, smsInviteSource.value),
        agreed_terms: true
      })
      if (res?.success) {
        clearStoredReferral()
        ElMessage.success('登录成功')
        userStore.login(res.data)
        visible.value = false
      }
    } catch (err) {
      ElMessage.error(extractErrMsg(err, '登录失败，请检查验证码'))
    } finally {
      loading.value = false
    }
  })
}

const submitPasswordLogin = async () => {
  if (!pwdFormRef.value || !ensureTermsAgreed()) return
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    let sliderToken = ''
    try {
      sliderToken = await sliderModalRef.value?.open()
    } catch {
      return
    }
    loading.value = true
    try {
      const res = await loginApi({
        username: pwdForm.value.username,
        password: pwdForm.value.password,
        captcha_id: requirePwdCaptcha.value ? captchaId.value : undefined,
        captcha_code: requirePwdCaptcha.value ? pwdForm.value.captchaCode : undefined,
        slider_pass_token: sliderToken,
        agreed_terms: true
      })
      if (res?.success) {
        if (rememberMe.value) {
          localStorage.setItem('remember_username', pwdForm.value.username)
        } else {
          localStorage.removeItem('remember_username')
        }
        ElMessage.success('登录成功')
        userStore.login(res.data)
        visible.value = false
      }
    } catch (err) {
      const detail = err?.response?.data?.data ?? err?.response?.data?.detail
      if (detail?.require_captcha) {
        requirePwdCaptcha.value = true
        pwdForm.value.captchaCode = ''
        refreshCaptcha()
      }
      ElMessage.error(extractErrMsg(err, '用户名或密码错误'))
    } finally {
      loading.value = false
    }
  })
}

const submitRegister = async () => {
  if (!regFormRef.value || !ensureTermsAgreed()) return
  await regFormRef.value.validate(async (valid) => {
    if (!valid) return
    let sliderToken = ''
    try {
      sliderToken = await sliderModalRef.value?.open()
    } catch {
      return
    }
    loading.value = true
    try {
      const res = await registerApi({
        username: regForm.value.phone,
        phone: regForm.value.phone,
        sms_code: regForm.value.smsCode,
        password: regForm.value.password,
        ...buildInvitePayload(regForm.value.inviteCode, regInviteSource.value),
        slider_pass_token: sliderToken,
        agreed_terms: true
      })
      if (res?.success) {
        clearStoredReferral()
        ElMessage.success('注册成功，请使用手机号或密码登录')
        pwdForm.value.username = regForm.value.phone
        switchMode('password')
      }
    } catch (err) {
      ElMessage.error(extractErrMsg(err, '注册失败，请检查输入信息'))
    } finally {
      loading.value = false
    }
  })
}

const submitResetPassword = async () => {
  if (!resetFormRef.value) return
  await resetFormRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      const res = await resetPasswordApi({
        phone: resetForm.value.phone,
        sms_code: resetForm.value.smsCode,
        new_password: resetForm.value.newPassword
      })
      if (res?.success) {
        ElMessage.success(res.message || '密码重置成功，请重新登录')
        pwdForm.value.username = resetForm.value.phone
        switchMode('password')
      }
    } catch (err) {
      ElMessage.error(extractErrMsg(err, '重置密码失败'))
    } finally {
      loading.value = false
    }
  })
}

defineExpose({ open })
</script>

<style scoped>
.login-container {
  padding: 6px 14px 4px;
}
.mode-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 4px;
  margin-bottom: 18px;
  border-radius: 10px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}
.mode-tab {
  border: none;
  background: transparent;
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  transition: all 0.2s;
}
.mode-tab.active {
  background: var(--dash-surface-card, var(--el-bg-color));
  color: var(--el-color-primary);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}
.code-input-container {
  display: flex;
  gap: 10px;
  width: 100%;
  align-items: center;
}
.code-input {
  flex: 1;
}
.send-btn {
  width: 112px;
  flex-shrink: 0;
}
.captcha-box {
  width: 112px;
  height: 40px;
  padding: 0;
  border-radius: 6px;
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: #0f172a;
  cursor: pointer;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.captcha-box img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.captcha-placeholder {
  font-size: 12px;
  color: #94a3b8;
}
.pwd-meta-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: -4px 0 10px;
  font-size: 13px;
}
.pwd-meta-row a,
.login-links a {
  color: var(--el-color-primary);
  text-decoration: none;
}
.terms-row {
  margin: 4px 0 12px;
}
.terms-text {
  font-size: 12px;
  line-height: 1.5;
  white-space: normal;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.terms-text a {
  color: var(--el-color-primary);
  text-decoration: none;
}
.submit-btn {
  width: 100%;
}
.login-links {
  margin-top: 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.muted-hint {
  opacity: 0.85;
}
.referral-auto-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 14px;
  border-radius: 8px;
  font-size: 12px;
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary) 28%, transparent);
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.referral-auto-banner a {
  color: var(--el-color-primary);
  text-decoration: none;
  flex-shrink: 0;
}
.num-text {
  font-variant-numeric: tabular-nums;
}
:deep(.el-dialog__body) {
  padding-top: 8px;
}
</style>
