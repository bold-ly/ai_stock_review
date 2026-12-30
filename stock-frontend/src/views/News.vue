<template>
  <div class="news-cloud-page">
    <!-- 页头 -->
    <header class="nc-page-header">
      <div class="nc-title-group">
        <h1 class="nc-page-title">新闻词云与舆情速览</h1>
        <p class="nc-page-sub">
          多源财经新闻热词聚类与情绪证据链 · 有效热词 <span class="num">{{ validKeywords.length }}</span> 个
        </p>
      </div>
      <div class="nc-header-right">
        <span class="nc-flag num">数据截至 {{ overview.updateTime || '--' }}</span>
        <el-date-picker
          v-model="selectedDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          size="small"
          :clearable="false"
          class="nc-date-picker"
          @change="onDateChange"
        />
        <button type="button" class="nc-btn" :disabled="fetching" @click="fetchData">
          <el-icon :class="{ 'nc-spin': fetching }"><Refresh /></el-icon>
          <span>刷新</span>
        </button>
      </div>
    </header>

    <!-- KPI 概览 -->
    <div class="nc-kpi-row">
      <section class="nc-kpi nc-kpi-main" title="参考值 = 50 + (积极占比 - 消极占比) × 0.8 + 中性占比 × 0.1，仅按当日真实情绪占比换算">
        <div class="nc-kpi-label">舆情情绪结构</div>
        <div class="nc-kpi-value num">{{ sentimentIndex }}<span class="nc-kpi-denom"> / 100</span></div>
        <div class="nc-sentiment-bar">
          <i class="s-pos" :style="{ width: `${positivePct}%` }"></i>
          <i class="s-neu" :style="{ width: `${neutralPct}%` }"></i>
          <i class="s-neg" :style="{ width: `${negativePct}%` }"></i>
        </div>
        <div class="nc-sentiment-legend num">
          <span><i class="dot-pos"></i>积极 {{ fmtPct(positivePct) }}</span>
          <span><i class="dot-neu"></i>中性 {{ fmtPct(neutralPct) }}</span>
          <span><i class="dot-neg"></i>消极 {{ fmtPct(negativePct) }}</span>
        </div>
      </section>
      <button
        type="button"
        class="nc-kpi nc-kpi-action"
        :class="{ active: newsMode === 'all' }"
        @click="jumpToNewsMode('all')"
      >
        <div class="nc-kpi-head">
          <span class="nc-kpi-label">当日新闻总数</span>
          <span class="nc-kpi-hint">看最新 →</span>
        </div>
        <div class="nc-kpi-value num">{{ totalCount }}</div>
        <div class="nc-kpi-foot">来源：多源财经媒体 · 去重后</div>
      </button>
      <button
        type="button"
        class="nc-kpi nc-kpi-action kpi-rise"
        :class="{ active: newsMode === 'pos' }"
        @click="jumpToNewsMode('pos')"
      >
        <div class="nc-kpi-head">
          <span class="nc-kpi-label">积极新闻</span>
          <span class="nc-kpi-hint rise">看 TOP10 →</span>
        </div>
        <div class="nc-kpi-value num rise">{{ overview.positiveCount || 0 }}</div>
        <div class="nc-kpi-foot num">占比 {{ fmtPct(positivePct) }}</div>
      </button>
      <button
        type="button"
        class="nc-kpi nc-kpi-action kpi-fall"
        :class="{ active: newsMode === 'neg' }"
        @click="jumpToNewsMode('neg')"
      >
        <div class="nc-kpi-head">
          <span class="nc-kpi-label">消极新闻</span>
          <span class="nc-kpi-hint fall">看 TOP10 →</span>
        </div>
        <div class="nc-kpi-value num fall">{{ overview.negativeCount || 0 }}</div>
        <div class="nc-kpi-foot num">占比 {{ fmtPct(negativePct) }}</div>
      </button>
    </div>

    <!-- 主网格：词云 + TOP20 热词榜 -->
    <div class="nc-main-grid">
      <section class="nc-card nc-wc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">新闻热词云图</div>
            <div class="nc-card-meta">{{ wordcloudMetaText }}</div>
          </div>
          <div class="nc-card-tools">
            <div class="nc-segmented" role="group" aria-label="着色方式">
              <button type="button" :class="{ active: colorMode === 'freq' }" @click="colorMode = 'freq'">按频次</button>
              <button type="button" :class="{ active: colorMode === 'real' }" @click="colorMode = 'real'">按真实情绪</button>
            </div>
            <div class="nc-segmented" role="group" aria-label="展示词数">
              <button
                v-for="n in topNOptions"
                :key="n"
                type="button"
                :class="{ active: topN === n }"
                @click="topN = n"
              >TOP {{ n }}</button>
            </div>
            <div class="nc-search-box" :class="{ 'has-value': !!keyword }">
              <input v-model="keyword" type="text" placeholder="定位热词" autocomplete="off" aria-label="定位热词" />
              <button type="button" class="nc-clear" title="清空" @click="keyword = ''">×</button>
            </div>
          </div>
        </div>
        <div class="nc-card-body nc-wc-card-body">
          <div class="nc-wordcloud-box" :style="{ aspectRatio: `900 / ${wordcloudHeight}` }">
            <svg ref="wordcloudMeasure" class="nc-wc-measure" aria-hidden="true" focusable="false">
              <text
                v-for="term in wordcloudTerms"
                :key="term.name"
                :font-size="term.size"
                :font-weight="term.fontWeight"
              >{{ term.name }}</text>
            </svg>
            <svg
              class="nc-wc-svg"
              :viewBox="`0 0 900 ${wordcloudHeight}`"
              preserveAspectRatio="xMidYMid meet"
              role="img"
              aria-label="新闻热词云图"
              @mouseleave="hoveredWord = ''"
            >
              <g
                v-for="node in wordcloudNodes"
                :key="node.name"
                class="nc-wc-word"
                :class="[
                  `tone-${node.tone}`,
                  {
                    dim: isWordDimmed(node),
                    hit: node.hit,
                    hovered: hoveredWord === node.name
                  }
                ]"
                role="button"
                tabindex="0"
                @mouseenter="hoveredWord = node.name"
                @mouseleave="hoveredWord = ''"
                @click="openDrawer(node.name)"
                @keydown.enter="openDrawer(node.name)"
              >
                <title>{{ wordTooltip(node) }}</title>
                <rect
                  :x="node.x"
                  :y="node.y"
                  :width="node.w"
                  :height="node.h"
                  rx="6"
                  class="nc-wc-pill"
                />
                <text
                  :x="node.textX"
                  :y="node.textY"
                  :font-size="node.size"
                  :font-weight="node.fontWeight"
                >{{ node.name }}</text>
              </g>
            </svg>
            <div v-if="wordcloudNodes.length === 0" class="nc-wc-empty">
              {{ keyword ? '无匹配热词' : '暂无热词数据' }}
            </div>
          </div>
          <div class="nc-wc-legend">
            <span class="num">已过滤 {{ hiddenNoise }} 个噪声词 · 实际展示 {{ wordcloudNodes.length }} 个 · 点击或悬停可联动右侧热词榜</span>
            <span v-if="colorMode === 'real'" class="nc-scale">
              <i class="dot-pos"></i>偏积极
              <i class="dot-neu"></i>中性
              <i class="dot-neg"></i>偏消极
            </span>
            <span v-else class="nc-scale">
              <span>低频</span>
              <i class="sw-t4"></i><i class="sw-t3"></i><i class="sw-t2"></i><i class="sw-t1"></i>
              <span>高频</span>
            </span>
          </div>
        </div>
      </section>

      <section class="nc-card nc-rank-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">TOP 20 热词榜</div>
            <div class="nc-card-meta">红/灰/绿微条表示关联新闻真实情绪分布</div>
          </div>
          <span class="nc-card-meta num">共 {{ validKeywords.length }} 个</span>
        </div>
        <div class="nc-card-body nc-rank-body">
          <div class="nc-rank-scroll" @mouseleave="hoveredWord = ''">
            <table class="nc-rank-table">
              <thead>
                <tr>
                  <th class="c-rank">#</th>
                  <th class="c-word">热词</th>
                  <th class="c-val">频次</th>
                  <th class="c-bar">热度 / 真实情绪分布</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(item, idx) in rankRows"
                  :key="item.name"
                  :class="{
                    active: selectedWord === item.name,
                    hovered: hoveredWord === item.name
                  }"
                  @mouseenter="hoveredWord = item.name"
                  @mouseleave="hoveredWord = ''"
                  @click="openDrawer(item.name)"
                >
                  <td class="c-rank num">
                    <span class="nc-rank-badge" :class="{ top: idx < 3 }">{{ String(idx + 1).padStart(2, '0') }}</span>
                  </td>
                  <td class="c-word"><span class="nc-rank-name" :title="item.name">{{ item.name }}</span></td>
                  <td class="c-val num">
                    <span>{{ item.value }}</span>
                  </td>
                  <td class="c-bar" :title="rankSentimentTooltip(item.name)">
                    <div class="nc-rank-bars">
                      <div class="nc-rank-bar"><i :style="{ width: `${rankBarPct(item.value)}%` }"></i></div>
                      <div class="nc-rank-sent-bar">
                        <template v-if="rankSentiment(item.name).total > 0">
                          <i class="s-pos" :style="{ width: `${rankSentiment(item.name).posPct}%` }"></i>
                          <i class="s-neu" :style="{ width: `${rankSentiment(item.name).neuPct}%` }"></i>
                          <i class="s-neg" :style="{ width: `${rankSentiment(item.name).negPct}%` }"></i>
                        </template>
                        <i v-else class="s-empty" style="width: 100%"></i>
                      </div>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="rankRows.length === 0" class="nc-empty">暂无热词</div>
          </div>
        </div>
      </section>
    </div>

    <!-- 底部网格：上下分栏情绪趋势 + 积极/消极/最新新闻 -->
    <div class="nc-bottom-grid">
      <section class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">情绪结构趋势（近 {{ trendDays }} 个交易日）</div>
            <div class="nc-card-meta">已排除周末与休市 · 上图积极率 / 消极率，下图当日新闻量 · 点击任意列切换</div>
          </div>
          <div class="nc-card-tools">
            <button
              v-if="canReturnLatest"
              type="button"
              class="nc-btn nc-btn-sm active"
              @click="returnToLatest"
            >回到最新 ({{ latestTrendDate.slice(5) }})</button>
            <div class="nc-segmented" role="group" aria-label="趋势窗口">
              <button type="button" :class="{ active: trendDays === 7 }" @click="setTrendDays(7)">近 7 日</button>
              <button type="button" :class="{ active: trendDays === 14 }" @click="setTrendDays(14)">近 14 日</button>
            </div>
          </div>
        </div>
        <div class="nc-card-body">
          <div class="nc-trend-wrap">
            <div ref="trendChartEl" class="nc-trend-chart" role="img" :aria-label="`近 ${trendDays} 日情绪结构分栏趋势图`"></div>
            <div v-if="!trendList.length" class="nc-wc-empty">暂无趋势数据</div>
          </div>
          <div class="nc-trend-note">{{ trendNote }}</div>
        </div>
      </section>

      <section ref="newsCardEl" class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">{{ newsCardTitle }}</div>
            <div class="nc-card-meta">{{ newsCardMeta }}</div>
          </div>
          <div class="nc-segmented" role="group" aria-label="新闻列表模式">
            <button type="button" :class="{ active: newsMode === 'pos' }" @click="newsMode = 'pos'">积极 TOP10</button>
            <button type="button" :class="{ active: newsMode === 'neg' }" @click="newsMode = 'neg'">消极 TOP10</button>
            <button type="button" :class="{ active: newsMode === 'all' }" @click="newsMode = 'all'">最新新闻</button>
          </div>
        </div>
        <div class="nc-card-body">
          <div class="nc-news-list">
            <div v-for="(item, idx) in displayNews" :key="`${item.title}-${idx}`" class="nc-news-row">
              <div class="nc-news-top">
                <span class="nc-s-tag" :class="item.sentiment || 'neutral'">{{ sentimentLabel(item.sentiment) }}</span>
                <span class="nc-news-score num" :class="item.sentiment || 'neutral'">{{ fmtScore(item.sentimentScore) }}</span>
                <span class="nc-news-src">{{ item.source || '--' }}</span>
                <span class="num">{{ fmtShortTime(item.publishTime) }}</span>
                <a
                  v-if="item.url"
                  class="nc-news-link"
                  :href="item.url"
                  target="_blank"
                  rel="noopener noreferrer"
                >原文 ↗</a>
              </div>
              <button
                type="button"
                class="nc-news-title"
                :title="item.title || item.content || ''"
                @click="openNewsDetail(item)"
              >{{ item.title || item.content || '' }}</button>
            </div>
            <div v-if="displayNews.length === 0" class="nc-empty">暂无新闻</div>
          </div>
        </div>
      </section>
    </div>

    <!-- 热词证据抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      direction="rtl"
      :size="newsDrawerSize"
      append-to-body
      :show-close="false"
      class="nc-drawer"
      :class="{ 'is-resizing-drawer': isNewsResizing }"
      @closed="selectedWord = ''"
    >
      <DrawerResizeHandle
        side="right"
        :active="isNewsResizing"
        :value="newsDrawerWidth"
        :min="newsMinWidth"
        :max="newsMaxWidth"
        label="拖拽调整新闻详情侧栏宽度"
        @resize-start="startNewsResize"
        @reset="resetNewsWidth"
        @keydown="handleNewsResizeKeydown"
      />
      <template #header>
        <div class="nc-drawer-head">
          <div>
            <div class="nc-drawer-title">热词证据 · {{ selectedWord }}</div>
            <div class="nc-drawer-sub num">
              当日词频 {{ selectedKeywordFreq }} 次 · 占新闻总数 {{ selectedKeywordPct }} · 点击标题查看系统内全文
            </div>
          </div>
          <button type="button" class="nc-drawer-close" aria-label="关闭" @click="drawerVisible = false">×</button>
        </div>
      </template>
      <div class="nc-drawer-tools">
        <div class="nc-segmented" role="group" aria-label="证据情绪筛选">
          <button
            v-for="opt in sentimentOptions"
            :key="opt.value"
            type="button"
            :class="{ active: drawerSentiment === opt.value }"
            @click="drawerSentiment = opt.value"
          >{{ opt.label }}</button>
        </div>
        <span class="nc-card-meta num">
          当前 {{ drawerHits.length }} 条 · 全量积极 {{ drawerCounts.positive }} / 中性 {{ drawerCounts.neutral }} / 消极 {{ drawerCounts.negative }}
        </span>
      </div>
      <div class="nc-drawer-list">
        <div v-for="(item, idx) in drawerHits" :key="`${item.title}-${idx}`" class="nc-news-row">
          <div class="nc-news-top">
            <span class="nc-s-tag" :class="item.sentiment || 'neutral'">{{ sentimentLabel(item.sentiment) }}</span>
            <span class="nc-news-score num" :class="item.sentiment || 'neutral'">{{ fmtScore(item.sentimentScore) }}</span>
            <span class="nc-news-src">{{ item.source || '--' }}</span>
            <span class="num">{{ fmtShortTime(item.publishTime) }}</span>
            <a
              v-if="item.url"
              class="nc-news-link"
              :href="item.url"
              target="_blank"
              rel="noopener noreferrer"
            >原文 ↗</a>
          </div>
          <button
            type="button"
            class="nc-news-title"
            :title="item.title || ''"
            @click="openNewsDetail(item, selectedWord)"
          >
            <template v-for="(part, pIdx) in highlightParts(item.title, selectedWord)" :key="pIdx">
              <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
            </template>
          </button>
          <div
            v-if="item.content && item.content !== item.title"
            class="nc-drawer-summary"
          >
            <template v-for="(part, pIdx) in highlightParts(item.content.slice(0, 150), selectedWord)" :key="pIdx">
              <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
            </template>
          </div>
        </div>
        <div v-if="drawerHits.length === 0" class="nc-empty">该情绪下无关联新闻</div>
      </div>
    </el-drawer>

    <!-- 新闻全文详情 -->
    <el-dialog
      v-model="detailVisible"
      width="640px"
      append-to-body
      :show-close="false"
      class="nc-detail-dialog"
      @closed="detailNews = null; detailHighlightWord = ''"
    >
      <template #header>
        <div class="nc-modal-head">
          <span>新闻详情</span>
          <button type="button" class="nc-drawer-close" aria-label="关闭" @click="detailVisible = false">×</button>
        </div>
      </template>
      <div v-if="detailNews" class="nc-detail-body">
        <div class="nc-news-top nc-detail-meta">
          <span class="nc-s-tag" :class="detailNews.sentiment || 'neutral'">{{ sentimentLabel(detailNews.sentiment) }}</span>
          <span class="nc-news-score num" :class="detailNews.sentiment || 'neutral'">{{ fmtScore(detailNews.sentimentScore) }}</span>
          <span>{{ detailNews.source || '--' }}</span>
          <span class="num">{{ detailNews.publishTime || '--' }}</span>
        </div>
        <div class="nc-detail-title">
          <template v-for="(part, pIdx) in highlightParts(detailNews.title || detailNews.content || '', detailHighlightWord)" :key="pIdx">
            <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
          </template>
        </div>
        <div v-if="detailBody" class="nc-detail-content">
          <template v-for="(part, pIdx) in highlightParts(detailBody, detailHighlightWord)" :key="pIdx">
            <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
          </template>
        </div>
        <div v-else class="nc-detail-content nc-detail-empty">该来源未提供独立正文，以上为系统收录的完整标题内容</div>
        <div class="nc-detail-url">
          <template v-if="detailNews.url">
            <span class="nc-detail-url-label">来源原文</span>
            <a class="nc-detail-url-link" :href="detailNews.url" target="_blank" rel="noopener noreferrer">{{ detailNews.url }}</a>
          </template>
          <span v-else class="nc-detail-url-none">该来源未提供原文链接，以上为系统收录的完整信息</span>
        </div>
      </div>
      <template #footer>
        <div class="nc-modal-foot">
          <a
            v-if="detailNews?.url"
            class="nc-btn primary nc-detail-jump"
            :href="detailNews.url"
            target="_blank"
            rel="noopener noreferrer"
          >打开原文 ↗</a>
          <button type="button" class="nc-btn" @click="detailVisible = false">关闭</button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, shallowRef, watch, watchPostEffect, nextTick } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: newsDrawerWidth,
  drawerSize: newsDrawerSize,
  isResizing: isNewsResizing,
  minWidth: newsMinWidth,
  maxWidth: newsMaxWidth,
  startResize: startNewsResize,
  resetWidth: resetNewsWidth,
  handleResizeKeydown: handleNewsResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_news',
  defaultWidth: 560,
  minWidth: 420,
  maxWidth: 1080,
  side: 'right',
})
import { Refresh } from '@element-plus/icons-vue'
import { getNewsOverview, getNewsList, getNewsTrend } from '@/api/news'
import { isRequestCanceled } from '@/utils/request'
import { getLatestDate } from '@/utils/dateDefaults'
import { APP_FONT_FAMILY, setupEChartsGlobalFont } from '@/utils/echartsFont'
import {
  filterValidKeywords,
  computeSentimentIndex,
  computeKeywordSentimentStats,
  getWordCloudTerms,
  layoutWordCloud,
  highlightParts
} from '@/utils/newsCloud'

