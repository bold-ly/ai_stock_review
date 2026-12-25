<template>
  <div class="referrals-admin-page">
    <!-- 1. 推荐活动与风控配置 -->
    <el-card shadow="never" class="admin-card config-card" v-loading="configLoading">
      <template #header>
        <div class="card-head">
          <div class="head-left">
            <span class="card-title">推荐拉新与风控参数配置</span>
            <el-tag size="small" :type="configForm.enabled ? 'success' : 'info'" effect="plain">
              {{ configForm.enabled ? '活动运行中' : '活动已暂停' }}
            </el-tag>
          </div>
          <div class="head-meta num-text" v-if="configMeta.updated_at">
            最近更新：{{ configMeta.updated_by || 'admin' }} · {{ configMeta.updated_at }}
          </div>
        </div>
      </template>

      <el-form :model="configForm" label-position="top" class="config-form">
        <div class="config-grid">
          <el-form-item label="活动总开关">
            <el-switch
              v-model="configForm.enabled"
              inline-prompt
              active-text="开启"
              inactive-text="关闭"
            />
          </el-form-item>

          <el-form-item label="推荐人奖励（天）">
            <el-input-number v-model="configForm.inviter_reward_days" :min="1" :max="365" />
          </el-form-item>

          <el-form-item label="新用户额外加赠（天）">
            <el-input-number v-model="configForm.invitee_reward_days" :min="0" :max="365" />
          </el-form-item>

          <el-form-item label="单账号累计奖励上限（次）">
            <el-input-number v-model="configForm.max_rewards_per_user" :min="0" :max="1000" />
          </el-form-item>

          <el-form-item label="同 IP 24h 最多发奖（次）">
            <el-input-number v-model="configForm.ip_daily_limit" :min="0" :max="100" />
          </el-form-item>

          <el-form-item label="新号拉新冷却期（小时）">
            <el-input-number v-model="configForm.inviter_cooldown_hours" :min="0" :max="720" />
          </el-form-item>

          <el-form-item label="注册后补填窗口（小时）">
            <el-input-number v-model="configForm.bind_grace_hours" :min="0" :max="720" />
          </el-form-item>

          <el-form-item label="赠送/试用 VIP3 AI 日配额（次）">
            <el-input-number v-model="configForm.gift_vip3_daily_quota" :min="0" :max="10000" />
          </el-form-item>
        </div>

        <div class="config-actions">
          <el-button type="primary" :loading="savingConfig" @click="saveConfig">
            保存配置并立即生效
          </el-button>
        </div>
      </el-form>
    </el-card>

    <!-- 2. 推荐流水与风控审计 -->
    <el-card shadow="never" class="admin-card table-card" v-loading="tableLoading">
      <template #header>
        <div class="filter-bar">
          <div class="left-filters">
            <el-input
              v-model="filters.keyword"
              placeholder="搜索推荐码/推荐人/受邀人"
              clearable
              style="width: 230px"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-input
              v-model="filters.reward_ip"
              placeholder="按奖励触发 IP 精确筛选"
              clearable
              style="width: 190px"
              @keyup.enter="handleSearch"
            />

            <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px" @change="handleSearch">
              <el-option label="已发放" value="rewarded" />
              <el-option label="待首次登录" value="pending" />
              <el-option label="已作废扣回" value="revoked" />
              <el-option label="风控拒绝" value="rejected" />
            </el-select>

            <el-button type="primary" plain @click="handleSearch">筛选</el-button>
          </div>
          <div class="right-actions">
            <el-button plain @click="fetchRecords">刷新列表</el-button>
          </div>
        </div>
      </template>

      <el-table :data="records" style="width: 100%" stripe border empty-text="暂无推荐流水记录">
        <el-table-column prop="id" label="ID" width="75" />
        <el-table-column label="推荐码" width="120">
          <template #default="{ row }">
            <span class="num-text code-cell">{{ row.referral_code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="推荐人" min-width="150">
          <template #default="{ row }">
            <div class="user-cell">
              <span class="user-main">{{ row.inviter_username || `#${row.inviter_user_id}` }}</span>
              <span class="user-sub num-text">{{ row.inviter_phone || '--' }}</span>
              <el-tag v-if="row.inviter_referral_disabled" type="danger" size="small" effect="plain">已冻结</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="受邀用户" min-width="150">
          <template #default="{ row }">
            <div class="user-cell">
              <span class="user-main">{{ row.invitee_username || `#${row.invitee_user_id}` }}</span>
              <span class="user-sub num-text">{{ row.invitee_phone || '--' }}</span>
              <el-tag v-if="row.invitee_is_active === 0" type="info" size="small" effect="plain">已禁用</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="110" align="center">
          <template #default="{ row }">
            <span class="source-text">{{ sourceLabel(row.bind_source) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="奖励天数" width="130" align="center">
          <template #default="{ row }">
            <span class="num-text">邀 +{{ row.inviter_reward_days || 0 }}d / 新 +{{ row.invitee_reward_days || 0 }}d</span>
          </template>
        </el-table-column>
        <el-table-column label="触发 IP" width="140">
          <template #default="{ row }">
            <span class="num-text">{{ row.reward_ip || '--' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="115" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="statusMeta(row.status).type" effect="plain">
              {{ statusMeta(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="时间与备注" min-width="190">
          <template #default="{ row }">
            <div class="num-text time-text">{{ row.rewarded_at || row.created_at || '--' }}</div>
            <div v-if="row.revoke_reason" class="reason-text">{{ row.revoke_reason }}</div>
            <div v-if="row.revoked_by" class="reason-text">作废人 {{ row.revoked_by }} · {{ row.revoked_at }}</div>
            <div v-if="row.revocation_details" class="reason-text">
              <template v-if="row.revocation_details.legacy_untracked">历史奖励缺少权益明细，未自动扣回</template>
              <template v-else>实际扣回：推荐人 {{ formatReferralDuration(row.revocation_details.inviter?.deducted_seconds) }}，受邀人 {{ formatReferralDuration(row.revocation_details.invitee?.deducted_seconds) }}</template>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right" align="center">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'rewarded'"
              link
              type="danger"
              @click="openRevokeDialog(row)"
            >
              作废扣回
            </el-button>
            <span v-else class="muted-cell">--</span>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-container">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="total"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 作废扣回弹窗 -->
    <el-dialog v-model="revokeDialogVisible" title="作废推荐记录并扣回天数" width="440px" destroy-on-close>
      <div class="revoke-tip">
        确认作废记录 <b>#{{ revokeTarget?.id }}</b>？
        <template v-if="revokeTarget?.entitlements_tracked">系统扣回双方尚未使用的本笔赠送时长，并保留付费有效期和新人基础试用。</template>
        <template v-else>这笔历史奖励缺少权益明细，作废时不自动扣回。</template>
        推荐人累计违规满 3 次将冻结拉新资格。
      </div>
      <el-form label-position="top">
        <el-form-item label="作废原因">
          <el-input
            v-model="revokeReason"
            maxlength="200"
            show-word-limit
            placeholder="例如：同设备/接码平台异常批量刷号"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="revokeDialogVisible = false">取消</el-button>
        <el-button type="danger" :loading="revoking" @click="confirmRevoke">确认作废并扣回</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { formatReferralDuration } from '@/utils/referral'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import {
  getReferralConfig,
  updateReferralConfig,
  getAdminReferralRecords,
  revokeAdminReferralRecord
} from '@/api/admin'

const configLoading = ref(false)
const savingConfig = ref(false)
const tableLoading = ref(false)
const revoking = ref(false)

const configForm = reactive({
  enabled: true,
  inviter_reward_days: 7,
  invitee_reward_days: 3,
  max_rewards_per_user: 12,
  ip_daily_limit: 2,
  inviter_cooldown_hours: 24,
  bind_grace_hours: 24,
  gift_vip3_daily_quota: 20,
})
const configMeta = reactive({
  updated_by: '',
  updated_at: '',
})

const records = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const filters = reactive({
  keyword: '',
  reward_ip: '',
  status: '',
})

const revokeDialogVisible = ref(false)
const revokeTarget = ref(null)
const revokeReason = ref('风控作废：异常批量刷号')

const statusMeta = (status) => {
  switch (status) {
    case 'rewarded':
      return { label: '已发放', type: 'success' }
    case 'pending':
      return { label: '待首次登录', type: 'warning' }
    case 'revoked':
      return { label: '已作废扣回', type: 'danger' }
    default:
      return { label: '风控拒绝', type: 'info' }
  }
}

const sourceLabel = (source) => {
  switch (source) {
    case 'register':
      return '密码注册'
    case 'sms':
      return '短信自动注册'
    case 'manual_bind':
      return '24h 补填'
    default:
      return source || '--'
  }
}

const fetchConfig = async () => {
  configLoading.value = true
  try {
    const res = await getReferralConfig()
    if (res?.success && res.data) {
      Object.assign(configForm, {
        enabled: Boolean(res.data.enabled),
        inviter_reward_days: Number(res.data.inviter_reward_days ?? 7),
        invitee_reward_days: Number(res.data.invitee_reward_days ?? 3),
        max_rewards_per_user: Number(res.data.max_rewards_per_user ?? 12),
        ip_daily_limit: Number(res.data.ip_daily_limit ?? 2),
        inviter_cooldown_hours: Number(res.data.inviter_cooldown_hours ?? 24),
        bind_grace_hours: Number(res.data.bind_grace_hours ?? 24),
        gift_vip3_daily_quota: Number(res.data.gift_vip3_daily_quota ?? 20),
      })
      configMeta.updated_by = res.data.updated_by || ''
      configMeta.updated_at = res.data.updated_at || ''
    }
  } finally {
    configLoading.value = false
  }
}

const saveConfig = async () => {
  savingConfig.value = true
  try {
    const res = await updateReferralConfig({ ...configForm })
    if (res?.success) {
      ElMessage.success(res.message || '推荐配置已保存')
      if (res.data) {
        configMeta.updated_by = res.data.updated_by || ''
        configMeta.updated_at = res.data.updated_at || ''
      }
    }
  } catch (err) {
    ElMessage.error(err?.response?.data?.detail || err?.response?.data?.message || '保存配置失败')
  } finally {
    savingConfig.value = false
  }
}

const fetchRecords = async () => {
  tableLoading.value = true
  try {
    const res = await getAdminReferralRecords({
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value,
      status: filters.status,
      keyword: filters.keyword,
      reward_ip: filters.reward_ip,
    })
    if (res?.success && res.data) {
      records.value = res.data.list || []
      total.value = Number(res.data.total || 0)
    }
  } finally {
    tableLoading.value = false
  }
}

const handleSearch = () => {
  currentPage.value = 1
  fetchRecords()
}

const handleSizeChange = () => {
  currentPage.value = 1
  fetchRecords()
}

const handleCurrentChange = () => {
  fetchRecords()
}

const openRevokeDialog = (row) => {
  revokeTarget.value = row
  revokeReason.value = '风控作废：异常批量刷号'
  revokeDialogVisible.value = true
}

const confirmRevoke = async () => {
  if (!revokeTarget.value) return
  const cleanReason = revokeReason.value.trim()
  if (!cleanReason) {
    return ElMessage.warning('请填写作废原因')
  }
  revoking.value = true
  try {
    const res = await revokeAdminReferralRecord(revokeTarget.value.id, { reason: cleanReason })
    if (res?.success) {
      ElMessage.success(res.message || '已作废并扣回')
      revokeDialogVisible.value = false
      await fetchRecords()
    }
  } catch (err) {
    ElMessage.error(err?.response?.data?.detail || err?.response?.data?.message || '作废失败')
  } finally {
    revoking.value = false
  }
}

onMounted(async () => {
  await Promise.all([fetchConfig(), fetchRecords()])
})
</script>

<style scoped>
.referrals-admin-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  font-family: var(--font-family-sans);
  color: var(--text-color-primary);
}

.admin-card {
  background: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  border-radius: 10px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.head-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.card-title {
  font-size: 16px;
  font-weight: 700;
}

.head-meta {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.config-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px 20px;
}

.config-actions {
  margin-top: 8px;
}

.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.left-filters {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.user-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.user-main {
  font-weight: 600;
  font-size: 13px;
}

.user-sub {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.code-cell {
  font-weight: 700;
  letter-spacing: 0.6px;
}

.time-text {
  font-size: 12px;
}

.reason-text {
  font-size: 12px;
  color: var(--el-color-danger, #ef4444);
  margin-top: 2px;
}

.muted-cell {
  color: var(--text-color-secondary);
}

.revoke-tip {
  font-size: 13px;
  line-height: 1.65;
  margin-bottom: 14px;
  color: var(--text-color-primary);
}

.num-text {
  font-variant-numeric: tabular-nums;
}

.pagination-container {
  margin-top: 18px;
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 1100px) {
  .config-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .config-grid {
    grid-template-columns: 1fr;
  }
}
</style>
