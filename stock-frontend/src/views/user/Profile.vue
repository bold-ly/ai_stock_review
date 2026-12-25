<template>
  <div class="profile-page">
    <!-- 顶部真实资产概览（4卡：会员权益 / AI配额 / 自选股 / 专属推荐码） -->
    <section class="pc-kpi-grid">
      <div class="pc-kpi-card pc-kpi-clickable" @click="router.push('/member-center')">
        <div class="pc-kpi-head">
          <span class="pc-kpi-label">会员等级与有效期</span>
          <span class="pc-pill" :class="vipBadgeClass">{{ displayVipLabel }}</span>
        </div>
        <div class="pc-kpi-value num-text">{{ memberValidityText }}</div>
        <div class="pc-kpi-foot">
          <span v-if="memberInfo?.is_holiday_boost" class="pc-boost-note">休市免费体验全站功能中</span>
          <span v-else>{{ memberInfo?.user_level || (localUserInfo.is_admin ? '超级管理员' : '普通用户') }}</span>
          <span class="pc-link">会员中心 →</span>
        </div>
      </div>

      <div class="pc-kpi-card pc-kpi-clickable" @click="router.push('/member-center')">
        <div class="pc-kpi-head">
          <span class="pc-kpi-label">今日 AI 研判配额</span>
          <span class="pc-kpi-sub-badge">{{ aiQuotaStateText }}</span>
        </div>
        <div class="pc-kpi-value num-text">
          <template v-if="aiQuota.unlimited">不限次数</template>
          <template v-else>{{ aiQuota.used }} / {{ aiQuota.limit ?? '--' }} <small>次</small></template>
        </div>
        <div class="pc-kpi-foot">
          <span v-if="aiQuota.unlimited">全功能免限次调用</span>
          <el-progress
            v-else-if="aiQuota.limit > 0"
            :percentage="aiQuotaPercent"
            :stroke-width="5"
            :show-text="false"
            class="pc-quota-bar"
          />
          <span v-else class="pc-muted">正在同步今日配额</span>
          <span class="pc-link">配额说明 →</span>
        </div>
      </div>

      <div class="pc-kpi-card pc-kpi-clickable" @click="router.push('/watchlist')">
        <div class="pc-kpi-head">
          <span class="pc-kpi-label">我的自选股</span>
          <span class="pc-kpi-sub-badge num-text">{{ watchlistStats.groupCount }} 个分组</span>
        </div>
        <div class="pc-kpi-value num-text">{{ watchlistStats.totalCount }} <small>只</small></div>
        <div class="pc-kpi-foot">
          <span>跨终端云端同步保存</span>
          <span class="pc-link">管理自选 →</span>
        </div>
      </div>

      <div class="pc-kpi-card">
        <div class="pc-kpi-head">
          <span class="pc-kpi-label">专属推荐码</span>
          <span class="pc-kpi-sub-badge num-text">已邀 {{ referralSummary.invitedCount }} 人</span>
        </div>
        <div class="pc-kpi-value pc-code-val num-text">{{ referralSummary.code || '--' }}</div>
        <div class="pc-kpi-foot">
          <button
            v-if="referralSummary.code"
            type="button"
            class="pc-inline-btn"
            @click="copyReferralCode"
          >复制推荐码</button>
          <button
            v-if="referralSummary.code"
            type="button"
            class="pc-inline-btn"
            @click="copyReferralLink"
          >复制邀请链接</button>
          <span v-else class="pc-muted">登录后自动生成</span>
          <span class="pc-link pc-link-btn" @click="router.push('/member-center')">拉新详情 →</span>
        </div>
      </div>
    </section>

    <!-- 主体布局：左档案体检卡 + 右功能 Tab -->
    <section class="pc-main-grid">
      <!-- 左侧：账号档案与安全体检 -->
      <aside class="pc-side-col">
        <div class="pc-card pc-profile-card">
          <div class="pc-avatar-wrap">
            <el-upload
              class="pc-avatar-uploader"
              action="#"
              :show-file-list="false"
              :auto-upload="false"
              :on-change="handleAvatarChange"
              accept="image/jpeg,image/png,image/webp,image/gif"
            >
              <el-avatar v-if="localUserInfo.avatar" :size="92" :src="localUserInfo.avatar" />
              <el-avatar v-else :size="92" class="pc-default-avatar">{{ avatarText }}</el-avatar>
              <div class="pc-avatar-mask">
                <el-icon :size="20"><Camera /></el-icon>
                <span>更换头像</span>
              </div>
            </el-upload>
          </div>
          <div class="pc-avatar-hint">支持 JPG / PNG / WEBP / GIF，不超过 2MB</div>

          <h2 class="pc-display-name">{{ displayName }}</h2>
          <div class="pc-role-row">
            <span class="pc-pill" :class="vipBadgeClass">
              <el-icon><Star /></el-icon>
              <span>{{ displayVipLabel }}</span>
            </span>
            <button
              type="button"
              class="pc-privacy-btn"
              :title="showPlainContact ? '隐藏敏感信息' : '显示明文联系方式'"
              @click="showPlainContact = !showPlainContact"
            >
              <el-icon><View v-if="!showPlainContact" /><Hide v-else /></el-icon>
              <span>{{ showPlainContact ? '隐藏' : '明文' }}</span>
            </button>
          </div>

          <div class="pc-meta-list">
            <div class="pc-meta-item">
              <span class="pc-meta-label">用户名</span>
              <span class="pc-meta-value num-text">{{ maskedUsername }}</span>
            </div>
            <div class="pc-meta-item">
              <span class="pc-meta-label">手机号</span>
              <span class="pc-meta-value num-text">{{ displayPhone }}</span>
            </div>
            <div class="pc-meta-item">
              <span class="pc-meta-label">绑定邮箱</span>
              <span class="pc-meta-value">{{ displayEmail }}</span>
            </div>
            <div class="pc-meta-item">
              <span class="pc-meta-label">注册时间</span>
              <span class="pc-meta-value num-text">{{ formatProfileTime(localUserInfo.created_at, { dateOnly: true }) }}</span>
            </div>
            <div class="pc-meta-item">
              <span class="pc-meta-label">最近登录</span>
              <span class="pc-meta-value num-text">{{ formatProfileTime(lastLoginAt) }}</span>
            </div>
          </div>

          <div class="pc-divider"></div>

          <!-- 客观安全体检 -->
          <div class="pc-security-check">
            <div class="pc-sec-head">
              <span>账号安全体检</span>
              <span class="pc-sec-score num-text">{{ securityProfile.score }}分 · {{ securityProfile.levelLabel }}</span>
            </div>
            <div
              v-for="chk in securityProfile.checks"
              :key="chk.key"
              class="pc-sec-item"
            >
              <el-icon :class="chk.passed ? 'is-ok' : 'is-warn'">
                <CircleCheckFilled v-if="chk.passed" />
                <WarningFilled v-else />
              </el-icon>
              <div class="pc-sec-text">
                <span class="pc-sec-title">{{ chk.label }}</span>
                <span class="pc-sec-tip">{{ chk.tip }}</span>
              </div>
            </div>
          </div>

          <div class="pc-side-actions">
            <el-button type="primary" plain @click="router.push('/member-center')">查看会员与卡密</el-button>
            <el-button type="danger" plain :loading="loggingOut" @click="handleLogout">安全退出登录</el-button>
          </div>
        </div>
      </aside>

      <!-- 右侧：基本资料 / 安全中心 / 偏好与足迹 -->
      <main class="pc-card pc-content-card">
        <el-tabs v-model="activeTab" class="pc-tabs">
          <!-- Tab 1: 基本资料 -->
          <el-tab-pane label="基本资料" name="basic">
            <div class="pc-pane-head">
              <h3>个人资料设置</h3>
              <p>昵称与邮箱将在顶部导航及会员中心同步展示；修改手机号需经短信核验。</p>
            </div>

            <el-form
              ref="basicFormRef"
              :model="basicForm"
              :rules="basicRules"
              label-width="92px"
              class="pc-form"
            >
              <el-form-item label="登录用户名">
                <el-input :model-value="localUserInfo.username || '--'" disabled />
              </el-form-item>

              <el-form-item label="用户昵称" prop="nickname">
                <el-input
                  v-model="basicForm.nickname"
                  placeholder="设置个性化昵称（最多 20 个字符）"
                  maxlength="20"
                  clearable
                />
              </el-form-item>

              <el-form-item label="绑定手机号">
                <div class="pc-phone-row">
                  <span class="pc-phone-val num-text">{{ displayPhone }}</span>
                  <el-button link type="primary" @click="openPhoneDialog">
                    {{ localUserInfo.phone ? '短信换绑手机号' : '立即绑定手机号' }}
                  </el-button>
                </div>
              </el-form-item>

              <el-form-item label="联系邮箱" prop="email">
                <el-input
                  v-model="basicForm.email"
                  placeholder="请输入常用邮箱（留空保存可解除绑定）"
                  clearable
                />
              </el-form-item>

              <el-form-item>
                <el-button type="primary" :loading="basicLoading" @click="submitBasicInfo">
                  保存基本资料
                </el-button>
              </el-form-item>
            </el-form>
          </el-tab-pane>

          <!-- Tab 2: 安全中心 -->
          <el-tab-pane label="安全中心" name="security">
            <div class="pc-pane-head">
              <h3>登录密码与会话安全</h3>
              <p>系统启用单设备会话互斥保护；修改或重置密码后将自动吊销旧会话并要求重新登录。</p>
            </div>

            <div class="pc-mode-switch">
              <button
                type="button"
                class="pc-mode-btn"
                :class="{ active: pwdMode === 'change' }"
                @click="pwdMode = 'change'"
              >凭原密码修改</button>
              <button
                type="button"
                class="pc-mode-btn"
                :class="{ active: pwdMode === 'sms' }"
                @click="openSmsResetMode"
              >短信验证码设置 / 重置密码</button>
            </div>

            <!-- 凭原密码修改 -->
            <el-form
              v-if="pwdMode === 'change'"
              ref="pwdFormRef"
              :model="pwdForm"
              :rules="pwdRules"
              label-width="104px"
              class="pc-form"
            >
              <el-form-item label="当前密码" prop="old_password">
                <el-input
                  v-model="pwdForm.old_password"
                  type="password"
                  show-password
                  placeholder="请输入当前登录密码"
                />
              </el-form-item>
              <el-form-item label="新密码" prop="new_password">
                <el-input
                  v-model="pwdForm.new_password"
                  type="password"
                  show-password
                  placeholder="6~20 位，需同时包含字母与数字"
                />
              </el-form-item>
              <el-form-item label="确认新密码" prop="confirm_password">
                <el-input
                  v-model="pwdForm.confirm_password"
                  type="password"
                  show-password
                  placeholder="请再次输入新密码"
                />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" :loading="pwdLoading" @click="submitPassword">
                  确认修改密码
                </el-button>
              </el-form-item>
            </el-form>

            <!-- 短信验证码重置/设置密码（兼容短信注册用户） -->
            <el-form
              v-else
              ref="smsPwdFormRef"
              :model="smsPwdForm"
              :rules="smsPwdRules"
              label-width="104px"
              class="pc-form"
            >
              <el-form-item label="验证手机号">
                <el-input :model-value="localUserInfo.phone ? maskPhone(localUserInfo.phone) : '请先在基本资料绑定手机号'" disabled />
              </el-form-item>
              <el-form-item label="图形验证码" prop="captchaCode">
                <div class="pc-verify-row">
                  <el-input v-model.trim="smsPwdForm.captchaCode" placeholder="输入图形验证码" maxlength="6" />
                  <button type="button" class="pc-captcha-btn" @click="refreshResetCaptcha">
                    <img v-if="resetCaptcha?.image" :src="resetCaptcha.image" alt="图形验证码" />
                    <span v-else>获取验证码</span>
                  </button>
                </div>
              </el-form-item>
              <el-form-item label="短信验证码" prop="smsCode">
                <div class="pc-verify-row">
                  <el-input v-model.trim="smsPwdForm.smsCode" placeholder="6位短信验证码" maxlength="6" inputmode="numeric" />
                  <el-button
                    :loading="resetSmsSending"
                    :disabled="!localUserInfo.phone || !smsPwdForm.captchaCode || !resetCaptcha || remaining(localUserInfo.phone) > 0"
                    @click="sendResetSmsCode"
                  >
                    {{ remaining(localUserInfo.phone) ? `${remaining(localUserInfo.phone)}s 后重发` : '获取短信码' }}
                  </el-button>
                </div>
              </el-form-item>
              <el-form-item label="新密码" prop="newPassword">
                <el-input
                  v-model="smsPwdForm.newPassword"
                  type="password"
                  show-password
                  placeholder="6~20 位，需同时包含字母与数字"
                />
              </el-form-item>
              <el-form-item label="确认新密码" prop="confirmPassword">
                <el-input
                  v-model="smsPwdForm.confirmPassword"
                  type="password"
                  show-password
                  placeholder="请再次输入新密码"
                />
              </el-form-item>
              <el-form-item>
                <el-button
                  type="primary"
                  :loading="smsPwdLoading"
                  :disabled="!localUserInfo.phone"
                  @click="submitSmsResetPassword"
                >
                  验证并设置新密码
                </el-button>
              </el-form-item>
            </el-form>

            <div class="pc-divider"></div>

            <!-- 近期安全动态（真实 user_activity_logs） -->
            <div class="pc-section-row">
              <div>
                <h4 class="pc-sub-title">近期登录与安全动态</h4>
                <p class="pc-sub-desc">仅展示当前登录账号的操作记录（IP 已脱敏保护）。</p>
              </div>
              <el-button size="small" :loading="logsLoading" @click="loadSecurityLogs">刷新记录</el-button>
            </div>

            <el-table :data="securityLogs" size="small" class="pc-log-table" empty-text="暂无近期安全记录">
              <el-table-column prop="action_label" label="操作类型" min-width="130" />
              <el-table-column prop="ip_masked" label="来源 IP" width="140">
                <template #default="{ row }">
                  <span class="num-text">{{ row.ip_masked || '--' }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="status" label="状态" width="90" align="center">
                <template #default="{ row }">
                  <el-tag size="small" :type="row.status === 'success' ? 'success' : 'danger'" effect="plain">
                    {{ row.status === 'success' ? '成功' : '异常' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="created_at" label="时间" min-width="155" align="right">
                <template #default="{ row }">
                  <span class="num-text">{{ formatProfileTime(row.created_at) }}</span>
                </template>
              </el-table-column>
            </el-table>

            <div class="pc-legal-bar">
              <span>协议与隐私查阅：</span>
              <el-button link type="primary" @click="openAgreement('terms')">《用户服务协议》</el-button>
              <el-button link type="primary" @click="openAgreement('privacy')">《隐私政策》</el-button>
              <el-button link type="primary" @click="openAgreement('disclaimer')">《投研风险提示》</el-button>
            </div>
          </el-tab-pane>

          <!-- Tab 3: 偏好与足迹 -->
          <el-tab-pane label="偏好与足迹" name="preferences">
            <div class="pc-pane-head">
              <h3>工作台偏好与查看足迹</h3>
              <p>以下设置通过用户偏好配置按当前账号隔离持久化，跨设备登录自动同步。</p>
            </div>

            <!-- 外观主题与落地页 -->
            <div class="pc-pref-block">
              <div class="pc-pref-item">
                <div>
                  <div class="pc-pref-title">界面视觉主题</div>
                  <div class="pc-pref-desc">在科技深色与简约浅色间即时切换，全局图表同步适配。</div>
                </div>
                <div class="pc-theme-group">
                  <button
                    v-for="t in themes"
                    :key="t.id"
                    type="button"
                    class="pc-theme-btn"
                    :class="{ active: currentTheme === t.id }"
                    @click="handleSelectTheme(t.id)"
                  >{{ t.label }}</button>
                </div>
              </div>

              <div class="pc-pref-item">
                <div>
                  <div class="pc-pref-title">默认优先工作台</div>
                  <div class="pc-pref-desc">登录系统或访问首页根入口时将自动进入所选工作台（支持输入关键词搜索，保存至云端偏好）。</div>
                </div>
                <el-select
                  :model-value="defaultLandingPath"
                  filterable
                  placeholder="搜索或选择默认工作台"
                  style="width: 240px"
                  @change="handleDefaultLandingChange"
                >
                  <el-option-group
                    v-for="group in landingOptionGroups"
                    :key="group.label"
                    :label="group.label"
                  >
                    <el-option
                      v-for="opt in group.options"
                      :key="opt.path"
                      :label="opt.label"
                      :value="opt.path"
                    />
                  </el-option-group>
                </el-select>
              </div>
            </div>

            <div class="pc-divider"></div>

            <!-- 常用直达菜单管理 -->
            <div class="pc-section-row">
              <div>
                <h4 class="pc-sub-title">常用直达菜单（{{ favoriteItems.length }} / 8）</h4>
                <p class="pc-sub-desc">与全局快捷搜索面板（Ctrl+K）及侧边栏收藏实时同步。</p>
              </div>
            </div>

            <div v-if="favoriteItems.length" class="pc-chip-wrap">
              <div v-for="menu in favoriteItems" :key="menu.path" class="pc-menu-chip">
                <button type="button" class="pc-chip-main" @click="router.push(menu.path)">
                  <span>{{ menu.label }}</span>
                  <small v-if="menu.category">{{ menu.category }}</small>
                </button>
                <button
                  type="button"
                  class="pc-chip-close"
                  title="移出常用"
                  aria-label="移出常用"
                  @click="toggleFavorite(menu.path)"
                >×</button>
              </div>
            </div>
            <div v-else class="pc-empty-note">暂未收藏常用菜单，可点击下方快捷标签添加。</div>

            <div class="pc-quick-add">
              <span class="pc-quick-label">快速添加常用：</span>
              <button
                v-for="item in quickCandidateMenus"
                :key="item.path"
                type="button"
                class="pc-add-pill"
                :class="{ added: isFavorite(item.path) }"
                @click="toggleFavorite(item.path)"
              >
                {{ isFavorite(item.path) ? '✓ ' : '+ ' }}{{ item.label }}
              </button>
            </div>

            <div class="pc-divider"></div>

            <!-- 最近查看个股足迹 -->
            <div class="pc-section-row">
              <div>
                <h4 class="pc-sub-title">最近查看个股足迹（{{ recentStocks.length }} / 6）</h4>
                <p class="pc-sub-desc">点击个股标签可直接拉起右侧「个股诊断」抽屉。</p>
              </div>
              <el-button
                v-if="recentStocks.length"
                size="small"
                type="danger"
                plain
                @click="handleClearRecentStocks"
              >清空足迹</el-button>
            </div>

            <div v-if="recentStocks.length" class="pc-chip-wrap">
              <div v-for="stk in recentStocks" :key="stk.code" class="pc-stock-chip">
                <button
                  type="button"
                  class="pc-chip-main"
                  @click="openStockDiagnosis?.(stk.code, stk.name, recentStocks)"
                >
                  <span>{{ stk.name || stk.code }}</span>
                  <small class="num-text">{{ stk.code }}</small>
                </button>
                <button
                  type="button"
                  class="pc-chip-close"
                  title="删除记录"
                  aria-label="删除记录"
                  @click="preferencesStore.removeRecentStock(stk.code)"
                >×</button>
              </div>
            </div>
            <div v-else class="pc-empty-note">暂无最近查看个股，点击任意个股即可自动记录。</div>
          </el-tab-pane>
        </el-tabs>
      </main>
    </section>

    <!-- 换绑/绑定手机号弹窗 -->
    <el-dialog v-model="phoneDialog" title="短信核验绑定手机号" width="min(440px, calc(100vw - 24px))" append-to-body>
      <el-form label-position="top" @submit.prevent="submitPhone">
        <el-form-item label="新手机号">
          <el-input v-model.trim="phoneForm.phone" aria-label="新手机号" maxlength="11" inputmode="tel" placeholder="请输入 11 位常用实名手机号" />
        </el-form-item>
        <el-form-item label="图形验证码">
          <div class="pc-verify-row">
            <el-input v-model.trim="phoneForm.captcha" aria-label="图形验证码" maxlength="6" placeholder="输入右侧字符" />
            <button type="button" class="pc-captcha-btn" aria-label="刷新图形验证码" @click="refreshPhoneCaptcha">
              <img v-if="phoneCaptcha?.image" :src="phoneCaptcha.image" alt="图形验证码" />
              <span v-else>获取图形验证码</span>
            </button>
          </div>
        </el-form-item>
        <el-form-item label="短信验证码">
          <div class="pc-verify-row">
            <el-input v-model.trim="phoneForm.code" aria-label="短信验证码" maxlength="6" inputmode="numeric" autocomplete="one-time-code" placeholder="6位数字验证码" />
            <el-button :loading="phoneSending" :disabled="!validPhone || !phoneForm.captcha || !phoneCaptcha || remaining(phoneForm.phone) > 0" @click="sendPhoneCode">
              {{ remaining(phoneForm.phone) ? remaining(phoneForm.phone) + 's 后重发' : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>
        <el-button type="primary" native-type="submit" :loading="phoneSaving" :disabled="!validPhone || !/^\d{6}$/.test(phoneForm.code)">
          确认绑定
        </el-button>
      </el-form>
    </el-dialog>

    <LegalAgreementModal ref="agreementModalRef" />
  </div>
</template>

<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Camera, CircleCheckFilled, Hide, Star, View, WarningFilled } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { usePreferencesStore } from '@/stores/preferences'
import { useWatchlistStore } from '@/stores/watchlist'
import { useTheme } from '@/composables/useTheme'
import { useMenu } from '@/composables/useMenu'
import { useRecentStocks } from '@/composables/useRecentStocks'
import { useSmsCooldown } from '@/composables/useSmsCooldown'
import {
  bindPhone,
  getCaptcha,
  getSecurityLogs,
  getUserInfo,
  resetPassword,
  sendSms,
  updatePassword,
  updateUserInfo,
  uploadAvatar,
} from '@/api/auth'
import { getReferralInfo, getUserMemberInfo } from '@/api/member'
import { getWatchlist } from '@/api/watchlist'
import { buildReferralLink } from '@/utils/referral'
import {
  LANDING_OPTION_GROUPS,
  computeSecurityProfile,
  formatProfileTime,
  maskEmail,
  maskPhone,
  normalizeProfileAiQuota,
  resolveLandingPath,
  summarizeWatchlistStats,
  validateAvatarFile,
  validatePasswordComplexity,
} from '@/utils/profileCenter'
import LegalAgreementModal from '@/components/LegalAgreementModal.vue'

const router = useRouter()
const userStore = useUserStore()
const preferencesStore = usePreferencesStore()
const watchlistStore = useWatchlistStore()
const openStockDiagnosis = inject('openStockDiagnosis', null)

const { themes, currentTheme, setTheme } = useTheme()
const { allMenuItems, favoriteItems, isFavorite, toggleFavorite } = useMenu()
const { recentStocks } = useRecentStocks()
const { remaining, start: startCooldown } = useSmsCooldown()

const activeTab = ref('basic')
const showPlainContact = ref(false)
const loggingOut = ref(false)
const localUserInfo = ref({ ...(userStore.userInfo || {}) })
const memberInfo = ref(null)
const referralInfo = ref(null)
const watchlistStats = ref({ totalCount: 0, groupCount: 0 })
const securityLogs = ref([])
const logsLoading = ref(false)
const agreementModalRef = ref(null)

// === 计算属性（身份/隐私脱敏/资产） ===
const displayName = computed(() => {
  const nick = String(localUserInfo.value.nickname || '').trim()
  if (nick) return nick
  if (localUserInfo.value.phone) return maskPhone(localUserInfo.value.phone)
  return localUserInfo.value.username || '未登录用户'
})

const avatarText = computed(() => (displayName.value || '用').charAt(0).toUpperCase())

const displayPhone = computed(() => {
  const p = localUserInfo.value.phone
  if (!p) return '未绑定'
  return showPlainContact.value ? p : maskPhone(p)
})

const displayEmail = computed(() => {
  const e = localUserInfo.value.email
  if (!e) return '未绑定'
  return showPlainContact.value ? e : maskEmail(e)
})

const maskedUsername = computed(() => {
  const u = localUserInfo.value.username || '--'
  if (!showPlainContact.value && /^1[3-9]\d{9}$/.test(u)) return maskPhone(u)
  return u
})

const displayVipLabel = computed(() => {
  if (localUserInfo.value.is_admin || localUserInfo.value.role === 'admin') return '管理员'
  return memberInfo.value?.vip_name || localUserInfo.value.vip_name || 'VIP0'
})

const vipBadgeClass = computed(() => {
  if (localUserInfo.value.is_admin || localUserInfo.value.role === 'admin') return 'is-admin'
  const lv = Number(memberInfo.value?.vip_level ?? localUserInfo.value.vip_level ?? 0)
  return lv >= 3 ? 'is-annual' : (lv > 0 ? 'is-vip' : 'is-free')
})

const memberValidityText = computed(() => {
  if (localUserInfo.value.is_admin || localUserInfo.value.role === 'admin') return '永久全功能开放'
  if (memberInfo.value?.validity) return memberInfo.value.validity
  if (localUserInfo.value.vip_expire_at) return formatProfileTime(localUserInfo.value.vip_expire_at, { dateOnly: true })
  return '免费基础版'
})

const aiQuota = computed(() => normalizeProfileAiQuota(memberInfo.value, localUserInfo.value))

const aiQuotaPercent = computed(() => {
  if (!aiQuota.value.limit) return 0
  return Math.min(100, Math.round((aiQuota.value.used / aiQuota.value.limit) * 100))
})

const aiQuotaStateText = computed(() => {
  if (aiQuota.value.unlimited) return '不限次'
  if (memberInfo.value?.is_holiday_boost) return '休市提权'
  return '按日重置'
})

const referralSummary = computed(() => ({
  code: referralInfo.value?.referral_code || localUserInfo.value.referral_code || '',
  invitedCount: Number(referralInfo.value?.rewarded_count ?? referralInfo.value?.invited_count ?? referralInfo.value?.records?.length ?? 0),
}))

const lastLoginAt = computed(() => {
  return localUserInfo.value.last_login_at || securityLogs.value.find((l) => l.action_type === 'login')?.created_at || ''
})

const securityProfile = computed(() => computeSecurityProfile({
  phone: localUserInfo.value.phone,
  email: localUserInfo.value.email,
}))

// === 偏好工作台 ===
const landingOptionGroups = LANDING_OPTION_GROUPS

const defaultLandingPath = computed(() => resolveLandingPath(preferencesStore.extra))

const quickCandidateMenus = computed(() => {
  const preferredPaths = ['/dashboard', '/watchlist', '/news-intel', '/market-analysis', '/capital-sector-flow', '/anomaly-workbench']
  const map = new Map(allMenuItems.value.map((m) => [m.path, m]))
  return preferredPaths.map((p) => map.get(p)).filter(Boolean)
})

function handleSelectTheme(id) {
  setTheme(id)
  preferencesStore.updateExtra({ theme: id })
  ElMessage.success(`已切换至${id === 'tech' ? '科技深色' : '简约浅色'}`)
}

async function handleDefaultLandingChange(path) {
  await preferencesStore.updateExtra({ defaultLandingPath: path })
  ElMessage.success('默认优先工作台偏好已保存')
}

async function handleClearRecentStocks() {
  try {
    await ElMessageBox.confirm('确认清空最近查看的个股足迹吗？', '提示', { type: 'warning' })
    await preferencesStore.clearRecentStocks()
    ElMessage.success('查看足迹已清空')
  } catch {
    // cancelled
  }
}

// === 基本资料表单 ===
const basicFormRef = ref(null)
const basicLoading = ref(false)
const basicForm = ref({
  nickname: '',
  email: '',
})

const basicRules = {
  nickname: [{ max: 20, message: '昵称长度不能超过 20 个字符', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' }],
}

function syncBasicFormFromUser(user) {
  if (!user) return
  localUserInfo.value = { ...user }
  basicForm.value = {
    nickname: user.nickname || '',
    email: user.email || '',
  }
}

const handleAvatarChange = async (uploadFile) => {
  const file = uploadFile?.raw
  const check = validateAvatarFile(file)
  if (!check.valid) {
    ElMessage.error(check.message)
    return
  }
  const formData = new FormData()
  formData.append('file', file)
  try {
    const res = await uploadAvatar(formData)
    if (res?.success && res.data?.url) {
      localUserInfo.value.avatar = res.data.url
      userStore.setUserInfo({ ...userStore.userInfo, avatar: res.data.url })
      ElMessage.success('头像已更新')
    } else {
      ElMessage.error(res?.message || '头像上传失败')
    }
  } catch (error) {
    if (!error?._handled) ElMessage.error(error?.response?.data?.message || '头像上传失败，请重试')
  }
}

const submitBasicInfo = async () => {
  if (!basicFormRef.value) return
  await basicFormRef.value.validate(async (valid) => {
    if (!valid) return
    basicLoading.value = true
    try {
      const payload = {
        nickname: String(basicForm.value.nickname || '').trim(),
        email: String(basicForm.value.email || '').trim(),
      }
      const res = await updateUserInfo(payload)
      if (res?.success && res.data) {
        syncBasicFormFromUser(res.data)
        userStore.setUserInfo(res.data)
        ElMessage.success('基本资料已更新')
      } else {
        ElMessage.error(res?.message || '资料更新失败')
      }
    } catch (error) {
      if (!error?._handled) ElMessage.error(error?.response?.data?.message || '资料更新失败')
    } finally {
      basicLoading.value = false
    }
  })
}

// === 换绑手机号 ===
const phoneDialog = ref(false)
const phoneForm = ref({ phone: '', captcha: '', code: '' })
const phoneCaptcha = ref(null)
const phoneSending = ref(false)
const phoneSaving = ref(false)
const validPhone = computed(() => /^1[3-9]\d{9}$/.test(phoneForm.value.phone))
let phoneCaptchaSeq = 0

async function refreshPhoneCaptcha() {
  const seq = ++phoneCaptchaSeq
  phoneCaptcha.value = null
  phoneForm.value.captcha = ''
  try {
    const result = await getCaptcha()
    if (seq === phoneCaptchaSeq && result?.success) phoneCaptcha.value = result.data
  } catch {
    ElMessage.warning('获取图形验证码失败，请重试')
  }
}

function openPhoneDialog() {
  phoneForm.value = { phone: '', captcha: '', code: '' }
  phoneDialog.value = true
  refreshPhoneCaptcha()
}

async function sendPhoneCode() {
  const { phone, captcha } = phoneForm.value
  if (!validPhone.value || !captcha || !phoneCaptcha.value || remaining(phone) || phoneSending.value) return
  phoneSending.value = true
  try {
    const result = await sendSms({
      phone,
      purpose: 'bind_phone',
      captcha_id: phoneCaptcha.value.captcha_id,
      captcha_code: captcha,
    })
    if (!result?.success) {
      ElMessage.error(result?.message || '短信发送失败')
      return
    }
    startCooldown(phone)
    ElMessage.success('验证码已发送')
  } catch (error) {
    const message = error?.response?.data?.message || '短信发送失败'
    if (message.includes('频繁')) startCooldown(phone)
    if (!error?._handled) ElMessage.error(message)
  } finally {
    phoneSending.value = false
    if (phoneDialog.value) refreshPhoneCaptcha()
  }
}

async function submitPhone() {
  if (!validPhone.value || !/^\d{6}$/.test(phoneForm.value.code) || phoneSaving.value) return
  phoneSaving.value = true
  try {
    const result = await bindPhone({ phone: phoneForm.value.phone, sms_code: phoneForm.value.code })
    if (!result?.success || !result.data) {
      ElMessage.error(result?.message || '手机号绑定失败')
      return
    }
    syncBasicFormFromUser(result.data)
    userStore.setUserInfo(result.data)
    phoneDialog.value = false
    ElMessage.success('手机号已更新')
    loadSecurityLogs()
  } catch (error) {
    if (!error?._handled) ElMessage.error(error?.response?.data?.message || '手机号绑定失败')
  } finally {
    phoneSaving.value = false
  }
}

// === 安全中心：修改密码 / 短信重置密码 ===
const pwdMode = ref('change')
const pwdFormRef = ref(null)
const pwdLoading = ref(false)
const pwdForm = ref({ old_password: '', new_password: '', confirm_password: '' })

const validatePwdField = (_rule, value, callback) => {
  const res = validatePasswordComplexity(value)
  if (!res.valid) callback(new Error(res.message))
  else callback()
}

const pwdRules = {
  old_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [{ required: true, validator: validatePwdField, trigger: 'blur' }],
  confirm_password: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== pwdForm.value.new_password) callback(new Error('两次输入的新密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
}

const submitPassword = async () => {
  if (!pwdFormRef.value) return
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    pwdLoading.value = true
    try {
      const res = await updatePassword({
        old_password: pwdForm.value.old_password,
        new_password: pwdForm.value.new_password,
      })
      if (res?.success) {
        ElMessage.success('密码修改成功，请使用新密码重新登录')
        await userStore.logout({ revoke: false })
        router.push('/login')
      } else {
        ElMessage.error(res?.message || '密码修改失败')
      }
    } catch (error) {
      if (!error?._handled) ElMessage.error(error?.response?.data?.message || '密码修改失败')
    } finally {
      pwdLoading.value = false
    }
  })
}

const smsPwdFormRef = ref(null)
const smsPwdLoading = ref(false)
const resetSmsSending = ref(false)
const resetCaptcha = ref(null)
const smsPwdForm = ref({ captchaCode: '', smsCode: '', newPassword: '', confirmPassword: '' })
let resetCaptchaSeq = 0

const smsPwdRules = {
  captchaCode: [{ required: true, message: '请输入图形验证码', trigger: 'blur' }],
  smsCode: [{ pattern: /^\d{6}$/, message: '请输入 6 位短信验证码', trigger: 'blur' }],
  newPassword: [{ required: true, validator: validatePwdField, trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== smsPwdForm.value.newPassword) callback(new Error('两次输入的新密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
}

async function refreshResetCaptcha() {
  const seq = ++resetCaptchaSeq
  resetCaptcha.value = null
  smsPwdForm.value.captchaCode = ''
  try {
    const res = await getCaptcha()
    if (seq === resetCaptchaSeq && res?.success) resetCaptcha.value = res.data
  } catch {
    ElMessage.warning('获取图形验证码失败')
  }
}

function openSmsResetMode() {
  pwdMode.value = 'sms'
  smsPwdForm.value = { captchaCode: '', smsCode: '', newPassword: '', confirmPassword: '' }
  refreshResetCaptcha()
}

async function sendResetSmsCode() {
  const phone = localUserInfo.value.phone
  if (!phone || !smsPwdForm.value.captchaCode || !resetCaptcha.value || remaining(phone) || resetSmsSending.value) return
  resetSmsSending.value = true
  try {
    const res = await sendSms({
      phone,
      purpose: 'reset_password',
      captcha_id: resetCaptcha.value.captcha_id,
      captcha_code: smsPwdForm.value.captchaCode,
    })
    if (!res?.success) {
      ElMessage.error(res?.message || '短信发送失败')
      return
    }
    startCooldown(phone)
    ElMessage.success('短信验证码已发送')
  } catch (error) {
    const msg = error?.response?.data?.message || '短信发送失败'
    if (msg.includes('频繁')) startCooldown(phone)
    if (!error?._handled) ElMessage.error(msg)
  } finally {
    resetSmsSending.value = false
    refreshResetCaptcha()
  }
}

async function submitSmsResetPassword() {
  if (!smsPwdFormRef.value || !localUserInfo.value.phone) return
  await smsPwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    smsPwdLoading.value = true
    try {
      const res = await resetPassword({
        phone: localUserInfo.value.phone,
        sms_code: smsPwdForm.value.smsCode,
        new_password: smsPwdForm.value.newPassword,
      })
      if (res?.success) {
        ElMessage.success('密码重置成功，请使用新密码重新登录')
        await userStore.logout({ revoke: false })
        router.push('/login')
      } else {
        ElMessage.error(res?.message || '密码重置失败')
      }
    } catch (error) {
      if (!error?._handled) ElMessage.error(error?.response?.data?.message || '密码重置失败')
    } finally {
      smsPwdLoading.value = false
    }
  })
}

// === 安全日志 / 协议 / 推荐码 / 退出 ===
async function loadSecurityLogs() {
  logsLoading.value = true
  try {
    const res = await getSecurityLogs(12)
    if (res?.success && res.data) {
      securityLogs.value = Array.isArray(res.data.logs) ? res.data.logs : []
      if (res.data.last_login_at) {
        localUserInfo.value.last_login_at = res.data.last_login_at
      }
    }
  } finally {
    logsLoading.value = false
  }
}

function openAgreement(tab) {
  agreementModalRef.value?.open(tab)
}

async function copyText(text, successMsg) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(successMsg)
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

function copyReferralCode() {
  if (referralSummary.value.code) copyText(referralSummary.value.code, '专属推荐码已复制')
}

function copyReferralLink() {
  if (referralSummary.value.code) copyText(buildReferralLink(referralSummary.value.code), '专属邀请链接已复制')
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确认退出当前登录会话吗？', '安全退出', { type: 'warning' })
    loggingOut.value = true
    await userStore.logout({ revoke: true })
    router.push('/login')
  } catch {
    // cancelled or logout error handled
  } finally {
    loggingOut.value = false
  }
}

// === 初始化并发加载 ===
onMounted(async () => {
  syncBasicFormFromUser(userStore.userInfo)
  preferencesStore.ensureLoaded()
  watchlistStore.ensureLoaded()

  const [meRes, memRes, refRes, wlRes] = await Promise.allSettled([
    getUserInfo({ _silent: true }),
    getUserMemberInfo(),
    getReferralInfo(),
    getWatchlist(),
    loadSecurityLogs(),
  ])

  if (meRes.status === 'fulfilled' && meRes.value?.success && meRes.value.data) {
    syncBasicFormFromUser(meRes.value.data)
    userStore.setUserInfo(meRes.value.data)
  }
  if (memRes.status === 'fulfilled' && memRes.value?.success && memRes.value.data) {
    memberInfo.value = memRes.value.data
  }
  if (refRes.status === 'fulfilled' && refRes.value?.success && refRes.value.data) {
    referralInfo.value = refRes.value.data
  }
  if (wlRes.status === 'fulfilled' && wlRes.value?.success && wlRes.value.data) {
    watchlistStats.value = summarizeWatchlistStats(wlRes.value.data)
  }
})
</script>

<style scoped>
.profile-page {
  min-height: 100%;
  padding: 18px 22px 26px;
  color: var(--nc-text, var(--dash-text-label, #0f172a));
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.num-text {
  font-variant-numeric: tabular-nums;
}

.pc-card {
  background: var(--nc-panel, var(--dash-metric-bg, #ffffff));
  border: 1px solid var(--nc-border, var(--dash-metric-border, #e2e8f0));
  border-radius: 10px;
  box-shadow: var(--dash-panel-shadow, none);
}

/* 顶部资产 4 卡 */
.pc-kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.pc-kpi-card {
  background: var(--nc-panel, var(--dash-metric-bg, #ffffff));
  border: 1px solid var(--nc-border, var(--dash-metric-border, #e2e8f0));
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.2s, background-color 0.2s;
}

.pc-kpi-clickable {
  cursor: pointer;
}

.pc-kpi-clickable:hover {
  border-color: var(--nc-link, #2563eb);
  background: var(--nc-hover, var(--dash-box-hover, #eef3fa));
}

.pc-kpi-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pc-kpi-label {
  font-size: 12px;
  color: var(--nc-muted, var(--dash-text-sub, #64748b));
}

.pc-kpi-sub-badge {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--nc-panel-2, var(--dash-box-bg, #f8fafc));
  border: 1px solid var(--nc-border-soft, var(--dash-table-border, #edf2f7));
  color: var(--nc-muted, #64748b);
}

.pc-kpi-value {
  font-size: 20px;
  font-weight: 700;
  color: var(--nc-text, var(--dash-number, #0f172a));
  line-height: 1.25;
}

.pc-kpi-value small {
  font-size: 12px;
  font-weight: 500;
  color: var(--nc-muted, #64748b);
}

.pc-code-val {
  letter-spacing: 1px;
  color: var(--nc-link, #2563eb);
}

.pc-kpi-foot {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--nc-muted, #64748b);
  flex-wrap: wrap;
}

.pc-quota-bar {
  flex: 1;
  min-width: 90px;
}

.pc-boost-note {
  color: var(--color-rise, #ef4444);
  font-weight: 500;
}

.pc-link {
  color: var(--nc-link, #2563eb);
  font-size: 12px;
  font-weight: 500;
}

.pc-link-btn {
  cursor: pointer;
}

.pc-inline-btn {
  padding: 2px 8px;
  border: 1px solid var(--nc-border, #cbd5e1);
  border-radius: 4px;
  background: var(--nc-panel-2, #f8fafc);
  color: var(--nc-text, #0f172a);
  font-size: 11px;
  cursor: pointer;
}

.pc-inline-btn:hover {
  border-color: var(--nc-link, #2563eb);
  color: var(--nc-link, #2563eb);
}

.pc-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.pc-pill.is-admin,
.pc-pill.is-annual {
  color: #d97706;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.35);
}

.pc-pill.is-vip {
  color: var(--nc-link, #2563eb);
  background: var(--nc-link-bg, #eff6ff);
  border: 1px solid color-mix(in srgb, var(--nc-link, #2563eb) 35%, transparent);
}

.pc-pill.is-free {
  color: var(--nc-muted, #64748b);
  background: var(--nc-panel-2, #f8fafc);
  border: 1px solid var(--nc-border, #e2e8f0);
}

/* 主网格 */
.pc-main-grid {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.pc-profile-card {
  padding: 22px 18px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.pc-avatar-wrap {
  position: relative;
  width: 92px;
  height: 92px;
  cursor: pointer;
}

.pc-avatar-uploader {
  width: 100%;
  height: 100%;
}

.pc-default-avatar {
  background: var(--nc-link, #2563eb);
  color: #ffffff;
  font-size: 32px;
  font-weight: 600;
}

.pc-avatar-mask {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: rgba(15, 23, 42, 0.6);
  color: #ffffff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 11px;
  opacity: 0;
  transition: opacity 0.2s;
}

.pc-avatar-wrap:hover .pc-avatar-mask {
  opacity: 1;
}

.pc-avatar-hint {
  margin-top: 8px;
  font-size: 11px;
  color: var(--nc-sub, #94a3b8);
}

.pc-display-name {
  margin: 12px 0 8px;
  font-size: 20px;
  font-weight: 700;
  color: var(--nc-text, #0f172a);
}

.pc-role-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}

.pc-privacy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--nc-border, #e2e8f0);
  background: var(--nc-panel-2, #f8fafc);
  color: var(--nc-muted, #64748b);
  font-size: 11px;
  cursor: pointer;
}

.pc-privacy-btn:hover {
  color: var(--nc-link, #2563eb);
  border-color: var(--nc-link, #2563eb);
}

.pc-meta-list {
  width: 100%;
  border-top: 1px solid var(--nc-border-soft, #edf2f7);
  padding-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pc-meta-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
}

.pc-meta-label {
  color: var(--nc-muted, #64748b);
  flex-shrink: 0;
}

.pc-meta-value {
  color: var(--nc-text, #0f172a);
  text-align: right;
  word-break: break-all;
}

.pc-divider {
  width: 100%;
  height: 1px;
  background: var(--nc-border-soft, #edf2f7);
  margin: 16px 0;
}

.pc-security-check {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pc-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
}

.pc-sec-score {
  color: #10b981;
  font-size: 12px;
}

.pc-sec-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--nc-panel-2, #f8fafc);
  border: 1px solid var(--nc-border-soft, #edf2f7);
}

.pc-sec-item .is-ok {
  color: #10b981;
  margin-top: 2px;
}

.pc-sec-item .is-warn {
  color: #f59e0b;
  margin-top: 2px;
}

.pc-sec-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pc-sec-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--nc-text, #0f172a);
}

.pc-sec-tip {
  font-size: 11px;
  color: var(--nc-muted, #64748b);
}

.pc-side-actions {
  width: 100%;
  margin-top: 16px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.pc-side-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}

/* 右侧内容卡片 */
.pc-content-card {
  padding: 14px 20px 22px;
  min-height: 540px;
}

.pc-pane-head {
  margin: 4px 0 18px;
}

.pc-pane-head h3 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: var(--nc-text, #0f172a);
}

.pc-pane-head p {
  margin: 0;
  font-size: 12px;
  color: var(--nc-muted, #64748b);
}

.pc-form {
  max-width: 520px;
}

.pc-phone-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.pc-phone-val {
  font-size: 14px;
  font-weight: 500;
}

.pc-mode-switch {
  display: inline-flex;
  border: 1px solid var(--nc-border, #e2e8f0);
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 18px;
}

.pc-mode-btn {
  padding: 6px 14px;
  border: none;
  background: var(--nc-panel-2, #f8fafc);
  color: var(--nc-muted, #64748b);
  font-size: 12px;
  cursor: pointer;
}

.pc-mode-btn + .pc-mode-btn {
  border-left: 1px solid var(--nc-border, #e2e8f0);
}

.pc-mode-btn.active {
  background: var(--nc-link-bg, #eff6ff);
  color: var(--nc-link, #2563eb);
  font-weight: 600;
}

.pc-verify-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.pc-verify-row :deep(.el-input) {
  flex: 1;
  min-width: 0;
}

.pc-captcha-btn {
  height: 32px;
  padding: 0 8px;
  border: 1px solid var(--nc-border, #cbd5e1);
  border-radius: 4px;
  background: var(--nc-panel-2, #f8fafc);
  color: var(--nc-muted, #64748b);
  font-size: 12px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
}

.pc-captcha-btn img {
  height: 24px;
}

.pc-section-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.pc-sub-title {
  margin: 0 0 2px;
  font-size: 14px;
  font-weight: 600;
}

.pc-sub-desc {
  margin: 0;
  font-size: 12px;
  color: var(--nc-muted, #64748b);
}

.pc-log-table {
  width: 100%;
}

.pc-legal-bar {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--nc-border-soft, #edf2f7);
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--nc-muted, #64748b);
}

/* 偏好设置 */
.pc-pref-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pc-pref-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--nc-panel-2, #f8fafc);
  border: 1px solid var(--nc-border-soft, #edf2f7);
  flex-wrap: wrap;
}

.pc-pref-title {
  font-size: 13px;
  font-weight: 600;
}

.pc-pref-desc {
  font-size: 12px;
  color: var(--nc-muted, #64748b);
  margin-top: 2px;
}

.pc-theme-group {
  display: inline-flex;
  border: 1px solid var(--nc-border, #e2e8f0);
  border-radius: 6px;
  overflow: hidden;
}

.pc-theme-btn {
  padding: 6px 14px;
  border: none;
  background: var(--nc-panel, #ffffff);
  color: var(--nc-muted, #64748b);
  font-size: 12px;
  cursor: pointer;
}

.pc-theme-btn + .pc-theme-btn {
  border-left: 1px solid var(--nc-border, #e2e8f0);
}

.pc-theme-btn.active {
  background: var(--nc-link, #2563eb);
  color: #ffffff;
  font-weight: 600;
}

.pc-chip-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pc-menu-chip,
.pc-stock-chip {
  display: inline-flex;
  align-items: center;
  border: 1px solid var(--nc-border, #e2e8f0);
  border-radius: 6px;
  background: var(--nc-panel-2, #f8fafc);
  overflow: hidden;
}

.pc-chip-main {
  border: none;
  background: transparent;
  color: var(--nc-text, #0f172a);
  padding: 6px 10px;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.pc-chip-main:hover {
  color: var(--nc-link, #2563eb);
}

.pc-chip-main small {
  font-size: 11px;
  color: var(--nc-muted, #64748b);
}

.pc-chip-close {
  border: none;
  border-left: 1px solid var(--nc-border-soft, #edf2f7);
  background: transparent;
  color: var(--nc-muted, #64748b);
  padding: 6px 8px;
  font-size: 13px;
  line-height: 1;
  cursor: pointer;
}

.pc-chip-close:hover {
  color: var(--color-rise, #ef4444);
  background: var(--nc-hover, #eef3fa);
}

.pc-quick-add {
  margin-top: 10px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.pc-quick-label {
  font-size: 12px;
  color: var(--nc-muted, #64748b);
}

.pc-add-pill {
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px dashed var(--nc-border, #cbd5e1);
  background: transparent;
  color: var(--nc-muted, #64748b);
  font-size: 11px;
  cursor: pointer;
}

.pc-add-pill.added,
.pc-add-pill:hover {
  border-style: solid;
  border-color: var(--nc-link, #2563eb);
  color: var(--nc-link, #2563eb);
  background: var(--nc-link-bg, #eff6ff);
}

.pc-empty-note {
  font-size: 12px;
  color: var(--nc-sub, #94a3b8);
  padding: 8px 0;
}

.pc-muted {
  color: var(--nc-sub, #94a3b8);
}

@media (max-width: 1200px) {
  .pc-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 960px) {
  .pc-main-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .profile-page {
    padding: 12px;
  }
  .pc-kpi-grid {
    grid-template-columns: 1fr;
  }
}
</style>
