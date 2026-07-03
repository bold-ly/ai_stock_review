import request from '@/utils/request'

/**
 * 获取 K 线数据、实时行情和涨停热点（keyword 可选，默认上证指数）
 * @param {Object} params - 查询参数 (start_date, end_date, keyword)
 * @returns {Promise}
 */
export function getShIndexData(params) {
    return request({
        url: '/api/v1/sh-index/kline',
        method: 'get',
        params
    })
}

/**
 * 获取涨停热点板块数据
 * @param {Object} params - 查询参数 (date)
 * @returns {Promise}
 */
export function getZtPoolData(params) {
    return request({
        url: '/api/v1/sh-index/zt-pool',
        method: 'get',
        params
    })
}

/**
 * 获取上证指数实时行情
 * @returns {Promise}
 */
export function getShIndexSpot() {
    return request({
        url: '/api/v1/sh-index/spot',
        method: 'get'
    })
}