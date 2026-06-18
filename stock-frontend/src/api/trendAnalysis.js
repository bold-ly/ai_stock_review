import request from '@/utils/request'

/**
 * 获取板块涨停统计表数据 (Tab1)
 * @param {string} date - 交易日期 YYYY-MM-DD
 * @returns {Promise}
 */
export function getTrendReasonStats(date) {
  return request({
    url: '/api/v1/trend/sector-stats',
    method: 'get',
    params: { date }
  })
}

/**
 * 获取某板块下的涨停个股详情 (弹窗用)
 * @param {string} date - 交易日期 YYYY-MM-DD
 * @param {string} sector - 板块名称
 * @returns {Promise}
 */
export function getTrendReasonStockDetails(date, sector) {
  return request({
    url: '/api/v1/trend/sector-stocks',
    method: 'get',
    params: { date, sector }
  })
}

/**
 * 获取板块涨停数曲线图数据 (Tab2)
 * @param {string} endDate - 截止日期 YYYY-MM-DD
 * @param {number} days - 天数范围
 * @param {string} keyword - 搜索关键词
 * @returns {Promise}
 */
export function getTrendThemeCurve(endDate, days, keyword) {
  return request({
    url: '/api/v1/trend/sector-curve',
    method: 'get',
    params: { endDate, days, keyword }
  })
}
