/**
 * 个股涨停历史格式化与折叠辅助函数（纯函数，无 DOM 依赖，便于 Node 单测）。
 */

function isFiniteNumber(val) {
  return val !== null && val !== undefined && val !== '' && Number.isFinite(Number(val))
}

export function formatBoardLabel(item = {}) {
  const rawStat = String(item?.limitStat || '').trim()
  const count = isFiniteNumber(item?.boardCount) ? Number(item.boardCount) : null

  const slashMatch = /^(\d+)\s*\/\s*(\d+)$/.exec(rawStat)
  if (slashMatch) {
    const days = Number(slashMatch[1])
    const boards = Number(slashMatch[2])
    if (days === 1 && boards === 1) return '首板'
    if (days === boards && boards > 1) return `${boards}连板`
    if (days > 0 && boards > 0) return `${days}天${boards}板`
  }

  if (rawStat) return rawStat
  if (count === null || count <= 0) return '—'
  if (count === 1) return '首板'
  return `${count}连板`
}

export function isMultiBoardItem(item = {}) {
  const rawStat = String(item?.limitStat || '').trim()
  const slashMatch = /^(\d+)\s*\/\s*(\d+)$/.exec(rawStat)
  if (slashMatch) {
    return Number(slashMatch[1]) > 1 || Number(slashMatch[2]) > 1
  }
  const count = isFiniteNumber(item?.boardCount) ? Number(item.boardCount) : 0
  if (count > 1) return true
  return /连板|天\d+板/.test(rawStat) && !/^首板$/.test(rawStat)
}

export function formatSealAmount(amount) {
  if (!isFiniteNumber(amount)) return '—'
  const num = Number(amount)
  if (Math.abs(num) >= 1e8) {
    return `${(num / 1e8).toFixed(2)}亿`
  }
  return `${Math.round(num / 1e4)}万`
}

export function formatOpenTimes(openTimes) {
  if (!isFiniteNumber(openTimes)) return '—'
  return `${Math.trunc(Number(openTimes))}次`
}

export function formatLimitPrice(price) {
  if (!isFiniteNumber(price)) return '—'
  return Number(price).toFixed(2)
}

export function formatLimitPct(pct) {
  if (!isFiniteNumber(pct)) return '—'
  const num = Number(pct)
  return `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`
}

export function formatTurnoverRate(rate) {
  if (!isFiniteNumber(rate)) return '—'
  return `${Number(rate).toFixed(2)}%`
}

export function formatCoverageInfo(meta = {}) {
  const start = String(meta?.rangeStart || '').trim()
  const end = String(meta?.rangeEnd || '').trim()
  const days = isFiniteNumber(meta?.archivedDays) ? Math.max(0, Math.trunc(Number(meta.archivedDays))) : 0

  return {
    rangeText: start && end ? `${start} — ${end}` : '',
    noteText: days > 0 ? `近${days}交易日本地收录，不代表完整历史` : '暂无本地涨停归档数据',
  }
}

export function buildVisibleLimitUpRows(items, showAll = false, defaultLimit = 6) {
  const list = Array.isArray(items) ? items : []
  const limit = Math.max(1, Math.trunc(Number(defaultLimit) || 6))
  const hasMore = list.length > limit
  const rows = showAll || !hasMore ? list : list.slice(0, limit)
  return {
    rows,
    hasMore,
    hiddenCount: hasMore && !showAll ? list.length - limit : 0,
  }
}

export function toggleExpandedRowKey(currentKey, tradeDate) {
  const next = String(tradeDate || '').trim()
  if (!next) return ''
  return currentKey === next ? '' : next
}
