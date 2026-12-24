<template>
  <div class="news-cloud-page">
    <!-- 页头 -->
    <header class="nc-page-header">
      <div class="nc-title-group">
        <h1 class="nc-page-title">新闻词云与舆情速览</h1>
        <p class="nc-page-sub">
          多源财经新闻热词聚类与情绪证据链 · 有效热词 {{ validKeywords.length }} 个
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
        <button
          type="button"
          class="nc-btn"
          :class="{ active: colorMode === 'ai' }"
          @click="switchColorMode('ai')"
        >
          AI 语境判读 · VIP2
        </button>
        <button type="button" class="nc-btn" :disabled="fetching" @click="fetchData">
          <el-icon :class="{ 'nc-spin': fetching }"><Refresh /></el-icon>
          <span>刷新</span>
        </button>
      </div>
    </header>

    <!-- KPI 概览 -->
    <div class="nc-kpi-row">
      <section class="nc-kpi" title="参考值 = 50 + (积极占比 - 消极占比) × 0.8 + 中性占比 × 0.1，仅按当日真实情绪占比换算">
        <div class="nc-kpi-label">舆情情绪结构</div>
        <div class="nc-kpi-value num">{{ sentimentIndex }}<span class="nc-kpi-denom"> / 100</span></div>
        <div class="nc-sentiment-bar">
          <i class="s-pos" :style="{ width: `${positivePct}%` }"></i>
          <i class="s-neu" :style="{ width: `${neutralPct}%` }"></i>
          <i class="s-neg" :style="{ width: `${negativePct}%` }"></i>
        </div>
        <div class="nc-sentiment-legend">
          <span><i class="dot-pos"></i>积极 {{ fmtPct(positivePct) }}</span>
          <span><i class="dot-neu"></i>中性 {{ fmtPct(neutralPct) }}</span>
          <span><i class="dot-neg"></i>消极 {{ fmtPct(negativePct) }}</span>
        </div>
      </section>
      <section class="nc-kpi">
        <div class="nc-kpi-label">当日新闻总数</div>
        <div class="nc-kpi-value num">{{ totalCount }}</div>
        <div class="nc-kpi-foot">来源：多源财经媒体 · 去重后</div>
      </section>
      <section class="nc-kpi">
        <div class="nc-kpi-label">积极新闻</div>
        <div class="nc-kpi-value num rise">{{ overview.positiveCount || 0 }}</div>
        <div class="nc-kpi-foot">占比 {{ fmtPct(positivePct) }}</div>
      </section>
      <section class="nc-kpi">
        <div class="nc-kpi-label">消极新闻</div>
        <div class="nc-kpi-value num fall">{{ overview.negativeCount || 0 }}</div>
        <div class="nc-kpi-foot">占比 {{ fmtPct(negativePct) }}</div>
      </section>
    </div>

    <!-- 主网格：词云 + TOP20 热词榜 -->
    <div class="nc-main-grid">
      <section class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">新闻热词云图</div>
            <div class="nc-card-meta">
              {{ colorMode === 'ai'
                ? '字号 = 词频 · 颜色 = AI 情绪（未覆盖词中性）'
                : '字号 = 词频 · 颜色 = 频次档位（无随机色、不暗示情绪）' }}
            </div>
          </div>
          <div class="nc-card-tools">
            <div class="nc-segmented" role="group" aria-label="着色方式">
              <button type="button" :class="{ active: colorMode === 'freq' }" @click="switchColorMode('freq')">按频次</button>
              <button type="button" :class="{ active: colorMode === 'ai' }" @click="switchColorMode('ai')">按 AI 情绪</button>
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
        <div class="nc-card-body">
          <div class="nc-wordcloud-box">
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
            >
              <g
                v-for="node in wordcloudNodes"
                :key="node.name"
                class="nc-wc-word"
                :class="[`tone-${node.tone}`, { dim: node.dim, hit: node.hit }]"
                role="button"
                tabindex="0"
                @click="openDrawer(node.name)"
                @keydown.enter="openDrawer(node.name)"
              >
                <title>{{ node.name }} · {{ node.value }} 次</title>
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
            <span>已过滤 {{ hiddenNoise }} 个噪声词（纯数字/百分比/通用词） · 实际展示 {{ wordcloudNodes.length }} 个</span>
            <span v-if="colorMode === 'ai'" class="nc-scale">
              <i class="dot-pos"></i>积极
              <i class="dot-neu"></i>中性
              <i class="dot-neg"></i>消极
            </span>
            <span v-else class="nc-scale">
              <span>低频</span>
              <i class="sw-low"></i><i class="sw-mid"></i><i class="sw-high"></i>
              <span>高频</span>
            </span>
          </div>
        </div>
      </section>

      <section class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">TOP 20 热词榜</div>
            <div class="nc-card-meta">点击任意词查看关联新闻证据</div>
          </div>
          <span class="nc-card-meta num">共 {{ validKeywords.length }} 个有效热词</span>
        </div>
        <div class="nc-card-body nc-rank-body">
          <div class="nc-rank-scroll">
            <table class="nc-rank-table">
              <thead>
                <tr>
                  <th class="c-rank">#</th>
                  <th class="c-word">热词</th>
                  <th class="c-val">频次</th>
                  <th class="c-bar">占比</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="(item, idx) in rankRows"
                  :key="item.name"
                  :class="{ active: selectedWord === item.name }"
                  @click="openDrawer(item.name)"
                >
                  <td class="c-rank num">{{ String(idx + 1).padStart(2, '0') }}</td>
                  <td class="c-word"><span class="nc-rank-name" :title="item.name">{{ item.name }}</span></td>
                  <td class="c-val num">{{ item.value }}</td>
                  <td class="c-bar">
                    <div class="nc-rank-bar"><i :style="{ width: `${rankBarPct(item.value)}%` }"></i></div>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="rankRows.length === 0" class="nc-empty">暂无热词</div>
          </div>
        </div>
      </section>
    </div>

    <!-- 底部网格：情绪结构趋势 + 消极新闻 -->
    <div class="nc-bottom-grid">
      <section class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">情绪结构趋势（近 7 日）</div>
            <div class="nc-card-meta">按积极率 / 消极率对比，柱高为当日新闻总量</div>
          </div>
          <span class="nc-card-meta">点击日期查看当日</span>
        </div>
        <div class="nc-card-body">
          <div class="nc-trend-box">
            <svg
              class="nc-trend-svg"
              viewBox="0 0 900 250"
              preserveAspectRatio="xMidYMid meet"
              role="img"
              aria-label="近 7 日情绪结构趋势"
            >
              <g v-for="g in trendGeometry.gridLines" :key="`grid-${g.pct}`">
                <line :x1="42" :y1="g.y1" :x2="878" :y2="g.y2" class="nc-grid-line" />
                <text :x="g.labelX" :y="g.labelY" text-anchor="end" class="nc-axis-label">{{ g.pct }}%</text>
              </g>
              <g
                v-for="bar in trendGeometry.bars"
                :key="`bar-${bar.date}`"
                class="nc-trend-hit"
                @click="selectDate(bar.date)"
              >
                <title>{{ bar.date }} · {{ bar.totalCount }} 条新闻（点击查看当日）</title>
                <rect :x="bar.x" :y="bar.y" :width="bar.width" :height="bar.height" rx="3" class="nc-trend-bar" />
                <text :x="bar.labelX" :y="bar.labelY" text-anchor="middle" class="nc-axis-label">
                  {{ bar.label }}
                </text>
              </g>
              <path
                v-for="line in trendGeometry.lines"
                :key="line.key"
                :d="line.path"
                class="nc-trend-line"
                :class="line.cls"
              />
              <circle
                v-for="(point, idx) in trendGeometry.points"
                :key="`pt-${idx}`"
                :cx="point.cx"
                :cy="point.cy"
                r="3"
                class="nc-trend-dot"
                :class="point.cls"
              />
            </svg>
          </div>
          <div class="nc-trend-note">{{ trendGeometry.note }}</div>
        </div>
      </section>

      <section class="nc-card">
        <div class="nc-card-head">
          <div>
            <div class="nc-card-title">{{ newsMode === 'neg' ? '消极情绪新闻 · TOP 10' : '最新新闻 · TOP 10' }}</div>
            <div class="nc-card-meta">
              {{ newsMode === 'neg' ? '按真实情绪分排序（点击标题看系统内全文，可回溯原文）' : `当日共 ${newsList.length} 条，按发布时间倒序 · 点击标题看系统内全文` }}
            </div>
          </div>
          <div class="nc-segmented" role="group" aria-label="新闻列表模式">
            <button type="button" :class="{ active: newsMode === 'neg' }" @click="newsMode = 'neg'">消极 TOP10</button>
            <button type="button" :class="{ active: newsMode === 'all' }" @click="newsMode = 'all'">最新新闻</button>
          </div>
        </div>
        <div class="nc-card-body">
          <div class="nc-news-list">
            <div v-for="(item, idx) in displayNews" :key="`${item.title}-${idx}`" class="nc-news-row">
              <div class="nc-news-top">
                <span>{{ item.source || '--' }}</span>
                <span class="num">{{ fmtShortTime(item.publishTime) }}</span>
                <span class="nc-news-score num">{{ fmtScore(item.sentimentScore) }}</span>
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
      size="560px"
      append-to-body
      :show-close="false"
      class="nc-drawer"
      @closed="selectedWord = ''"
    >
      <template #header>
        <div class="nc-drawer-head">
          <div>
            <div class="nc-drawer-title">热词证据 · {{ selectedWord }}</div>
            <div class="nc-drawer-sub">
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
            <span class="num">{{ fmtScore(item.sentimentScore) }}</span>
            <span>{{ item.source || '--' }}</span>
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

    <!-- AI 语境判读权益说明 -->
    <el-dialog
      v-model="aiModalVisible"
      width="460px"
      append-to-body
      :show-close="false"
      class="nc-ai-dialog"
      @close="onAiModalClose"
    >
      <template #header>
        <div class="nc-modal-head">
          <span>AI 语境判读 · VIP2 权益</span>
          <button type="button" class="nc-drawer-close" aria-label="关闭" @click="aiModalVisible = false">×</button>
        </div>
      </template>
      <div class="nc-modal-body">
        词云默认按<strong>真实词频</strong>着色，不随机赋色、不用颜色暗示情绪。AI 语境判读仅在开通 VIP2 后可用：
        <ul>
          <li>仅对 Top 40 个<strong>有效热词</strong>（已过滤纯数字/百分比）做语境情绪判读，其余词保持中性色。</li>
          <li>上下文改为「每个热词取 1~2 条含该词的真实新闻标题」，不再随机抽样。</li>
          <li>受 VIP2、6 次/分钟与每日配额保护；结果按词集合校验后缓存，不重复消耗额度。</li>
          <li>如需完整研报（核心事件、产业趋势、风险提示），请前往
            <router-link :to="{ name: 'NewsAnalysis' }" class="nc-inline-link" @click="aiModalVisible = false">AI 新闻分析</router-link>。
          </li>
        </ul>
        普通用户无需 AI 也可完整使用：热词榜、关联新闻证据、情绪筛选与原文回溯均不设 VIP 门槛。
      </div>
      <template #footer>
        <div class="nc-modal-foot">
          <button
            v-if="aiEligible && !Object.keys(aiMap).length"
            type="button"
            class="nc-btn primary"
            :disabled="aiRefining"
            @click="startAiRefine"
          >{{ aiRefining ? '判读中...' : '开始 AI 判读' }}</button>
          <button type="button" class="nc-btn primary" @click="aiModalVisible = false">知道了</button>
        </div>
      </template>
    </el-dialog>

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
          <span class="num">{{ fmtScore(detailNews.sentimentScore) }}</span>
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
import { ref, computed, onMounted, onUnmounted, shallowRef, watchPostEffect } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { getNewsOverview, getNewsList, getAiKeywordsRefine } from '@/api/news'
import { isRequestCanceled } from '@/utils/request'
import { getLatestDate } from '@/utils/dateDefaults'
import { useUserStore } from '@/stores/user'
import {
  filterValidKeywords,
  computeSentimentIndex,
  getWordCloudTerms,
  layoutWordCloud,
  buildTrendGeometry,
  highlightParts
} from '@/utils/newsCloud'

