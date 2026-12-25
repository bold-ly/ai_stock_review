/**
 * 题材搜索页面纯工具函数（严格区分真实零值与缺失 null/undefined）。
 */

export function isFiniteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

export function formatQuoteNumber(value, digits = 2, suffix = '') {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  return `${num.toFixed(digits)}${suffix}`
}

export function formatChangePct(value) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(2)}%`
}

export function getChangeTone(value) {
  if (value === null || value === undefined || value === '') return 'missing'
  const num = Number(value)
  if (!Number.isFinite(num)) return 'missing'
  if (num > 0) return 'rise'
  if (num < 0) return 'fall'
  return 'flat'
}

export function parseThemeKeywords(raw) {
  const seen = new Set()
  const out = []
  for (const part of String(raw || '').split(/[,，]/)) {
    const clean = part.trim()
    if (!clean) continue
    const key = clean.toLowerCase()
    if (!seen.has(key)) {
      seen.add(key)
      out.push(clean)
    }
  }
  return out
}

export function mergeSearchHistory(history, keyword, maxItems = 8) {
  const clean = parseThemeKeywords(keyword).join(',')
  if (!clean) return Array.isArray(history) ? history.slice(0, maxItems) : []
  const list = Array.isArray(history) ? history.filter((item) => typeof item === 'string' && item.trim() && item !== clean) : []
  return [clean, ...list].slice(0, maxItems)
}

export function csvEscapeCell(value) {
  let str = value === null || value === undefined ? '' : String(value)
  if (/^[=+\-@\t\r]/.test(str)) {
    str = `'${str}`
  }
  return `"${str.replace(/"/g, '""')}"`
}

export function buildThemeStocksCsv(rows) {
  const headers = [
    '股票代码', '股票名称', '最新价', '涨跌幅(%)', '换手率(%)',
    '流通市值(亿)', '总市值(亿)', '所属行业', '匹配概念板', '最近涨停时间', '涨停状态'
  ]
  const lines = [headers.map(csvEscapeCell).join(',')]
  for (const row of rows || []) {
    lines.push([
      row.stockCode ?? '',
      row.stockName ?? '',
      row.latestPrice ?? '',
      row.changePct ?? '',
      row.turnoverRate ?? '',
      row.floatMarketCap ?? '',
      row.totalMarketCap ?? '',
      row.industry ?? '',
      Array.isArray(row.matchedBoards) ? row.matchedBoards.join('、') : (row.theme ?? ''),
      row.lastLimitTime ?? '',
      row.limitInfo ?? ''
    ].map(csvEscapeCell).join(','))
  }
  return `\uFEFF${lines.join('\r\n')}`
}

export function nextSortState(currentField, currentOrder, targetField) {
  if (currentField !== targetField) {
    return { field: targetField, order: 'desc' }
  }
  if (currentOrder === 'desc') {
    return { field: targetField, order: 'asc' }
  }
  return { field: '', order: 'desc' }
}

export function extractBoardNames(row) {
  if (Array.isArray(row?.matchedBoards) && row.matchedBoards.length > 0) {
    return row.matchedBoards.filter(Boolean)
  }
  const raw = String(row?.theme || '').trim()
  if (!raw || raw === '-' || raw === '—') return []
  return raw.split(/[、,，]/).map((s) => s.trim()).filter(Boolean)
}
