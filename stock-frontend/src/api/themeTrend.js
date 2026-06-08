import request from '@/utils/request'

// 获取散点图数据（板块波动率散点图：20日涨幅 × 年化波动率）
export function getThemeTrendScatter(date, period = 20) {
  return request({
    url: '/api/v1/theme-trend/scatter',
    method: 'get',
    params: { date, period },
    timeout: 120000
  })
}

// 获取折线图数据（板块指数走势对比，归一化到起点=100）
export function getThemeTrendLine(sectors, startDate, endDate) {
  return request({
    url: '/api/v1/theme-trend/line',
    method: 'get',
    params: {
      sectors: sectors.join(','),
      start_date: startDate,
      end_date: endDate
    },
    timeout: 60000
  })
}

// 获取表格数据（板块排行 + 涨幅/波动率指标）
export function getThemeTrendTable(date, period = 20) {
  return request({
    url: '/api/v1/theme-trend/table',
    method: 'get',
    params: { date, period },
    timeout: 120000
  })
}

// 获取板块成分股数据（含20日涨幅/波动率）
export function getThemeTrendStocks(sectorCode, period = 20) {
  return request({
    url: '/api/v1/theme-trend/stocks',
    method: 'get',
    params: { sector_code: sectorCode, period },
    timeout: 60000
  })
}

// 获取所有可用板块名称列表（供折线图多选框使用）
export function getThemeTrendSectors() {
  return request({
    url: '/api/v1/theme-trend/sectors',
    method: 'get',
    timeout: 30000
  })
}
