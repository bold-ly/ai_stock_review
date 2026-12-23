import request from '@/utils/request'

/**
 * 获取游资列表
 * @param {Object} params - 查询参数 (date, keyword)
 * @returns {Promise}
 */
export function getHotMoneyList(params) {
    return request({
      url: '/api/v1/lhb/hot-money/list',
      method: 'get',
      params
    })
}

/**
 * 获取单游资详细操作记录
 * @param {Object} params - 查询参数 (date, name, page, pageSize)
 * @returns {Promise}
 */
export function getHotMoneyDetail(params) {
    return request({
      url: '/api/v1/lhb/hot-money/detail',
      method: 'get',
      params
    })
}

/**
 * 获取游资龙虎榜资金 8 态行为数据（复用市场分析口径）
 * @param {Object} params - 查询参数 (date)
 * @returns {Promise}
 */
export function getHotMoneyFund8Behavior(params) {
    return request({
      url: '/api/v1/lhb/hot-money/fund8-behavior',
      method: 'get',
      params
    })
}