const userStore = useUserStore()
// 与后端 VipService.calculate_effective_vip_level 对齐：管理员全局豁免
const aiEligible = computed(() =>
  !!userStore.userInfo?.is_admin || Number(userStore.userInfo?.vip_level || 0) >= 2
)

const overview = ref({})
const newsList = ref([])
const selectedDate = ref(getLatestDate())
const fetching = ref(false)

const topN = ref(100)
const topNOptions = [60, 100, 150]
const colorMode = ref('freq')
const keyword = ref('')
const aiMap = ref({})
const aiRefining = ref(false)
const aiModalVisible = ref(false)
const aiModalFromToggle = ref(false)

const newsMode = ref('neg')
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

const wordcloudMeasure = ref(null)
const wordcloudHeight = computed(() => ({ 60: 360, 100: 480, 150: 600 })[topN.value])
const wordcloudTerms = computed(() => getWordCloudTerms(validKeywords.value, topN.value))
const wordcloudBounds = shallowRef(new Map())
watchPostEffect(() => {
  const terms = wordcloudTerms.value
  const bounds = new Map()
  wordcloudMeasure.value?.querySelectorAll('text').forEach((textNode, index) => {
    const box = textNode.getBBox()
    if (box.width > 0 && box.height > 0) bounds.set(terms[index].name, box)
  })
  wordcloudBounds.value = bounds
})

