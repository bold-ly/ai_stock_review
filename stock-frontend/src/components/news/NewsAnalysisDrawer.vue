<template>
  <el-drawer
    :model-value="visible"
    :size="newsAnalysisDrawerSize"
    direction="rtl"
    append-to-body
    class="news-evidence-drawer"
    :class="{ 'is-resizing-drawer': isNewsAnalysisResizing }"
    @update:model-value="(val) => emit('update:visible', val)"
  >
    <DrawerResizeHandle
      side="right"
      :active="isNewsAnalysisResizing"
      :value="newsAnalysisDrawerWidth"
      :min="newsAnalysisMinWidth"
      :max="newsAnalysisMaxWidth"
      label="拖拽调整新闻证据侧栏宽度"
      @resize-start="startNewsAnalysisResize"
      @reset="resetNewsAnalysisWidth"
      @keydown="handleNewsAnalysisResizeKeydown"
    />
    <template #header>
      <div class="drawer-header-wrap">
        <div class="drawer-title">{{ title }}</div>
        <div class="drawer-subtitle num">{{ subtitle }}</div>
      </div>
    </template>

    <div class="drawer-filter-row">
      <button
        v-for="opt in sentimentTabs"
        :key="opt.key"
        type="button"
        class="filter-pill"
        :class="{ active: sentimentFilter === opt.key }"
        @click="sentimentFilter = opt.key"
      >
        {{ opt.label }}
      </button>
    </div>

    <div v-if="filteredArticles.length" class="drawer-news-list">
      <article v-for="(item, idx) in filteredArticles" :key="`${idx}-${item.title}`" class="drawer-news-card">
        <div class="card-meta">
          <div class="meta-left">
            <span class="sent-badge" :class="getSentimentTagMeta(item.sentiment).cls">
              {{ getSentimentTagMeta(item.sentiment).label }}
            </span>
            <span>{{ item.source || '财经资讯' }}</span>
          </div>
          <span class="num">{{ formatPubTime(item.publishTime) }}</span>
        </div>
        <div class="card-title">{{ item.title }}</div>
        <p v-if="item.content" class="card-snippet">{{ item.content }}</p>
        <a
          v-if="item.url"
          :href="item.url"
          target="_blank"
          rel="noopener noreferrer"
          class="card-link"
        >
          查看原文 ↗
        </a>
      </article>
    </div>
    <div v-else class="drawer-empty">
      当前条件下暂无匹配的公开新闻记录
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { getSentimentTagMeta } from '@/utils/newsAnalysisUtils'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: newsAnalysisDrawerWidth,
  drawerSize: newsAnalysisDrawerSize,
  isResizing: isNewsAnalysisResizing,
  minWidth: newsAnalysisMinWidth,
  maxWidth: newsAnalysisMaxWidth,
  startResize: startNewsAnalysisResize,
  resetWidth: resetNewsAnalysisWidth,
  handleResizeKeydown: handleNewsAnalysisResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_news_analysis',
  defaultWidth: 480,
  minWidth: 380,
  maxWidth: 960,
  side: 'right',
})

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: '相关新闻原文' },
  subtitle: { type: String, default: '' },
  articles: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:visible'])

const sentimentFilter = ref('all')

const sentimentTabs = [
  { key: 'all', label: '全部' },
  { key: 'positive', label: '偏积极' },
  { key: 'neutral', label: '中性' },
  { key: 'negative', label: '偏消极' },
]

watch(() => props.visible, (open) => {
  if (open) sentimentFilter.value = 'all'
})

const filteredArticles = computed(() => {
  const list = Array.isArray(props.articles) ? props.articles : []
  if (sentimentFilter.value === 'all') return list.slice(0, 80)
  return list.filter(a => (a?.sentiment || 'neutral') === sentimentFilter.value).slice(0, 80)
})

function formatPubTime(raw) {
  const s = String(raw || '')
  return s.length >= 16 ? s.slice(5, 16) : (s || '--')
}
</script>

<style scoped lang="scss">
.drawer-header-wrap {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.drawer-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.drawer-subtitle {
  font-size: 12px;
  color: var(--dash-text-code);
}

.drawer-filter-row {
  display: flex;
  gap: 6px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.filter-pill {
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-sub);
  font-family: inherit;
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;

  &.active {
    background: var(--dash-tab-hover);
    border-color: var(--dash-control-focus-border);
    color: var(--dash-link);
    font-weight: 600;
  }
}

.drawer-news-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.drawer-news-card {
  padding: 10px 12px;
  border: 1px solid var(--dash-grid-divider);
  border-radius: 6px;
  background: var(--dash-tab-bg);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-code);
}

.meta-left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.sent-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--dash-grid-border);

  &.rise {
    color: #dc2626;
    background: rgba(220, 38, 38, 0.09);
    border-color: rgba(220, 38, 38, 0.24);
  }

  &.fall {
    color: #059669;
    background: rgba(5, 150, 105, 0.09);
    border-color: rgba(5, 150, 105, 0.24);
  }

  &.neutral {
    color: var(--dash-text-sub);
    background: var(--card-bg-color);
  }
}

.card-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-label);
  line-height: 1.45;
}

.card-snippet {
  margin: 0;
  font-size: 12px;
  color: var(--dash-text-sub);
  line-height: 1.5;
}

.card-link {
  font-size: 12px;
  color: var(--dash-link);
  text-decoration: none;
  align-self: flex-start;

  &:hover {
    text-decoration: underline;
  }
}

.drawer-empty {
  padding: 36px 16px;
  text-align: center;
  color: var(--dash-text-sub);
  font-size: 13px;
}

.num {
  font-variant-numeric: tabular-nums;
}
</style>
