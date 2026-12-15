<template>
  <div class="profile-container">
    <el-row :gutter="24">
      <!-- 左侧个人信息总览 -->
      <el-col :span="8" :xs="24">
        <el-card class="profile-card" shadow="hover">
          <div class="avatar-wrapper">
            <el-upload
              class="avatar-uploader"
              action="#"
              :show-file-list="false"
              :auto-upload="false"
              :on-change="handleAvatarChange"
              accept="image/*"
            >
              <el-avatar v-if="localUserInfo.avatar" :size="100" :src="localUserInfo.avatar" />
              <el-avatar v-else :size="100" class="default-avatar">{{ avatarText }}</el-avatar>
              <div class="avatar-mask">
                <el-icon :size="24" color="#fff"><Camera /></el-icon>
              </div>
            </el-upload>
          </div>
          
          <div class="user-main-info">
            <h2 class="nickname">{{ displayName }}</h2>
            <div class="vip-badge-wrapper" v-if="localUserInfo.vip_name">
              <el-tag type="warning" effect="dark" round>
                <el-icon><Star /></el-icon> {{ localUserInfo.vip_name }}
              </el-tag>
            </div>
          </div>
          
          <div class="user-sub-info">
            <div class="info-item">
              <span class="label">用户名：</span>
              <span class="value">{{ localUserInfo.username || '--' }}</span>
            </div>
            <div class="info-item">
              <span class="label">注册时间：</span>
              <span class="value">{{ formatDate(localUserInfo.created_at) }}</span>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧详细设置 -->
      <el-col :span="16" :xs="24">
        <el-card class="settings-card" shadow="hover">
          <el-tabs v-model="activeTab">
            
            <!-- 基本信息 -->
            <el-tab-pane label="基本信息" name="basic">
              <el-form 
                ref="basicFormRef" 
                :model="basicForm" 
                :rules="basicRules" 
                label-width="80px" 
                class="settings-form"
              >
                <el-form-item label="昵称" prop="nickname">
                  <el-input v-model="basicForm.nickname" placeholder="请输入昵称" maxlength="20" />
                </el-form-item>
                <el-form-item label="手机号">
                  <span>{{ localUserInfo.phone || '未绑定' }}</span>
                  <el-button link type="primary" @click="openPhoneDialog">{{ localUserInfo.phone ? '换绑手机号' : '绑定手机号' }}</el-button>
                </el-form-item>
                <el-form-item label="邮箱" prop="email">
                  <el-input v-model="basicForm.email" placeholder="请输入邮箱" />
                </el-form-item>
                <el-form-item>
                  <el-button type="primary" :loading="basicLoading" @click="submitBasicInfo">
                    保存修改
                  </el-button>
                </el-form-item>
              </el-form>
            </el-tab-pane>

            <!-- 安全设置 -->
            <el-tab-pane label="安全设置" name="security">
              <el-form 
                ref="pwdFormRef" 
                :model="pwdForm" 
                :rules="pwdRules" 
                label-width="100px" 
                class="settings-form"
              >
                <el-alert
                  title="修改密码后，您需要使用新密码重新登录系统。"
                  type="warning"
                  show-icon
                  :closable="false"
                  style="margin-bottom: 20px;"
                />
                <el-form-item label="原密码" prop="old_password">
                  <el-input 
                    v-model="pwdForm.old_password" 
                    type="password" 
                    show-password 
                    placeholder="请输入当前密码" 
                  />
                </el-form-item>
                <el-form-item label="新密码" prop="new_password">
                  <el-input 
                    v-model="pwdForm.new_password" 
                    type="password" 
                    show-password 
                    placeholder="请输入新密码" 
                  />
                </el-form-item>
                <el-form-item label="确认新密码" prop="confirm_password">
                  <el-input 
                    v-model="pwdForm.confirm_password" 
                    type="password" 
                    show-password 
                    placeholder="请再次输入新密码" 
                  />
                </el-form-item>
                <el-form-item>
                  <el-button type="primary" :loading="pwdLoading" @click="submitPassword">
                    修改密码
                  </el-button>
                </el-form-item>
              </el-form>
            </el-tab-pane>

          </el-tabs>
        </el-card>
      </el-col>
    </el-row>
  </div>
    <el-dialog v-model="phoneDialog" title="绑定手机号" width="min(440px, calc(100vw - 24px))" append-to-body>
      <el-form label-position="top" @submit.prevent="submitPhone">
        <el-form-item label="新手机号">
          <el-input v-model.trim="phoneForm.phone" aria-label="新手机号" maxlength="11" inputmode="tel" />
        </el-form-item>
        <el-form-item label="图形验证码">
          <div class="phone-verification">
            <el-input v-model.trim="phoneForm.captcha" aria-label="图形验证码" maxlength="6" />
            <el-button aria-label="刷新图形验证码" @click="refreshPhoneCaptcha">
              <img v-if="phoneCaptcha?.image" :src="phoneCaptcha.image" alt="图形验证码" />
              <span v-else>获取图形验证码</span>
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="短信验证码">
          <div class="phone-verification">
            <el-input v-model.trim="phoneForm.code" aria-label="短信验证码" maxlength="6" inputmode="numeric" autocomplete="one-time-code" />
            <el-button :loading="phoneSending" :disabled="!validPhone || !phoneForm.captcha || !phoneCaptcha || remaining(phoneForm.phone) > 0" @click="sendPhoneCode">
              {{ remaining(phoneForm.phone) ? remaining(phoneForm.phone) + 's 后重发' : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>
        <el-button type="primary" native-type="submit" :loading="phoneSaving" :disabled="!validPhone || !/^\d{6}$/.test(phoneForm.code)">
          确认绑定
        </el-button>
      </el-form>
    </el-dialog>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Camera, Star } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { updateUserInfo, updatePassword, uploadAvatar, getCaptcha, sendSms, bindPhone } from '@/api/auth'

import { useSmsCooldown } from '@/composables/useSmsCooldown'

const router = useRouter()
const userStore = useUserStore()

// 本地用户信息拷贝，避免直接修改 store
const localUserInfo = ref({})
const activeTab = ref('basic')

// 格式化时间
const formatDate = (dateStr) => {
  if (!dateStr) return '--'
  return new Date(dateStr).toLocaleDateString()
}

const displayName = computed(() => {
  return localUserInfo.value.nickname || localUserInfo.value.phone || localUserInfo.value.username || '未设置'
})

const avatarText = computed(() => {
  const name = displayName.value || '用'
  return name.charAt(0).toUpperCase()
})

// === 基本信息表单 ===
const basicFormRef = ref(null)
const basicLoading = ref(false)
const basicForm = ref({
  nickname: '',
  email: ''
})

const basicRules = {
  email: [
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }
  ]
}

