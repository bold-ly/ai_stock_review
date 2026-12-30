<template>
  <div class="sa-panel sa-ai-panel">
    <div class="sa-panel-header">
      <div class="sa-panel-title-wrap">
        <span class="sa-ai-badge">AI</span>
        <span class="sa-panel-title">AI 复盘</span>
        <el-tag
          v-if="review?.is_fallback || review?.is_simulated"
          size="small"
          type="warning"
          effect="plain"
        >
          {{ review?.model_label || '规则降级复盘' }}
        </el-tag>
        <el-tag
          v-else-if="review?.model_label"
          size="small"
          type="success"
          effect="plain"
        >
          {{ review.model_label }}
        </el-tag>
      </div>

      <div class="sa-ai-actions">
        <el-tooltip content="复制报告" placement="top">
          <el-button
            size="small"
            text
            :disabled="!review"
            :icon="CopyDocument"
            @click="copyReport"
          />
        </el-tooltip>
        <el-tooltip content="导出 Markdown" placement="top">
          <el-button
            size="small"
            text
            :disabled="!review"
            :icon="Download"
            @click="exportMarkdown"
          />
        </el-tooltip>
        <el-tooltip content="打印 / 导出 PDF" placement="top">
          <el-button
            size="small"
            text
            :disabled="!review"
            :icon="Printer"
            @click="printPdf"
          />
        </el-tooltip>
      </div>
    </div>

    <div v-if="loading" class="sa-skeleton-wrap">
      <el-skeleton :rows="5" animated />
    </div>

    <div v-else-if="!review" class="sa-ai-empty">
      <div class="sa-ai-empty-tip">
        基于当前板块实时行情、资金流、关联新闻与历史样本生成结构化复盘报告
      </div>
      <el-button
        type="primary"
        :disabled="!sectorCode"
        :loading="loading"
        @click="$emit('generate', false)"
      >
        生成完整复盘报告
      </el-button>
    </div>

    <div v-else class="sa-ai-content">
      <div class="sa-ai-subtitle">
        <span>{{ review.sector_name || sectorName }} 异动复盘</span>
        <span v-if="review.generated_at" class="sa-gen-time">{{ review.generated_at }}</span>
      </div>

      <div class="sa-ai-sections">
        <div class="sa-ai-sec">
          <div class="sa-sec-title is-summary">事件总结</div>
          <p class="sa-sec-text">{{ review.event_summary }}</p>
        </div>

        <div v-if="review.core_drivers?.length" class="sa-ai-sec">
          <div class="sa-sec-title is-driver">核心驱动</div>
          <ul class="sa-sec-list">
            <li v-for="(d, idx) in review.core_drivers" :key="idx">{{ d }}</li>
          </ul>
        </div>

        <div v-if="review.risk_warnings?.length" class="sa-ai-sec">
          <div class="sa-sec-title is-risk">风险提示</div>
          <ul class="sa-sec-list">
            <li v-for="(r, idx) in review.risk_warnings" :key="idx">{{ r }}</li>
          </ul>
        </div>

        <div v-if="review.follow_up_watch?.length" class="sa-ai-sec">
          <div class="sa-sec-title is-watch">后续观察</div>
          <ul class="sa-sec-list">
            <li v-for="(w, idx) in review.follow_up_watch" :key="idx">{{ w }}</li>
          </ul>
        </div>
      </div>

      <div class="sa-ai-footer">
        <el-button
          type="primary"
          plain
          size="small"
          :loading="loading"
          @click="$emit('generate', true)"
        >
          重新生成复盘
        </el-button>
        <el-button size="small" @click="drawerVisible = true">查看全文 / 导出</el-button>
      </div>

      <div class="sa-disclaimer">
        {{ review.disclaimer || '注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。' }}
      </div>
    </div>

    <!-- 完整复盘抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="`${review?.sector_name || sectorName || ''} AI 深度复盘报告`"
      :size="reviewDrawerSize"
      :class="{ 'is-resizing-drawer': isReviewResizing }"
      append-to-body
    >
      <DrawerResizeHandle
        side="right"
        :active="isReviewResizing"
        :value="reviewDrawerWidth"
        :min="reviewMinWidth"
        :max="reviewMaxWidth"
        label="拖拽调整复盘报告侧栏宽度"
        @resize-start="startReviewResize"
        @reset="resetReviewWidth"
        @keydown="handleReviewResizeKeydown"
      />
      <div v-if="review" class="sa-drawer-report">
        <div class="sa-drawer-toolbar">
          <el-button size="small" type="primary" :icon="CopyDocument" @click="copyReport">
            复制全文
          </el-button>
          <el-button size="small" :icon="Download" @click="exportMarkdown">
            导出 Markdown
          </el-button>
          <el-button size="small" :icon="Printer" @click="printPdf">
            打印 / PDF
          </el-button>
        </div>

        <div class="sa-drawer-block">
          <h4>一、事件总结</h4>
          <p>{{ review.event_summary }}</p>
        </div>
        <div class="sa-drawer-block">
          <h4>二、核心驱动</h4>
          <ul>
            <li v-for="(d, i) in review.core_drivers || []" :key="i">{{ d }}</li>
          </ul>
        </div>
        <div class="sa-drawer-block">
          <h4>三、风险提示</h4>
          <ul>
            <li v-for="(r, i) in review.risk_warnings || []" :key="i">{{ r }}</li>
          </ul>
        </div>
        <div class="sa-drawer-block">
          <h4>四、后续观察</h4>
          <ul>
            <li v-for="(w, i) in review.follow_up_watch || []" :key="i">{{ w }}</li>
          </ul>
        </div>

        <div class="sa-disclaimer">
          {{ review.disclaimer || '注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。' }}
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Download, Printer } from '@element-plus/icons-vue'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: reviewDrawerWidth,
  drawerSize: reviewDrawerSize,
  isResizing: isReviewResizing,
  minWidth: reviewMinWidth,
  maxWidth: reviewMaxWidth,
  startResize: startReviewResize,
  resetWidth: resetReviewWidth,
  handleResizeKeydown: handleReviewResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_sector_ai_review',
  defaultWidth: 520,
  minWidth: 400,
  maxWidth: 1040,
  side: 'right',
})

