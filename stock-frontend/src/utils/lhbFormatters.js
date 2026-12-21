/**
 * 龙虎榜统一数值与状态格式化工具（后端统一输出人民币元，前端统一转万/亿展示）
 * 严格区分真实零值 (0) 与缺失值 (null / undefined -> '—')。
 */

export function isNilOrBlank(val) {
  return val === null || val === undefined || val === '' || Number.isNaN(Number(val))
}

/**
 * 将人民币元自适应格式化为「亿」或「万」
 * @param {number|null|undefined} yuan
 * @param {Object} opts
 * @returns {string}
 */
export function formatYuanAmount(yuan, { showPlus = false, unitMode = 'auto', decimals = 2 } = {}) {
  if (yuan === null || yuan === undefined || yuan === '') return '—'
  const num = Number(yuan)
  if (!Number.isFinite(num)) return '—'
  if (num === 0) return '0.00万'

  const abs = Math.abs(num)
  const sign = num > 0 && showPlus ? '+' : num < 0 ? '-' : ''

  if (unitMode === 'yi' || (unitMode === 'auto' && abs >= 1e8)) {
    return `${sign}${(abs / 1e8).toFixed(decimals)}亿`
  }
  if (unitMode === 'wan' || (unitMode === 'auto' && abs >= 1e4)) {
    return `${sign}${(abs / 1e4).toFixed(decimals)}万`
  }
  return `${sign}${abs.toFixed(decimals)}元`
}

/**
 * 格式化百分比数值（输入 9.98 表示 9.98%）
 */
export function formatPct(val, { showPlus = true, decimals = 2 } = {}) {
  if (val === null || val === undefined || val === '') return '—'
  const num = Number(val)
  if (!Number.isFinite(num)) return '—'
  if (num === 0) return `0.${'0'.repeat(decimals)}%`
  const sign = num > 0 && showPlus ? '+' : ''
  return `${sign}${num.toFixed(decimals)}%`
}

/**
 * 格式化价格
 */
export function formatPrice(val, decimals = 2) {
  if (val === null || val === undefined || val === '') return '—'
  const num = Number(val)
  if (!Number.isFinite(num)) return '—'
  return num.toFixed(decimals)
}

/**
 * 格式化整数（如次数、家数）
 */
export function formatInt(val) {
  if (val === null || val === undefined || val === '') return '—'
  const num = Number(val)
  if (!Number.isFinite(num)) return '—'
  return String(Math.round(num))
}

/**
 * 涨跌 / 资金正负颜色类名
 */
export function getDirectionColorClass(val) {
  if (val === null || val === undefined || val === '') return ''
  const num = Number(val)
  if (!Number.isFinite(num) || num === 0) return ''
  return num > 0 ? 'text-rise' : 'text-fall'
}

/**
 * 概率 / 上涨比例弱色阶类名（默认阈值 50%）
 */
export function getProbColorClass(val, threshold = 50) {
  if (val === null || val === undefined || val === '') return ''
  const num = Number(val)
  if (!Number.isFinite(num)) return ''
  return num >= threshold ? 'prob-high' : 'prob-low'
}

export const MARKET_LABELS = {
  SH: '沪市主板',
  SZ: '深市主板',
  CYB: '创业板',
  KCB: '科创板',
  BJ: '北交所',
  OTHER: '其他',
}

export function getMarketLabel(market) {
  return MARKET_LABELS[String(market || '').toUpperCase()] || '—'
}

export const DATA_STATUS_META = {
  ready: { type: 'success', text: '数据已更新' },
  no_data: { type: 'info', text: '确认无数据（休市或当日无上榜记录）' },
  unreleased: { type: 'warning', text: '盘后数据尚未发布，请 16:30 后刷新' },
  partial: { type: 'warning', text: '部分数据已就绪（部分上游分页/日期缺失）' },
  degraded: { type: 'warning', text: '上游波动，当前展示本地最近有效缓存' },
  error: { type: 'error', text: '数据获取失败，请稍后重试' },
}