setupEChartsGlobalFont()

const overview = ref({})
const newsList = ref([])
const anchoredTrend = ref([])
const trendDays = ref(7)
const selectedDate = ref(getLatestDate())
const fetching = ref(false)
let fetchSeq = 0
let trendSeq = 0

const topN = ref(100)
const topNOptions = [60, 100, 150]
const colorMode = ref('freq')
const keyword = ref('')
const hoveredWord = ref('')

const newsMode = ref('neg')
const newsCardEl = ref(null)
const drawerVisible = ref(false)
const selectedWord = ref('')
const drawerSentiment = ref('all')
const detailVisible = ref(false)
const detailNews = ref(null)
const detailHighlightWord = ref('')
const sentimentOptions = [
  { value: 'all', label: '全部情绪' },
  { value: 'positive', label: '积极' },
  { value: 'neutral', label: '中性' },
  { value: 'negative', label: '消极' }
]

const keywordStats = computed(() => filterValidKeywords(overview.value.keywords || []))
const validKeywords = computed(() => keywordStats.value.valid)
const hiddenNoise = computed(() => keywordStats.value.hiddenCount)
const totalCount = computed(() => overview.value.totalCount || newsList.value.length || 0)
const positivePct = computed(() => overview.value.positivePct || 0)
const neutralPct = computed(() => overview.value.neutralPct || 0)
const negativePct = computed(() => overview.value.negativePct || 0)
const sentimentIndex = computed(() =>
  computeSentimentIndex(positivePct.value, neutralPct.value, negativePct.value)
)