const wordcloud = computed(() => layoutWordCloud(validKeywords.value, {
  topN: topN.value,
  height: wordcloudHeight.value,
  boundsByWord: wordcloudBounds.value,
  keyword: keyword.value,
  aiMap: aiMap.value,
  colorMode: colorMode.value
}))
const wordcloudNodes = computed(() => wordcloud.value.nodes)
const rankRows = computed(() => validKeywords.value.slice(0, 20))
const rankMax = computed(() => rankRows.value.length ? rankRows.value[0].value : 1)
const rankBarPct = (value) => ((value / Math.max(1, rankMax.value)) * 100).toFixed(1)
const trendGeometry = computed(() => buildTrendGeometry(overview.value.trend || []))

const displayNews = computed(() => {
  if (newsMode.value === 'neg') return overview.value.topNegative || []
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

function switchColorMode(mode) {
  if (mode === 'freq') {
    colorMode.value = 'freq'
    return
  }
  if (!Object.keys(aiMap.value).length) {
    aiModalFromToggle.value = true
    aiModalVisible.value = true
    return
  }
  colorMode.value = 'ai'
}

function onAiModalClose() {
  if (aiModalFromToggle.value && !Object.keys(aiMap.value).length) {
    colorMode.value = 'freq'
  }
  aiModalFromToggle.value = false
}

async function startAiRefine() {
  if (aiRefining.value) return
  aiRefining.value = true
  try {
    const res = await getAiKeywordsRefine({ trade_date: selectedDate.value })
    if (res.success && res.data && Object.keys(res.data).length) {
      aiMap.value = res.data
      colorMode.value = 'ai'
      aiModalVisible.value = false
      aiModalFromToggle.value = false
      ElMessage.success(`已完成 ${Object.keys(res.data).length} 个热词的语境判读`)
    } else {
      ElMessage.warning(res.message || 'AI 判读暂不可用')
    }
  } catch (err) {
    ElMessage.warning(err?.response?.data?.detail || err?.message || 'AI 判读暂不可用，请检查 VIP2 权益或稍后重试')
  } finally {
    aiRefining.value = false
  }
}

function onDateChange() {
  aiMap.value = {}
  colorMode.value = 'freq'
  selectedWord.value = ''
  drawerVisible.value = false
  fetchData()
}

function selectDate(date) {
  if (!date || date === selectedDate.value) return
  selectedDate.value = date
  onDateChange()
}

async function fetchData() {
  fetching.value = true
  try {
    const params = { trade_date: selectedDate.value }
    const [ovRes, listRes] = await Promise.allSettled([
      getNewsOverview(params),
      getNewsList(params)
    ])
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
    if (isRequestCanceled(err)) return
    ElMessage.warning('获取新闻数据失败')
  } finally {
    fetching.value = false
  }
}

function onNewsRefresh() {
  selectedDate.value = getLatestDate()
  onDateChange()
}

onMounted(() => {
  fetchData()
  window.addEventListener('news-refresh', onNewsRefresh)
})

onUnmounted(() => {
  window.removeEventListener('news-refresh', onNewsRefresh)
})
</script>

<style scoped>
.news-cloud-page {
  padding: 16px 24px 24px;
  min-height: 100vh;
  background: var(--nc-bg);
  color: var(--nc-text);
  font-family: 'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif;
  font-size: 14px;
  line-height: 1.5;
}
.num { font-variant-numeric: tabular-nums; }

/* 页头 */
.nc-page-header { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 12px; flex-wrap: wrap; }
.nc-page-title { margin: 0; font-size: 20px; font-weight: 600; }
.nc-page-sub { font-size: 12px; color: var(--nc-muted); margin: 3px 0 0; }
.nc-header-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.nc-flag { font-size: 12px; color: var(--nc-muted); border: 1px solid var(--nc-border); border-radius: 4px; padding: 4px 9px; background: var(--nc-panel); }
.nc-date-picker { width: 136px; }
.nc-btn { height: 30px; padding: 0 12px; border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel); color: var(--nc-text); display: inline-flex; align-items: center; gap: 5px; }
.nc-btn:hover:not(:disabled) { background: var(--nc-hover); }
.nc-btn:disabled { opacity: .6; cursor: not-allowed; }
.nc-btn.active, .nc-btn.primary { background: var(--nc-link-bg); border-color: var(--nc-link); color: var(--nc-link); font-weight: 600; }
.nc-spin { animation: nc-rotate 1s linear infinite; }
@keyframes nc-rotate { from { transform: rotate(0); } to { transform: rotate(360deg); } }

.nc-segmented { display: inline-flex; border: 1px solid var(--nc-border); border-radius: 6px; overflow: hidden; }
.nc-segmented button { height: 30px; padding: 0 11px; border: none; border-right: 1px solid var(--nc-border); background: var(--nc-panel); color: var(--nc-muted); font-size: 12px; }
.nc-segmented button:last-child { border-right: none; }
.nc-segmented button:hover { background: var(--nc-hover); }
.nc-segmented button.active { background: var(--nc-link-bg); color: var(--nc-link); font-weight: 600; }

/* KPI */
.nc-kpi-row { display: grid; grid-template-columns: 1.35fr repeat(3, 1fr); gap: 10px; margin-bottom: 12px; }
.nc-kpi { border: 1px solid var(--nc-border); border-radius: 8px; background: var(--nc-panel); padding: 12px 16px; box-shadow: var(--nc-shadow); }
.nc-kpi-label { font-size: 12px; color: var(--nc-muted); }
.nc-kpi-value { font-size: 24px; font-weight: 600; line-height: 1.25; margin-top: 2px; }
.nc-kpi-denom { font-size: 13px; color: var(--nc-muted); font-weight: 400; }
.nc-kpi-foot { font-size: 11px; color: var(--nc-sub); margin-top: 4px; }
.rise { color: var(--nc-rise); }
.fall { color: var(--nc-fall); }
.nc-sentiment-bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; margin-top: 9px; background: var(--nc-panel-2); }
.nc-sentiment-bar i { display: block; height: 100%; }
.nc-sentiment-bar .s-pos { background: var(--nc-rise); }
.nc-sentiment-bar .s-neu { background: var(--nc-wc-3); }
.nc-sentiment-bar .s-neg { background: var(--nc-fall); }
.nc-sentiment-legend { display: flex; gap: 14px; margin-top: 7px; font-size: 11px; color: var(--nc-muted); }
.nc-sentiment-legend span { display: inline-flex; align-items: center; gap: 5px; }
.dot-pos, .dot-neu, .dot-neg { width: 7px; height: 7px; border-radius: 2px; display: inline-block; flex: 0 0 auto; }
.dot-pos { background: var(--nc-rise); }
.dot-neu { background: var(--nc-wc-3); }
.dot-neg { background: var(--nc-fall); }

