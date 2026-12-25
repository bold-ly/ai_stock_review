export function formatAmountWan(val) {
  if (val === 0 || val === '0') return '0.00'
  if (val === null || val === undefined || val === '') return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return String(val)
  const sign = n > 0 ? '+' : ''
  return `${sign}${n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatAmountYi(val) {
  const n = Number(val || 0)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}`
}

export function directionClass(val) {
  const n = Number(val || 0)
  return n > 0 ? 'rise' : (n < 0 ? 'fall' : 'flat')
}

export function normalizeChartData(payload) {
  const src = payload && typeof payload === 'object' ? payload : {}
  const clean = arr => (Array.isArray(arr) ? arr : [])
    .filter(item => item && item.name)
    .map(item => ({ name: String(item.name), value: Number(item.value || 0) || 0 }))
  return {
    instTotal: Number(src.instTotal || 0) || 0,
    hotTotal: Number(src.hotTotal || 0) || 0,
    instData: clean(src.instData),
    hotData: clean(src.hotData),
  }
}

export function topBarItems(data = [], limit = 8) {
  return [...(Array.isArray(data) ? data : [])]
    .sort((a, b) => Math.abs(b.value || 0) - Math.abs(a.value || 0))
    .slice(0, limit)
}

export function calcNetTotal(data = []) {
  return (Array.isArray(data) ? data : []).reduce((sum, item) => sum + Number(item.value || 0), 0)
}

export function sectorOptions(list = []) {
  return [...new Set((Array.isArray(list) ? list : []).map(row => row?.sector).filter(Boolean))]
    .sort((a, b) => String(a).localeCompare(String(b), 'zh-CN'))
}

export function filterAndSortList(list = [], options = {}) {
  const {
    keyword = '',
    sector = '',
    sortKey = 'listCount',
    page = 1,
    pageSize = 20,
  } = options
  const kw = String(keyword || '').trim().toLowerCase()
  let rows = (Array.isArray(list) ? list : []).filter(row => {
    if (sector && row?.sector !== sector) return false
    if (!kw) return true
    return String(row?.stockCode || '').toLowerCase().includes(kw)
      || String(row?.stockName || '').toLowerCase().includes(kw)
      || String(row?.sector || '').toLowerCase().includes(kw)
  })
  rows = [...rows].sort((a, b) => Number(b?.[sortKey] || 0) - Number(a?.[sortKey] || 0))
  const total = rows.length
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const safePage = Math.min(Math.max(1, Number(page) || 1), pages)
  return {
    rows: rows.slice((safePage - 1) * pageSize, safePage * pageSize),
    total,
    page: safePage,
    pages,
  }
}