// 真实关联新闻情绪统计（按词频前 topN 词聚合，供词云真实情绪模式与 TOP20 微条共用）
const keywordSentimentStats = computed(() =>
  computeKeywordSentimentStats(validKeywords.value.slice(0, Math.max(topN.value, 20)), newsList.value)
)

const wordcloudMeasure = ref(null)
const wordcloudHeight = computed(() => ({ 60: 360, 100: 410, 150: 460 })[topN.value] || 410)
const wordcloudTerms = computed(() => getWordCloudTerms(validKeywords.value, topN.value))
const wordcloudBounds = shallowRef(new Map())
watchPostEffect(() => {
  const terms = wordcloudTerms.value
  const bounds = new Map()
  wordcloudMeasure.value?.querySelectorAll('text').forEach((textNode, index) => {
    const box = textNode.getBBox()
    if (box.width > 0 && box.height > 0 && terms[index]) {
      bounds.set(terms[index].name, box)
    }
  })
  wordcloudBounds.value = bounds
})

const wordcloud = computed(() => layoutWordCloud(validKeywords.value, {
  topN: topN.value,
  height: wordcloudHeight.value,
  boundsByWord: wordcloudBounds.value,
  keyword: keyword.value,
  realSentimentMap: keywordSentimentStats.value,
  colorMode: colorMode.value
}))
const wordcloudNodes = computed(() => wordcloud.value.nodes)
const wordcloudMetaText = computed(() => {
  if (colorMode.value === 'real') return '字号 = 词频 · 颜色 = 关联新闻规则情绪主导方向（免费、无随机色）'
  return '字号 = 词频 · 颜色 = 四档频次梯度（中性配色、不暗示情绪）'
})

function isWordDimmed(node) {
  if (node.dim) return true
  if (hoveredWord.value && hoveredWord.value !== node.name) return true
  return false
}

function wordTooltip(node) {
  const st = keywordSentimentStats.value[node.name]
  if (st && st.total > 0) {
    return `${node.name} · 词频 ${node.value} 次\n关联 ${st.total} 条：积极 ${st.positive} / 中性 ${st.neutral} / 消极 ${st.negative}`
  }
  return `${node.name} · 词频 ${node.value} 次`
}

