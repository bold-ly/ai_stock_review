import request from '@/utils/request'

const API = '/api/v1/theme-rotation'

function unwrap(res) {
  if (res && res.success) return { success: true, data: res.data }
  return { success: false, data: null, message: res?.message || '请求失败' }
}

/** 板块资金博弈分时图（真实数据，支持历史交易日） */
export function getSectorFundGame(params = {}) {
  const query = {
    metric: params.type || params.metric || '强度',
    trade_date: params.tradeDate || undefined
  }
  if (params.forceRefresh) {
    query.force_refresh = true
  }
  return request({
    url: `${API}/fund-game`,
    method: 'get',
    params: query,
    timeout: 120000
  }).then(unwrap)
}

/** 精选板块强度轮动表 */
export function getSectorRotationRanking(params = {}) {
  return request({
    url: `${API}/ranking`,
    method: 'get',
    params: {
      date_range: params.dateRange || '最新日期',
      end_date: params.endDate || undefined
    },
    timeout: 120000
  }).then(unwrap)
}

/** 领涨股龙一~龙五 */
export function getSectorLeadingStocks(params = {}) {
  return request({
    url: `${API}/leading-stocks`,
    method: 'get',
    params: {
      sector_name: params.sectorName,
      date_range: params.dateRange || '最新日期',
      end_date: params.endDate || undefined
    },
    timeout: 60000
  }).then(unwrap)
}

/** 板块强度 & 成交额 */
export function getSectorStrengthVolume(params = {}) {
  return request({
    url: `${API}/strength-volume`,
    method: 'get',
    params: {
      sector_name: params.sectorName,
      date_range: params.dateRange || '最新日期',
      end_date: params.endDate || undefined
    },
    timeout: 60000
  }).then(unwrap)
}

/** 板块上榜次数 */
export function getSectorAppearanceCount(params = {}) {
  return request({
    url: `${API}/appearance`,
    method: 'get',
    params: {
      date_range: params.dateRange || '最新日期',
      end_date: params.endDate || undefined
    },
    timeout: 60000
  }).then(unwrap)
}

/** 板块成分股（双击板块） */
export function getSectorAllStocks(params = {}) {
  return request({
    url: `${API}/sector-stocks`,
    method: 'get',
    params: {
      sector_name: params.sectorName,
      limit: params.limit || 30
    },
    timeout: 60000
  }).then(unwrap)
}

/** 元数据：最新交易日、可用日期列表 */
export function getThemeRotationMeta() {
  return request({
    url: `${API}/meta`,
    method: 'get',
    timeout: 30000
  }).then(unwrap)
}
