import request from '@/utils/request'

/**
 * 获取后台管理概览统计数据 (包含 KPI 和 趋势数据)
 */
export function getAdminOverviewStats() {
  return request({
    url: '/api/v1/admin/stats',
    method: 'get'
  })
}

/**
 * 获取近期用户活动日志 (登录、注册)
 */
export function getRecentUserLogs(params) {
  return request({
    url: '/api/v1/admin/logs',
    method: 'get',
    params
  })
}

/**
 * 获取后台用户列表
 */
export function getAdminUsers(params) {
  return request({
    url: '/api/v1/admin/users',
    method: 'get',
    params
  })
}

/**
 * 新建后台用户
 */
export function createAdminUser(data) {
  return request({
    url: '/api/v1/admin/users',
    method: 'post',
    data
  })
}

/**
 * 更新后台用户信息
 */
export function updateAdminUser(userId, data) {
  return request({
    url: `/api/v1/admin/users/${userId}`,
    method: 'put',
    data
  })
}

/**
 * 删除后台用户
 */
export function deleteAdminUser(userId) {
  return request({
    url: `/api/v1/admin/users/${userId}`,
    method: 'delete'
  })
}

/**
 * 获取后台卡密列表
 */
export function getAdminCdks(params) {
  return request({
    url: '/api/v1/admin/cdks',
    method: 'get',
    params
  })
}

/**
 * 获取大模型 Token 用量统计与折算费用概览
 */
export function getTokenUsageStats(params) {
  return request({
    url: '/api/v1/admin/token-stats',
    method: 'get',
    params
  })
}

/**
 * 获取大模型 Token 消耗流水明细
 */
export function getTokenUsageLogs(params) {
  return request({
    url: '/api/v1/admin/token-logs',
    method: 'get',
    params
  })
}

/**
 * 获取后台 AI 预算与 VIP 日配额配置及今日熔断状态
 */
export function getAiBudgetConfig() {
  return request({
    url: '/api/v1/admin/ai-budget-config',
    method: 'get'
  })
}

/**
 * 更新后台 AI 预算与 VIP 日配额配置（立即生效）
 */
export function updateAiBudgetConfig(data) {
  return request({
    url: '/api/v1/admin/ai-budget-config',
    method: 'put',
    data
  })
}

/**
 * 解除今日全站 Token 熔断状态（保留已预留额度）
 */
export function resetAiBudgetCircuit() {
  return request({
    url: '/api/v1/admin/ai-budget-config/reset-circuit',
    method: 'post'
  })
}

/**
 * 获取后台推荐活动与风控参数配置
 */
export function getReferralConfig() {
  return request({
    url: '/api/v1/admin/referral-config',
    method: 'get'
  })
}

/**
 * 保存后台推荐活动与风控参数配置
 */
export function updateReferralConfig(data) {
  return request({
    url: '/api/v1/admin/referral-config',
    method: 'put',
    data
  })
}

/**
 * 分页查询推荐拉新流水
 */
export function getAdminReferralRecords(params) {
  return request({
    url: '/api/v1/admin/referral-records',
    method: 'get',
    params
  })
}

/**
 * 作废单笔推荐记录并自动扣回天数
 */
export function revokeAdminReferralRecord(recordId, data) {
  return request({
    url: `/api/v1/admin/referral-records/${recordId}/revoke`,
    method: 'post',
    data
  })
}