const rankRows = computed(() => validKeywords.value.slice(0, 20))
const rankMax = computed(() => rankRows.value.length ? rankRows.value[0].value : 1)
const rankBarPct = (value) => ((value / Math.max(1, rankMax.value)) * 100).toFixed(1)
const EMPTY_SENT = { positive: 0, neutral: 0, negative: 0, total: 0, posPct: 0, neuPct: 0, negPct: 0, dominantTone: 'neutral' }
function rankSentiment(name) {
  return keywordSentimentStats.value[name] || EMPTY_SENT
}
function rankSentimentTooltip(name) {
  const st = rankSentiment(name)
  if (!st.total) return '暂无关联新闻情绪样本'
  return `关联 ${st.total} 条 · 积极 ${st.positive}(${st.posPct.toFixed(0)}%) / 中性 ${st.neutral}(${st.neuPct.toFixed(0)}%) / 消极 ${st.negative}(${st.negPct.toFixed(0)}%)`
}

const trendList = computed(() =>
  anchoredTrend.value.length
    ? anchoredTrend.value
    : (Array.isArray(overview.value.trend) ? overview.value.trend : [])
)
const latestTrendDate = computed(() => {
  const list = trendList.value
  for (let i = list.length - 1; i >= 0; i--) {
    if (Number(list[i]?.totalCount || 0) > 0 && list[i]?.date) return list[i].date
  }
  return list.length ? (list[list.length - 1]?.date || '') : ''
})
const canReturnLatest = computed(() =>
  Boolean(latestTrendDate.value && selectedDate.value && selectedDate.value !== latestTrendDate.value)
)
const trendNote = computed(() => {
  const list = trendList.value
  const avg = list.reduce((s, t) => s + Number(t.totalCount || 0), 0) / Math.max(1, list.length)
  const lowDays = list
    .filter(t => Number(t.totalCount || 0) < avg * 0.2)
    .map(t => `${String(t.date || '').slice(5)}(${t.totalCount || 0}条)`)
  const base = '红=积极率，绿=消极率，灰柱=当日新闻量（仅统计 A 股交易日，日期选择器仍可查周末快讯）。'
  return lowDays.length
    ? `${base} 标注「少」为盘中采集尚未完成或样本偏少（${lowDays.join('、')}），占比仍可参考。`
    : base
})

const newsCardTitle = computed(() => {
  if (newsMode.value === 'pos') return '积极情绪新闻 · TOP 10'
  if (newsMode.value === 'neg') return '消极情绪新闻 · TOP 10'
  return '最新新闻 · TOP 10'
})
const newsCardMeta = computed(() => {
  if (newsMode.value === 'pos') return '按真实情绪分降序（点击标题看系统内全文，可回溯原文）'
  if (newsMode.value === 'neg') return '按真实情绪分升序（点击标题看系统内全文，可回溯原文）'
  return `当日共 ${newsList.value.length} 条，按发布时间倒序 · 点击标题看系统内全文`
})

const displayNews = computed(() => {
  if (newsMode.value === 'pos') {
    return newsList.value
      .filter(n => n.sentiment === 'positive')
      .slice()
      .sort((a, b) => {
        const diff = Number(b.sentimentScore || 0) - Number(a.sentimentScore || 0)
        if (diff !== 0) return diff
        return String(b.publishTime || '').localeCompare(String(a.publishTime || ''))
      })
      .slice(0, 10)
  }
  if (newsMode.value === 'neg') {
    if (Array.isArray(overview.value.topNegative) && overview.value.topNegative.length) {
      return overview.value.topNegative
    }
    return newsList.value
      .filter(n => n.sentiment === 'negative')
      .slice()
      .sort((a, b) => {
        const diff = Number(a.sentimentScore || 0) - Number(b.sentimentScore || 0)
        if (diff !== 0) return diff
        return String(b.publishTime || '').localeCompare(String(a.publishTime || ''))
      })
      .slice(0, 10)
  }
  return newsList.value
    .slice()
    .sort((a, b) => String(b.publishTime || '').localeCompare(String(a.publishTime || '')))
    .slice(0, 10)
})

const selectedKeywordFreq = computed(() => {
  const hit = validKeywords.value.find(k => k.name === selectedWord.value)
  return hit ? hit.value : '--'
})
const selectedKeywordPct = computed(() => {
  const hit = validKeywords.value.find(k => k.name === selectedWord.value)
  return hit ? fmtPct((hit.value / Math.max(1, totalCount.value)) * 100) : '--'
})

const allWordNews = computed(() => {
  const word = selectedWord.value
  if (!word) return []
  return newsList.value.filter(n =>
    (n.title || '').includes(word) || (n.content || '').includes(word)
  )
})
const drawerCounts = computed(() => {
  const cnt = { positive: 0, neutral: 0, negative: 0 }
  allWordNews.value.forEach(n => {
    if (cnt[n.sentiment] != null) cnt[n.sentiment]++
  })
  return cnt
})
const drawerHits = computed(() => {
  const list = drawerSentiment.value === 'all'
    ? allWordNews.value
    : allWordNews.value.filter(n => n.sentiment === drawerSentiment.value)
  return list.slice().sort((a, b) =>
    String(b.publishTime || '').localeCompare(String(a.publishTime || ''))
  )
})

function fmtPct(n, d = 1) {
  return Number(n || 0).toFixed(d) + '%'
}
function fmtScore(n) {
  return Number(n || 0).toFixed(2)
}
function fmtShortTime(t) {
  return String(t || '').slice(5, 16)
}
function sentimentLabel(s) {
  return { positive: '积极', neutral: '中性', negative: '消极' }[s] || '中性'
}

const detailBody = computed(() => {
  const n = detailNews.value
  if (!n) return ''
  const content = String(n.content || '').trim()
  const title = String(n.title || '').trim()
  return content && content !== title ? content : ''
})

function jumpToNewsMode(mode) {
  newsMode.value = mode
  nextTick(() => {
    newsCardEl.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  })
}

function openDrawer(word) {
  if (!word) return
  selectedWord.value = word
  drawerSentiment.value = 'all'
  drawerVisible.value = true
}

function openNewsDetail(item, highlightWord = '') {
  if (!item) return
  detailNews.value = item
  detailHighlightWord.value = highlightWord || ''
  detailVisible.value = true
}

function onDateChange() {
  selectedWord.value = ''
  hoveredWord.value = ''
  drawerVisible.value = false
  fetchData()
}

function selectDate(date) {
  if (!date || date === selectedDate.value) return
  selectedDate.value = date
  onDateChange()
}

async function fetchData() {
  const seq = ++fetchSeq
  fetching.value = true
  try {
    const params = { trade_date: selectedDate.value }
    const [ovRes, listRes] = await Promise.allSettled([
      getNewsOverview(params),
      getNewsList(params)
    ])
    if (seq !== fetchSeq) return
    if (ovRes.status === 'fulfilled' && ovRes.value?.success) {
      overview.value = ovRes.value.data || {}
      newsList.value = listRes.status === 'fulfilled' && Array.isArray(listRes.value?.data)
        ? listRes.value.data
        : []
      if (!ovRes.value.data) {
        ElMessage.info(ovRes.value.message || '该日期无新闻数据')
      }
    } else {
      ElMessage.warning(ovRes.status === 'rejected'
        ? '获取新闻数据失败'
        : (ovRes.value?.message || '获取新闻数据失败'))
    }
  } catch (err) {
    if (seq !== fetchSeq || isRequestCanceled(err)) return
    ElMessage.warning('获取新闻数据失败')
  } finally {
    if (seq === fetchSeq) fetching.value = false
  }
}

/* ================= ECharts 双轴情绪趋势 ================= */
const trendChartEl = ref(null)
let trendChart = null
let trendResizeObserver = null
let themeObserver = null

