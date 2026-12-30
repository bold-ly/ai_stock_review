<template>
  <div class="changelog-page">
    <div class="cl-wrap">
      <!-- 顶部标题栏 -->
      <header class="cl-hero">
        <div class="cl-hero-main">
          <div class="cl-eyebrow">系统公告 / 版本演进</div>
          <div class="cl-title-row">
            <h1 class="cl-title">更新日志</h1>
            <span v-if="latestVersion" class="cl-version-chip">
              <i class="cl-live-dot" />
              当前版本 {{ latestVersion }}
            </span>
          </div>
          <p class="cl-subtitle">
            记录开宝乐每次功能上线、数据口径升级与体验改进，帮助你快速了解系统最新变化
          </p>
        </div>

        <div class="cl-stats">
          <div class="cl-stat-item">
            <span class="cl-stat-num">{{ releases.length }}</span>
            <span class="cl-stat-label">个发布版本</span>
          </div>
          <span class="cl-stat-divider" aria-hidden="true" />
          <div class="cl-stat-item">
            <span class="cl-stat-num">{{ totalItemCount }}</span>
            <span class="cl-stat-label">项更新记录</span>
          </div>
        </div>
      </header>

      <!-- 分类筛选与搜索工具栏 -->
      <section class="cl-toolbar" aria-label="筛选更新日志">
        <div class="cl-cats" role="tablist" aria-label="更新分类">
          <button
            v-for="cat in CHANGELOG_CATEGORIES"
            :key="cat.key"
            type="button"
            role="tab"
            class="cl-cat-btn"
            :class="{ active: activeCategory === cat.key }"
            :aria-selected="activeCategory === cat.key"
            @click="activeCategory = cat.key"
          >
            <span>{{ cat.label }}</span>
            <span class="cl-cat-count">{{ categoryCounts[cat.key] ?? 0 }}</span>
          </button>
        </div>

        <div class="cl-search-group">
          <div class="cl-search-box">
            <el-icon class="cl-search-icon"><Search /></el-icon>
            <input
              v-model.trim="searchQuery"
              type="search"
              class="cl-search-input"
              placeholder="搜索版本、功能或关键词"
              aria-label="搜索更新日志"
            />
            <button
              v-if="searchQuery"
              type="button"
              class="cl-clear-btn"
              aria-label="清空搜索"
              @click="searchQuery = ''"
            >
              ×
            </button>
          </div>
          <button
            v-if="activeCategory !== 'all' || searchQuery"
            type="button"
            class="cl-reset-btn"
            @click="resetFilters"
          >
            重置
          </button>
        </div>
      </section>

      <!-- 主体双栏：左侧版本索引 + 右侧版本卡片流 -->
      <div class="cl-body">
        <aside class="cl-aside" aria-label="版本时间线索引">
          <div class="cl-aside-title">版本索引</div>
          <nav class="cl-nav-list">
            <button
              v-for="rel in releases"
              :key="rel.version"
              type="button"
              class="cl-nav-item"
              :class="{
                active: activeVersion === rel.version,
                empty: !visibleCountByVersion[rel.version],
              }"
              :disabled="!visibleCountByVersion[rel.version]"
              @click="scrollToVersion(rel.version)"
            >
              <div class="cl-nav-top">
                <span class="cl-nav-ver">{{ rel.version }}</span>
                <span v-if="rel.version === latestVersion" class="cl-nav-latest">最新</span>
                <span v-else class="cl-nav-count">{{ visibleCountByVersion[rel.version] || 0 }}</span>
              </div>
              <div class="cl-nav-date">{{ rel.date }}</div>
            </button>
          </nav>
        </aside>

        <main class="cl-feed">
          <div v-if="!filteredReleases.length" class="cl-empty">
            <p class="cl-empty-title">没有找到符合条件的更新记录</p>
            <p class="cl-empty-sub">试试切换分类或清空搜索关键词</p>
            <button type="button" class="cl-reset-btn is-primary" @click="resetFilters">
              查看全部更新
            </button>
          </div>

          <section
            v-for="release in filteredReleases"
            :id="`cl-ver-${release.version}`"
            :key="release.version"
            class="cl-release-card"
          >
            <div class="cl-release-head">
              <div class="cl-release-meta">
                <span class="cl-release-ver">{{ release.version }}</span>
                <span v-if="release.version === latestVersion" class="cl-latest-tag">最新版本</span>
                <span class="cl-release-date">
                  <el-icon><Clock /></el-icon>
                  {{ release.date }}
                </span>
              </div>
              <span class="cl-status-pill">
                <el-icon><Check /></el-icon>
                {{ release.status }}
              </span>
            </div>

            <p v-if="release.summary" class="cl-release-summary">{{ release.summary }}</p>

            <div class="cl-item-list">
              <article
                v-for="item in release.items"
                :key="item.id"
                class="cl-item"
              >
                <div class="cl-item-icon" :class="`is-${item.category}`" aria-hidden="true">
                  <el-icon :size="16"><component :is="categoryIcon(item.category)" /></el-icon>
                </div>

                <div class="cl-item-content">
                  <div class="cl-item-head">
                    <span class="cl-tag" :class="`is-${item.category}`">
                      {{ categoryLabel(item.category) }}
                    </span>
                    <h3 class="cl-item-title">{{ item.title }}</h3>
                  </div>
                  <p class="cl-item-desc">{{ item.desc }}</p>
                </div>

                <button
                  v-if="item.route"
                  type="button"
                  class="cl-link-btn"
                  @click="goFeature(item.route.path)"
                >
                  <span>{{ item.route.label }}</span>
                  <el-icon :size="13"><ArrowRight /></el-icon>
                </button>
              </article>
            </div>
          </section>
        </main>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onActivated } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  Check,
  Clock,
  Cpu,
  DataAnalysis,
  MagicStick,
  Promotion,
  Search,
  Tools,
} from '@element-plus/icons-vue'
import {
  CHANGELOG_CATEGORIES,
  CHANGELOG_RELEASES,
  useChangelogReadState,
} from '@/data/changelog'

