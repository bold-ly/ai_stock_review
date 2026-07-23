import request from '@/utils/request'

/**
 * 获取指定指数日K线数据（统一接口）
 * @param {string} code - 指数代码: sh000001/sz399001/sh000680/sh000688/800005
 * @param {number} months - 查询月数，默认3
 */
export function getIndexKline(code, months = 3) {
  return request({
    url: `/api/v1/sh-index/kline/${code}`,
    method: 'get',
    params: { months },
  })
}