async function fetchAnchoredTrend(days = trendDays.value) {
  const seq = ++trendSeq
  try {
    const res = await getNewsTrend({ days })
    if (seq !== trendSeq) return
    if (res?.success && Array.isArray(res.data)) {
      anchoredTrend.value = res.data
    }
  } catch (err) {
    if (seq !== trendSeq || isRequestCanceled(err)) return
  }
}

function setTrendDays(days) {
  if (trendDays.value === days) return
  trendDays.value = days
  fetchAnchoredTrend(days)
}

function returnToLatest() {
  const target = latestTrendDate.value || getLatestDate()
  if (!target || target === selectedDate.value) return
  selectedDate.value = target
  onDateChange()
}

function readThemeVar(name, fallback) {
  if (typeof window === 'undefined') return fallback
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return val || fallback
}

function fmtCompactCount(v) {
  const n = Number(v || 0)
  if (n >= 1000) return `${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}k`
  return String(n)
}

function buildTrendOption() {
  const list = trendList.value
  if (!list.length) return null

  const riseColor = readThemeVar('--nc-rise', '#e11d48')
  const fallColor = readThemeVar('--nc-fall', '#10b981')
  const textColor = readThemeVar('--nc-text', '#0f172a')
  const mutedColor = readThemeVar('--nc-muted', '#64748b')
  const subColor = readThemeVar('--nc-sub', '#94a3b8')
  const borderColor = readThemeVar('--nc-border', '#e2e8f0')
  const panelColor = readThemeVar('--nc-panel', '#ffffff')
  const linkColor = readThemeVar('--nc-link', '#2563eb')
  const barColor = readThemeVar('--nc-trend-bar', 'rgba(148,163,184,0.32)')

  const isCompact = list.length > 9
  const avgTotal = list.reduce((s, t) => s + Number(t.totalCount || 0), 0) / Math.max(1, list.length)
  const lowFlags = list.map(t => Number(t.totalCount || 0) < avgTotal * 0.2)
  const labels = list.map((t, i) => {
    const d = String(t.date || '').slice(5)
    return `${d}${lowFlags[i] && !isCompact ? '·少' : ''}`
  })
  const posRates = list.map(t => t.totalCount ? Number(((t.positiveCount || 0) / t.totalCount * 100).toFixed(1)) : 0)
  const negRates = list.map(t => t.totalCount ? Number(((t.negativeCount || 0) / t.totalCount * 100).toFixed(1)) : 0)
  const totals = list.map(t => Number(t.totalCount || 0))

  const allRates = [...posRates, ...negRates]
  const rawMax = Math.max(15, ...allRates)
  const rawMin = Math.min(...allRates)
  const pctMin = rawMin >= 8 ? Math.floor((rawMin - 4) / 5) * 5 : 0
  const pctMax = Math.min(100, Math.ceil((rawMax + 6) / 5) * 5)
  const activeIdx = list.findIndex(t => t.date === selectedDate.value)

  return {
    textStyle: { fontFamily: APP_FONT_FAMILY },
    animationDuration: 280,
    axisPointer: {
      link: [{ xAxisIndex: 'all' }],
      type: 'line',
      lineStyle: { color: linkColor, width: 1, type: 'dashed', opacity: 0.6 }
    },
    legend: {
      top: 0,
      left: 'center',
      itemWidth: 12,
      itemHeight: 8,
      itemGap: 18,
      textStyle: { color: mutedColor, fontSize: 12, fontFamily: APP_FONT_FAMILY },
      data: [
        '积极率',
        '消极率',
        { name: '新闻量', itemStyle: { color: barColor } }
      ]
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: {
        type: 'line',
        lineStyle: { color: linkColor, width: 1, type: 'dashed', opacity: 0.6 }
      },
      backgroundColor: panelColor,
      borderColor,
      borderWidth: 1,
      padding: [8, 12],
      extraCssText: 'box-shadow: 0 8px 24px rgba(0,0,0,0.22); border-radius: 8px;',
      textStyle: { color: textColor, fontSize: 12, fontFamily: APP_FONT_FAMILY },
      position(point, _params, _dom, _rect, size) {
        const [x, y] = point
        const viewW = size.viewSize[0]
        const boxW = size.contentSize[0]
        const left = x + boxW + 18 < viewW ? x + 16 : Math.max(8, x - boxW - 16)
        const top = Math.max(26, Math.min(y - 24, 96))
        return [left, top]
      },
      formatter(params) {
        const idx = params?.[0]?.dataIndex ?? 0
        const row = list[idx]
        if (!row) return ''
        const total = Number(row.totalCount || 0)
        const pos = Number(row.positiveCount || 0)
        const neg = Number(row.negativeCount || 0)
        const neu = row.neutralCount != null ? Number(row.neutralCount) : Math.max(0, total - pos - neg)
        const activeBadge = row.date === selectedDate.value
          ? `<span style="margin-left:6px;padding:0 5px;border-radius:3px;background:${linkColor}22;color:${linkColor};font-size:12px;font-weight:600;">当前</span>` : ''
        const lowTip = lowFlags[idx]
          ? `<div style="color:${mutedColor};font-size:12px;margin-top:4px;border-top:1px dashed ${borderColor};padding-top:4px;">盘中采集尚未完成或样本偏少，占比仍可参考</div>` : ''
        const clickTip = row.date !== selectedDate.value
          ? `<div style="color:${subColor};font-size:12px;margin-top:3px;">点击切换查看当日详情</div>` : ''
        return [
          `<div style="font-weight:600;margin-bottom:5px;font-variant-numeric:tabular-nums;">${row.date}${activeBadge}</div>`,
          `<div style="display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums;margin-bottom:2px;"><span><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${riseColor};margin-right:5px;"></i>积极</span><b>${pos} (${posRates[idx]}%)</b></div>`,
          `<div style="display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums;margin-bottom:2px;"><span><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${fallColor};margin-right:5px;"></i>消极</span><b>${neg} (${negRates[idx]}%)</b></div>`,
          `<div style="display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums;margin-bottom:2px;color:${mutedColor};"><span><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${subColor};margin-right:5px;"></i>中性</span><span>${neu} (${total ? ((neu / total) * 100).toFixed(1) : '0.0'}%)</span></div>`,
          `<div style="display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums;margin-top:3px;padding-top:3px;border-top:1px solid ${borderColor};color:${mutedColor};"><span>新闻总量</span><b style="color:${textColor};">${total} 条</b></div>`,
          lowTip,
          clickTip
        ].join('')
      }
    },
    grid: [
      { top: 34, right: 16, left: 48, height: 142 },
      { top: 214, right: 16, left: 48, height: 62 }
    ],
    xAxis: [
      {
        type: 'category',
        gridIndex: 0,
        data: labels,
        axisLine: { lineStyle: { color: borderColor } },
        axisTick: { show: false },
        axisLabel: { show: false }
      },
      {
        type: 'category',
        gridIndex: 1,
        data: labels,
        axisLine: { lineStyle: { color: borderColor } },
        axisTick: { show: false },
        axisLabel: {
          interval: 0,
          margin: 9,
          color: (_val, idx) => (list[idx]?.date === selectedDate.value ? linkColor : mutedColor),
          fontWeight: (_val, idx) => (list[idx]?.date === selectedDate.value ? 700 : 400),
          fontSize: isCompact ? 10 : 11,
          fontFamily: APP_FONT_FAMILY
        }
      }
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        name: '占比',
        nameGap: 8,
        nameTextStyle: { color: subColor, fontSize: 12, align: 'right', padding: [0, 4, 0, 0] },
        min: pctMin,
        max: pctMax,
        splitNumber: 3,
        splitLine: { lineStyle: { color: borderColor, type: 'dashed', opacity: 0.65 } },
        axisLabel: { color: mutedColor, fontSize: 12, formatter: '{value}%' }
      },
      {
        type: 'value',
        gridIndex: 1,
        name: '条数',
        nameGap: 6,
        nameTextStyle: { color: subColor, fontSize: 12, align: 'right', padding: [0, 4, 0, 0] },
        min: 0,
        splitNumber: 2,
        splitLine: { lineStyle: { color: borderColor, type: 'dashed', opacity: 0.4 } },
        axisLabel: { color: mutedColor, fontSize: 12, formatter: fmtCompactCount }
      }
    ],
    series: [
      {
        name: '积极率',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        smooth: 0.3,
        showSymbol: true,
        symbol: 'circle',
        symbolSize: (_val, params) => (params.dataIndex === activeIdx ? 10 : (isCompact ? 5 : 6)),
        data: posRates.map((val, idx) => ({
          value: val,
          itemStyle: {
            color: riseColor,
            borderColor: panelColor,
            borderWidth: idx === activeIdx ? 2.5 : 1.5,
            shadowBlur: idx === activeIdx ? 8 : 0,
            shadowColor: riseColor
          }
        })),
        label: {
          show: !isCompact,
          position: 'top',
          distance: 5,
          fontSize: 12,
          color: riseColor,
          fontFamily: APP_FONT_FAMILY,
          formatter: ({ value }) => `${Number(value).toFixed(1)}%`
        },
        lineStyle: { width: 2.2, color: riseColor },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: `${riseColor}22` },
            { offset: 1, color: `${riseColor}00` }
          ])
        },
        z: 3
      },
      {
        name: '消极率',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        smooth: 0.3,
        showSymbol: true,
        symbol: 'circle',
        symbolSize: (_val, params) => (params.dataIndex === activeIdx ? 10 : (isCompact ? 5 : 6)),
        data: negRates.map((val, idx) => ({
          value: val,
          itemStyle: {
            color: fallColor,
            borderColor: panelColor,
            borderWidth: idx === activeIdx ? 2.5 : 1.5,
            shadowBlur: idx === activeIdx ? 8 : 0,
            shadowColor: fallColor
          }
        })),
        label: {
          show: !isCompact,
          position: 'bottom',
          distance: 5,
          fontSize: 12,
          color: fallColor,
          fontFamily: APP_FONT_FAMILY,
          formatter: ({ value }) => `${Number(value).toFixed(1)}%`
        },
        lineStyle: { width: 2.2, color: fallColor },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: `${fallColor}18` },
            { offset: 1, color: `${fallColor}00` }
          ])
        },
        z: 2
      },
      {
        name: '新闻量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        barMaxWidth: isCompact ? 16 : 28,
        itemStyle: { color: barColor, borderRadius: [4, 4, 0, 0] },
        data: totals.map((val, idx) => {
          const isActive = idx === activeIdx
          const isLow = lowFlags[idx]
          return {
            value: val,
            itemStyle: {
              color: isActive ? linkColor : barColor,
              opacity: isActive ? 0.92 : (isLow ? 0.45 : 0.85),
              borderRadius: [4, 4, 0, 0]
            }
          }
        }),
        z: 1
      }
    ]
  }
}