defineOptions({ name: 'Changelog' })

const router = useRouter()
const { latestVersion, markAsRead } = useChangelogReadState()

const releases = CHANGELOG_RELEASES
const activeCategory = ref('all')
const searchQuery = ref('')
const activeVersion = ref(latestVersion)

const CATEGORY_META = {
  feature: { label: '新功能', icon: Promotion },
  upgrade: { label: '系统升级', icon: Cpu },
  experience: { label: '体验优化', icon: MagicStick },
  data: { label: '数据口径', icon: DataAnalysis },
  fix: { label: '问题修复', icon: Tools },
}

const categoryLabel = (key) => CATEGORY_META[key]?.label || '更新'
const categoryIcon = (key) => CATEGORY_META[key]?.icon || Promotion

const totalItemCount = computed(() =>
  releases.reduce((sum, rel) => sum + (rel.items?.length || 0), 0)
)

const categoryCounts = computed(() => {
  const counts = { all: 0 }
  for (const cat of CHANGELOG_CATEGORIES) {
    if (cat.key !== 'all') counts[cat.key] = 0
  }
  const kw = searchQuery.value.toLowerCase()
  for (const rel of releases) {
    for (const item of rel.items || []) {
      const hitKw =
        !kw ||
        rel.version.toLowerCase().includes(kw) ||
        rel.date.includes(kw) ||
        (rel.summary || '').toLowerCase().includes(kw) ||
        item.title.toLowerCase().includes(kw) ||
        item.desc.toLowerCase().includes(kw)
      if (!hitKw) continue
      counts.all += 1
      counts[item.category] = (counts[item.category] || 0) + 1
    }
  }
  return counts
})

const filteredReleases = computed(() => {
  const kw = searchQuery.value.toLowerCase()
  const cat = activeCategory.value
  return releases
    .map((rel) => {
      const items = (rel.items || []).filter((item) => {
        const hitCat = cat === 'all' || item.category === cat
        const hitKw =
          !kw ||
          rel.version.toLowerCase().includes(kw) ||
          rel.date.includes(kw) ||
          (rel.summary || '').toLowerCase().includes(kw) ||
          item.title.toLowerCase().includes(kw) ||
          item.desc.toLowerCase().includes(kw)
        return hitCat && hitKw
      })
      return items.length ? { ...rel, items } : null
    })
    .filter(Boolean)
})

const visibleCountByVersion = computed(() => {
  const map = {}
  for (const rel of filteredReleases.value) {
    map[rel.version] = rel.items.length
  }
  return map
})