/* 网格与卡片 */
.nc-main-grid, .nc-bottom-grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(340px, 1fr); gap: 12px; align-items: start; }
.nc-bottom-grid { margin-top: 12px; }
.nc-card { border: 1px solid var(--nc-border); border-radius: 8px; background: var(--nc-panel); box-shadow: var(--nc-shadow); overflow: hidden; }
.nc-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 11px 14px; border-bottom: 1px solid var(--nc-border); flex-wrap: wrap; }
.nc-card-title { font-size: 14px; font-weight: 600; }
.nc-card-meta { font-size: 11px; color: var(--nc-sub); }
.nc-card-tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.nc-card-body { padding: 12px 14px; }
.nc-rank-body { padding: 6px 10px 10px; }

.nc-search-box { position: relative; }
.nc-search-box input { height: 30px; width: 160px; padding: 0 24px 0 9px; border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel-2); color: var(--nc-text); font-size: 12px; outline: none; }
.nc-search-box input:focus { border-color: var(--nc-link); }
.nc-search-box .nc-clear { position: absolute; right: 2px; top: 2px; width: 22px; height: 26px; border: none; background: transparent; color: var(--nc-sub); display: none; }
.nc-search-box.has-value .nc-clear { display: block; }

/* 词云 */
.nc-wordcloud-box { position: relative; height: 360px; background: var(--nc-panel-2); border: 1px solid var(--nc-border-soft); border-radius: 6px; overflow: hidden; }
.nc-wc-svg { width: 100%; height: 100%; display: block; }
.nc-wc-measure { position: absolute; width: 1px; height: 1px; visibility: hidden; pointer-events: none; }
.nc-wc-word { cursor: pointer; }
.nc-wc-word text { fill: var(--nc-wc-3); transition: fill .12s; }
.nc-wc-word.tone-high text { fill: var(--nc-wc-1); }
.nc-wc-word.tone-mid text { fill: var(--nc-wc-2); }
.nc-wc-word.tone-low text { fill: var(--nc-wc-3); }
.nc-wc-word.tone-positive text { fill: var(--nc-wc-positive); }
.nc-wc-word.tone-negative text { fill: var(--nc-wc-negative); }
.nc-wc-word.tone-neutral text { fill: var(--nc-wc-3); }
.nc-wc-word.dim text { fill: var(--nc-wc-3); }
.nc-wc-word:hover text, .nc-wc-word:focus-visible text, .nc-wc-word.hit text { fill: var(--nc-wc-hit); }
.nc-wc-word.hit text { text-decoration: underline; }
.nc-wc-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--nc-muted); font-size: 13px; }
.nc-wc-legend { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 2px 0; font-size: 11px; color: var(--nc-sub); flex-wrap: wrap; }
.nc-scale { display: inline-flex; align-items: center; gap: 5px; }
.nc-scale i { width: 9px; height: 9px; border-radius: 2px; display: inline-block; margin-left: 6px; }
.nc-scale i:first-child { margin-left: 0; }
.sw-low { background: var(--nc-wc-3); }
.sw-mid { background: var(--nc-wc-2); }
.sw-high { background: var(--nc-wc-1); }