function resolveTrendDateFromPixel(offsetX, offsetY) {
  if (!trendChart || !trendList.value.length) return ''
  const pt = [offsetX, offsetY]
  const inTop = trendChart.containPixel({ gridIndex: 0 }, pt)
  const inBot = trendChart.containPixel({ gridIndex: 1 }, pt)
  // 允许点击底部 X 轴日期标签区
  const chartH = trendChart.getHeight()
  const inLabelStrip = offsetY >= 268 && offsetY <= chartH - 4 && offsetX >= 40 && offsetX <= trendChart.getWidth() - 12
  if (!inTop && !inBot && !inLabelStrip) return ''
  const coord = trendChart.convertFromPixel({ seriesIndex: 2 }, [offsetX, Math.min(offsetY, 248)])
  const idx = Array.isArray(coord) ? Math.round(coord[0]) : -1
  if (idx < 0 || idx >= trendList.value.length) return ''
  return trendList.value[idx]?.date || ''
}

function renderTrendChart() {
  if (!trendChartEl.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendChartEl.value)
    const zr = trendChart.getZr()
    zr.on('click', (params) => {
      const target = resolveTrendDateFromPixel(params.offsetX, params.offsetY)
      if (target) selectDate(target)
    })
    zr.on('mousemove', (params) => {
      const target = resolveTrendDateFromPixel(params.offsetX, params.offsetY)
      zr.setCursorStyle(target ? 'pointer' : 'default')
    })
  }
  const opt = buildTrendOption()
  if (opt) {
    trendChart.setOption(opt, true)
  } else {
    trendChart.clear()
  }
}

watch([trendList, selectedDate], () => {
  nextTick(renderTrendChart)
}, { deep: true })

function onNewsRefresh() {
  selectedDate.value = getLatestDate()
  fetchAnchoredTrend(trendDays.value)
  onDateChange()
}

onMounted(() => {
  fetchData()
  fetchAnchoredTrend(trendDays.value)
  window.addEventListener('news-refresh', onNewsRefresh)
  nextTick(() => {
    renderTrendChart()
    if (trendChartEl.value && typeof ResizeObserver !== 'undefined') {
      trendResizeObserver = new ResizeObserver(() => trendChart?.resize())
      trendResizeObserver.observe(trendChartEl.value)
    }
    if (typeof MutationObserver !== 'undefined') {
      themeObserver = new MutationObserver(() => renderTrendChart())
      themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme'] })
    }
  })
})

onUnmounted(() => {
  window.removeEventListener('news-refresh', onNewsRefresh)
  trendResizeObserver?.disconnect()
  themeObserver?.disconnect()
  trendChart?.dispose()
  trendChart = null
})
</script>

<style scoped>
.news-cloud-page {
  padding: 16px 24px 28px;
  min-height: 100vh;
  background: var(--nc-bg);
  color: var(--nc-text);
  font-family: var(--font-family-sans);
  font-size: 14px;
  line-height: 1.5;
}
.num { font-variant-numeric: tabular-nums; }

/* 页头 */
.nc-page-header { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 14px; flex-wrap: wrap; }
.nc-page-title { margin: 0; font-size: 20px; font-weight: 600; letter-spacing: -0.01em; }
.nc-page-sub { font-size: 12px; color: var(--nc-muted); margin: 3px 0 0; }
.nc-header-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.nc-flag { font-size: 12px; color: var(--nc-muted); border: 1px solid var(--nc-border); border-radius: 6px; padding: 4px 10px; background: var(--nc-panel); }
.nc-date-picker { width: 136px; }
.nc-btn { height: 30px; padding: 0 12px; border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel); color: var(--nc-text); display: inline-flex; align-items: center; gap: 5px; font-family: inherit; font-size: 12px; cursor: pointer; transition: background .15s, border-color .15s, color .15s; white-space: nowrap; }
.nc-btn-sm { height: 28px; padding: 0 10px; font-size: 12px; }
.nc-btn:hover:not(:disabled) { background: var(--nc-hover); }
.nc-btn:disabled { opacity: .6; cursor: not-allowed; }
.nc-btn.active, .nc-btn.primary { background: var(--nc-link-bg); border-color: var(--nc-link); color: var(--nc-link); font-weight: 600; }
.nc-spin { animation: nc-rotate 1s linear infinite; }
@keyframes nc-rotate { from { transform: rotate(0); } to { transform: rotate(360deg); } }

.nc-segmented { display: inline-flex; border: 1px solid var(--nc-border); border-radius: 6px; overflow: hidden; background: var(--nc-panel); }
.nc-segmented button { height: 28px; padding: 0 10px; border: none; border-right: 1px solid var(--nc-border); background: transparent; color: var(--nc-muted); font-family: inherit; font-size: 12px; cursor: pointer; transition: background .15s, color .15s; white-space: nowrap; }
.nc-segmented button:last-child { border-right: none; }
.nc-segmented button:hover { background: var(--nc-hover); color: var(--nc-text); }
.nc-segmented button.active { background: var(--nc-link-bg); color: var(--nc-link); font-weight: 600; }