function scrollToVersion(version) {
  activeVersion.value = version
  const el = document.getElementById(`cl-ver-${version}`)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

function resetFilters() {
  activeCategory.value = 'all'
  searchQuery.value = ''
  activeVersion.value = latestVersion
}

function goFeature(path) {
  if (!path) return
  router.push(path)
}

onMounted(() => {
  markAsRead()
})

onActivated(() => {
  markAsRead()
})
</script>

<style scoped lang="scss">
.changelog-page {
  --cl-bg: var(--bg-color-page, var(--el-bg-color-page));
  --cl-surface: var(--card-bg-color, var(--dash-metric-bg));
  --cl-surface-soft: var(--dash-box-bg, var(--surface-muted-bg));
  --cl-border: var(--dash-panel-border-color, var(--border-color-light));
  --cl-hover: var(--dash-row-hover, var(--surface-hover-bg));
  --cl-text: var(--dash-text-label, var(--text-color-primary));
  --cl-sub: var(--dash-text-sub, var(--text-color-regular));
  --cl-muted: var(--text-color-secondary, #64748b);
  --cl-accent: var(--el-color-primary, #2563eb);
  --cl-success: var(--el-color-success, #10b981);
  --cl-warning: var(--el-color-warning, #d97706);
  --cl-rise: var(--color-rise, #ef4444);

  min-height: 100%;
  background: var(--cl-bg);
  color: var(--cl-text);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.cl-wrap {
  max-width: 1240px;
  margin: 0 auto;
  padding: 20px 24px 40px;
}

.cl-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  padding: 20px 24px;
  margin-bottom: 16px;
  border-radius: 12px;
  background:
    radial-gradient(circle at 92% 18%, color-mix(in srgb, var(--cl-accent) 12%, transparent), transparent 46%),
    var(--cl-surface);
  border: 1px solid var(--cl-border);
}

.cl-eyebrow {
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-accent);
  letter-spacing: 0.04em;
  margin-bottom: 6px;
}

.cl-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.cl-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  color: var(--cl-text);
  line-height: 1.25;
}

.cl-version-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-accent);
  background: color-mix(in srgb, var(--cl-accent) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--cl-accent) 28%, transparent);
}

.cl-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--cl-success);
}

.cl-subtitle {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--cl-sub);
  line-height: 1.5;
}

.cl-stats {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
  padding: 10px 16px;
  border-radius: 10px;
  background: var(--cl-surface-soft);
  border: 1px solid var(--cl-border);
}

.cl-stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 64px;
}

.cl-stat-num {
  font-size: 20px;
  font-weight: 700;
  color: var(--cl-text);
  line-height: 1.2;
}

.cl-stat-label {
  font-size: 12px;
  color: var(--cl-muted);
  margin-top: 2px;
}

.cl-stat-divider {
  width: 1px;
  height: 28px;
  background: var(--cl-border);
}

.cl-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.cl-cats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.cl-cat-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--cl-border);
  background: var(--cl-surface);
  color: var(--cl-sub);
  font-family: var(--font-family-sans);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background-color 0.16s ease;

  &:hover {
    border-color: var(--cl-accent);
    color: var(--cl-text);
  }

  &.active {
    background: color-mix(in srgb, var(--cl-accent) 13%, var(--cl-surface));
    border-color: var(--cl-accent);
    color: var(--cl-accent);
    font-weight: 600;
  }
}

.cl-cat-count {
  font-size: 12px;
  opacity: 0.72;
}

.cl-search-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cl-search-box {
  position: relative;
  display: flex;
  align-items: center;
  width: 240px;
}

.cl-search-icon {
  position: absolute;
  left: 10px;
  color: var(--cl-muted);
  font-size: 14px;
  pointer-events: none;
}

.cl-search-input {
  width: 100%;
  height: 32px;
  padding: 0 28px 0 30px;
  border-radius: 8px;
  border: 1px solid var(--cl-border);
  background: var(--cl-surface);
  color: var(--cl-text);
  font-family: var(--font-family-sans);
  font-size: 12px;
  outline: none;
  transition: border-color 0.16s ease;

  &::placeholder {
    color: var(--cl-muted);
  }

  &:focus {
    border-color: var(--cl-accent);
  }
}

.cl-clear-btn {
  position: absolute;
  right: 8px;
  border: 0;
  background: transparent;
  color: var(--cl-muted);
  font-size: 15px;
  cursor: pointer;
  padding: 0 2px;

  &:hover {
    color: var(--cl-text);
  }
}

.cl-reset-btn {
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--cl-border);
  background: var(--cl-surface);
  color: var(--cl-sub);
  font-family: var(--font-family-sans);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease;

  &:hover {
    border-color: var(--cl-accent);
    color: var(--cl-accent);
  }

  &.is-primary {
    background: var(--cl-accent);
    border-color: var(--cl-accent);
    color: #fff;
  }
}

.cl-body {
  display: grid;
  grid-template-columns: 176px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.cl-aside {
  position: sticky;
  top: 16px;
  padding: 14px 12px;
  border-radius: 12px;
  background: var(--cl-surface);
  border: 1px solid var(--cl-border);
}

.cl-aside-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-muted);
  padding: 0 8px 8px;
  margin-bottom: 6px;
  border-bottom: 1px solid var(--cl-border);
}

.cl-nav-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.cl-nav-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 8px 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--cl-sub);
  text-align: left;
  font-family: var(--font-family-sans);
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;

  &:hover:not(:disabled) {
    background: var(--cl-hover);
    color: var(--cl-text);
  }

  &.active {
    background: color-mix(in srgb, var(--cl-accent) 12%, transparent);
    color: var(--cl-accent);

    .cl-nav-ver {
      color: var(--cl-accent);
    }
  }

  &.empty,
  &:disabled {
    opacity: 0.42;
    cursor: default;
  }
}

