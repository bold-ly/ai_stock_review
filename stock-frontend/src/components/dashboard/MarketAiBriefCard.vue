<template>
  <section class="ai-brief-card" :class="{ 'is-stale': brief.isStale }" aria-label="今日 30 秒 AI 盘面总结">
    <div class="brief-header">
      <div class="header-left">
        <div class="ai-badge-icon">
          <el-icon :size="15"><Opportunity /></el-icon>
        </div>
        <h2 class="brief-title">今日 30 秒 AI 盘面总结</h2>
        <span v-if="brief.hasData && brief.sessionLabel" class="session-pill">
          {{ brief.sessionLabel }}
        </span>
        <span v-if="brief.hasData && brief.tradeDate" class="date-pill tabular" :class="{ 'is-warn': brief.isStale }">
          {{ brief.isStale ? `历史 ${brief.tradeDate}` : brief.tradeDate }}
        </span>
      </div>

      <div class="header-right">
        <span v-if="generatedAtDisplay" class="meta-time tabular">
          生成于 {{ generatedAtDisplay }}
        </span>
        <el-button
          v-if="isAdmin && !isPreview"
          size="small"
          plain
          class="regen-btn"
          :loading="regenerating"
          :icon="Refresh"
          @click="handleRegenerate"
        >
          重算总结
        </el-button>
      </div>
    </div>

    <!-- 加载骨架 -->
    <div v-if="loading && !hasLoadedOnce" class="brief-loading">
      <el-skeleton animated :rows="2" />
    </div>

    <!-- 有真实 AI 总结 -->
    <template v-else-if="brief.hasData && brief.summary">
      <p class="brief-headline">{{ brief.summary.headline }}</p>

      <div class="brief-pillars">
        <div class="pillar-item tone-temp">
          <span class="pillar-label">水温</span>
          <span class="pillar-text">{{ brief.summary.temperature }}</span>
        </div>
        <div class="pillar-item tone-main">
          <span class="pillar-label">主线</span>
          <span class="pillar-text">{{ brief.summary.mainline }}</span>
        </div>
        <div class="pillar-item tone-risk">
          <span class="pillar-label">风险</span>
          <span class="pillar-text">{{ brief.summary.risk }}</span>
        </div>
      </div>

      <div class="brief-footer">
        <span class="ai-disclaimer">
          注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。
        </span>
        <span v-if="brief.sourceSnapshotDate && brief.sourceSnapshotDate !== brief.tradeDate" class="snapshot-note tabular">
          参考快照日期：{{ brief.sourceSnapshotDate }}
        </span>
      </div>
    </template>

    <!-- 暂无生成记录 -->
    <div v-else class="brief-empty">
      <span>
        {{ isPreview ? '登录后查看每日盘前 / 午盘 / 盘后 AI 盘面总结。' : '暂未生成 AI 盘面总结，将在交易日盘前 09:05 / 午盘 11:35 / 盘后 15:20 自动更新。' }}
      </span>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from 'vue'
import { Opportunity, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getMarketAiBrief, generateMarketAiBrief } from '@/api/marketAiBrief'
import { useUserStore } from '@/stores/user'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const userStore = useUserStore()
const isAdmin = computed(() => Boolean(userStore.userInfo?.is_admin || userStore.userInfo?.role === 'admin'))

const loading = ref(false)
const regenerating = ref(false)
const hasLoadedOnce = ref(false)
const brief = ref({
  hasData: false,
  tradeDate: '',
  sessionWindow: '',
  sessionLabel: '',
  sourceSnapshotDate: '',
  modelName: '',
  generatedAt: '',
  isStale: false,
  summary: null,
})

const generatedAtDisplay = computed(() => {
  const ts = String(brief.value.generatedAt || '')
  if (!ts) return ''
  return ts.length >= 16 ? ts.slice(5, 16) : ts
})

async function refreshData(silent = false) {
  if (props.isPreview) return
  if (!localStorage.getItem('auth_token')) return
  if (!silent) {
    loading.value = true
  }
  try {
    const res = await getMarketAiBrief()
    if (res?.success && res.data) {
      brief.value = res.data
      hasLoadedOnce.value = true
    }
  } catch {
    // 静默保留上次有效状态
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

async function handleRegenerate() {
  if (regenerating.value) return
  regenerating.value = true
  try {
    const res = await generateMarketAiBrief()
    if (res?.success && res.data) {
      brief.value = res.data
      hasLoadedOnce.value = true
      ElMessage.success('AI 盘面总结已更新')
    } else {
      ElMessage.warning(res?.message || '暂未完成重算')
    }
  } catch {
    ElMessage.error('重算请求失败，请稍后重试')
  } finally {
    regenerating.value = false
  }
}

defineExpose({
  refreshData,
})
</script>

<style scoped>
.ai-brief-card {
  margin-bottom: 20px;
  padding: 14px 18px 12px;
  border-radius: 10px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-panel-border-color, var(--dash-metric-border));
  box-shadow: var(--dash-panel-shadow, 0 1px 4px rgba(0, 21, 41, 0.06));
  font-family: var(--font-family-sans);
  position: relative;
  overflow: hidden;
}

.ai-brief-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3.5px;
  background: linear-gradient(180deg, #3b71ff 0%, #06b6d4 100%);
}

.tabular {
  font-variant-numeric: tabular-nums;
}

.brief-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.ai-badge-icon {
  width: 26px;
  height: 26px;
  border-radius: 7px;
  background: rgba(59, 113, 255, 0.14);
  color: var(--dash-link);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.brief-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-label);
  line-height: 1.2;
}

.session-pill,
.date-pill {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.session-pill {
  background: rgba(59, 113, 255, 0.14);
  color: var(--dash-link);
}

.date-pill {
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-metric-border);
  color: var(--dash-text-sub);
}

.date-pill.is-warn {
  background: rgba(245, 158, 11, 0.14);
  border-color: rgba(245, 158, 11, 0.35);
  color: #d97706;
}

:global(html.dark) .date-pill.is-warn {
  color: #fbbf24;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.meta-time {
  font-size: 12px;
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.regen-btn {
  font-family: var(--font-family-sans);
}

.brief-headline {
  margin: 0 0 11px;
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.55;
  color: var(--dash-text-label);
}

.brief-pillars {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.pillar-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-metric-border);
  min-width: 0;
}

.pillar-label {
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
  margin-top: 1px;
}

.pillar-item.tone-temp .pillar-label {
  background: rgba(59, 113, 255, 0.14);
  color: #2563eb;
}

.pillar-item.tone-main .pillar-label {
  background: rgba(6, 182, 212, 0.14);
  color: #0891b2;
}

.pillar-item.tone-risk .pillar-label {
  background: rgba(239, 68, 68, 0.14);
  color: #dc2626;
}

:global(html.dark) .pillar-item.tone-temp .pillar-label {
  color: #60a5fa;
}

:global(html.dark) .pillar-item.tone-main .pillar-label {
  color: #22d3ee;
}

:global(html.dark) .pillar-item.tone-risk .pillar-label {
  color: #f87171;
}

.pillar-text {
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--dash-ai-text);
  word-break: break-word;
}

.brief-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 9px;
}

.ai-disclaimer,
.snapshot-note {
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--dash-text-sub);
  opacity: 0.88;
}

.brief-empty {
  font-size: 13px;
  color: var(--dash-text-sub);
  padding: 6px 0 2px;
}

.brief-loading :deep(.el-skeleton__item) {
  height: 14px;
  margin-top: 8px;
}

@media (max-width: 960px) {
  .brief-pillars {
    grid-template-columns: 1fr;
  }
}
</style>