/* KPI */
.nc-kpi-row { display: grid; grid-template-columns: 1.45fr repeat(3, 1fr); gap: 12px; margin-bottom: 14px; }
.nc-kpi { border: 1px solid var(--nc-border); border-radius: 10px; background: var(--nc-panel); padding: 13px 16px; box-shadow: var(--nc-shadow); text-align: left; color: inherit; font-family: inherit; }
.nc-kpi-action { cursor: pointer; transition: border-color .16s, box-shadow .16s, transform .16s; }
.nc-kpi-action:hover { border-color: var(--nc-link); transform: translateY(-1px); }
.nc-kpi-action.active { border-color: var(--nc-link); box-shadow: 0 0 0 1px var(--nc-link), var(--nc-shadow); }
.nc-kpi-action.kpi-rise:hover, .nc-kpi-action.kpi-rise.active { border-color: var(--nc-rise); box-shadow: 0 0 0 1px var(--nc-rise), var(--nc-shadow); }
.nc-kpi-action.kpi-fall:hover, .nc-kpi-action.kpi-fall.active { border-color: var(--nc-fall); box-shadow: 0 0 0 1px var(--nc-fall), var(--nc-shadow); }
.nc-kpi-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.nc-kpi-hint { font-size: 12px; color: var(--nc-sub); opacity: .85; white-space: nowrap; flex: 0 0 auto; }
.nc-kpi-label { font-size: 12px; color: var(--nc-muted); white-space: nowrap; }
.nc-kpi-value { font-size: 26px; font-weight: 700; line-height: 1.2; margin-top: 3px; }
.nc-kpi-denom { font-size: 13px; color: var(--nc-muted); font-weight: 400; }
.nc-kpi-foot { font-size: 12px; color: var(--nc-sub); margin-top: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rise { color: var(--nc-rise); }
.fall { color: var(--nc-fall); }
.nc-sentiment-bar { display: flex; height: 8px; border-radius: 999px; overflow: hidden; margin-top: 9px; background: var(--nc-panel-2); }
.nc-sentiment-bar i { display: block; height: 100%; transition: width .25s ease; }
.nc-sentiment-bar .s-pos { background: var(--nc-rise); }
.nc-sentiment-bar .s-neu { background: var(--nc-wc-neutral-bg); }
.nc-sentiment-bar .s-neg { background: var(--nc-fall); }
.nc-sentiment-legend { display: flex; gap: 14px; margin-top: 7px; font-size: 12px; color: var(--nc-muted); flex-wrap: wrap; }
.nc-sentiment-legend span { display: inline-flex; align-items: center; gap: 5px; }
.dot-pos, .dot-neu, .dot-neg { width: 7px; height: 7px; border-radius: 2px; display: inline-block; flex: 0 0 auto; }
.dot-pos { background: var(--nc-rise); }
.dot-neu { background: var(--nc-wc-neutral-bg); }
.dot-neg { background: var(--nc-fall); }

/* 网格与卡片 */
.nc-main-grid { display: grid; grid-template-columns: minmax(0, 1.58fr) minmax(350px, 1fr); gap: 12px; align-items: stretch; }
.nc-bottom-grid { display: grid; grid-template-columns: minmax(0, 1.32fr) minmax(360px, 1fr); gap: 12px; margin-top: 12px; align-items: stretch; }
.nc-card { border: 1px solid var(--nc-border); border-radius: 10px; background: var(--nc-panel); box-shadow: var(--nc-shadow); overflow: hidden; display: flex; flex-direction: column; min-width: 0; }
.nc-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 11px 15px; border-bottom: 1px solid var(--nc-border); flex-wrap: wrap; }
.nc-card-title { font-size: 14px; font-weight: 600; }
.nc-card-meta { font-size: 12px; color: var(--nc-sub); margin-top: 2px; }
.nc-card-tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.nc-card-body { padding: 12px 15px; flex: 1; display: flex; flex-direction: column; min-height: 0; }
.nc-rank-body { padding: 6px 10px 10px; }

.nc-search-box { position: relative; }
.nc-search-box input { height: 28px; width: 140px; padding: 0 24px 0 9px; border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel-2); color: var(--nc-text); font-family: inherit; font-size: 12px; outline: none; transition: border-color .15s, width .15s; }
.nc-search-box input:focus { border-color: var(--nc-link); width: 164px; }
.nc-search-box .nc-clear { position: absolute; right: 2px; top: 1px; width: 22px; height: 26px; border: none; background: transparent; color: var(--nc-sub); cursor: pointer; display: none; }
.nc-search-box.has-value .nc-clear { display: block; }

/* 词云 */
.nc-wc-card-body { justify-content: space-between; }
.nc-wordcloud-box {
  position: relative;
  width: 100%;
  min-height: 330px;
  max-height: 520px;
  background: var(--nc-wc-canvas, var(--nc-panel-2));
  border: 1px solid var(--nc-border-soft);
  border-radius: 8px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.nc-wc-svg { width: 100%; height: 100%; display: block; }
.nc-wc-measure { position: absolute; width: 1px; height: 1px; visibility: hidden; pointer-events: none; }
.nc-wc-word { cursor: pointer; transition: opacity .16s ease; }
.nc-wc-pill { fill: transparent; transition: fill .16s ease; }
.nc-wc-word text { fill: var(--nc-wc-3); transition: fill .15s ease; user-select: none; }
.nc-wc-word.tone-tier-1 text { fill: var(--nc-wc-1); }
.nc-wc-word.tone-tier-2 text { fill: var(--nc-wc-2); }
.nc-wc-word.tone-tier-3 text { fill: var(--nc-wc-3); }
.nc-wc-word.tone-tier-4 text { fill: var(--nc-wc-4); }
.nc-wc-word.tone-positive text { fill: var(--nc-wc-positive); }
.nc-wc-word.tone-negative text { fill: var(--nc-wc-negative); }
.nc-wc-word.tone-neutral text { fill: var(--nc-wc-4); }
.nc-wc-word.dim { opacity: 0.24; }
.nc-wc-word.hovered, .nc-wc-word:hover, .nc-wc-word:focus-visible, .nc-wc-word.hit { opacity: 1; outline: none; }
.nc-wc-word.hovered .nc-wc-pill, .nc-wc-word:hover .nc-wc-pill, .nc-wc-word.hit .nc-wc-pill { fill: var(--nc-wc-pill); }
.nc-wc-word.hovered text, .nc-wc-word:hover text, .nc-wc-word:focus-visible text, .nc-wc-word.hit text { fill: var(--nc-wc-hit); }
.nc-wc-word.hit text { text-decoration: underline; text-underline-offset: 3px; }
.nc-wc-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--nc-muted); font-size: 13px; pointer-events: none; }
.nc-wc-legend { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 9px 2px 0; font-size: 12px; color: var(--nc-sub); flex-wrap: wrap; }
.nc-scale { display: inline-flex; align-items: center; gap: 5px; }
.nc-scale i { width: 10px; height: 8px; border-radius: 2px; display: inline-block; margin-left: 4px; }
.nc-scale i:first-child { margin-left: 0; }
.sw-t4 { background: var(--nc-wc-4); }
.sw-t3 { background: var(--nc-wc-3); }
.sw-t2 { background: var(--nc-wc-2); }
.sw-t1 { background: var(--nc-wc-1); }

