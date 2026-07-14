/** 带「天数」筛选的默认查询天数 */
export const DEFAULT_QUERY_DAYS = 15

/** 格式化为 YYYY-MM-DD（本地时区，避免 toISOString 时区偏差） */
export function formatDateYMD(date = new Date()) {
  const d = date instanceof Date ? date : new Date(date)
  if (Number.isNaN(d.getTime())) return ''
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

/** 最新日期：默认取本地今天 */
export function getLatestDate() {
  return formatDateYMD(new Date())
}

/** 默认日期范围：[开始日, 结束日]，结束日为最新日期 */
export function getDefaultDateRange(spanDays = 30) {
  const end = new Date()
  const start = new Date()
  start.setDate(start.getDate() - spanDays)
  return [formatDateYMD(start), formatDateYMD(end)]
}

/** 龙虎榜相关默认最新日期：取前一个交易日 */
export function getLhbLatestDate() {
  const d = new Date()
  const day = d.getDay()
  if (day === 1) { // 周一
    d.setDate(d.getDate() - 3)
  } else if (day === 0) { // 周日
    d.setDate(d.getDate() - 2)
  } else { // 其他
    d.setDate(d.getDate() - 1)
  }
  return formatDateYMD(d)
}
