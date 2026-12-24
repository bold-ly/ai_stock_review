import request from '@/utils/request'

/**
 * 行业全景 · 跨市场热力联动与行业纵深投研 API
 */

/**
 * 获取跨市场行业热力矩阵概览（A股 / 美股ETF / 港股ETF与蓝筹）
 * @param {{ forceRefresh?: boolean }} params
 */
export function getIndustryPanoramaOverview(params = {}, signal) {
  const { forceRefresh = false } = params
  return request({
    url: '/api/v1/industry-panorama/overview',
    method: 'get',
    params: { force_refresh: forceRefresh },
    signal,
    timeout: 30000
  })
}

/**
 * 获取指定行业的纵深走势、商品期货参考与关联上市公司估值明细
 * @param {string} sectorId
 * @param {boolean} forceRefresh
 */
export function getIndustryPanoramaDetail(sectorId = '半导体', forceRefresh = false) {
  return request({
    url: '/api/v1/industry-panorama/detail',
    method: 'get',
    params: { sector_id: sectorId, force_refresh: forceRefresh },
    timeout: 30000
  })
}
