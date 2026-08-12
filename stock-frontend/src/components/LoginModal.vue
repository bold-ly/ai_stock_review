<template>
  <el-dialog
    v-model="visible"
    title="登录 / 注册"
    width="400px"
    :close-on-click-modal="false"
    :show-close="true"
    class="login-modal"
    @closed="handleClosed"
  >
    <div class="login-container">
      <div class="login-desc">为了您的账号安全及使用更多功能，请使用手机号登录</div>
      <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent>
        <el-form-item prop="phone">
          <el-input
            v-model="form.phone"
            placeholder="请输入手机号"
            clearable
            :prefix-icon="User"
            size="large"
          />
        </el-form-item>

        <el-form-item prop="code">
          <div class="code-input-container">
            <el-input
              v-model="form.code"
              placeholder="请输入6位验证码"
              maxlength="6"
              :prefix-icon="Key"
              size="large"
              class="code-input"
            />
            <el-button
              type="primary"
              plain
              size="large"
              :disabled="countdown > 0 || !isPhoneValid"
              @click="sendCode"
              class="send-btn"
            >
              {{ countdown > 0 ? `${countdown}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          @click="submitLogin"
        >
          登录 / 注册
        </el-button>
      </el-form>
      <div class="login-footer">
        未注册的手机号验证后自动创建账号
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { User, Key } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import axios from '@/utils/request'
import { useUserStore } from '@/stores/user'

const visible = ref(false)
const formRef = ref(null)
const loading = ref(false)
const countdown = ref(0)
let timer = null

const form = ref({
  phone: '',
  code: ''
})

const userStore = useUserStore()

const rules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }
  ],
  code: [
    { required: true, message: '请输入验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ]
}

const isPhoneValid = computed(() => {
  return /^1[3-9]\d{9}$/.test(form.value.phone)
})

const open = () => {
  visible.value = true
}

const handleClosed = () => {
  form.value.phone = ''
  form.value.code = ''
  if (timer) {
    clearInterval(timer)
    timer = null
  }
  countdown.value = 0
}

const startCountdown = () => {
  countdown.value = 60
  timer = setInterval(() => {
    countdown.value--
    if (countdown.value <= 0) {
      clearInterval(timer)
      timer = null
    }
  }, 1000)
}

const sendCode = async () => {
  if (!isPhoneValid.value) return
  
  try {
    const res = await axios.post('/api/v1/auth/send-sms', { phone: form.value.phone })
    if (res && res.success) {
      ElMessage.success('验证码已发送')
      startCountdown()
    }
  } catch (err) {
    // 错误在 request.js 已处理，如需额外处理可在此进行
  }
}

const submitLogin = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      loading.value = true
      try {
        const res = await axios.post('/api/v1/auth/login-sms', {
          phone: form.value.phone,
          code: form.value.code
        })
        if (res && res.success) {
          ElMessage.success('登录成功')
          userStore.login(res.data)
          visible.value = false
        }
      } catch (err) {
        // ...
      } finally {
        loading.value = false
      }
    }
  })
}

defineExpose({
  open
})
</script>

<style scoped>
.login-container {
  padding: 10px 20px;
}
.login-desc {
  font-size: 14px;
  color: var(--text-color-regular, #606266);
  margin-bottom: 24px;
  text-align: center;
}
.code-input-container {
  display: flex;
  gap: 12px;
  width: 100%;
}
.code-input {
  flex: 1;
}
.send-btn {
  width: 120px;
}
.submit-btn {
  width: 100%;
  margin-top: 10px;
}
.login-footer {
  margin-top: 16px;
  text-align: center;
  font-size: 12px;
  color: var(--text-color-secondary, #909399);
}
:deep(.el-dialog__body) {
  padding-top: 10px;
}
</style>
