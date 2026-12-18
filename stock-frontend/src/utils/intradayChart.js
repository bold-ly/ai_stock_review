/**
 * 判断分时序列是否具备完整的 OHLC 蜡烛图四价数据
 * @param {Array<Object>} rows
 * @returns {boolean}
 */
export function hasIntradayOhlc(rows) {
  if (!Array.isArray(rows) || rows.length === 0) return false
  return rows.some(
    (r) =>
      r &&
      r.open != null &&
      r.high != null &&
      r.low != null &&
      r.close != null &&
      Number.isFinite(Number(r.open)) &&
      Number.isFinite(Number(r.high)) &&
      Number.isFinite(Number(r.low)) &&
      Number(r.close) > 0,
  )
}

function toClockMinutes(clock) {
  const parts = String(clock || '').slice(0, 5).split(':')
  if (parts.length !== 2) return null
  const hh = Number(parts[0])
  const mm = Number(parts[1])
  if (!Number.isInteger(hh) || !Number.isInteger(mm)) return null
  return hh * 60 + mm
}

/**
 * 将 1 分钟 OHLC 分时序列按指定分钟粒度（如 1 分钟 / 5 分钟）聚合为蜡烛图数据
 * @param {Array<Object>} rows
 * @param {number} bucketMinutes
 * @returns {Array<Object>}
 */
export function aggregateIntradayCandles(rows, bucketMinutes = 5) {
  if (!Array.isArray(rows) || rows.length === 0) return []
  const size = Math.max(1, Number(bucketMinutes) || 1)
  const normalized = []

  for (const r of rows) {
    if (!r) continue
    const close = Number(r.close)
    if (!Number.isFinite(close) || close <= 0) continue
    const open = r.open != null && Number.isFinite(Number(r.open)) && Number(r.open) > 0 ? Number(r.open) : close
    const high = r.high != null && Number.isFinite(Number(r.high)) && Number(r.high) > 0 ? Number(r.high) : Math.max(open, close)
    const low = r.low != null && Number.isFinite(Number(r.low)) && Number(r.low) > 0 ? Number(r.low) : Math.min(open, close)
    const amt = r.amount != null && Number.isFinite(Number(r.amount)) && Number(r.amount) >= 0 ? Number(r.amount) : null
    const vol = r.volume != null && Number.isFinite(Number(r.volume)) && Number(r.volume) >= 0 ? Number(r.volume) : null
    normalized.push({
      date: r.date || '',
      time: String(r.time || '').slice(0, 5),
      open,
      close,
      high,
      low,
      amount: amt,
      volume: vol,
      pct: r.pct != null && Number.isFinite(Number(r.pct)) ? Number(r.pct) : null,
    })
  }

  if (size <= 1) return normalized

  const buckets = new Map()
  for (const bar of normalized) {
    const totalMin = toClockMinutes(bar.time)
    if (totalMin === null) continue
    const isMorning = totalMin <= 690
    const sessionKey = isMorning ? 'AM' : 'PM'
    const offset = isMorning ? Math.max(0, totalMin - 570) : Math.max(0, totalMin - 780)
    const idx = offset === 0 ? 0 : Math.ceil(offset / size) - 1
    const key = `${bar.date}|${sessionKey}|${idx}`

    const existing = buckets.get(key)
    if (!existing) {
      buckets.set(key, { ...bar })
    } else {
      existing.close = bar.close
      existing.high = Math.max(existing.high, bar.high)
      existing.low = Math.min(existing.low, bar.low)
      existing.time = bar.time
      existing.pct = bar.pct != null ? bar.pct : existing.pct
      if (bar.amount != null) {
        existing.amount = (existing.amount ?? 0) + bar.amount
      }
      if (bar.volume != null) {
        existing.volume = (existing.volume ?? 0) + bar.volume
      }
    }
  }

  return Array.from(buckets.values())
}
