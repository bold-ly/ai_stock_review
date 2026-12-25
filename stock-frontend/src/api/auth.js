import axios from 'axios'
import request, { buildApiUrl } from '@/utils/request'

/**
 * 获取图形验证码
 */
export function getCaptcha() {
  return request({
    url: '/api/v1/auth/captcha',
    method: 'get',
    timeout: 10000,
    _silent: true
  })
}

/**
 * 获取拼图滑块验证码
 */
export function getSliderCaptcha() {
  return request({
    url: '/api/v1/auth/slider-captcha',
    method: 'get',
    timeout: 10000,
    _silent: true
  })
}

/**
 * 校验拼图滑块并换取一次性 pass_token
 * @param {Object} data - { slider_id, x, duration_ms, track }
 */
export function verifySliderCaptcha(data) {
  return request({
    url: '/api/v1/auth/slider-verify',
    method: 'post',
    data,
    timeout: 10000,
    _silent: true
  })
}

/**
 * 发送短信验证码
 * @param {Object} data - { phone, purpose, captcha_id, captcha_code }
 */
export function sendSms(data) {
  return request({
    url: '/api/v1/auth/send-sms',
    method: 'post',
    data,
    timeout: 15000,
    _silent: true
  })
}

/**
 * 短信验证码登录/自动注册
 * @param {Object} data - { phone, code, agreed_terms }
 */
export function loginBySms(data) {
  return request({
    url: '/api/v1/auth/login-sms',
    method: 'post',
    data,
    timeout: 15000,
    _silent: true
  })
}

/**
 * 忘记密码：短信重置密码
 * @param {Object} data - { phone, sms_code, new_password }
 */
export function resetPassword(data) {
  return request({
    url: '/api/v1/auth/reset-password',
    method: 'post',
    data,
    timeout: 15000,
    _silent: true
  })
}

/**
 * 换绑/绑定手机号
 * @param {Object} data - { phone, sms_code }
 */
export function bindPhone(data) {
  return request({
    url: '/api/v1/auth/bind-phone',
    method: 'post',
    data,
    timeout: 15000
  })
}

/**
 * 服务端登出（吊销 session_id）
 */
export async function logoutApi(token) {
  const { data } = await axios.post(buildApiUrl('/api/v1/auth/logout'), null, {
    headers: { Authorization: 'Bearer ' + token },
    timeout: 5000
  })
  return data
}

/**
 * 用户注册
 * @param {Object} data - { username, password, phone, sms_code, agreed_terms, email?, invite_code? }
 */
export function register(data) {
  return request({
    url: '/api/v1/auth/register',
    method: 'post',
    data,
    timeout: 15000,
    _silent: true  // 由调用方自行处理错误消息
  })
}

/**
 * 用户登录
 * @param {Object} data - { username, password }
 */
export function login(data) {
  return request({
    url: '/api/v1/auth/login',
    method: 'post',
    data,
    timeout: 15000,
    _silent: true  // 由调用方自行处理错误消息
  })
}

/**
 * 获取当前用户信息
 * @param {Object} extraConfig - 额外 Axios 请求配置（如 requireLiveData / _silent）
 */
export function getUserInfo(extraConfig = {}) {
  return request({
    url: '/api/v1/auth/me',
    method: 'get',
    timeout: 15000,
    ...extraConfig
  })
}

/**
 * 更新当前用户信息
 * @param {Object} data - { phone?, email? }
 */
export function updateUserInfo(data) {
  return request({
    url: '/api/v1/auth/me',
    method: 'put',
    data,
    timeout: 15000
  })
}

/**
 * 修改密码
 * @param {Object} data - { old_password, new_password }
 */
export function updatePassword(data) {
  return request({
    url: '/api/v1/auth/password',
    method: 'put',
    data,
    timeout: 15000
  })
}

/**
 * 上传头像
 * @param {FormData} data - 包含文件的 FormData
 */
export function uploadAvatar(data) {
  return request({
    url: '/api/v1/auth/avatar',
    method: 'post',
    data,
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    timeout: 30000
  })
}

/**
 * 获取当前登录用户的持久化偏好（常用直达菜单、最近查看个股等）
 */
export function getUserPreferences() {
  return request({
    url: '/api/v1/auth/preferences',
    method: 'get',
    timeout: 10000,
    _silent: true
  })
}

/**
 * 保存当前登录用户的持久化偏好
 * @param {Object} data - { favorite_menus?, recent_stocks?, extra? }
 */
export function updateUserPreferences(data) {
  return request({
    url: '/api/v1/auth/preferences',
    method: 'put',
    data,
    timeout: 10000,
    _silent: true
  })
}

/**
 * 预校验推荐码是否可用（最小披露，仅返回 valid）
 * @param {string} code
 */
export function checkReferralCode(code) {
  return request({
    url: '/api/v1/auth/referral/check',
    method: 'get',
    params: { code },
    timeout: 8000,
    _silent: true
  })
}

/**
 * 获取当前登录用户的近期安全活动记录（脱敏 IP）
 */
export function getSecurityLogs(limit = 12) {
  return request({
    url: '/api/v1/auth/security/logs',
    method: 'get',
    params: { limit },
    timeout: 10000,
    _silent: true
  })
}
