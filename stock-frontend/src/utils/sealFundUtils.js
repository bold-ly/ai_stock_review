/**
 * 封板资金页面纯逻辑工具函数
 * 用于：封成比计算、时间/金额格式化、跨题材个股去重、风控过滤与排序
 */

const META_BOARD_RE = /昨日(连板|打|涨停|首板|触板|反包)/

/** 判断是否为复盘指标类伪题材标签（如「昨日连板_含一字」） */
export function isMetaRotationBoard(name) {
  return META_BOARD_RE.test(String(name || ''))
}

/** 计算封成比（封板资金 / 当日成交额 * 100），无法计算时返回 null */
export function calcSealRatio(stock) {
  if (!stock || typeof stock !== 'object') return null
  const seal = Number(stock.sealAmount)
  const amt = Number(stock.amount)
  if (!Number.isFinite(seal) || !Number.isFinite(amt) || amt <= 0) {
    return null
  }
  return (seal / amt) * 100
}

/** 格式化 5/6 位紧凑时间串（093909 / 93333 -> 09:39:09） */
export function formatSealTime(raw) {
  const text = String(raw ?? '').trim()
  if (!text) return '--'
  if (/^\d{2}:\d{2}(:\d{2})?$/.test(text)) return text
  const digits = text.replace(/\D/g, '')
  if (digits.length === 6) {
    return `${digits.slice(0, 2)}:${digits.slice(2, 4)}:${digits.slice(4, 6)}`
  }
  if (digits.length === 5) {
    return `0${digits.slice(0, 1)}:${digits.slice(1, 3)}:${digits.slice(3, 5)}`
  }
  return text
}

/** 格式化以元为单位的金额（亿 / 万 / 元），缺失值返回 '--' */
export function formatSealMoneyYuan(val, signed = false) {
  if (val === null || val === undefined || val === '') return '--'
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  const abs = Math.abs(num)
  const prefix = num < 0 ? '-' : signed && num > 0 ? '+' : ''
  if (abs >= 1e8) return `${prefix}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${prefix}${Math.round(abs / 1e4)}万`
  return `${prefix}${abs.toFixed(0)}元`
}

/** 格式化以亿元为单位的数值，缺失值返回 '--' */
export function formatYiValue(val, signed = true) {
  if (val === null || val === undefined || val === '') return '--'
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  const prefix = signed && num > 0 ? '+' : ''
  return `${prefix}${num.toFixed(2)}亿`
}

/** 将多题材分组下的涨停个股按 6 位代码去重，合并所属题材列表 */
export function deduplicateLimitStocks(groups) {
  const byCode = new Map()
  for (const group of groups || []) {
    const groupName = group?.name || ''
    for (const stock of group?.stocks || []) {
      const code = String(stock?.code ?? '').trim().padStart(6, '0')
      if (!code || code === '000000') continue
      if (!byCode.has(code)) {
        byCode.set(code, {
          ...stock,
          code,
          themes: groupName ? [groupName] : [],
        })
      } else {
        const existing = byCode.get(code)
        if (groupName && !existing.themes.includes(groupName)) {
          existing.themes.push(groupName)
        }
      }
    }
  }
  return Array.from(byCode.values())
}

/** 根据快捷风控标签判断是否命中 */
export function matchesQuickFilter(stock, filterKey = 'all') {
  if (!stock || filterKey === 'all') return true
  const openTimes = Number(stock.openTimes || 0)
  const boardCount = Number(stock.boardCount || 1)
  const ratio = calcSealRatio(stock)
  const firstDigits = String(stock.firstTime || '').replace(/\D/g, '').padStart(6, '0')

  switch (filterKey) {
    case 'early_solid':
      return Boolean(firstDigits && firstDigits !== '000000') && firstDigits <= '093500' && openTimes === 0
    case 'clean':
      return openTimes === 0
    case 'bombed':
      return openTimes > 0 || Boolean(stock.bombed)
    case 'multi':
      return boardCount >= 2
    case 'high_ratio':
      return ratio !== null && ratio >= 30
    default:
      return true
  }
}

/** 关键词模糊匹配代码、名称、原因、行业、逻辑或归属题材 */
export function matchesStockSearch(stock, query, extraThemeText = '') {
  const q = String(query ?? '').trim().toLowerCase()
  if (!q) return true
  const hay = [
    stock?.code,
    stock?.name,
    stock?.reason,
    stock?.industry,
    stock?.logic,
    ...(stock?.themes || []),
    extraThemeText,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
  return hay.includes(q)
}

/** 10日轮动联动筛选匹配：命中当前组名，或命中股票概念原因/所属行业/归属题材 */
export function matchesLinkedTheme(stock, groupName, selectedTheme) {
  const target = String(selectedTheme ?? '').trim().toLowerCase()
  if (!target) return true
  if (String(groupName ?? '').trim().toLowerCase() === target) return true
  const text = [stock?.reason, stock?.industry, ...(stock?.themes || [])]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
  return text.includes(target)
}

/** 按指定字段排序封板标的（返回新数组，不修改原数组） */
export function sortSealStocks(list, sortBy = 'sealAmount_desc') {
  const [field, dir = 'desc'] = String(sortBy || 'sealAmount_desc').split('_')
  const mul = dir === 'asc' ? 1 : -1

  return [...(list || [])].sort((a, b) => {
    if (field === 'firstTime') {
      const ta = String(a?.firstTime || '').replace(/\D/g, '').padStart(6, '0') || '999999'
      const tb = String(b?.firstTime || '').replace(/\D/g, '').padStart(6, '0') || '999999'
      return ta.localeCompare(tb) * mul
    }
    if (field === 'sealRatio') {
      const ra = calcSealRatio(a)
      const rb = calcSealRatio(b)
      if (ra === null && rb === null) return 0
      if (ra === null) return 1
      if (rb === null) return -1
      return (ra - rb) * mul
    }
    const rawA = a?.[field]
    const rawB = b?.[field]
    const va = rawA === null || rawA === undefined || !Number.isFinite(Number(rawA)) ? null : Number(rawA)
    const vb = rawB === null || rawB === undefined || !Number.isFinite(Number(rawB)) ? null : Number(rawB)
    if (va === null && vb === null) return 0
    if (va === null) return 1
    if (vb === null) return -1
    return (va - vb) * mul
  })
}
