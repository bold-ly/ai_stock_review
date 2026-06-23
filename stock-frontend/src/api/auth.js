import request from '@/utils/request'

/**
 * 用户注册
 * @param {Object} data - { username, password, phone?, email?, inviteCode? }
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
 */
export function getUserInfo() {
  return request({
    url: '/api/v1/auth/me',
    method: 'get',
    timeout: 15000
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