const props = defineProps({
  review: {
    type: Object,
    default: null,
  },
  sectorCode: {
    type: String,
    default: '',
  },
  sectorName: {
    type: String,
    default: '',
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

defineEmits(['generate'])

const drawerVisible = ref(false)

const buildMarkdownText = () => {
  const r = props.review
  if (!r) return ''
  const name = r.sector_name || props.sectorName || props.sectorCode
  const lines = [
    `# ${name} 板块异动复盘报告`,
    '',
    `- 生成时间：${r.generated_at || '--'}`,
    `- 模式标识：${r.model_label || 'AI 分析'}`,
    '',
    '## 一、事件总结',
    r.event_summary || '暂无',
    '',
    '## 二、核心驱动',
    ...(r.core_drivers || []).map((item) => `- ${item}`),
    '',
    '## 三、风险提示',
    ...(r.risk_warnings || []).map((item) => `- ${item}`),
    '',
    '## 四、后续观察',
    ...(r.follow_up_watch || []).map((item) => `- ${item}`),
    '',
    '---',
    r.disclaimer || '注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。',
  ]
  return lines.join('\n')
}

const copyReport = async () => {
  const text = buildMarkdownText()
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('复盘报告已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请检查浏览器剪贴板权限')
  }
}

const exportMarkdown = () => {
  const text = buildMarkdownText()
  if (!text) return
  const name = props.review?.sector_name || props.sectorName || props.sectorCode || 'sector'
  const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${name}_异动复盘_${new Date().toISOString().slice(0, 10)}.md`
  a.click()
  URL.revokeObjectURL(url)
}

const printPdf = () => {
  const r = props.review
  if (!r) return
  const win = window.open('', '_blank', 'width=820,height=720')
  if (!win) {
    ElMessage.warning('请允许弹出窗口以打印或导出 PDF')
    return
  }
  const esc = (s) =>
    String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
  const listHtml = (arr) =>
    (arr || []).map((x) => `<li>${esc(x)}</li>`).join('') || '<li>暂无</li>'

  win.document.write(`
    <!doctype html>
    <html>
    <head>
      <meta charset="utf-8" />
      <title>${esc(r.sector_name || props.sectorName)} 异动复盘报告</title>
      <style>
        body { font-family: 'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif; padding: 32px; color: #1e293b; line-height: 1.65; }
        h1 { font-size: 20px; margin-bottom: 6px; }
        .meta { font-size: 12px; color: #64748b; margin-bottom: 18px; }
        h2 { font-size: 15px; margin-top: 16px; border-left: 3px solid #2563eb; padding-left: 8px; }
        ul { padding-left: 20px; }
        .disclaimer { margin-top: 24px; padding-top: 12px; border-top: 1px solid #e2e8f0; font-size: 12px; color: #64748b; }
      </style>
    </head>
    <body>
      <h1>${esc(r.sector_name || props.sectorName)} 板块异动复盘报告</h1>
      <div class="meta">生成时间：${esc(r.generated_at || '--')} | 模式：${esc(r.model_label || 'AI 分析')}</div>
      <h2>事件总结</h2>
      <p>${esc(r.event_summary)}</p>
      <h2>核心驱动</h2>
      <ul>${listHtml(r.core_drivers)}</ul>
      <h2>风险提示</h2>
      <ul>${listHtml(r.risk_warnings)}</ul>
      <h2>后续观察</h2>
      <ul>${listHtml(r.follow_up_watch)}</ul>
      <div class="disclaimer">${esc(r.disclaimer || '注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。')}</div>
    </body>
    </html>
  `)
  win.document.close()
  win.focus()
  win.print()
}
</script>

<style scoped>
.sa-panel {
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  height: 100%;
  box-sizing: border-box;
}

.sa-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.sa-panel-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.sa-ai-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: linear-gradient(135deg, #4f46e5, #2563eb);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
}

.sa-panel-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-ai-actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

.sa-ai-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 14px;
  padding: 16px 8px;
}

.sa-ai-empty-tip {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  line-height: 1.6;
}

.sa-ai-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.sa-ai-subtitle {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
  margin-bottom: 8px;
}

.sa-gen-time {
  font-size: 12px;
  font-weight: 400;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-ai-sections {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-right: 4px;
}

.sa-ai-sec {
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}

.sa-sec-title {
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 4px;
}

.sa-sec-title.is-summary { color: #3b82f6; }
.sa-sec-title.is-driver { color: #ef4444; }
.sa-sec-title.is-risk { color: #f59e0b; }
.sa-sec-title.is-watch { color: #10b981; }

.sa-sec-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--dash-text-regular, var(--el-text-color-regular));
}

.sa-sec-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--dash-text-regular, var(--el-text-color-regular));
}

.sa-ai-footer {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.sa-disclaimer {
  margin-top: 8px;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  line-height: 1.4;
}

.sa-drawer-report {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sa-drawer-toolbar {
  display: flex;
  gap: 8px;
}

.sa-drawer-block h4 {
  margin: 0 0 6px;
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.sa-drawer-block p,
.sa-drawer-block li {
  font-size: 13px;
  line-height: 1.65;
  color: var(--el-text-color-regular);
}
</style>