const phoneDialog = ref(false)
const phoneForm = ref({ phone: '', captcha: '', code: '' })
const phoneCaptcha = ref(null)
const phoneSending = ref(false)
const phoneSaving = ref(false)
const validPhone = computed(() => /^1[3-9]\d{9}$/.test(phoneForm.value.phone))
const { remaining, start: startCooldown } = useSmsCooldown()
let captchaRequest = 0

async function refreshPhoneCaptcha() {
  const request = ++captchaRequest
  phoneCaptcha.value = null
  phoneForm.value.captcha = ''
  try {
    const result = await getCaptcha()
    if (request === captchaRequest && result.success) phoneCaptcha.value = result.data
  } catch {
    ElMessage.warning('获取图形验证码失败，请重试')
  }
}

function openPhoneDialog() {
  phoneForm.value = { phone: '', captcha: '', code: '' }
  phoneDialog.value = true
  refreshPhoneCaptcha()
}

async function sendPhoneCode() {
  const { phone, captcha } = phoneForm.value
  if (!validPhone.value || !captcha || !phoneCaptcha.value || remaining(phone) || phoneSending.value) return
  phoneSending.value = true
  try {
    const result = await sendSms({ phone, purpose: 'bind_phone', captcha_id: phoneCaptcha.value.captcha_id, captcha_code: captcha })
    if (!result.success) return
    startCooldown(phone)
    ElMessage.success('验证码已发送')
  } catch (error) {
    const message = error.response?.data?.message || '短信发送失败'
    if (message.includes('频繁')) startCooldown(phone)
    if (!error?._handled) ElMessage.error(message)
  } finally {
    phoneSending.value = false
    if (phoneDialog.value) refreshPhoneCaptcha()
  }
}

async function submitPhone() {
  if (!validPhone.value || !/^\d{6}$/.test(phoneForm.value.code) || phoneSaving.value) return
  phoneSaving.value = true
  try {
    const result = await bindPhone({ phone: phoneForm.value.phone, sms_code: phoneForm.value.code })
    if (!result.success) return
    localUserInfo.value = { ...result.data }
    userStore.setUserInfo(result.data)
    phoneDialog.value = false
    ElMessage.success('手机号已更新')
  } catch (error) {
    if (!error?._handled) ElMessage.error(error.response?.data?.message || '手机号绑定失败')
  } finally {
    phoneSaving.value = false
  }
}

