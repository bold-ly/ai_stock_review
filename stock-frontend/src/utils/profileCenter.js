import { parseUtcTimestamp } from './utcTime.js'

export const DEFAULT_LANDING_PATH = '/dashboard'

export const LANDING_OPTIONS = [
  { label: '首页工作台', path: '/dashboard' },
  { label: '自选股', path: '/watchlist' },
  { label: '新闻情报站', path: '/news-intel' },
  { label: '市场分析', path: '/market-analysis' },
  { label: '实时异动追踪', path: '/sector-anomaly-monitor' },
]

const ALLOWED_LANDING_PATHS = new Set(LANDING_OPTIONS.map((item) => item.path))

export function resolveLandingPath(extra = null) {
  const candidate = String(extra?.defaultLandingPath || '').trim()
  return ALLOWED_LANDING_PATHS.has(candidate) ? candidate : DEFAULT_LANDING_PATH
}

export const ALLOWED_AVATAR_MIME_TYPES = new Set([
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
  'image/gif',
])

export const MAX_AVATAR_BYTES = 2 * 1024 * 1024

export function maskPhone(phone) {
  const s = String(phone || '').trim()
  if (!s) return '未绑定'
  if (/^1[3-9]\d{9}$/.test(s)) {
    return `${s.slice(0, 3)}****${s.slice(7)}`
  }
  if (s.length >= 7) {
    return `${s.slice(0, 3)}****${s.slice(-2)}`
  }
  return s
}

export function maskEmail(email) {
  const s = String(email || '').trim()
  if (!s) return '未绑定'
  const atIdx = s.indexOf('@')
  if (atIdx <= 0) return s
  const local = s.slice(0, atIdx)
  const domain = s.slice(atIdx)
  if (local.length <= 2) return `${local[0]}***${domain}`
  return `${local.slice(0, 3)}***${domain}`
}

export function formatProfileTime(value, { dateOnly = false } = {}) {
  if (!value) return '--'
  const raw = String(value).trim()
  const parsed = parseUtcTimestamp(raw)
  const d = Number.isNaN(parsed) ? new Date(raw) : new Date(parsed)
  if (Number.isNaN(d.getTime())) return raw.slice(0, dateOnly ? 10 : 16)
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  if (dateOnly) return `${y}-${m}-${day}`
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  return `${y}-${m}-${day} ${hh}:${mm}`
}

export function validatePasswordComplexity(password) {
  const s = String(password || '')
  if (s.length < 6 || s.length > 20) {
    return { valid: false, message: '密码长度需在 6 到 20 个字符' }
  }
  if (!/[A-Za-z]/.test(s) || !/\d/.test(s)) {
    return { valid: false, message: '密码必须同时包含字母和数字' }
  }
  return { valid: true, message: '' }
}

export function validateAvatarFile(file) {
  if (!file) return { valid: false, message: '请选择图片文件' }
  const mime = String(file.type || '').toLowerCase()
  if (!ALLOWED_AVATAR_MIME_TYPES.has(mime)) {
    return { valid: false, message: '仅支持 JPG、PNG、WEBP 或 GIF 格式图片' }
  }
  if (Number(file.size || 0) <= 0) {
    return { valid: false, message: '图片文件不能为空' }
  }
  if (Number(file.size || 0) > MAX_AVATAR_BYTES) {
    return { valid: false, message: '头像大小不能超过 2MB' }
  }
  return { valid: true, message: '' }
}

export function computeSecurityProfile({ phone, email } = {}) {
  const hasPhone = Boolean(String(phone || '').trim())
  const hasEmail = Boolean(String(email || '').trim())
  const checks = [
    { key: 'phone', label: '手机短信核验', passed: hasPhone, tip: hasPhone ? '可用于登录与找回密码' : '建议尽快绑定实名手机号' },
    { key: 'email', label: '备用邮箱绑定', passed: hasEmail, tip: hasEmail ? '已绑定找回与通知邮箱' : '可绑定邮箱完善账号资料' },
    { key: 'session', label: '单设备会话互斥保护', passed: true, tip: '新设备登录自动吊销旧会话' },
  ]
  const score = (hasPhone ? 45 : 0) + (hasEmail ? 25 : 0) + 30
  const levelLabel = score >= 90 ? '高' : (score >= 70 ? '良' : '待完善')
  return {
    score,
    levelLabel,
    checks,
  }
}
