import request from '@/utils/request'

/**
 * 获取龙虎榜统计数据
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @returns {Promise}
 */
export function getDragonTigerStats(date) {
    return request({
        url: '/api/v1/lhb/stats',
        method: 'get',
        params: { date }
    })
}

/**
 * 获取龙虎榜列表数据
 * @param {Object} params - 查询参数 (date, page, pageSize)
 * @returns {Promise}
 */
export function getDragonTigerList(params) {
    return request({
        url: '/api/v1/lhb/list',
        method: 'get',
        params
    })
}
