import test from 'node:test'
import assert from 'node:assert/strict'
import {
  maskPhone,
  maskEmail,
  formatProfileTime,
  validatePasswordComplexity,
  validateAvatarFile,
  computeSecurityProfile,
  resolveLandingPath,
  DEFAULT_AVATAR_URL,
  DEFAULT_LANDING_PATH,
  LANDING_OPTIONS,
  LANDING_OPTION_GROUPS,
  normalizeProfileAiQuota,
  resolveUserAvatar,
  summarizeWatchlistStats,
} from '../profileCenter.js'

test('maskPhone 与 maskEmail 正确脱敏手机号与邮箱', () => {
  assert.equal(maskPhone('15070557429'), '150****7429')
  assert.equal(maskPhone(''), '未绑定')
  assert.equal(maskEmail('442886705@qq.com'), '442***@qq.com')
  assert.equal(maskEmail('ab@test.com'), 'a***@test.com')
  assert.equal(maskEmail(''), '未绑定')
})

test('formatProfileTime 兼容 UTC 时间戳与纯日期输出', () => {
  assert.match(formatProfileTime('2026-06-17 08:30:00'), /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/)
  assert.match(formatProfileTime('2026-06-17 08:30:00', { dateOnly: true }), /^\d{4}-\d{2}-\d{2}$/)
  assert.equal(formatProfileTime(''), '--')
})

test('validatePasswordComplexity 与后端复杂度规则对齐', () => {
  assert.equal(validatePasswordComplexity('abc123').valid, true)
  assert.equal(validatePasswordComplexity('123456').valid, false)
  assert.equal(validatePasswordComplexity('abcdef').valid, false)
  assert.equal(validatePasswordComplexity('a1b2').valid, false)
})

test('validateAvatarFile 拦截 SVG、空文件及超限图片', () => {
  assert.equal(validateAvatarFile({ type: 'image/png', size: 1024 }).valid, true)
  assert.equal(validateAvatarFile({ type: 'image/svg+xml', size: 1024 }).valid, false)
  assert.equal(validateAvatarFile({ type: 'image/jpeg', size: 3 * 1024 * 1024 }).valid, false)
  assert.equal(validateAvatarFile({ type: 'image/png', size: 0 }).valid, false)
})

test('computeSecurityProfile 按真实绑定情况计算安全体检结果', () => {
  const full = computeSecurityProfile({ phone: '15070557429', email: 'a@b.com' })
  assert.equal(full.score, 100)
  assert.equal(full.levelLabel, '高')
  const phoneOnly = computeSecurityProfile({ phone: '15070557429', email: '' })
  assert.equal(phoneOnly.score, 75)
  assert.equal(phoneOnly.levelLabel, '良')
})

test('resolveLandingPath 仅放行白名单工作台路径并回退默认首页', () => {
  assert.equal(resolveLandingPath(null), DEFAULT_LANDING_PATH)
  assert.equal(resolveLandingPath({ defaultLandingPath: '/news-intel' }), '/news-intel')
  assert.equal(resolveLandingPath({ defaultLandingPath: '/watchlist' }), '/watchlist')
  assert.equal(resolveLandingPath({ defaultLandingPath: '/anomaly-workbench' }), '/anomaly-workbench')
  assert.equal(resolveLandingPath({ defaultLandingPath: '/capital-listed-stat' }), '/capital-listed-stat')
  assert.equal(resolveLandingPath({ defaultLandingPath: '/login' }), DEFAULT_LANDING_PATH)
  assert.equal(resolveLandingPath({ defaultLandingPath: 'https://evil.test' }), DEFAULT_LANDING_PATH)
  assert.ok(LANDING_OPTION_GROUPS.length >= 10)
  assert.equal(new Set(LANDING_OPTIONS.map((o) => o.path)).size, LANDING_OPTIONS.length)
  assert.ok(LANDING_OPTIONS.every((o) => o.path.startsWith('/')))
})

test('normalizeProfileAiQuota 正确读取嵌套 ai_quota 字段', () => {
  assert.deepEqual(
    normalizeProfileAiQuota({ ai_quota: { used: 1, limit: 100, unlimited: false } }, { is_admin: false }),
    { unlimited: false, used: 1, limit: 100 }
  )
  assert.deepEqual(
    normalizeProfileAiQuota({ ai_quota: { used: 3, limit: null, unlimited: true } }, { is_admin: true }),
    { unlimited: true, used: 3, limit: null }
  )
  assert.deepEqual(
    normalizeProfileAiQuota(null, { is_admin: false, ai_quota_used: 2 }),
    { unlimited: false, used: 2, limit: null }
  )
})

test('summarizeWatchlistStats 从 items 统计真实股票数与去重分组数', () => {
  assert.deepEqual(
    summarizeWatchlistStats({
      items: [
        { code: '600519', groupName: 'hold' },
        { code: '000001', groupName: 'hold' },
        { code: '300750', groupName: 'chance' },
      ],
    }),
    { totalCount: 3, groupCount: 2 }
  )
  assert.deepEqual(summarizeWatchlistStats(null), { totalCount: 0, groupCount: 0 })
})

test('resolveUserAvatar 在未设置头像时回退到系统默认头像并保留自定义头像', () => {
  assert.equal(resolveUserAvatar(''), DEFAULT_AVATAR_URL)
  assert.equal(resolveUserAvatar('   '), DEFAULT_AVATAR_URL)
  assert.equal(resolveUserAvatar(null), DEFAULT_AVATAR_URL)
  assert.equal(resolveUserAvatar(undefined), DEFAULT_AVATAR_URL)
  assert.equal(resolveUserAvatar('/api/v1/auth/avatars/abc.png'), '/api/v1/auth/avatars/abc.png')
})
