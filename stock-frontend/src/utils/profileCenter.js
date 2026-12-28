import { parseUtcTimestamp } from './utcTime.js'

export const DEFAULT_LANDING_PATH = '/dashboard'

export const LANDING_OPTION_GROUPS = [
  {
    label: '常用基础',
    options: [
      { label: '首页工作台', path: '/dashboard' },
      { label: '自选股', path: '/watchlist' },
      { label: '宏观数据看板', path: '/macro-data' },
    ],
  },
  {
    label: '市场',
    options: [
      { label: '市场分析', path: '/market-analysis' },
      { label: '行业全景', path: '/industry-panorama' },
      { label: '领涨股分析', path: '/leader-analysis' },
    ],
  },
  {
    label: '新闻',
    options: [
      { label: '快讯要闻', path: '/capital-flash-news' },
      { label: '新闻词云图', path: '/news' },
      { label: 'AI新闻分析', path: '/news-analysis' },
      { label: '新闻情报站', path: '/news-intel' },
      { label: '新闻周期', path: '/news-cycle' },
    ],
  },
  {
    label: '资金',
    options: [
      { label: '板块资金流向', path: '/capital-sector-flow' },
      { label: '个股资金流向', path: '/capital-stock-flow' },
      { label: '封板资金', path: '/capital-seal-fund' },
      { label: '涨跌停资金', path: '/capital-daily' },
    ],
  },
  {
    label: '龙虎榜',
    options: [
      { label: '龙虎榜数据', path: '/capital-lhb' },
      { label: '游资龙虎榜', path: '/capital-hot-money-lhb' },
      { label: '游资方向', path: '/capital-hot-money-direction' },
      { label: '上榜统计', path: '/capital-listed-stat' },
      { label: '游资统计', path: '/capital-hot-money-stat' },
    ],
  },
  {
    label: '龙头',
    options: [
      { label: '连板龙头股票', path: '/leader-consecutive' },
      { label: '涨停龙头', path: '/leader-limit-up' },
      { label: '涨停梯队', path: '/leader-echelon' },
    ],
  },
  {
    label: '国家队',
    options: [
      { label: '国家队持仓', path: '/capital-national-team' },
      { label: '国家队动向', path: '/capital-national-team-research' },
    ],
  },
  {
    label: '周期',
    options: [
      { label: '指数周期', path: '/cycle-index' },
      { label: '上证(个股)指数', path: '/index-sh-stocks' },
      { label: '情绪周期', path: '/cycle-sentiment' },
    ],
  },
  {
    label: '投研',
    options: [
      { label: '产业链图谱', path: '/industry-chain' },
    ],
  },
  {
    label: '题材',
    options: [
      { label: '概念题材', path: '/theme-concept' },
      { label: '题材搜索', path: '/theme-search' },
      { label: '题材趋势', path: '/theme-trend' },
      { label: '题材梯队', path: '/theme-echelon' },
      { label: '精选板块轮动', path: '/theme-rotation' },
    ],
  },
  {
    label: '情绪',
    options: [
      { label: '涨停情绪与切换', path: '/sentiment-limit-switch' },
      { label: '短线交易情绪', path: '/sentiment-short-term' },
    ],
  },
  {
    label: '热点',
    options: [
      { label: 'A股排行榜', path: '/popularity-rank' },
      { label: '当日 & 预期热点股', path: '/hot-day-expectation' },
      { label: '明天炒什么', path: '/hot-tomorrow' },
    ],
  },
  {
    label: '趋势',
    options: [
      { label: '涨幅分析', path: '/trend-increase-analysis' },
      { label: '多题材连板晋级看板', path: '/theme-promotion-board' },
      { label: '热点板块涨幅数据', path: '/theme-hot-sector-growth' },
    ],
  },
  {
    label: '异动',
    options: [
      { label: '严重异动监控', path: '/anomaly-monitor' },
      { label: '实时异动追踪', path: '/anomaly-workbench' },
      { label: '板块异动监控', path: '/sector-anomaly' },
    ],
  },
]

export const LANDING_OPTIONS = LANDING_OPTION_GROUPS.flatMap((group) => group.options)

const ALLOWED_LANDING_PATHS = new Set(LANDING_OPTIONS.map((item) => item.path))

export function resolveLandingPath(extra = null) {
  const candidate = String(extra?.defaultLandingPath || '').trim()
  return ALLOWED_LANDING_PATHS.has(candidate) ? candidate : DEFAULT_LANDING_PATH
}

export const DEFAULT_AVATAR_URL = '/default-avatar.jpg'

export function resolveUserAvatar(avatar) {
  const s = String(avatar || '').trim()
  return s || DEFAULT_AVATAR_URL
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

export function normalizeProfileAiQuota(memberInfo = null, userInfo = null) {
  const quota = memberInfo?.ai_quota
  const unlimited = Boolean(userInfo?.is_admin || memberInfo?.is_admin || quota?.unlimited)
  const used = Number(quota?.used ?? userInfo?.ai_quota_used ?? 0)
  const rawLimit = quota?.limit
  const limit = rawLimit === null || rawLimit === undefined ? null : Number(rawLimit)
  return {
    unlimited,
    used: Number.isFinite(used) ? used : 0,
    limit: Number.isFinite(limit) ? limit : null,
  }
}

export function summarizeWatchlistStats(payload = null) {
  const items = Array.isArray(payload?.items) ? payload.items : []
  const groupSet = new Set(
    items.map((item) => String(item?.groupName || item?.pool || '').trim()).filter(Boolean)
  )
  return {
    totalCount: items.length,
    groupCount: groupSet.size,
  }
}