/* TOP20 热词榜 */
.nc-rank-table { width: 100%; border-collapse: collapse; table-layout: fixed; }
.nc-rank-table th { font-size: 11px; font-weight: 500; color: var(--nc-sub); text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--nc-border); }
.nc-rank-table td { font-size: 12px; padding: 7px 8px; border-bottom: 1px solid var(--nc-border-soft); vertical-align: middle; }
.nc-rank-table tbody tr { cursor: pointer; }
.nc-rank-table tbody tr:hover, .nc-rank-table tbody tr.active { background: var(--nc-hover); }
.nc-rank-table .c-rank { width: 38px; color: var(--nc-sub); }
.nc-rank-table .c-word { width: 34%; }
.nc-rank-table .c-val { width: 58px; text-align: right; }
.nc-rank-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: inline-block; max-width: 100%; vertical-align: middle; }
.nc-rank-bar { height: 6px; border-radius: 3px; background: var(--nc-panel-2); overflow: hidden; }
.nc-rank-bar i { display: block; height: 100%; background: var(--nc-link); }
.nc-rank-table tbody tr:hover .nc-rank-bar i, .nc-rank-table tbody tr.active .nc-rank-bar i { background: var(--nc-warn); }
.nc-rank-scroll { max-height: 430px; overflow-y: auto; }

