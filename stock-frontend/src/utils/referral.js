const REFERRAL_STORAGE_KEY = 'stock_referral_pending'
const REFERRAL_TTL_MS = 7 * 24 * 60 * 60 * 1000
const REFERRAL_CODE_RE = /^[A-Za-z0-9_-]{4,20}$/
const VIRTUAL_PREFIXES = new Set(['170', '171', '162', '165', '167'])

/**
 * 规范化并校验推荐码格式（统一转大写）
 * @param {unknown} raw
 * @returns {string}
 */
export function sanitizeReferralCode(raw) {
  if (typeof raw !== 'string') return ''
  const cleaned = raw.trim().toUpperCase()
  if (!cleaned || !REFERRAL_CODE_RE.test(cleaned)) return ''
  return cleaned
}

export function buildInvitePayload(raw, source) {
  const automatic = source === 'auto'
  const code = automatic ? sanitizeReferralCode(raw) : String(raw ?? '').trim().toUpperCase()
  return { invite_code: code || undefined, invite_source: automatic ? 'auto' : 'manual' }
}

export function formatReferralDuration(seconds) {
  const parts = []
  let remainder = Math.max(0, Math.floor(Number(seconds) || 0))
  for (const [label, size] of [['天', 86400], ['小时', 3600], ['分', 60], ['秒', 1]]) {
    const amount = Math.floor(remainder / size)
    if (amount > 0) parts.push(`${amount} ${label}`)
    remainder %= size
  }
  return parts.join(' ') || '0 秒'
}

/**
 * 从路由 query 中提取推荐码（支持 ?ref= 或 ?invite_code=）
 * @param {Record<string, unknown> | null | undefined} query
 * @returns {string}
 */
export function extractRefFromQuery(query) {
  if (!query || typeof query !== 'object') return ''
  const raw = Array.isArray(query.ref) ? query.ref[0] : (query.ref ?? query.invite_code)
  return sanitizeReferralCode(raw)
}

/**
 * 判断是否为高风险虚拟运营商号段（170/171/162/165/167）
 * @param {unknown} phone
 * @returns {boolean}
 */
export function isVirtualCarrierPhone(phone) {
  if (typeof phone !== 'string') return false
  const cleaned = phone.trim()
  return /^1[3-9]\d{9}$/.test(cleaned) && VIRTUAL_PREFIXES.has(cleaned.slice(0, 3))
}

/**
 * 构造邀请落地链接
 * @param {string} code
 * @param {string} [origin]
 * @returns {string}
 */
export function buildReferralLink(code, origin = '') {
  const clean = sanitizeReferralCode(code)
  if (!clean) return ''
  const base = origin || (typeof window !== 'undefined' ? window.location.origin : '')
  return `${base}/login?ref=${encodeURIComponent(clean)}`
}

/**
 * 捕获 URL 中的推荐码并持久化（7 天 TTL）
 * @param {Record<string, unknown>} query
 * @param {Storage | null} [storage]
 * @param {number} [nowMs]
 * @returns {string}
 */
export function captureReferralFromUrl(query, storage = null, nowMs = Date.now()) {
  const code = extractRefFromQuery(query)
  if (!code) return ''
  const store = storage || (typeof window !== 'undefined' ? window.localStorage : null)
  if (store) {
    try {
      store.setItem(
        REFERRAL_STORAGE_KEY,
        JSON.stringify({ code, source: 'auto', savedAt: nowMs })
      )
    } catch {
      // 忽略隐私模式 storage 异常
    }
  }
  return code
}

/**
 * 读取尚未过期的缓存推荐码
 * @param {Storage | null} [storage]
 * @param {number} [nowMs]
 * @returns {{ code: string, source: 'auto' } | null}
 */
export function getStoredReferral(storage = null, nowMs = Date.now()) {
  const store = storage || (typeof window !== 'undefined' ? window.localStorage : null)
  if (!store) return null
  try {
    const raw = store.getItem(REFERRAL_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    const code = sanitizeReferralCode(parsed?.code)
    const savedAt = Number(parsed?.savedAt || 0)
    if (!code || !Number.isFinite(savedAt) || nowMs - savedAt > REFERRAL_TTL_MS) {
      store.removeItem(REFERRAL_STORAGE_KEY)
      return null
    }
    return { code, source: 'auto' }
  } catch {
    return null
  }
}

/**
 * 清除缓存的推荐码
 * @param {Storage | null} [storage]
 */
export function clearStoredReferral(storage = null) {
  const store = storage || (typeof window !== 'undefined' ? window.localStorage : null)
  if (!store) return
  try {
    store.removeItem(REFERRAL_STORAGE_KEY)
  } catch {
    // ignore
  }
}
