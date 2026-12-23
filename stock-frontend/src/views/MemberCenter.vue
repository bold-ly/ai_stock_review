<template>
  <div class="member-center-page" v-loading="loading">
    <!-- 1. 顶部账户与当前权益总览 -->
    <section class="mc-card account-overview">
      <div class="account-left">
        <div class="avatar-ring" :class="{ 'is-vip': isActivePaidVip }">
          <el-avatar v-if="userStore.userInfo?.avatar" :size="58" :src="userStore.userInfo.avatar" />
          <el-icon v-else :size="30"><UserFilled /></el-icon>
        </div>
        <div class="account-meta">
          <div class="account-top-row">
            <span class="account-phone">{{ userInfo.phone || '--' }}</span>
            <span class="tier-pill" :class="tierPillClass">
              <el-icon><Trophy /></el-icon>
              <span>{{ userInfo.vipName || 'VIP0' }}</span>
            </span>
            <span v-if="statusPillText" class="status-pill" :class="{ 'is-boost': userInfo.isHolidayBoost }">
              {{ statusPillText }}
            </span>
          </div>
          <div class="account-sub-row">
            <span>邮箱：{{ userInfo.email || '未绑定' }}</span>
            <span class="sub-dot">·</span>
            <span>注册时间：<span class="num-text">{{ userInfo.registerTime || '--' }}</span></span>
          </div>
        </div>
      </div>

      <div class="account-metrics">
        <div class="metric-tile">
          <div class="metric-label">当前等级与有效期</div>
          <div class="metric-val">{{ userInfo.userLevel || '普通用户' }}</div>
          <div class="metric-sub num-text">{{ validityDisplay }}</div>
        </div>

        <div class="metric-tile">
          <div class="metric-label">今日 AI 研判配额</div>
          <div class="metric-val num-text">
            <template v-if="aiQuota.unlimited">不限次数</template>
            <template v-else>{{ aiQuota.used }} / {{ aiQuota.limit ?? '--' }} <span class="metric-unit">次</span></template>
          </div>
          <el-progress
            v-if="!aiQuota.unlimited && aiQuota.limit > 0"
            :percentage="aiQuotaPercent"
            :stroke-width="5"
            :show-text="false"
            class="quota-progress"
          />
          <div v-else class="metric-sub">管理员豁免日次数上限</div>
        </div>

        <div class="metric-tile metric-tile-clickable" @click="scrollToRedemptions">
          <div class="metric-label">卡密兑换记录</div>
          <div class="metric-val num-text">{{ redemptions.length }} <span class="metric-unit">笔</span></div>
          <div class="metric-sub link-text">查看明细 →</div>
        </div>
      </div>
    </section>

    <!-- 2. 单方案年度会员主推 Hero 卡（¥99/年） -->
    <section v-if="primaryPlan" class="mc-card hero-plan-card">
      <div class="hero-left">
        <div class="hero-badge-row">
          <span class="hero-badge">
            <el-icon><Star /></el-icon>
            {{ primaryPlan.badge || 'VIP3 · 全功能解锁' }}
          </span>
          <span v-if="userInfo.isAdmin" class="admin-preview-tag">管理员已永久解锁全部功能（以下为对外展示方案）</span>
          <span v-else-if="!userInfo.isTradingDay" class="holiday-tag">今日休市，全站免费体验中</span>
        </div>

        <h1 class="hero-title">{{ primaryPlan.title }}</h1>
        <p class="hero-subtitle">{{ primaryPlan.subtitle }}</p>

        <ul class="hero-features">
          <li v-for="(feat, idx) in primaryPlan.cardFeatures" :key="idx" class="hero-feature-item">
            <el-icon class="feat-check"><CircleCheckFilled /></el-icon>
            <span>{{ feat }}</span>
          </li>
        </ul>

        <div class="channel-tip">
          <el-icon class="tip-icon"><InfoFilled /></el-icon>
          <span>购买渠道：前往淘宝店铺搜索 <b>「开宝乐」</b> 获取 16 位年度会员卡密，购买后在右侧直接核销生效。</span>
        </div>
      </div>

      <div class="hero-right">
        <div class="price-panel">
          <div class="price-caption">年度专享价</div>
          <div class="price-main num-text">
            <span class="price-currency">¥</span>
            <span class="price-amount">{{ primaryPlan.price }}</span>
            <span class="price-unit">{{ primaryPlan.unit }}</span>
          </div>
          <div class="price-daily num-text">{{ primaryPlan.dailyPriceHint || '折合仅约 ¥0.27/天' }}</div>

          <el-button
            type="primary"
            size="large"
            class="buy-cta-btn"
            @click="guideDialogVisible = true"
          >
            {{ isActivePaidVip ? '续费年度会员（叠加365天）' : '获取年度会员卡密' }}
          </el-button>

          <div class="inline-divider">
            <span>已有卡密？直接兑换</span>
          </div>

          <div class="inline-redeem-box">
            <el-input
              v-model="cdkCode"
              placeholder="输入 16 位兑换码"
              size="large"
              clearable
              maxlength="32"
              class="redeem-input"
              @keyup.enter="submitCdk"
            />
            <el-button
              type="primary"
              plain
              size="large"
              :loading="redeeming"
              class="redeem-submit-btn"
              @click="submitCdk"
            >
              立即兑换
            </el-button>
          </div>
          <div class="redeem-footnote">核销后即时生效，同等级有效期内自动顺延</div>
        </div>
      </div>
    </section>

    <!-- 3. 免费版 vs 年度会员 权益对比 -->
    <section class="mc-card compare-card">
      <div class="section-head">
        <div>
          <h2 class="section-title">免费版 vs 年度会员 权益对比</h2>
          <p class="section-desc">按交易日真实权限口径公示；休市日（周末及法定节假日）非会员亦可体验全站功能。</p>
        </div>
      </div>

      <div class="compare-table-wrap">
        <table class="compare-table">
          <thead>
            <tr>
              <th class="col-feature">功能模块 / 权益</th>
              <th class="col-free">免费版（VIP0）</th>
              <th class="col-vip">年度会员（VIP3 · ¥99/年）</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in comparisonRows" :key="row.name">
              <td class="cell-feature">
                <div class="feat-name">{{ row.name }}</div>
                <div v-if="row.desc" class="feat-desc">{{ row.desc }}</div>
              </td>
              <td class="cell-free">
                <span v-if="row.freeText" class="cmp-text">{{ row.freeText }}</span>
                <el-icon v-else-if="row.free" class="cmp-yes"><CircleCheckFilled /></el-icon>
                <span v-else class="cmp-no">—</span>
              </td>
              <td class="cell-vip">
                <span v-if="row.vipText" class="cmp-text is-vip-text">{{ row.vipText }}</span>
                <el-icon v-else class="cmp-yes is-vip-icon"><CircleCheckFilled /></el-icon>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 4. 我的卡密兑换记录 -->
    <section ref="redemptionSectionRef" class="mc-card history-card">
      <div class="section-head">
        <div>
          <h2 class="section-title">我的卡密兑换记录</h2>
          <p class="section-desc">仅展示当前登录账号已核销的卡密（卡密已脱敏保护）。</p>
        </div>
      </div>

      <el-table :data="redemptions" class="history-table" empty-text="暂无卡密兑换记录">
        <el-table-column prop="masked_code" label="卡密（脱敏）" min-width="180">
          <template #default="{ row }">
            <span class="num-text code-mask">{{ row.masked_code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="vip_name" label="对应等级" width="120" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.vip_level >= 3 ? 'warning' : 'info'" effect="plain">
              {{ row.vip_name }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="duration_days" label="增加时长" width="120" align="center">
          <template #default="{ row }">
            <span class="num-text duration-text">+{{ row.duration_days }} 天</span>
          </template>
        </el-table-column>
        <el-table-column prop="used_at" label="兑换时间" min-width="180" align="center">
          <template #default="{ row }">
            <span class="num-text">{{ row.used_at || '--' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <!-- 获取卡密引导弹窗（单层轻提示） -->
    <el-dialog v-model="guideDialogVisible" title="获取年度会员卡密" width="440px" class="guide-dialog">
      <div class="guide-body">
        <p class="guide-lead">当前仅提供唯一套餐：<b>年度会员 · ¥99 / 年</b>（VIP3 全功能解锁 365 天）。</p>
        <ol class="guide-steps">
          <li>打开淘宝，搜索店铺 <b>「开宝乐」</b></li>
          <li>下单「AI 量化投研 · 年度会员（365天）」获取 16 位兑换码</li>
          <li>返回本页，在右侧「已有卡密？直接兑换」输入框粘贴并点击「立即兑换」</li>
        </ol>
      </div>
      <template #footer>
        <el-button @click="guideDialogVisible = false">我知道了</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { UserFilled, Trophy, Star, InfoFilled, CircleCheckFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getUserMemberInfo, getMemberPlans, getMemberRedemptions } from '@/api/member'
import request from '@/utils/request'
import { useUserStore } from '@/stores/user'

const loading = ref(true)
const redeeming = ref(false)
const guideDialogVisible = ref(false)
const cdkCode = ref('')
const redemptionSectionRef = ref(null)

const userInfo = ref({
  phone: '',
  isAdmin: false,
  vipLevel: 0,
  effectiveVipLevel: 0,
  isHolidayBoost: false,
  isTradingDay: true,
  vipName: 'VIP0',
  statusText: '',
  userLevel: '普通用户',
  validity: '未开通',
  email: '',
  registerTime: '',
  isTrialing: false,
  trialExpireAt: '',
})
const aiQuota = ref({
  used: 0,
  limit: null,
  unlimited: false,
  vip0_limit: null,
  vip3_limit: null,
})
const plans = ref([])
const redemptions = ref([])
const userStore = useUserStore()

const primaryPlan = computed(() => plans.value[0] || null)

const isActivePaidVip = computed(() => userInfo.value.isAdmin || (userInfo.value.vipLevel > 0 && !userInfo.value.isTrialing))

const tierPillClass = computed(() => {
  if (userInfo.value.isAdmin) return 'is-admin'
  const name = String(userInfo.value.vipName || '').toLowerCase()
  if (name === 'svip') return 'is-svip'
  if (userInfo.value.vipLevel >= 3) return 'is-annual'
  if (userInfo.value.vipLevel > 0) return 'is-legacy'
  return 'is-free'
})

const trialRemainDays = computed(() => {
  if (!userInfo.value.isTrialing || !userInfo.value.trialExpireAt) return 0
  const ts = new Date(String(userInfo.value.trialExpireAt).replace(/-/g, '/')).getTime()
  if (!Number.isFinite(ts)) return 0
  return Math.max(1, Math.ceil((ts - Date.now()) / 86400000))
})

const statusPillText = computed(() => {
  if (userInfo.value.isAdmin) {
    return '全功能永久开放'
  }
  if (userInfo.value.isTrialing && trialRemainDays.value > 0) {
    return `试用体验中 · 剩 ${trialRemainDays.value} 天`
  }
  if (userInfo.value.isHolidayBoost) {
    return '休市日免费体验 VIP3 中'
  }
  return userInfo.value.statusText || ''
})

const validityDisplay = computed(() => {
  if (userInfo.value.isAdmin) return '永久有效（管理员权限）'
  const v = userInfo.value.validity
  if (!v || v === '未开通') return '有效期：未开通'
  if (v === '永久') return '有效期：永久'
  return `有效期至 ${v}`
})

const aiQuotaPercent = computed(() => {
  if (!aiQuota.value.limit || aiQuota.value.limit <= 0) return 0
  return Math.min(100, Math.round((aiQuota.value.used / aiQuota.value.limit) * 100))
})

const comparisonRows = computed(() => {
  const freeQuotaText = aiQuota.value.vip0_limit != null ? `${aiQuota.value.vip0_limit} 次 / 日` : '按后台配置'
  const vipQuotaText = aiQuota.value.vip3_limit != null ? `${aiQuota.value.vip3_limit} 次 / 日` : '按后台配置'
  return [
    {
      name: '基础看板与自选',
      desc: '首页、自选股、宏观数据看板、新闻词云图、概念题材、题材搜索、连板龙头股票',
      free: true,
    },
    {
      name: '进阶复盘与快讯',
      desc: '市场分析、行业全景、领涨股分析、快讯要闻、龙虎榜数据、涨停龙头、涨停梯队、个股资金流',
      free: false,
    },
    {
      name: '专业资金与情绪周期',
      desc: '板块资金流向、暗盘资金、国家队持仓与动向、情绪周期、精选板块轮动、AI 新闻分析',
      free: false,
    },
    {
      name: '旗舰游资与图谱投研',
      desc: '游资龙虎榜（含资金 8 态）、游资方向、产业链图谱、涨停情绪与切换、多题材连板晋级、明天炒什么',
      free: false,
    },
    {
      name: '每日 AI 研判调用次数',
      desc: '涵盖 AI 新闻分析、个股深度诊断、异动/板块复盘、国家队研究等（命中缓存不扣次）',
      freeText: freeQuotaText,
      vipText: vipQuotaText,
    },
    {
      name: '休市日免费体验特权',
      desc: '非交易日（周末/法定节假日）自动体验全站 VIP3 页面',
      free: true,
      vipText: '全年交易日+休市日畅享',
    },
  ]
})

const fetchUserInfo = async () => {
  const userRes = await getUserMemberInfo()
  if (userRes.success && userRes.data) {
    const data = userRes.data
    userInfo.value = {
      phone: data.phone,
      isAdmin: Boolean(data.is_admin),
      vipLevel: Number(data.vip_level || 0),
      effectiveVipLevel: Number(data.effective_vip_level || 0),
      isHolidayBoost: Boolean(data.is_holiday_boost),
      isTradingDay: data.is_trading_day !== false,
      vipName: data.vip_name || (data.is_admin ? '管理员' : 'VIP0'),
      statusText: data.status_text || '',
      userLevel: data.user_level || (data.is_admin ? '超级管理员' : '普通用户'),
      validity: data.validity || (data.is_admin ? '永久' : '未开通'),
      email: data.email || '未绑定',
      registerTime: data.register_time || '--',
      isTrialing: Boolean(data.is_trialing),
      trialExpireAt: data.trial_expire_at || '',
    }
    if (data.ai_quota) {
      aiQuota.value = {
        used: Number(data.ai_quota.used || 0),
        limit: data.ai_quota.limit === null || data.ai_quota.limit === undefined ? null : Number(data.ai_quota.limit),
        unlimited: Boolean(data.ai_quota.unlimited),
        vip0_limit: data.ai_quota.vip0_limit ?? null,
        vip3_limit: data.ai_quota.vip3_limit ?? null,
      }
    }
    const current = userStore.userInfo
    if (current) {
      userStore.setUserInfo({
        ...current,
        vip_level: data.is_admin ? current.vip_level : data.vip_level,
        vip_name: data.is_admin ? '管理员' : data.vip_name,
        vip_expire_at: data.validity,
        is_trialing: data.is_admin ? false : Boolean(data.is_trialing),
        trial_expire_at: data.is_admin ? null : (data.trial_expire_at || null),
      })
    }
  }
}

const fetchRedemptions = async () => {
  try {
    const res = await getMemberRedemptions()
    if (res.success && Array.isArray(res.data)) {
      redemptions.value = res.data
    }
  } catch (err) {
    console.error('Failed to fetch CDK redemptions', err)
  }
}

const scrollToRedemptions = () => {
  redemptionSectionRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const submitCdk = async () => {
  const code = cdkCode.value.trim()
  if (!code) {
    return ElMessage.warning('请输入卡密')
  }
  redeeming.value = true
  try {
    const res = await request.post('/api/v1/auth/redeem-cdk', { code })
    if (res.success) {
      ElMessage.success(res.message || '兑换成功')
      cdkCode.value = ''
      await Promise.all([fetchUserInfo(), fetchRedemptions()])
    } else {
      ElMessage.error(res.message || '兑换失败')
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.message || e.response?.data?.detail || '兑换失败')
  } finally {
    redeeming.value = false
  }
}

onMounted(async () => {
  try {
    const [planRes] = await Promise.allSettled([
      getMemberPlans(),
      fetchUserInfo(),
      fetchRedemptions(),
    ])
    if (planRes.status === 'fulfilled' && planRes.value?.success) {
      plans.value = planRes.value.data || []
    }
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.member-center-page {
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  min-width: 0;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 20px 24px 32px;
  font-family: var(--font-family-sans);
  color: var(--text-color-primary);
}

.num-text {
  font-variant-numeric: tabular-nums;
}

.mc-card {
  background: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  border-radius: 12px;
  box-shadow: var(--dash-panel-shadow, 0 2px 12px rgba(15, 23, 42, 0.05));
}

/* 1. 账户总览 */
.account-overview {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 20px;
  padding: 20px 24px;
}

.account-left {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 260px;
}

.avatar-ring {
  width: 62px;
  height: 62px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: color-mix(in srgb, var(--el-color-primary, #3b71ff) 12%, transparent);
  color: var(--el-color-primary, #3b71ff);
  border: 2px solid color-mix(in srgb, var(--el-color-primary, #3b71ff) 25%, transparent);
}

.avatar-ring.is-vip {
  background: color-mix(in srgb, #f59e0b 16%, transparent);
  color: #f59e0b;
  border-color: color-mix(in srgb, #f59e0b 45%, transparent);
}

.account-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.account-top-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.account-phone {
  font-size: 18px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.tier-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: var(--el-fill-color-light);
  color: var(--text-color-secondary);
  border: 1px solid var(--border-color-lighter, var(--el-border-color-light));
}

.tier-pill.is-annual {
  color: #d97706;
  background: color-mix(in srgb, #f59e0b 14%, transparent);
  border-color: color-mix(in srgb, #f59e0b 40%, transparent);
}

.tier-pill.is-admin {
  color: #7c3aed;
  background: color-mix(in srgb, #8b5cf6 16%, transparent);
  border-color: color-mix(in srgb, #8b5cf6 42%, transparent);
}

.tier-pill.is-svip {
  color: #9b7fd4;
  background: color-mix(in srgb, #8b5cf6 14%, transparent);
  border-color: color-mix(in srgb, #8b5cf6 35%, transparent);
}

html.dark .tier-pill.is-admin {
  color: #c4b5fd;
}

.admin-preview-tag {
  font-size: 12px;
  color: #7c3aed;
  background: color-mix(in srgb, #8b5cf6 12%, transparent);
  padding: 3px 10px;
  border-radius: 999px;
  font-weight: 600;
}

html.dark .admin-preview-tag {
  color: #c4b5fd;
}

.status-pill {
  font-size: 12px;
  color: var(--text-color-secondary);
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--el-fill-color-light);
}

.status-pill.is-boost {
  color: var(--el-color-success, #10b981);
  background: color-mix(in srgb, var(--el-color-success, #10b981) 12%, transparent);
}

.account-sub-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.sub-dot {
  opacity: 0.5;
}

.account-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(150px, 1fr));
  gap: 12px;
  flex: 1;
  max-width: 600px;
}

.metric-tile {
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--border-color-lighter, var(--el-border-color-extra-light));
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-tile-clickable {
  cursor: pointer;
  transition: border-color 0.2s ease, transform 0.2s ease;
}

.metric-tile-clickable:hover {
  border-color: var(--el-color-primary, #3b71ff);
  transform: translateY(-1px);
}

.metric-label {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.metric-val {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.metric-unit {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-color-secondary);
}

.metric-sub {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.link-text {
  color: var(--dash-link, var(--el-color-primary));
  font-weight: 600;
}

.quota-progress {
  margin-top: 2px;
}

/* 2. 单方案主推 Hero 卡 */
.hero-plan-card {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.95fr);
  overflow: hidden;
  border-color: color-mix(in srgb, #f59e0b 45%, var(--border-color-base, var(--el-border-color-light)));
}

.hero-left {
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-badge-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  color: #d97706;
  background: color-mix(in srgb, #f59e0b 14%, transparent);
  border: 1px solid color-mix(in srgb, #f59e0b 35%, transparent);
}

.holiday-tag {
  font-size: 12px;
  color: var(--el-color-success, #10b981);
  background: color-mix(in srgb, var(--el-color-success, #10b981) 12%, transparent);
  padding: 3px 10px;
  border-radius: 999px;
  font-weight: 600;
}

.hero-title {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
  line-height: 1.25;
}

.hero-subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--text-color-secondary);
  line-height: 1.6;
}

.hero-features {
  list-style: none;
  margin: 6px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hero-feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-color-primary);
}

.feat-check {
  color: var(--el-color-success, #10b981);
  font-size: 17px;
  margin-top: 2px;
  flex-shrink: 0;
}

.channel-tip {
  margin-top: auto;
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--text-color-secondary);
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.tip-icon {
  color: var(--el-color-primary, #3b71ff);
  margin-top: 3px;
  flex-shrink: 0;
}

.hero-right {
  padding: 28px 28px;
  display: flex;
  align-items: center;
  background: linear-gradient(
    180deg,
    color-mix(in srgb, #f59e0b 10%, transparent) 0%,
    color-mix(in srgb, var(--el-color-primary, #3b71ff) 6%, transparent) 100%
  );
  border-left: 1px solid var(--border-color-lighter, var(--el-border-color-lighter));
}

.price-panel {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.price-caption {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-color-secondary);
}

.price-main {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 4px;
  line-height: 1;
}

.price-currency {
  font-size: 22px;
  font-weight: 700;
  color: #d97706;
}

.price-amount {
  font-size: 52px;
  font-weight: 700;
  color: #d97706;
  letter-spacing: -1px;
}

.price-unit {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-secondary);
}

.price-daily {
  font-size: 12px;
  font-weight: 600;
  color: #b45309;
  background: color-mix(in srgb, #f59e0b 16%, transparent);
  padding: 3px 10px;
  border-radius: 999px;
}

html.dark .price-daily,
html.dark .price-currency,
html.dark .price-amount,
html.dark .hero-badge,
html.dark .tier-pill.is-annual {
  color: #fbbf24;
}

.buy-cta-btn {
  width: 100%;
  margin-top: 8px;
  height: 44px;
  border-radius: 8px;
  font-weight: 700;
  font-size: 15px;
  background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
  border: none;
  color: #ffffff;
}

.buy-cta-btn:hover {
  background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
  color: #ffffff;
}

.inline-divider {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.inline-divider::before,
.inline-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--border-color-lighter, var(--el-border-color-light));
}

.inline-redeem-box {
  width: 100%;
  display: flex;
  gap: 8px;
}

.redeem-input {
  flex: 1;
}

.redeem-submit-btn {
  flex-shrink: 0;
  font-weight: 600;
}

.redeem-footnote {
  font-size: 11px;
  color: var(--text-color-secondary);
}

/* 3. 权益对比表 */
.compare-card,
.history-card {
  padding: 20px 24px;
}

.section-head {
  margin-bottom: 14px;
}

.section-title {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 700;
}

.section-desc {
  margin: 0;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.compare-table-wrap {
  overflow-x: auto;
}

.compare-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 640px;
}

.compare-table th,
.compare-table td {
  padding: 13px 16px;
  border-bottom: 1px solid var(--border-color-lighter, var(--el-border-color-extra-light));
  text-align: center;
  font-size: 13px;
}

.compare-table th {
  font-weight: 700;
  color: var(--text-color-primary);
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
}

.compare-table .col-feature,
.compare-table .cell-feature {
  text-align: left;
  width: 52%;
}

.compare-table .col-free,
.compare-table .cell-free {
  width: 22%;
}

.compare-table .col-vip,
.compare-table .cell-vip {
  width: 26%;
  background: color-mix(in srgb, #f59e0b 6%, transparent);
}

.feat-name {
  font-weight: 600;
  color: var(--text-color-primary);
  margin-bottom: 2px;
}

.feat-desc {
  font-size: 12px;
  color: var(--text-color-secondary);
  line-height: 1.45;
}

.cmp-yes {
  color: var(--el-color-success, #10b981);
  font-size: 18px;
}

.cmp-yes.is-vip-icon {
  color: #f59e0b;
}

.cmp-no {
  color: var(--text-color-secondary);
  opacity: 0.55;
}

.cmp-text {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: var(--text-color-primary);
}

.cmp-text.is-vip-text {
  color: #d97706;
}

html.dark .cmp-text.is-vip-text {
  color: #fbbf24;
}

/* 4. 兑换记录 */
.history-table {
  width: 100%;
  background: transparent;
}

.code-mask {
  font-weight: 600;
  letter-spacing: 0.5px;
}

.duration-text {
  font-weight: 700;
  color: var(--el-color-success, #10b981);
}

.guide-body {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text-color-primary);
}

.guide-lead {
  margin: 0 0 10px;
}

.guide-steps {
  margin: 0;
  padding-left: 20px;
}

@media (max-width: 1024px) {
  .account-metrics {
    max-width: none;
    width: 100%;
  }

  .hero-plan-card {
    grid-template-columns: 1fr;
  }

  .hero-right {
    border-left: none;
    border-top: 1px solid var(--border-color-lighter, var(--el-border-color-lighter));
  }
}

@media (max-width: 680px) {
  .member-center-page {
    padding: 12px;
  }

  .account-metrics {
    grid-template-columns: 1fr;
  }

  .hero-left,
  .hero-right {
    padding: 20px 18px;
  }

  .inline-redeem-box {
    flex-direction: column;
  }
}
</style>