/* 趋势 */
.nc-trend-box { position: relative; height: 250px; }
.nc-trend-svg { width: 100%; height: 100%; display: block; }
.nc-grid-line { stroke: var(--nc-border); stroke-width: 1; }
.nc-axis-label { font-size: 11px; fill: var(--nc-muted); }
.nc-trend-hit { cursor: pointer; }
.nc-trend-bar { fill: var(--nc-panel-2); }
.nc-trend-hit:hover .nc-trend-bar { fill: var(--nc-hover); }
.nc-trend-line { fill: none; stroke-width: 2; }
.nc-trend-line.pos { stroke: var(--nc-rise); }
.nc-trend-line.neg { stroke: var(--nc-fall); }
.nc-trend-dot.pos { fill: var(--nc-rise); }
.nc-trend-dot.neg { fill: var(--nc-fall); }
.nc-trend-note { font-size: 11px; color: var(--nc-sub); padding: 4px 2px 0; }

/* 新闻列表 */
.nc-news-list { max-height: 288px; overflow-y: auto; }
.nc-news-row { padding: 9px 0; border-bottom: 1px solid var(--nc-border-soft); }
.nc-news-row:last-child { border-bottom: none; }
.nc-news-top { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--nc-sub); margin-bottom: 3px; flex-wrap: wrap; }
.nc-news-title { width: 100%; padding: 0; border: none; background: transparent; font-family: inherit; text-align: left; font-size: 12px; line-height: 1.5; color: var(--nc-text); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; text-decoration: none; cursor: pointer; }
.nc-news-title:hover { color: var(--nc-link); }
.nc-news-title:focus-visible { outline: 1px solid var(--nc-link); outline-offset: 2px; }
.nc-news-score { font-size: 11px; padding: 1px 5px; border-radius: 3px; background: var(--nc-panel-2); color: var(--nc-fall); }
.nc-news-link { font-size: 11px; color: var(--nc-link); text-decoration: none; margin-left: 6px; }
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
.nc-detail-url { margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--nc-border-soft); font-size: 11px; display: flex; align-items: flex-start; gap: 8px; }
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
.nc-drawer-sub { font-size: 11px; color: var(--nc-muted); margin-top: 4px; }
.nc-drawer-close { border: none; background: transparent; color: var(--nc-muted); font-size: 18px; line-height: 1; padding: 2px 6px; }
.nc-drawer-close:hover { color: var(--nc-text); }
.nc-drawer-tools { display: flex; align-items: center; gap: 8px; padding: 10px 18px; border-bottom: 1px solid var(--nc-border); flex-wrap: wrap; }
.nc-drawer-list { flex: 1; overflow-y: auto; padding: 8px 18px 20px; }
.nc-drawer-summary { font-size: 11px; color: var(--nc-muted); margin-top: 4px; line-height: 1.5; }
mark { background: var(--nc-mark); color: inherit; border-radius: 2px; padding: 0 1px; }
.nc-s-tag { display: inline-block; font-size: 10px; padding: 1px 5px; border-radius: 3px; border: 1px solid var(--nc-border); color: var(--nc-muted); }
.nc-s-tag.positive { color: var(--nc-rise); border-color: var(--nc-rise); }
.nc-s-tag.negative { color: var(--nc-fall); border-color: var(--nc-fall); }