// === 密码表单 ===
const pwdFormRef = ref(null)
const pwdLoading = ref(false)
const pwdForm = ref({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const validateConfirmPwd = (rule, value, callback) => {
  if (value !== pwdForm.value.new_password) {
    callback(new Error('两次输入的新密码不一致'))
  } else {
    callback()
  }
}

const pwdRules = {
  old_password: [
    { required: true, message: '请输入原密码', trigger: 'blur' }
  ],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度需在 6 到 20 个字符', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    { validator: validateConfirmPwd, trigger: 'blur' }
  ]
}

// === 初始化 ===
onMounted(() => {
  if (userStore.userInfo) {
    localUserInfo.value = { ...userStore.userInfo }
    basicForm.value = {
      nickname: userStore.userInfo.nickname || '',
      email: userStore.userInfo.email || ''
    }
  }
})

// === 方法 ===

// 头像修改
const handleAvatarChange = async (uploadFile) => {
  // 由于目前是预留接口阶段，直接调用 uploadAvatar 可能会报错 404
  // 这里做个前端拦截演示，等后端接好后移除即可
  const file = uploadFile.raw
  if (!file.type.startsWith('image/')) {
    ElMessage.error('请选择图片文件')
    return
  }
  
  const formData = new FormData()
  formData.append('file', file)
  
  try {
    const res = await uploadAvatar(formData)
    if (res.success && res.data?.url) {
      localUserInfo.value.avatar = res.data.url
      userStore.setUserInfo({ ...userStore.userInfo, avatar: res.data.url })
      ElMessage.success('头像上传成功')
    } else {
      ElMessage.error(res.message || '上传失败')
    }
  } catch (error) {
    console.warn('后端头像上传接口待实现', error)
    // 模拟成功用于前端展示
    const reader = new FileReader()
    reader.onload = (e) => {
      localUserInfo.value.avatar = e.target.result
      userStore.setUserInfo({ ...userStore.userInfo, avatar: e.target.result })
    }
    reader.readAsDataURL(file)
    ElMessage.success('头像修改成功 (前端模拟)')
  }
}

// 提交基本信息
const submitBasicInfo = async () => {
  if (!basicFormRef.value) return
  await basicFormRef.value.validate(async (valid) => {
    if (valid) {
      basicLoading.value = true
      try {
        const res = await updateUserInfo(basicForm.value)
        if (res.success) {
          ElMessage.success('资料已更新')
          // 更新本地状态
          localUserInfo.value = { ...localUserInfo.value, ...basicForm.value }
          userStore.setUserInfo({ ...userStore.userInfo, ...basicForm.value })
        } else {
          ElMessage.error(res.message || '更新失败')
        }
      } catch (error) {
        if (!error?._handled) ElMessage.error(error.response?.data?.message || '资料更新失败')
      } finally {
        basicLoading.value = false
      }
    }
  })
}

// 提交密码修改
const submitPassword = async () => {
  if (!pwdFormRef.value) return
  await pwdFormRef.value.validate(async (valid) => {
    if (valid) {
      pwdLoading.value = true
      try {
        const res = await updatePassword({
          old_password: pwdForm.value.old_password,
          new_password: pwdForm.value.new_password
        })
        if (res.success) {
          ElMessage.success('密码修改成功，请重新登录')
          userStore.logout({ revoke: false })
          router.push('/login')
        } else {
          ElMessage.error(res.message || '密码修改失败')
        }
      } catch (error) {
        console.warn('后端密码修改接口待实现', error)
        // 模拟失败或成功
        ElMessage.error('后端接口暂未实现，稍后联调')
      } finally {
        pwdLoading.value = false
      }
    }
  })
}
</script>

<style scoped>
.profile-container {
  padding: 24px;
  background-color: var(--bg-color-page, #f0f2f5);
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
}

.profile-card {
  text-align: center;
  border-radius: 8px;
  margin-bottom: 24px;
}

.avatar-wrapper {
  position: relative;
  width: 100px;
  height: 100px;
  margin: 0 auto 20px;
  cursor: pointer;
}

.avatar-uploader {
  width: 100%;
  height: 100%;
}

.default-avatar {
  background-color: var(--el-color-primary);
  color: #fff;
  font-size: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 鼠标悬停时的遮罩层 */
.avatar-mask {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.avatar-wrapper:hover .avatar-mask {
  opacity: 1;
}

.user-main-info {
  margin-bottom: 24px;
}

.nickname {
  margin: 0 0 12px;
  font-size: 24px;
  font-weight: 600;
  color: var(--text-color-primary, #303133);
}

.vip-badge-wrapper {
  display: flex;
  justify-content: center;
}

.user-sub-info {
  border-top: 1px solid var(--border-color-light, #ebeef5);
  padding-top: 20px;
  text-align: left;
}

.info-item {
  margin-bottom: 12px;
  font-size: 14px;
}

.info-item .label {
  color: var(--text-color-secondary, #909399);
}

.info-item .value {
  color: var(--text-color-regular, #606266);
}

.settings-card {
  border-radius: 8px;
  min-height: 400px;
}

.settings-form {
  max-width: 500px;
  margin-top: 20px;
}

/* 适配移动端 */
@media screen and (max-width: 768px) {
  .profile-container {
    padding: 12px;
  }
}
.phone-verification {
  display: flex;
  gap: 8px;
  width: 100%;

  .el-input { min-width: 0; }
  img { height: 24px; }
}
</style>
