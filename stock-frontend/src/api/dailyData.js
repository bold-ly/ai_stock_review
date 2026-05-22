import request from '@/utils/request'

/**
 * 获取每日板块行业 tags 统计数据
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @param {string} type - 板块类型 (limit-up, crack, limit-down)
 * @returns {Promise}
 */
export function getDailySectorTags(date, type) {
    return request({
        url: '/api/v1/daily-funds/sectors',
        method: 'get',
        params: { type }
    })
}

/**
 * 获取某一板块/行业下的个股卡片预览
 * @param {string} sectorId - 行业标识 (format: 'type:industry')
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @returns {Promise}
 */
export function getDailySectorStocks(sectorId, date) {
    return request({
        url: '/api/v1/daily-funds/sector-stocks',
        method: 'get',
        params: { sectorId }
    })
}

/**
 * 分页获取个股资金列表数据
 * @param {Object} params - 查询参数 (date, type, page, pageSize)
 * @returns {Promise}
 */
export function getDailyTableList(params) {
    return request({
        url: '/api/v1/daily-funds/list',
        method: 'get',
        params
    })
}