/* 权益弹窗 */
.nc-ai-dialog :deep(.el-dialog) { background: var(--nc-panel); border: 1px solid var(--nc-border); color: var(--nc-text); }
.nc-ai-dialog :deep(.el-dialog__header) { padding: 0; margin-right: 0; }
.nc-ai-dialog :deep(.el-dialog__body) { padding: 14px 16px; }
.nc-ai-dialog :deep(.el-dialog__footer) { padding: 10px 16px; border-top: 1px solid var(--nc-border); }
.nc-modal-head { display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; border-bottom: 1px solid var(--nc-border); font-weight: 600; }
.nc-modal-body { font-size: 12px; color: var(--nc-muted); line-height: 1.7; }
.nc-modal-body strong { color: var(--nc-text); }
.nc-modal-body ul { margin: 8px 0; padding-left: 18px; }
.nc-modal-foot { display: flex; justify-content: flex-end; gap: 8px; }
.nc-inline-link { color: var(--nc-link); text-decoration: none; font-weight: 600; }
.nc-inline-link:hover { text-decoration: underline; }

@media (max-width: 1200px) {
  .nc-main-grid, .nc-bottom-grid { grid-template-columns: 1fr; }
}
@media (max-width: 768px) {
  .news-cloud-page { padding: 12px; }
  .nc-kpi-row { grid-template-columns: repeat(2, 1fr); }
}
</style>