/* TOP20 热词榜 */
.nc-rank-scroll { flex: 1; min-height: 360px; max-height: 500px; overflow-y: auto; }
.nc-rank-table { width: 100%; border-collapse: collapse; table-layout: fixed; }
.nc-rank-table th { position: sticky; top: 0; z-index: 1; background: var(--nc-panel); font-size: 12px; font-weight: 500; color: var(--nc-sub); text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--nc-border); }
.nc-rank-table td { font-size: 12px; padding: 6px 8px; border-bottom: 1px solid var(--nc-border-soft); vertical-align: middle; }
.nc-rank-table tbody tr { cursor: pointer; transition: background .12s; }
.nc-rank-table tbody tr:hover, .nc-rank-table tbody tr.hovered, .nc-rank-table tbody tr.active { background: var(--nc-hover); }
.nc-rank-table .c-rank { width: 38px; color: var(--nc-sub); }
.nc-rank-table .c-word { width: 30%; }
.nc-rank-table .c-val { width: 48px; text-align: right; font-weight: 600; }
.nc-rank-badge { display: inline-flex; align-items: center; justify-content: center; min-width: 22px; height: 18px; border-radius: 4px; font-size: 12px; }
.nc-rank-badge.top { background: var(--nc-link-bg); color: var(--nc-link); font-weight: 700; }
.nc-rank-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: inline-block; max-width: 100%; vertical-align: middle; }
.nc-rank-bars { display: flex; flex-direction: column; gap: 3px; }
.nc-rank-bar { height: 5px; border-radius: 999px; background: var(--nc-panel-2); overflow: hidden; }
.nc-rank-bar i { display: block; height: 100%; background: var(--nc-link); border-radius: 999px; transition: background .15s; }
.nc-rank-table tbody tr:hover .nc-rank-bar i,
.nc-rank-table tbody tr.hovered .nc-rank-bar i,
.nc-rank-table tbody tr.active .nc-rank-bar i { background: var(--nc-warn); }
.nc-rank-sent-bar { display: flex; height: 4px; border-radius: 999px; overflow: hidden; background: var(--nc-panel-2); }
.nc-rank-sent-bar i { display: block; height: 100%; }
.nc-rank-sent-bar .s-pos { background: var(--nc-rise); }
.nc-rank-sent-bar .s-neu { background: var(--nc-wc-neutral-bg); }
.nc-rank-sent-bar .s-neg { background: var(--nc-fall); }
.nc-rank-sent-bar .s-empty { background: var(--nc-border-soft); }

/* 趋势 */
.nc-trend-wrap { position: relative; width: 100%; height: 314px; }
.nc-trend-chart { width: 100%; height: 100%; }
.nc-trend-note { font-size: 12px; color: var(--nc-sub); padding: 6px 2px 0; line-height: 1.5; }

/* 新闻列表 */
.nc-news-list { max-height: 342px; overflow-y: auto; flex: 1; }
.nc-news-row { padding: 9px 0; border-bottom: 1px solid var(--nc-border-soft); }
.nc-news-row:last-child { border-bottom: none; }
.nc-news-top { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--nc-sub); margin-bottom: 4px; flex-wrap: wrap; }
.nc-news-src { color: var(--nc-muted); }
.nc-news-title { width: 100%; padding: 0; border: none; background: transparent; font-family: inherit; text-align: left; font-size: 13px; line-height: 1.5; color: var(--nc-text); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; text-decoration: none; cursor: pointer; }
.nc-news-title:hover { color: var(--nc-link); }
.nc-news-title:focus-visible { outline: 1px solid var(--nc-link); outline-offset: 2px; }
.nc-news-score { font-size: 12px; padding: 1px 6px; border-radius: 4px; background: var(--nc-panel-2); color: var(--nc-muted); }
.nc-news-score.positive { color: var(--nc-rise); }
.nc-news-score.negative { color: var(--nc-fall); }
.nc-news-link { font-size: 12px; color: var(--nc-link); text-decoration: none; margin-left: auto; }
.nc-news-link:hover { text-decoration: underline; }
.nc-empty { text-align: center; padding: 28px 12px; color: var(--nc-muted); font-size: 12px; }

/* 新闻全文详情 */
.nc-detail-dialog :deep(.el-dialog) { background: var(--nc-panel); border: 1px solid var(--nc-border); color: var(--nc-text); }
.nc-detail-dialog :deep(.el-dialog__header) { padding: 0; margin-right: 0; }
.nc-detail-dialog :deep(.el-dialog__body) { padding: 14px 18px 6px; max-height: 62vh; overflow-y: auto; }
.nc-detail-dialog :deep(.el-dialog__footer) { padding: 10px 18px; border-top: 1px solid var(--nc-border); }
.nc-detail-meta { margin-bottom: 10px; }
.nc-detail-title { font-size: 15px; font-weight: 600; line-height: 1.55; color: var(--nc-text); word-break: break-word; }
.nc-detail-content { margin-top: 10px; font-size: 13px; line-height: 1.75; color: var(--nc-text); white-space: pre-wrap; word-break: break-word; }
.nc-detail-empty { color: var(--nc-muted); font-size: 12px; }
.nc-detail-url { margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--nc-border-soft); font-size: 12px; display: flex; align-items: flex-start; gap: 8px; }
.nc-detail-url-label { color: var(--nc-sub); flex: 0 0 auto; }
.nc-detail-url-link { color: var(--nc-link); text-decoration: none; word-break: break-all; }
.nc-detail-url-link:hover { text-decoration: underline; }
.nc-detail-url-none { color: var(--nc-muted); }
.nc-detail-jump { text-decoration: none; }
.nc-detail-dialog .nc-modal-foot { gap: 8px; }

/* 抽屉 */
.nc-drawer :deep(.el-drawer) { background: var(--nc-panel); border-left: 1px solid var(--nc-border); color: var(--nc-text); }
.nc-drawer :deep(.el-drawer__header) { margin-bottom: 0; padding: 0; }
.nc-drawer :deep(.el-drawer__body) { padding: 0; display: flex; flex-direction: column; overflow: hidden; }
.nc-drawer-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 14px 18px; border-bottom: 1px solid var(--nc-border); }
.nc-drawer-title { font-size: 16px; font-weight: 600; }
.nc-drawer-sub { font-size: 12px; color: var(--nc-muted); margin-top: 4px; }
.nc-drawer-close { border: none; background: transparent; color: var(--nc-muted); font-size: 18px; line-height: 1; padding: 2px 6px; cursor: pointer; }
.nc-drawer-close:hover { color: var(--nc-text); }
.nc-drawer-tools { display: flex; align-items: center; gap: 8px; padding: 10px 18px; border-bottom: 1px solid var(--nc-border); flex-wrap: wrap; }
.nc-drawer-list { flex: 1; overflow-y: auto; padding: 8px 18px 20px; }
.nc-drawer-summary { font-size: 12px; color: var(--nc-muted); margin-top: 4px; line-height: 1.5; }
mark { background: var(--nc-mark); color: inherit; border-radius: 2px; padding: 0 1px; }
.nc-s-tag { display: inline-block; font-size: 12px; line-height: 1.3; padding: 1px 6px; border-radius: 4px; border: 1px solid var(--nc-border); color: var(--nc-muted); flex: 0 0 auto; }
.nc-s-tag.positive { color: var(--nc-rise); border-color: var(--nc-rise); }
.nc-s-tag.negative { color: var(--nc-fall); border-color: var(--nc-fall); }

/* 弹窗通用样式 */
.nc-modal-head { display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; border-bottom: 1px solid var(--nc-border); font-weight: 600; }
.nc-modal-foot { display: flex; justify-content: flex-end; gap: 8px; }

@media (max-width: 1200px) {
  .nc-kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .nc-main-grid, .nc-bottom-grid { grid-template-columns: 1fr; }
  .nc-rank-scroll { max-height: 420px; }
}
@media (max-width: 768px) {
  .news-cloud-page { padding: 12px; }
  .nc-wordcloud-box { min-height: 260px; }
}
</style>
