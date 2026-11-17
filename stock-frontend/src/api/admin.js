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
