import request from '@/utils/request'

/**
 * 获取“市场总涨幅分析”数据
 * @param {Object} params - 查询参数 (date, days, sub_tab)
 * @returns {Promise}
 */
export function getMarketIncreaseData(params) {
  return request({
    url: '/api/v1/index-hot-money/market-increase',
    method: 'get',
    params
  })
}

/**
 * 获取“资金行业分析”的交易日流动卡片数据（默认 5 个交易日）
 * @param {Object} params - 查询参数 (date, days, sort_by)
 * @returns {Promise}
 */
export function getCapitalIndustryAnalysis(params) {
  return request({
    url: '/api/v1/index-hot-money/industry-analysis',
    method: 'get',
    params
  })
}

/**
 * 获取某个板块下的成分股明细列表
 * @param {Object} params - 查询参数 (sector_name, date)
 * @returns {Promise}
 */
export function getSectorConstituentStocks(params) {
  return request({
    url: '/api/v1/index-hot-money/sector-stocks',
    method: 'get',
    params
  })
}