.cl-nav-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.cl-nav-ver {
  font-size: 13px;
  font-weight: 700;
  color: var(--cl-text);
}

.cl-nav-latest {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-success);
  background: color-mix(in srgb, var(--cl-success) 14%, transparent);
}

.cl-nav-count {
  font-size: 12px;
  color: var(--cl-muted);
}

.cl-nav-date {
  font-size: 12px;
  color: var(--cl-muted);
}

.cl-feed {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.cl-release-card {
  padding: 20px 22px;
  border-radius: 12px;
  background: var(--cl-surface);
  border: 1px solid var(--cl-border);
  scroll-margin-top: 16px;
}

.cl-release-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.cl-release-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.cl-release-ver {
  font-size: 18px;
  font-weight: 700;
  color: var(--cl-text);
}

.cl-latest-tag {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-accent);
  background: color-mix(in srgb, var(--cl-accent) 12%, transparent);
}

.cl-release-date {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--cl-muted);
}

.cl-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--cl-success);
  background: color-mix(in srgb, var(--cl-success) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--cl-success) 24%, transparent);
}

.cl-release-summary {
  margin: 10px 0 14px;
  font-size: 13px;
  color: var(--cl-sub);
  line-height: 1.55;
}

.cl-item-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cl-item {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--cl-surface-soft);
  border: 1px solid var(--cl-border);
  transition: border-color 0.16s ease, background-color 0.16s ease;

  &:hover {
    border-color: color-mix(in srgb, var(--cl-accent) 36%, var(--cl-border));
    background: var(--cl-hover);
  }
}

.cl-item-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  margin-top: 2px;

  &.is-feature {
    color: var(--cl-accent);
    background: color-mix(in srgb, var(--cl-accent) 14%, transparent);
  }
  &.is-upgrade {
    color: var(--cl-rise);
    background: color-mix(in srgb, var(--cl-rise) 13%, transparent);
  }
  &.is-experience {
    color: var(--cl-success);
    background: color-mix(in srgb, var(--cl-success) 14%, transparent);
  }
  &.is-data {
    color: var(--el-color-info, #3b82f6);
    background: color-mix(in srgb, var(--el-color-info, #3b82f6) 14%, transparent);
  }
  &.is-fix {
    color: var(--cl-warning);
    background: color-mix(in srgb, var(--cl-warning) 14%, transparent);
  }
}

.cl-item-content {
  flex: 1;
  min-width: 0;
}

.cl-item-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 5px;
}

.cl-tag {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;

  &.is-feature {
    color: var(--cl-accent);
    background: color-mix(in srgb, var(--cl-accent) 12%, transparent);
  }
  &.is-upgrade {
    color: var(--cl-rise);
    background: color-mix(in srgb, var(--cl-rise) 12%, transparent);
  }
  &.is-experience {
    color: var(--cl-success);
    background: color-mix(in srgb, var(--cl-success) 12%, transparent);
  }
  &.is-data {
    color: var(--el-color-info, #3b82f6);
    background: color-mix(in srgb, var(--el-color-info, #3b82f6) 12%, transparent);
  }
  &.is-fix {
    color: var(--cl-warning);
    background: color-mix(in srgb, var(--cl-warning) 12%, transparent);
  }
}

.cl-item-title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--cl-text);
  line-height: 1.4;
}

.cl-item-desc {
  margin: 0;
  font-size: 13px;
  color: var(--cl-sub);
  line-height: 1.65;
}

.cl-link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  align-self: center;
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  border: 1px solid var(--cl-border);
  background: var(--cl-surface);
  color: var(--cl-accent);
  font-family: var(--font-family-sans);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;

  &:hover {
    border-color: var(--cl-accent);
    background: color-mix(in srgb, var(--cl-accent) 10%, var(--cl-surface));
  }
}

.cl-empty {
  padding: 56px 20px;
  border-radius: 12px;
  background: var(--cl-surface);
  border: 1px dashed var(--cl-border);
  text-align: center;
}

.cl-empty-title {
  margin: 0 0 6px;
  font-size: 15px;
  font-weight: 600;
  color: var(--cl-text);
}

.cl-empty-sub {
  margin: 0 0 16px;
  font-size: 13px;
  color: var(--cl-muted);
}

@media (max-width: 900px) {
  .cl-wrap {
    padding: 14px 14px 28px;
  }

  .cl-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .cl-body {
    grid-template-columns: 1fr;
  }

  .cl-aside {
    position: static;
  }

  .cl-nav-list {
    flex-direction: row;
    overflow-x: auto;
  }

  .cl-nav-item {
    min-width: 112px;
    flex: none;
  }

  .cl-item {
    flex-wrap: wrap;
  }

  .cl-link-btn {
    margin-left: 48px;
  }
}
</style>
