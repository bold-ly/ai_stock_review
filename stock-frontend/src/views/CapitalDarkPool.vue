<template>
  <div class="dark-pool-page">
    <div class="dp-wrap">
      <!-- 顶部标题与操作栏 -->
      <header class="dp-head">
        <div>
          <div class="dp-eyebrow">资金研究 / 明暗盘分析</div>
          <h1 class="dp-title">暗盘资金工作台</h1>
          <p class="dp-subtitle">按个股、行业和概念追踪明暗盘方向及资金活跃程度</p>
        </div>
        <div class="dp-actions">
          <label class="dp-datebox">
            <span>交易日</span>
            <el-select
              v-model="selectedDate"
              class="dp-date-select"
              placeholder="选择交易日"
              :disabled="!availableDates.length"
              @change="handleDateChange"
            >
              <el-option
                v-for="d in availableDates"
                :key="d.date"
                :label="d.isFinal ? d.date : `${d.date}（盘中）`"
                :value="d.date"
              />
            </el-select>
          </label>
          <button
            class="dp-btn"
            type="button"
            :disabled="refreshing"
            @click="handleManualRefresh"
          >
            <el-icon :class="{ 'is-spinning': refreshing }"><Refresh /></el-icon>
            <span>刷新快照</span>
          </button>
          <button
            class="dp-btn dp-btn-primary"
            type="button"
            :disabled="exporting || !ranking.total"
            @click="handleExport"
          >
            <el-icon><Download /></el-icon>
            <span>{{ exporting ? '导出中...' : '导出榜单' }}</span>
          </button>
        </div>
      </header>

      <!-- 口径与降级提示条 -->
      <div class="dp-notice" :class="{ 'is-degraded': overviewMeta.degraded }">
        <span class="dp-dot" />
        <span class="dp-notice-text">
          <template v-if="overviewMeta.notice">
            <strong>状态提示</strong> · {{ overviewMeta.notice }}
          </template>
          <template v-else>
            <strong>真实数据源</strong> · 接入东方财富暗盘资金榜公开接口，暗盘资金为公开行情推算的模型指标（非交易所账户资金）；缺失字段显示 —，概念板块存在重叠不作全市场加总。
          </template>
        </span>
        <a
          href="https://emrnweb.eastmoney.com/graymarket/home?appfenxiang=1"
          target="_blank"
          rel="noopener noreferrer"
          class="dp-notice-link"
        >
          参考东方财富榜单 ↗
        </a>
      </div>

      <!-- Tab 切换与快照范围状态 -->
      <div class="dp-toolbar">
        <div class="dp-tabs" role="tablist" aria-label="榜单类型">
          <button
            v-for="item in TAB_OPTIONS"
            :key="item.value"
            type="button"
            role="tab"
            class="dp-tab"
            :class="{ active: activeTab === item.value }"
            :aria-selected="activeTab === item.value"
            @click="handleTabChange(item.value)"
          >
            {{ item.label }}
          </button>
        </div>
        <div class="dp-scope">
          <span class="dp-status-dot" :class="statusDotClass" />
          <span>{{ scopeSummaryText }}</span>
        </div>
      </div>

      <!-- 错误提示（无数据或当前视图刷新失败） -->
      <div v-if="bannerErrorMsg" class="dp-error-banner">
        <span>{{ bannerErrorMsg }}</span>
        <button class="dp-btn dp-btn-small" type="button" @click="loadAll(false)">重试</button>
      </div>

      <!-- 4 张 KPI 指标卡 -->
      <section class="dp-metrics" aria-label="核心资金指标">
        <div v-for="card in metricCards" :key="card.label" class="dp-metric">
          <div class="dp-metric-label">{{ card.label }}</div>
          <div class="dp-metric-value" :class="card.tone">
            <template v-if="card.split">
              <span class="dp-pos">{{ card.left }}</span>
              <span class="dp-sep"> / </span>
              <span class="dp-neg">{{ card.right }}</span>
            </template>
            <template v-else>
              <span>{{ card.value }}</span>
              <span v-if="card.unit" class="dp-unit">{{ card.unit }}</span>
            </template>
          </div>
          <div class="dp-metric-hint">{{ card.hint }}</div>
        </div>
      </section>

      <!-- V3.0 暗盘资金分时流向面板 -->
      <section
        id="dp-intraday-panel"
        ref="intradaySectionRef"
        class="dp-panel dp-intraday"
        aria-label="暗盘资金分时流向"
      >
        <template v-if="intraday.points.length">
          <div class="dp-panel-head dp-intra-head">
            <div>
              <div class="dp-intra-title">
                <h2>暗盘资金分时流向</h2>
                <span class="dp-sample-tag" :class="collectorTagClass">
                  {{ collectorBadgeText }}
                </span>
              </div>
              <div class="dp-panel-desc">
                {{ currentTabLabel }} · {{ intraday.name || '—' }} · {{ intraday.tradeDate }} · {{ intraday.points.length }} 个真实采样点
              </div>
            </div>
            <div class="dp-intra-controls">
              <label class="dp-datebox">
                <span>标的</span>
                <el-select
                  v-model="intraday.code"
                  filterable
                  class="dp-intra-select"
                  placeholder="选择标的"
                  @change="code => chooseIntraday(code, false)"
                >
                  <el-option
                    v-for="s in intraday.symbols"
                    :key="s.code"
                    :label="activeTab === 'stock' ? `${s.name} ${s.code}` : s.name"
                    :value="s.code"
                  />
                </el-select>
              </label>
              <div class="dp-seg" role="group" aria-label="分时口径">
                <button
                  type="button"
                  :class="{ active: intraMode === 'cumulative' }"
                  @click="handleIntraModeChange('cumulative')"
                >
                  累计净额
                </button>
                <button
                  type="button"
                  :class="{ active: intraMode === 'interval' }"
                  @click="handleIntraModeChange('interval')"
                >
                  区间净额
                </button>
              </div>
            </div>
          </div>

          <div class="dp-intra-summary">
            <div class="dp-intra-stat">
              <div class="dp-intra-stat-label">
                <i class="dp-intra-swatch is-dark" />暗盘资金
              </div>
              <div class="dp-intra-value" :class="signClass(activeIntraMetrics.dark)">
                {{ formatSignedNum(activeIntraMetrics.dark, 2) }}
                <span v-if="activeIntraMetrics.dark !== null" class="dp-unit">亿</span>
              </div>
              <div class="dp-intra-note">
                {{ intraMode === 'cumulative' ? '累计' : '区间' }}净额 · {{ activeIntraMetrics.dark === null ? '首点/缺口无前值' : activeIntraPoint?.time || '—' }}
              </div>
            </div>
            <div class="dp-intra-stat">
              <div class="dp-intra-stat-label">
                <i class="dp-intra-swatch is-reg" />明盘资金
              </div>
              <div class="dp-intra-value" :class="signClass(activeIntraMetrics.regular)">
                {{ formatSignedNum(activeIntraMetrics.regular, 2) }}
                <span v-if="activeIntraMetrics.regular !== null" class="dp-unit">亿</span>
              </div>
              <div class="dp-intra-note">
                {{ intraMode === 'cumulative' ? '累计' : '区间' }}净额 · {{ activeIntraMetrics.regular === null ? '首点/缺口无前值' : activeIntraPoint?.time || '—' }}
              </div>
            </div>
            <div class="dp-intra-stat">
              <div class="dp-intra-stat-label">
                <i class="dp-intra-swatch is-total" />主力净流入（含暗盘）
              </div>
              <div class="dp-intra-value" :class="signClass(activeIntraMetrics.main)">
                {{ formatSignedNum(activeIntraMetrics.main, 2) }}
                <span v-if="activeIntraMetrics.main !== null" class="dp-unit">亿</span>
              </div>
              <div class="dp-intra-note">
                {{ intraMode === 'cumulative' ? '累计' : '区间' }}净额 · {{ activeIntraMetrics.main === null ? '首点/缺口无前值' : activeIntraPoint?.time || '—' }}
              </div>
            </div>
            <div class="dp-intra-stat is-info">
              <div class="dp-intra-stat-label">
                {{ intraCursorIdx === intraday.points.length - 1 ? '最新采样' : '当前查看' }}
              </div>
              <div class="dp-intra-value dp-num">
                {{ activeIntraPoint?.time || '—' }}
              </div>
              <div class="dp-intra-note">
                {{ activeIntraPoint?.session ? '午后时段' : '上午时段' }} · {{ intraCursorIdx + 1 }}/{{ intraday.points.length }} 点
              </div>
            </div>
          </div>

          <div class="dp-intra-plot">
            <div class="dp-plot-toolbar">
              <div class="dp-plot-caption">
                <span class="dp-session-dot" />
                <strong>{{ intraday.name || '—' }} · {{ intraMode === 'cumulative' ? '累计' : '区间' }}资金走势</strong>
                <span class="dp-muted" style="font-size: 11px">净额 / 亿元</span>
              </div>
              <div class="dp-series-list">
                <button
                  type="button"
                  class="dp-series-btn is-dark"
                  :aria-pressed="intraVisible.dark"
                  @click="toggleIntraSeries('dark')"
                >
                  <i />暗盘
                </button>
                <button
                  type="button"
                  class="dp-series-btn is-reg"
                  :aria-pressed="intraVisible.regular"
                  @click="toggleIntraSeries('regular')"
                >
                  <i />明盘
                </button>
                <button
                  type="button"
                  class="dp-series-btn is-total"
                  :aria-pressed="intraVisible.total"
                  @click="toggleIntraSeries('total')"
                >
                  <i />主力（含暗盘）
                </button>
              </div>
            </div>
            <div
              ref="intradayChartRef"
              class="dp-intraday-chart"
              tabindex="0"
              role="img"
              aria-label="暗盘资金分时流向图，支持左右方向键切换采样点"
              @keydown="handleIntraKeydown"
            />
          </div>

          <div class="dp-intra-bar">
            <div class="dp-intra-slider">
              <label for="dp-intra-cursor">查看时点</label>
              <input
                id="dp-intra-cursor"
                v-model.number="intraCursorIdx"
                type="range"
                :min="0"
                :max="Math.max(0, intraday.points.length - 1)"
                :disabled="intraday.points.length <= 1"
                @input="renderIntradayChart"
              />
              <button
                type="button"
                class="dp-btn dp-btn-small dp-btn-ghost"
                :disabled="intraCursorIdx === intraday.points.length - 1"
                @click="resetIntraCursor"
              >
                回到最新
              </button>
            </div>
            <span class="dp-timeline-note">
              <template v-if="intraday.collectorStatus?.state === 'cooldown'">
                熔断冷却中（预计 {{ intraday.collectorStatus.cooldownUntil }} 恢复）· 缺失时段真实断开不插值
              </template>
              <template v-else-if="intraday.collectorStatus?.state === 'throttled'">
                已自动降频至 {{ intraday.collectorStatus.effectiveIntervalMin }} 分钟采样 · 午间休市不连线
              </template>
              <template v-else-if="intraMode === 'cumulative'">
                {{ intraday.points.length === 1 ? '已记录首个真实采样点，后续盘中将持续连线积累' : '累计曲线 · 下方柱体为相邻真实采样差值 · 午间与缺口断开不插值' }}
              </template>
              <template v-else>
                同一时段相邻采样差值 · 各时段首点与缺口留空 · 午间不补值
              </template>
            </span>
          </div>
          <div v-if="intradayError" class="dp-inline-warn">
            分时刷新失败：{{ intradayError }}（当前展示上次成功采样）
          </div>
        </template>
        <div v-else class="dp-intra-empty">
          <span class="dp-status-dot" :class="{ 'is-warn': Boolean(intradayError) }" />
          <span>
            <strong>暗盘资金分时流向</strong> ·
            <template v-if="intradayLoading">正在读取盘中分时采样...</template>
            <template v-else-if="intradayError">加载失败：{{ intradayError }}</template>
            <template v-else>{{ `${overviewMeta.tradeDate || selectedDate || '当前日期'} 暂无盘中分时快照（历史日仅归档收盘定稿），盘中将按行业/概念 1 分钟、个股 5 分钟持续积累` }}</template>
          </span>
        </div>
      </section>

      <!-- 双分析面板：暗盘净额排行 + 明暗盘四象限 -->
      <section class="dp-analysis">
        <!-- 左：暗盘净额排行 -->
        <div class="dp-panel">
          <div class="dp-panel-head">
            <div>
              <h2>{{ barPanelTitle }}</h2>
              <div class="dp-panel-desc">蓝色实柱：暗盘 · 空心框：明盘（亿元）</div>
            </div>
            <div class="dp-seg" role="group" aria-label="排行方向">
              <button
                type="button"
                :class="{ active: barMode === 'in' }"
                @click="handleBarModeChange('in')"
              >
                净流入
              </button>
              <button
                type="button"
                :class="{ active: barMode === 'out' }"
                @click="handleBarModeChange('out')"
              >
                净流出
              </button>
            </div>
          </div>
          <div class="dp-bars-body">
            <template v-if="bars.length">
              <div
                v-for="row in bars"
                :key="row.code"
                class="dp-barrow"
                role="button"
                tabindex="0"
                :title="`${row.name}（${row.code}）：暗盘 ${formatYi(row.darkNetYi)}，明盘 ${formatYi(row.regularNetYi)}`"
                @click="openDetail(row.code)"
                @keydown.enter.prevent="openDetail(row.code)"
              >
                <span class="dp-barname">{{ row.name }}</span>
                <div class="dp-bararea">
                  <i class="dp-flowbar" :style="getBarStyle(row.darkNetYi)" />
                  <i class="dp-flowbar is-reg" :style="getBarStyle(row.regularNetYi)" />
                </div>
                <span class="dp-barval" :class="signClass(row.darkNet)">
                  {{ formatSignedNum(row.darkNetYi) }}
                </span>
              </div>
              <div class="dp-bar-axis">
                <span>−{{ barAxisMax }}</span>
                <span>0</span>
                <span>+{{ barAxisMax }}</span>
              </div>
            </template>
            <div v-else class="dp-panel-empty">
              {{ overviewLoading ? '正在加载暗盘排行...' : (overviewError || '暂无排行数据') }}
            </div>
          </div>
        </div>

        <!-- 右：明暗盘资金四象限（ECharts Canvas + 可点击象限筛选） -->
        <div class="dp-panel">
          <div class="dp-panel-head">
            <div>
              <h2>明暗盘资金四象限</h2>
              <div class="dp-panel-desc">横轴：明盘净额 · 纵轴：暗盘净额（亿元，对称对数刻度）</div>
            </div>
            <div class="dp-head-right">
              <div v-if="activeTab === 'stock'" class="dp-seg" role="group" aria-label="散点范围">
                <button
                  v-for="sc in SCATTER_SCOPES"
                  :key="sc.value"
                  type="button"
                  :class="{ active: scatterScope === sc.value }"
                  @click="handleScatterScopeChange(sc.value)"
                >
                  {{ sc.label }}
                </button>
              </div>
              <div v-else class="dp-legend">
                <span><i class="dp-dot-dark" />暗盘正</span>
                <span><i class="dp-dot-out" />暗盘负</span>
              </div>
            </div>
          </div>
          <div class="dp-scatter-wrap">
            <!-- 四象限快速筛选角标（基于全量精确家数） -->
            <div class="dp-quad-grid" role="group" aria-label="象限筛选">
              <button
                v-for="qd in QUAD_BUTTONS"
                :key="qd.key"
                type="button"
                class="dp-quad-btn"
                :class="[qd.cls, { selected: quadFilter === qd.key }]"
                :aria-pressed="quadFilter === qd.key"
                @click="toggleQuadFilter(qd.key)"
              >
                <span class="dp-quad-name">{{ qd.label }}</span>
                <strong class="dp-quad-num">{{ scatter.counts[qd.key] ?? 0 }}</strong>
              </button>
            </div>
            <div ref="scatterChartRef" class="dp-scatter-chart" />
            <div class="dp-scatter-foot">
              <span>
                <template v-if="activeTab === 'stock'">
                  绘图 {{ scatter.plottedCount }} / {{ scatter.totalPlottable }} 只代表标的（按体量与活跃度），象限数字为全市场精确家数
                </template>
                <template v-else>
                  悬浮高亮象限，点击象限筛选榜单，点击圆点查看详情
                </template>
              </span>
              <span v-if="quadFilter !== 'all'" class="dp-quad-active-tag">
                已筛选：{{ QUADRANT_LABELS[quadFilter] }}
                <button type="button" class="dp-link-btn" @click="toggleQuadFilter(quadFilter)">清除</button>
              </span>
            </div>
          </div>
        </div>
      </section>

      <!-- 资金榜单面板 -->
      <section class="dp-panel dp-ranking">
        <div class="dp-panel-head">
          <div>
            <h2>{{ currentTabLabel }}暗盘资金榜</h2>
            <div class="dp-panel-desc">
              <template v-if="quadFilter !== 'all'">
                象限筛选：{{ QUADRANT_LABELS[quadFilter] }} · 金额单位：亿元 · 点击行看暗盘详情，点股票名称看个股详情
              </template>
              <template v-else>
                金额单位：亿元 · 点击表头排序，点击行看暗盘详情，点股票名称/领涨股看个股详情
              </template>
            </div>
          </div>
          <div class="dp-scope">
            筛选结果 {{ ranking.total }} / {{ ranking.allTotal }}
          </div>
        </div>

        <div class="dp-rank-tools">
          <div class="dp-filters" role="group" aria-label="方向筛选">
            <button
              v-for="f in DIR_FILTERS"
              :key="f.value"
              type="button"
              class="dp-filterbtn"
              :class="{ active: dirFilter === f.value }"
              @click="handleDirFilterChange(f.value)"
            >
              {{ f.label }}
            </button>
          </div>
          <div class="dp-right-filters">
            <input
              v-model="searchInput"
              class="dp-search"
              type="search"
              :placeholder="activeTab === 'stock' ? '搜索股票名称 / 代码' : '搜索板块 / 领涨股'"
              :aria-label="activeTab === 'stock' ? '搜索股票名称或代码' : '搜索板块或领涨股'"
              @input="handleSearchInput"
            />
            <select
              v-model.number="pageSize"
              class="dp-select"
              aria-label="每页条数"
              @change="handlePageSizeChange"
            >
              <option :value="10">10 条/页</option>
              <option :value="20">20 条/页</option>
              <option :value="50">50 条/页</option>
            </select>
            <button type="button" class="dp-btn dp-btn-small dp-btn-ghost" @click="resetFilters">
              重置
            </button>
          </div>
        </div>

        <div v-if="rankingError && ranking.items.length" class="dp-inline-warn">
          榜单刷新失败：{{ rankingError }}（当前展示上次成功数据）
        </div>

        <div class="dp-table-scroll">
          <table class="dp-table">
            <thead>
              <tr>
                <th class="col-rank">排名</th>
                <th
                  class="col-name is-sortable"
                  :class="{ active: sortBy === 'name' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('name')"
                  @keydown.enter.prevent="handleSort('name')"
                >
                  {{ activeTab === 'stock' ? '股票名称' : '板块名称' }}
                  <span class="dp-sort-arrow">{{ sortIndicator('name') }}</span>
                </th>
                <th
                  v-if="activeTab === 'stock'"
                  class="is-sortable"
                  :class="{ active: sortBy === 'price' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('price')"
                  @keydown.enter.prevent="handleSort('price')"
                >
                  最新价
                  <span class="dp-sort-arrow">{{ sortIndicator('price') }}</span>
                </th>
                <th
                  class="is-sortable"
                  :class="{ active: sortBy === 'changePct' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('changePct')"
                  @keydown.enter.prevent="handleSort('changePct')"
                >
                  涨跌幅
                  <span class="dp-sort-arrow">{{ sortIndicator('changePct') }}</span>
                </th>
                <th
                  class="is-sortable"
                  :class="{ active: sortBy === 'darkNet' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('darkNet')"
                  @keydown.enter.prevent="handleSort('darkNet')"
                >
                  暗盘净额
                  <span class="dp-sort-arrow">{{ sortIndicator('darkNet') }}</span>
                </th>
                <th
                  class="is-sortable"
                  :class="{ active: sortBy === 'regularNet' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('regularNet')"
                  @keydown.enter.prevent="handleSort('regularNet')"
                >
                  明盘净额
                  <span class="dp-sort-arrow">{{ sortIndicator('regularNet') }}</span>
                </th>
                <th
                  class="is-sortable"
                  :class="{ active: sortBy === 'mainNet' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('mainNet')"
                  @keydown.enter.prevent="handleSort('mainNet')"
                >
                  主力净额
                  <span class="dp-sort-arrow">{{ sortIndicator('mainNet') }}</span>
                </th>
                <th
                  class="is-sortable"
                  :class="{ active: sortBy === 'activity' }"
                  tabindex="0"
                  role="button"
                  @click="handleSort('activity')"
                  @keydown.enter.prevent="handleSort('activity')"
                >
                  暗盘活跃度
                  <span class="dp-sort-arrow">{{ sortIndicator('activity') }}</span>
                </th>
                <template v-if="activeTab !== 'stock'">
                  <th
                    class="is-sortable"
                    :class="{ active: sortBy === 'inflowCount' }"
                    tabindex="0"
                    role="button"
                    @click="handleSort('inflowCount')"
                    @keydown.enter.prevent="handleSort('inflowCount')"
                  >
                    流入/流出
                    <span class="dp-sort-arrow">{{ sortIndicator('inflowCount') }}</span>
                  </th>
                  <th
                    class="is-sortable"
                    :class="{ active: sortBy === 'inflowRatio' }"
                    tabindex="0"
                    role="button"
                    @click="handleSort('inflowRatio')"
                    @keydown.enter.prevent="handleSort('inflowRatio')"
                  >
                    流入占比
                    <span class="dp-sort-arrow">{{ sortIndicator('inflowRatio') }}</span>
                  </th>
                  <th class="col-leader">领涨股</th>
                </template>
                <th class="col-quad">明暗方向</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="rankingLoading && !ranking.items.length">
                <td :colspan="tableColCount" class="dp-empty">正在加载暗盘资金榜单...</td>
              </tr>
              <tr v-else-if="rankingError && !ranking.items.length">
                <td :colspan="tableColCount" class="dp-empty">
                  榜单加载失败：{{ rankingError }}
                  <button type="button" class="dp-btn dp-btn-small" style="margin-left: 10px" @click="fetchRanking(false)">
                    重试
                  </button>
                </td>
              </tr>
              <tr v-else-if="!ranking.items.length">
                <td :colspan="tableColCount" class="dp-empty">
                  没有符合当前筛选条件的数据。
                  <button type="button" class="dp-btn dp-btn-small" style="margin-left: 10px" @click="resetFilters">
                    清除筛选
                  </button>
                </td>
              </tr>
              <tr
                v-for="row in ranking.items"
                v-else
                :key="row.code"
                tabindex="0"
                @click="openDetail(row.code)"
                @keydown.enter.prevent="openDetail(row.code)"
              >
                <td class="col-rank">
                  <span class="dp-ranknum">{{ String(row.rank).padStart(2, '0') }}</span>
                </td>
                <td class="col-name">
                  <div class="dp-name-line">
                    <template v-if="activeTab === 'stock'">
                      <button
                        type="button"
                        class="dp-stock-link"
                        title="查看个股详情"
                        @click.stop="openDiagnosis(row.code, row.name)"
                      >
                        <span class="dp-item-name">{{ row.name }}</span>
                        <span class="dp-item-code">{{ row.code }}</span>
                      </button>
                    </template>
                    <template v-else>
                      <div>
                        <div class="dp-item-name">{{ row.name }}</div>
                        <div class="dp-item-code">{{ row.code }}</div>
                      </div>
                    </template>
                    <button
                      v-if="intraday.points.length"
                      type="button"
                      class="dp-intra-pick"
                      :class="{ selected: intraday.code === row.code }"
                      :title="`查看 ${row.name} 当日分时`"
                      @click.stop="chooseIntraday(row.code, true)"
                    >
                      分时
                    </button>
                  </div>
                </td>
                <td v-if="activeTab === 'stock'" class="dp-num">
                  {{ formatPrice(row.price) }}
                </td>
                <td class="dp-num" :class="signClass(row.changePct)">
                  {{ formatPct(row.changePct, true) }}
                </td>
                <td class="dp-num" :class="signClass(row.darkNet)">
                  {{ formatMoneyCell(row.darkNetYi) }}
                  <span v-if="row.darkNetYi !== null" class="dp-cell-unit">亿</span>
                </td>
                <td class="dp-num" :class="signClass(row.regularNet)">
                  {{ formatMoneyCell(row.regularNetYi) }}
                  <span v-if="row.regularNetYi !== null" class="dp-cell-unit">亿</span>
                </td>
                <td class="dp-num" :class="signClass(row.mainNet)">
                  {{ formatMoneyCell(row.mainNetYi) }}
                  <span v-if="row.mainNetYi !== null" class="dp-cell-unit">亿</span>
                </td>
                <td>
                  <div v-if="row.activity !== null" class="dp-activity">
                    <span class="dp-track">
                      <i :style="{ width: `${Math.min(100, Math.max(0, row.activity) / 20 * 100)}%` }" />
                    </span>
                    <span class="dp-num">{{ row.activity.toFixed(2) }}%</span>
                  </div>
                  <span v-else class="dp-muted">—</span>
                </td>
                <template v-if="activeTab !== 'stock'">
                  <td class="dp-num">
                    <template v-if="row.inflowCount !== null || row.outflowCount !== null">
                      <span class="dp-pos">{{ row.inflowCount ?? '—' }}</span>
                      <span class="dp-sep"> / </span>
                      <span class="dp-neg">{{ row.outflowCount ?? '—' }}</span>
                    </template>
                    <span v-else class="dp-muted">—</span>
                  </td>
                  <td class="dp-num">{{ formatPct(row.inflowRatio, false) }}</td>
                  <td class="col-leader">
                    <button
                      v-if="row.leaderName && row.leaderCode"
                      type="button"
                      class="dp-leader-link"
                      title="查看领涨股详情"
                      @click.stop="openDiagnosis(row.leaderCode, row.leaderName)"
                    >
                      {{ row.leaderName }}
                    </button>
                    <span v-else class="dp-muted">{{ row.leaderName || '—' }}</span>
                  </td>
                </template>
                <td class="col-quad">
                  <span class="dp-pill" :class="quadClass(row.quadrant)">
                    {{ row.quadrantLabel }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="dp-table-bottom">
          <span>{{ pageRangeText }}</span>
          <div class="dp-pages">
            <button
              type="button"
              class="dp-pg"
              :disabled="ranking.page <= 1"
              @click="goPage(ranking.page - 1)"
            >
              ‹
            </button>
            <button
              v-for="p in pageButtons"
              :key="p"
              type="button"
              class="dp-pg"
              :class="{ sel: ranking.page === p }"
              @click="goPage(p)"
            >
              {{ p }}
            </button>
            <button
              type="button"
              class="dp-pg"
              :disabled="ranking.page >= ranking.totalPages"
              @click="goPage(ranking.page + 1)"
            >
              ›
            </button>
          </div>
        </div>
      </section>

      <footer class="dp-foot">
        数据口径：暗盘资金是基于公开行情推算的模型指标，并非交易所公布的账户资金。明盘与暗盘的合计仅限同一来源、同一统计口径；概念板块可能重叠，不对其进行全市场加总。本页面不构成投资建议。
      </footer>
    </div>

    <!-- 右侧详情抽屉 -->
    <el-drawer
      v-model="detailVisible"
      class="dp-detail-drawer"
      :class="{ 'is-resizing-drawer': isDetailResizing }"
      :size="detailDrawerSize"
      :append-to-body="true"
      destroy-on-close
      @opened="handleDrawerOpened"
      @closed="handleDrawerClosed"
    >
      <DrawerResizeHandle
        side="right"
        :active="isDetailResizing"
        :value="detailDrawerWidth"
        :min="detailMinWidth"
        :max="detailMaxWidth"
        label="拖拽调整暗盘详情侧栏宽度"
        @resize-start="startDetailResize"
        @reset="resetDetailWidth"
        @keydown="handleDetailResizeKeydown"
      />
      <template #header>
        <div class="dp-drawer-head">
          <div>
            <h2>{{ detailData?.item?.name || detailLoadingName || '暗盘资金详情' }}</h2>
            <div class="dp-drawer-code">
              {{ currentTabLabel }} · {{ detailData?.item?.code || detailCode }} · {{ detailData?.tradeDate || selectedDate }}
              <template v-if="detailData?.sourceTime"> · {{ detailData.sourceTime }}</template>
            </div>
          </div>
          <button
            v-if="diagnosisTarget"
            type="button"
            class="dp-btn dp-btn-small dp-btn-primary"
            @click="openDiagnosis(diagnosisTarget.code, diagnosisTarget.name)"
          >
            个股详情
          </button>
        </div>
      </template>

      <div v-if="detailLoading" class="dp-detail-loading">正在加载详情与历史趋势...</div>
      <div v-else-if="detailError" class="dp-detail-loading dp-muted">{{ detailError }}</div>
      <div v-else-if="detailData?.item" class="dp-detail">
        <div v-if="intraday.points.length" class="dp-detail-intra-bar">
          <button
            type="button"
            class="dp-btn dp-btn-small dp-btn-primary"
            @click="chooseIntraday(detailData.item.code, true)"
          >
            查看当日分时 ↗
          </button>
        </div>
        <div class="dp-detail-summary">
          <div class="dp-detail-box">
            <div class="dp-label">暗盘净额</div>
            <div class="dp-val" :class="signClass(detailData.item.darkNet)">
              {{ formatYi(detailData.item.darkNetYi) }}
            </div>
          </div>
          <div class="dp-detail-box">
            <div class="dp-label">明盘净额</div>
            <div class="dp-val" :class="signClass(detailData.item.regularNet)">
              {{ formatYi(detailData.item.regularNetYi) }}
            </div>
          </div>
          <div class="dp-detail-box">
            <div class="dp-label">主力净额（含暗盘）</div>
            <div class="dp-val" :class="signClass(detailData.item.mainNet)">
              {{ formatYi(detailData.item.mainNetYi) }}
            </div>
          </div>
          <div class="dp-detail-box">
            <div class="dp-label">暗盘活跃度</div>
            <div class="dp-val">
              {{ formatPct(detailData.item.activity, false) }}
            </div>
          </div>
        </div>

        <section class="dp-detail-section">
          <h3>当日资金结构</h3>
          <div class="dp-detail-row">
            <span>明暗盘方向</span>
            <strong class="dp-pill" :class="quadClass(detailData.item.quadrant)">
              {{ detailData.item.quadrantLabel }}
            </strong>
          </div>
          <div class="dp-detail-row">
            <span>涨跌幅</span>
            <strong class="dp-num" :class="signClass(detailData.item.changePct)">
              {{ formatPct(detailData.item.changePct, true) }}
            </strong>
          </div>
          <template v-if="activeTab === 'stock'">
            <div class="dp-detail-row">
              <span>最新价</span>
              <strong class="dp-num">
                {{ detailData.item.price !== null ? `${detailData.item.price.toFixed(2)} 元` : '—' }}
              </strong>
            </div>
            <div v-if="detailData.tags?.industry" class="dp-detail-row">
              <span>所属行业</span>
              <strong>{{ detailData.tags.industry }}</strong>
            </div>
            <div v-if="detailData.tags?.concepts?.length" class="dp-detail-row is-wrap">
              <span>相关概念</span>
              <div class="dp-tag-list">
                <button
                  v-for="c in detailData.tags.concepts"
                  :key="c"
                  type="button"
                  class="dp-tag dp-tag-link"
                  :title="`查看题材「${c}」相关股票`"
                  @click="navigateToConcept(c)"
                >
                  {{ c }}
                </button>
              </div>
            </div>
          </template>
          <template v-else>
            <div class="dp-detail-row">
              <span>暗盘流入 / 流出家数</span>
              <strong class="dp-num">
                {{ detailData.item.inflowCount ?? '—' }} / {{ detailData.item.outflowCount ?? '—' }}
              </strong>
            </div>
            <div class="dp-detail-row">
              <span>流入家数占比</span>
              <strong class="dp-num">{{ formatPct(detailData.item.inflowRatio, false) }}</strong>
            </div>
            <div class="dp-detail-row">
              <span>领涨股</span>
              <button
                v-if="detailData.item.leaderName && detailData.item.leaderCode"
                type="button"
                class="dp-leader-link"
                @click="openDiagnosis(detailData.item.leaderCode, detailData.item.leaderName)"
              >
                {{ detailData.item.leaderName }}（{{ detailData.item.leaderCode }}）
              </button>
              <strong v-else>{{ detailData.item.leaderName || '—' }}</strong>
            </div>
          </template>
          <div class="dp-detail-row">
            <span>数据时间</span>
            <strong class="dp-num">
              {{ detailData.tradeDate }} {{ detailData.sourceTime || '—' }}
              <span class="dp-muted" style="font-weight: 400">
                （{{ detailData.isFinal ? '收盘定稿' : '盘中快照' }}）
              </span>
            </strong>
          </div>
        </section>

        <section class="dp-detail-section">
          <h3>历史资金趋势（最多 5 个交易日）</h3>
          <div class="dp-legend" style="margin-bottom: 8px">
            <span><i class="dp-dot-dark" />暗盘净额</span>
            <span><i class="dp-dot-reg" />明盘净额</span>
          </div>
          <div ref="historyChartRef" class="dp-history-chart" />
          <table class="dp-history-table">
            <thead>
              <tr>
                <th>日期</th>
                <th>暗盘（亿）</th>
                <th>明盘（亿）</th>
                <th>主力（亿）</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="h in reversedHistory" :key="h.tradeDate">
                <td class="dp-num">{{ h.tradeDate.slice(5) }}</td>
                <td class="dp-num" :class="signClass(h.darkNet)">{{ formatSignedNum(h.darkNetYi) }}</td>
                <td class="dp-num" :class="signClass(h.regularNet)">{{ formatSignedNum(h.regularNetYi) }}</td>
                <td class="dp-num" :class="signClass(h.mainNet)">{{ formatSignedNum(h.mainNetYi) }}</td>
              </tr>
            </tbody>
          </table>
          <p class="dp-history-note">{{ detailData.historyNote }}</p>
        </section>

        <section class="dp-detail-section">
          <h3>结构摘要</h3>
          <div class="dp-detail-desc">{{ detailData.summary }}</div>
        </section>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, inject, onMounted, onActivated, onDeactivated, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh, Download } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import {
  getDarkPoolDates,
  getDarkPoolOverview,
  getDarkPoolRanking,
  getDarkPoolIntraday,
  getDarkPoolDetail,
  exportDarkPoolCsv,
} from '@/api/darkPool'
import { isRequestCanceled } from '@/utils/request'
import { getChartTheme, onChartThemeChange, observeChartContainer } from '@/utils/chartTheme'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

defineOptions({ name: 'CapitalDarkPool' })

const {
  drawerWidth: detailDrawerWidth,
  drawerSize: detailDrawerSize,
  isResizing: isDetailResizing,
  minWidth: detailMinWidth,
  maxWidth: detailMaxWidth,
  startResize: startDetailResize,
  resetWidth: resetDetailWidth,
  handleResizeKeydown: handleDetailResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_dark_pool',
  defaultWidth: 520,
  minWidth: 420,
  maxWidth: 1100,
  side: 'right',
})

const openStockDiagnosis = inject('openStockDiagnosis', null)
const router = useRouter()

const TAB_OPTIONS = [
  { value: 'stock', label: '个股资金' },
  { value: 'industry', label: '行业板块' },
  { value: 'concept', label: '概念板块' },
]
const DIR_FILTERS = [
  { value: 'all', label: '全部方向' },
  { value: 'in', label: '暗盘净流入' },
  { value: 'out', label: '暗盘净流出' },
  { value: 'diverge', label: '明暗背离' },
  { value: 'active', label: '高活跃 ≥ 10%' },
]
const SCATTER_SCOPES = [
  { value: 'top200', label: 'Top 200' },
  { value: 'top500', label: 'Top 500' },
  { value: 'all', label: '全量' },
]
const QUAD_BUTTONS = [
  { key: 'pn', label: '暗进明出', cls: 'is-tl' },
  { key: 'pp', label: '双向流入', cls: 'is-tr' },
  { key: 'nn', label: '双向流出', cls: 'is-bl' },
  { key: 'np', label: '明进暗出', cls: 'is-br' },
]
const QUADRANT_LABELS = {
  pp: '同向净流入',
  pn: '暗进明出',
  np: '明进暗出',
  nn: '同向净流出',
  zero: '方向持平',
  unknown: '数据缺失',
}

const activeTab = ref('stock')
const selectedDate = ref('')
const availableDates = ref([])
const barMode = ref('in')
const scatterScope = ref('top200')
const dirFilter = ref('all')
const quadFilter = ref('all')
const searchInput = ref('')
const searchQuery = ref('')
const sortBy = ref('darkNet')
const sortOrder = ref('desc')
const page = ref(1)
const pageSize = ref(20)

const overviewLoading = ref(false)
const rankingLoading = ref(false)
const refreshing = ref(false)
const exporting = ref(false)
const errorMsg = ref('')
const overviewError = ref('')
const rankingError = ref('')
const intradayError = ref('')
const overviewScope = reactive({ tab: '', date: '' })
const rankingScope = reactive({ tab: '', date: '' })
const intradayScope = reactive({ tab: '', date: '' })

const overviewMeta = reactive({
  tradeDate: '',
  sourceTime: '',
  fetchedAt: '',
  totalExpected: 0,
  totalSaved: 0,
  isFinal: false,
  degraded: false,
  notice: null,
})

const kpis = reactive({
  totalCount: 0,
  inflowCount: 0,
  outflowCount: 0,
  flatCount: 0,
  divergeCount: 0,
  highActivityCount: 0,
  darkSumYi: null,
  regularSumYi: null,
  topInflow: null,
  topOutflow: null,
})

const bars = ref([])
const scatter = reactive({
  counts: { pp: 0, pn: 0, np: 0, nn: 0, zero: 0, unknown: 0 },
  points: [],
  plottedCount: 0,
  totalPlottable: 0,
  scope: 'top200',
})

const ranking = reactive({
  items: [],
  total: 0,
  allTotal: 0,
  page: 1,
  pageSize: 20,
  totalPages: 1,
})

// 盘中分时流向状态
const intradayLoading = ref(false)
const intraMode = ref('cumulative')
const intraCursorIdx = ref(0)
const intraVisible = reactive({ dark: true, regular: true, total: true })
const intraday = reactive({
  code: '',
  name: '',
  tradeDate: '',
  intervalLabel: '5分钟采样',
  collectorStatus: null,
  symbols: [],
  points: [],
})

// 详情抽屉状态
const detailVisible = ref(false)
const detailCode = ref('')
const detailLoadingName = ref('')
const detailLoading = ref(false)
const detailError = ref('')
const detailData = ref(null)

// ECharts 实例与监听
const intradaySectionRef = ref(null)
const intradayChartRef = ref(null)
const scatterChartRef = ref(null)
const historyChartRef = ref(null)
let intradayChart = null
let scatterChart = null
let historyChart = null
let hoveredQuad = null
let scatterClickHitPoint = false
let stopIntradayObserver = null
let stopScatterObserver = null
let stopHistoryObserver = null
let stopThemeListener = null
let listenersActive = false
let isPageActive = false
let searchTimer = null

// 请求竞态保护
let refreshSeq = 0
let datesSeq = 0
let overviewSeq = 0
let rankingSeq = 0
let intradaySeq = 0
let detailSeq = 0
let datesCtrl = null
let overviewCtrl = null
let rankingCtrl = null
let intradayCtrl = null
let detailCtrl = null

const isOverviewStale = computed(() => Boolean(overviewError.value && overviewMeta.tradeDate))
const bannerErrorMsg = computed(() => {
  if (errorMsg.value) return errorMsg.value
  if (overviewError.value && overviewMeta.tradeDate) {
    return `概览刷新失败：${overviewError.value}（当前展示上次成功快照）`
  }
  return ''
})

const currentTabLabel = computed(() =>
  TAB_OPTIONS.find(t => t.value === activeTab.value)?.label?.replace('资金', '') || '个股'
)

const barPanelTitle = computed(() =>
  `${currentTabLabel.value}${barMode.value === 'in' ? '暗盘净流入' : '暗盘净流出'}前 ${bars.value.length || 0}`
)

const statusDotClass = computed(() => {
  if (overviewMeta.degraded || isOverviewStale.value) return 'is-warn'
  if (overviewMeta.isFinal) return 'is-final'
  return 'is-live'
})

const scopeSummaryText = computed(() => {
  if (!overviewMeta.tradeDate) return '等待加载快照...'
  const unitWord = activeTab.value === 'stock' ? '只个股' : '个板块'
  const stage = overviewMeta.isFinal ? '收盘定稿' : '盘中快照'
  const timePart = overviewMeta.sourceTime ? ` · ${overviewMeta.sourceTime}` : ''
  return `${overviewMeta.tradeDate} · ${overviewMeta.totalSaved} ${unitWord}${timePart} · ${stage}`
})

const metricCards = computed(() => {
  if (activeTab.value === 'stock') {
    return [
      {
        label: '全市场暗盘净额',
        value: formatSignedNum(kpis.darkSumYi),
        unit: kpis.darkSumYi !== null ? '亿' : '',
        tone: signClass(kpis.darkSumYi),
        hint: `汇总全部 ${kpis.totalCount} 只有效个股样本`,
      },
      {
        label: '全市场明盘净额',
        value: formatSignedNum(kpis.regularSumYi),
        unit: kpis.regularSumYi !== null ? '亿' : '',
        tone: signClass(kpis.regularSumYi),
        hint: `汇总全部 ${kpis.totalCount} 只有效个股样本`,
      },
      {
        label: '暗盘净流入 / 流出',
        split: true,
        left: kpis.inflowCount,
        right: kpis.outflowCount,
        hint: `持平 ${kpis.flatCount} 只`,
      },
      {
        label: '明暗盘背离',
        value: String(kpis.divergeCount),
        unit: '只',
        tone: '',
        hint: `高活跃标的 ${kpis.highActivityCount} 只（≥10%）`,
      },
    ]
  }
  const unitWord = activeTab.value === 'industry' ? '行业' : '概念'
  return [
    {
      label: '暗盘净流入居首',
      value: kpis.topInflow ? formatSignedNum(kpis.topInflow.darkNetYi) : '—',
      unit: kpis.topInflow ? '亿' : '',
      tone: kpis.topInflow ? 'dp-pos' : 'dp-muted',
      hint: kpis.topInflow?.name || '暂无净流入板块',
    },
    {
      label: '暗盘净流出居首',
      value: kpis.topOutflow ? formatSignedNum(kpis.topOutflow.darkNetYi) : '—',
      unit: kpis.topOutflow ? '亿' : '',
      tone: kpis.topOutflow ? 'dp-neg' : 'dp-muted',
      hint: kpis.topOutflow?.name || '暂无净流出板块',
    },
    {
      label: `净流入 / 流出${unitWord}`,
      split: true,
      left: kpis.inflowCount,
      right: kpis.outflowCount,
      hint: `${currentTabLabel.value}共 ${kpis.totalCount} 个，不作市场加总`,
    },
    {
      label: '明暗盘背离',
      value: String(kpis.divergeCount),
      unit: '个',
      tone: '',
      hint: `高活跃板块 ${kpis.highActivityCount} 个（≥10%）`,
    },
  ]
})

const barAxisMax = computed(() => {
  const vals = bars.value.flatMap(r => [
    Math.abs(Number(r.darkNetYi) || 0),
    Math.abs(Number(r.regularNetYi) || 0),
  ])
  const rawMax = Math.max(1, ...vals)
  if (rawMax <= 2) return Number(Math.ceil(rawMax * 2) / 2)
  return Math.ceil(rawMax / 5) * 5
})

const tableColCount = computed(() => (activeTab.value === 'stock' ? 9 : 11))

const pageRangeText = computed(() => {
  if (!ranking.total) return '共 0 条'
  const start = (ranking.page - 1) * ranking.pageSize + 1
  const end = Math.min(ranking.page * ranking.pageSize, ranking.total)
  return `显示 ${start}–${end} 条，共 ${ranking.total} 条`
})

const pageButtons = computed(() => {
  const total = ranking.totalPages || 1
  const cur = ranking.page || 1
  const start = Math.max(1, cur - 2)
  const end = Math.min(total, start + 4)
  const realStart = Math.max(1, end - 4)
  const list = []
  for (let i = realStart; i <= end; i += 1) list.push(i)
  return list
})

const reversedHistory = computed(() => {
  const list = detailData.value?.history || []
  return [...list].reverse()
})

const diagnosisTarget = computed(() => {
  const item = detailData.value?.item
  if (!item || activeTab.value !== 'stock') return null
  return { code: item.code, name: item.name }
})

const collectorBadgeText = computed(() => {
  const st = intraday.collectorStatus
  if (st?.state === 'cooldown') return `冷却中 ${st.cooldownUntil || ''}`.trim()
  if (st?.state === 'throttled') return `降频 ${st.effectiveIntervalMin}分钟采样`
  return intraday.intervalLabel || (activeTab.value === 'stock' ? '5分钟采样' : '1分钟采样')
})

const collectorTagClass = computed(() => {
  const state = intraday.collectorStatus?.state
  if (state === 'cooldown') return 'is-cooldown'
  if (state === 'throttled') return 'is-throttled'
  return ''
})

const activeIntraPoint = computed(() => {
  if (!intraday.points.length) return null
  const idx = Math.max(0, Math.min(intraCursorIdx.value, intraday.points.length - 1))
  return intraday.points[idx]
})

const activeIntraMetrics = computed(() => {
  const p = activeIntraPoint.value
  if (!p) return { dark: null, regular: null, main: null }
  if (intraMode.value === 'interval') {
    return {
      dark: p.deltaDarkNetYi,
      regular: p.deltaRegularNetYi,
      main: p.deltaMainNetYi,
    }
  }
  return {
    dark: p.darkNetYi,
    regular: p.regularNetYi,
    main: p.mainNetYi,
  }
})

function signClass(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return 'dp-muted'
  if (Number(v) > 0) return 'dp-pos'
  if (Number(v) < 0) return 'dp-neg'
  return 'dp-muted'
}

function quadClass(q) {
  if (q === 'pp') return 'is-red'
  if (q === 'nn') return 'is-green'
  if (q === 'pn' || q === 'np') return 'is-amber'
  return ''
}

function formatSignedNum(v, digits = 2) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  const n = Number(v)
  return `${n > 0 ? '+' : ''}${n.toFixed(digits)}`
}

function formatMoneyCell(v) {
  return formatSignedNum(v, 2)
}

function formatYi(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return `${formatSignedNum(v, 2)} 亿`
}

function formatPct(v, signed = false) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  const n = Number(v)
  return `${signed && n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

function formatPrice(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return Number(v).toFixed(2)
}

function getBarStyle(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) {
    return { display: 'none' }
  }
  const n = Number(val)
  const ratio = Math.min(1, Math.abs(n) / Math.max(0.01, barAxisMax.value)) * 49
  if (n >= 0) return { left: '50%', width: `${ratio}%` }
  return { left: `${50 - ratio}%`, width: `${ratio}%` }
}

function sortIndicator(field) {
  if (sortBy.value !== field) return '↕'
  return sortOrder.value === 'asc' ? '↑' : '↓'
}

function openDiagnosis(code, name) {
  if (typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, name)
  }
}

function navigateToConcept(concept) {
  const kw = String(concept || '').trim()
  if (!kw) return
  detailVisible.value = false
  // 勿前置 addTab：会触发 useTabs 的 watch(activeTab) 并发 push 无 query 路径，覆盖 keyword 参数
  router.push({ path: '/theme-search', query: { keyword: kw } })
}

// ── 对称对数刻度（symlog）：展开四象限零轴附近密集点，保留真实数值提示 ──
function symlog(v, scale) {
  const n = Number(v) || 0
  if (n === 0) return 0
  return Math.sign(n) * Math.log10(1 + Math.abs(n) / scale)
}

function invSymlog(y, scale) {
  const n = Number(y) || 0
  if (n === 0) return 0
  return Math.sign(n) * scale * (Math.pow(10, Math.abs(n)) - 1)
}

function computeSymLogScale(values, fallback) {
  const absSorted = values
    .map(v => Math.abs(Number(v) || 0))
    .filter(v => v > 0)
    .sort((a, b) => a - b)
  if (!absSorted.length) return fallback
  const q25 = absSorted[Math.floor(absSorted.length * 0.25)]
  return Math.max(fallback * 0.25, Math.min(fallback * 4, q25 || fallback))
}

function formatAxisYiFromLog(val, scale) {
  const real = invSymlog(val, scale)
  if (Math.abs(real) < 0.05) return '0'
  if (Math.abs(real) >= 10) return `${real > 0 ? '' : '-'}${Math.round(Math.abs(real))}`
  if (Math.abs(real) >= 1) return `${real.toFixed(1)}`
  return `${real.toFixed(2)}`
}

// ── 图表渲染（适配双主题） ────────────────────────────────────────

function resolveQuadFromPixel(offsetX, offsetY) {
  if (!scatterChart) return null
  const pt = scatterChart.convertFromPixel('grid', [offsetX, offsetY])
  if (!Array.isArray(pt) || pt.length < 2) return null
  const [x, y] = pt
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null
  const opt = scatterChart.getOption()
  const xAxis = opt?.xAxis?.[0]
  const yAxis = opt?.yAxis?.[0]
  if (xAxis && (x < xAxis.min || x > xAxis.max)) return null
  if (yAxis && (y < yAxis.min || y > yAxis.max)) return null
  if (x === 0 || y === 0) return null
  if (y > 0) return x > 0 ? 'pp' : 'pn'
  return x > 0 ? 'np' : 'nn'
}

function buildQuadAreas(maxLogX, maxLogY, isDark) {
  const specs = [
    { key: 'pn', x0: -maxLogX, x1: 0, y0: 0, y1: maxLogY, rgb: isDark ? '245,158,11' : '217,119,6' },
    { key: 'pp', x0: 0, x1: maxLogX, y0: 0, y1: maxLogY, rgb: '239,68,68' },
    { key: 'nn', x0: -maxLogX, x1: 0, y0: -maxLogY, y1: 0, rgb: '16,185,129' },
    { key: 'np', x0: 0, x1: maxLogX, y0: -maxLogY, y1: 0, rgb: isDark ? '245,158,11' : '217,119,6' },
  ]
  const accentBorder = isDark ? 'rgba(96,165,250,0.65)' : 'rgba(37,99,235,0.55)'
  const hoverBorder = isDark ? 'rgba(147,197,253,0.5)' : 'rgba(37,99,235,0.35)'
  return specs.map(s => {
    const isSelected = quadFilter.value === s.key
    const isHovered = hoveredQuad === s.key
    const alpha = isSelected ? 0.16 : isHovered ? 0.13 : 0.05
    return [
      {
        xAxis: s.x0,
        yAxis: s.y0,
        itemStyle: {
          color: `rgba(${s.rgb},${alpha})`,
          borderColor: isSelected ? accentBorder : isHovered ? hoverBorder : 'transparent',
          borderWidth: isSelected ? 1.5 : isHovered ? 1 : 0,
        },
      },
      { xAxis: s.x1, yAxis: s.y1 },
    ]
  })
}

function buildCornerMarks(maxLogX, maxLogY, isDark) {
  const baseCol = isDark ? 'rgba(203,213,225,0.68)' : 'rgba(71,85,105,0.72)'
  const activeCol = isDark ? '#93c5fd' : '#1d4ed8'
  const corners = [
    { key: 'pn', x: -maxLogX * 0.96, y: maxLogY * 0.94, label: '暗进明出', align: 'left', vAlign: 'top' },
    { key: 'pp', x: maxLogX * 0.96, y: maxLogY * 0.94, label: '双向流入', align: 'right', vAlign: 'top' },
    { key: 'nn', x: -maxLogX * 0.96, y: -maxLogY * 0.94, label: '双向流出', align: 'left', vAlign: 'bottom' },
    { key: 'np', x: maxLogX * 0.96, y: -maxLogY * 0.94, label: '明进暗出', align: 'right', vAlign: 'bottom' },
  ]
  return corners.map(m => {
    const active = quadFilter.value === m.key || hoveredQuad === m.key
    return {
      coord: [m.x, m.y],
      label: {
        show: true,
        formatter: m.label,
        align: m.align,
        verticalAlign: m.vAlign,
        color: active ? activeCol : baseCol,
        fontWeight: active ? 'bold' : 'normal',
        fontSize: active ? 11 : 10,
      },
    }
  })
}

let lastScatterBounds = { maxLogX: 1, maxLogY: 1 }

function updateScatterQuadOverlay() {
  if (!scatterChart) return
  const isDark = document.documentElement.classList.contains('dark')
  scatterChart.setOption({
    animation: false,
    series: [
      {
        markArea: {
          silent: true,
          z: 0,
          data: buildQuadAreas(lastScatterBounds.maxLogX, lastScatterBounds.maxLogY, isDark),
        },
        markPoint: {
          silent: true,
          symbol: 'rect',
          symbolSize: 1,
          itemStyle: { color: 'transparent' },
          data: buildCornerMarks(lastScatterBounds.maxLogX, lastScatterBounds.maxLogY, isDark),
        },
      },
    ],
  })
}

function renderScatterChart() {
  const el = scatterChartRef.value
  if (!el || el.clientWidth <= 0 || el.clientHeight <= 0) return
  if (!scatterChart) {
    scatterChart = echarts.init(el)
    scatterChart.on('click', (params) => {
      const code = params?.data?.code
      if (code) {
        scatterClickHitPoint = true
        openDetail(code)
      }
    })
    const zr = scatterChart.getZr()
    zr.on('mousemove', (e) => {
      const next = resolveQuadFromPixel(e.offsetX, e.offsetY)
      zr.setCursorStyle(next ? 'pointer' : 'default')
      if (next !== hoveredQuad) {
        hoveredQuad = next
        updateScatterQuadOverlay()
      }
    })
    zr.on('globalout', () => {
      if (hoveredQuad !== null) {
        hoveredQuad = null
        updateScatterQuadOverlay()
      }
    })
    zr.on('click', (e) => {
      if (scatterClickHitPoint || e.target) {
        scatterClickHitPoint = false
        return
      }
      const clickedQuad = resolveQuadFromPixel(e.offsetX, e.offsetY)
      if (clickedQuad) {
        toggleQuadFilter(clickedQuad)
      }
    })
  }
  const theme = getChartTheme()
  const isDark = document.documentElement.classList.contains('dark')
  const posColor = isDark ? '#5f9cf6' : '#2563eb'
  const negColor = isDark ? '#34d399' : '#059669'
  const lineCol = theme.splitLineColor || (isDark ? 'rgba(148,163,184,0.22)' : '#dbe3ee')

  const pts = scatter.points || []
  const scaleX = computeSymLogScale(
    pts.map(p => p.regularNetYi),
    activeTab.value === 'stock' ? 0.25 : 2.0
  )
  const scaleY = computeSymLogScale(
    pts.map(p => p.darkNetYi),
    activeTab.value === 'stock' ? 0.25 : 2.0
  )

  const mappedX = pts.map(p => symlog(p.regularNetYi, scaleX))
  const mappedY = pts.map(p => symlog(p.darkNetYi, scaleY))
  const maxLogX = Math.max(0.8, ...mappedX.map(Math.abs)) * 1.16
  const maxLogY = Math.max(0.8, ...mappedY.map(Math.abs)) * 1.16
  lastScatterBounds = { maxLogX, maxLogY }

  const dataPoints = pts.map((p, idx) => {
    const isSelQuad = quadFilter.value === 'all' || p.quadrant === quadFilter.value
    const act = Math.max(0, Math.min(20, Number(p.activity) || 4))
    const baseSize = activeTab.value === 'stock' ? 6 + act * 0.42 : 9 + act * 0.5
    const isPos = (Number(p.darkNet) || 0) >= 0
    return {
      value: [mappedX[idx], mappedY[idx]],
      realX: Number(p.regularNetYi) || 0,
      realY: Number(p.darkNetYi) || 0,
      code: p.code,
      name: p.name,
      activity: p.activity,
      changePct: p.changePct,
      quadrantLabel: p.quadrantLabel,
      symbolSize: isSelQuad ? baseSize : Math.max(5, baseSize * 0.72),
      itemStyle: {
        color: isPos ? posColor : negColor,
        opacity: isSelQuad ? (quadFilter.value === 'all' ? 0.8 : 0.92) : 0.14,
        borderColor: isDark ? '#101728' : '#ffffff',
        borderWidth: isSelQuad && quadFilter.value !== 'all' ? 1.5 : 1,
      },
    }
  })

  scatterChart.setOption({
    animationDuration: 280,
    grid: { left: 48, right: 62, top: 34, bottom: 32 },
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: theme.backgroundColor,
      borderColor: theme.axisLineColor,
      borderWidth: 1,
      textStyle: { color: theme.textColor, fontSize: 12 },
      formatter: (p) => {
        const d = p.data || {}
        if (!d.code) return ''
        return [
          `<strong>${d.name}</strong> <span style="opacity:.65">${d.code}</span>`,
          `暗盘：${formatYi(d.realY)}`,
          `明盘：${formatYi(d.realX)}`,
          `活跃度：${formatPct(d.activity, false)} · 涨幅：${formatPct(d.changePct, true)}`,
          `<span style="opacity:.75">${d.quadrantLabel || ''}</span>`,
        ].join('<br/>')
      },
    },
    xAxis: {
      type: 'value',
      name: '明盘(亿)',
      nameLocation: 'end',
      nameGap: 8,
      nameTextStyle: { color: theme.textColor, fontSize: 11, opacity: 0.78, align: 'left' },
      min: -Number(maxLogX.toFixed(4)),
      max: Number(maxLogX.toFixed(4)),
      splitNumber: 4,
      axisLine: { onZero: true, lineStyle: { color: lineCol } },
      axisTick: { show: false },
      axisLabel: {
        color: theme.textColor,
        fontSize: 10,
        showMinLabel: false,
        showMaxLabel: false,
        formatter: v => formatAxisYiFromLog(v, scaleX),
      },
      splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
    },
    yAxis: {
      type: 'value',
      name: '暗盘(亿)',
      nameLocation: 'end',
      nameGap: 10,
      nameTextStyle: { color: theme.textColor, fontSize: 11, opacity: 0.78 },
      min: -Number(maxLogY.toFixed(4)),
      max: Number(maxLogY.toFixed(4)),
      splitNumber: 4,
      axisLine: { onZero: true, lineStyle: { color: lineCol } },
      axisTick: { show: false },
      axisLabel: {
        color: theme.textColor,
        fontSize: 10,
        showMinLabel: false,
        showMaxLabel: false,
        formatter: v => formatAxisYiFromLog(v, scaleY),
      },
      splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
    },
    series: [
      {
        type: 'scatter',
        large: dataPoints.length > 800,
        data: dataPoints,
        markArea: {
          silent: true,
          z: 0,
          data: buildQuadAreas(maxLogX, maxLogY, isDark),
        },
        markPoint: {
          silent: true,
          symbol: 'rect',
          symbolSize: 1,
          itemStyle: { color: 'transparent' },
          data: buildCornerMarks(maxLogX, maxLogY, isDark),
        },
        emphasis: {
          scale: 1.45,
          itemStyle: { opacity: 1 },
        },
      },
    ],
  }, true)
}

function renderIntradayChart() {
  const el = intradayChartRef.value
  const pts = intraday.points || []
  if (!el || el.clientWidth <= 0 || el.clientHeight <= 0 || !pts.length) return
  if (intradayChart && intradayChart.getDom() !== el) {
    intradayChart.dispose()
    intradayChart = null
  }
  if (!intradayChart) {
    intradayChart = echarts.init(el)
    intradayChart.on('click', (params) => {
      if (params?.dataIndex !== undefined && params.dataIndex >= 0) {
        const slot = intradayChart._slotToPt?.[params.dataIndex]
        if (slot !== undefined && slot >= 0) {
          intraCursorIdx.value = slot
          renderIntradayChart()
        }
      }
    })
  }

  const theme = getChartTheme()
  const isDark = document.documentElement.classList.contains('dark')
  const colors = isDark
    ? { dark: '#fb788c', regular: '#60a9fa', total: '#eab95f', barPos: '#fa788b', barNeg: '#3fc69b' }
    : { dark: '#d74e61', regular: '#2176d4', total: '#a77516', barPos: '#d74e61', barNeg: '#159068' }
  const lineCol = theme.splitLineColor || (isDark ? 'rgba(148,163,184,0.22)' : '#dbe3ee')
  const gapFill = isDark ? 'rgba(23,35,52,0.72)' : 'rgba(234,240,246,0.9)'
  const showBars = intraMode.value === 'cumulative' && intraVisible.dark

  // 以真实点构建时间轴，若同时存在上午与下午点则在中间插入显式午休断口（不插值不连线）
  const amPts = pts.filter(p => Number(p.session) === 0)
  const pmPts = pts.filter(p => Number(p.session) === 1)
  const labels = []
  const darkData = []
  const regData = []
  const totalData = []
  const deltaData = []
  const slotToPt = []
  let lunchSlotIdx = -1

  const pushPoint = (p, origIdx) => {
    labels.push(p.time)
    slotToPt.push(origIdx)
    if (intraMode.value === 'cumulative') {
      darkData.push(p.darkNetYi)
      regData.push(p.regularNetYi)
      totalData.push(p.mainNetYi)
    } else {
      darkData.push(p.deltaDarkNetYi)
      regData.push(p.deltaRegularNetYi)
      totalData.push(p.deltaMainNetYi)
    }
    const dv = p.deltaDarkNetYi
    deltaData.push(dv === null || dv === undefined
      ? null
      : { value: dv, itemStyle: { color: dv >= 0 ? colors.barPos : colors.barNeg, borderRadius: [1, 1, 0, 0] } })
  }

  const pushNull = (lbl) => {
    labels.push(lbl)
    slotToPt.push(-1)
    darkData.push(null)
    regData.push(null)
    totalData.push(null)
    deltaData.push(null)
  }

  pts.forEach((p, idx) => {
    if (idx > 0 && amPts.length && pmPts.length && Number(pts[idx - 1].session) === 0 && Number(p.session) === 1) {
      lunchSlotIdx = labels.length
      pushNull('午休')
    } else if (p.gapBefore) {
      pushNull('')
    }
    pushPoint(p, idx)
  })
  intradayChart._slotToPt = slotToPt

  const activeSlot = slotToPt.indexOf(Math.max(0, Math.min(intraCursorIdx.value, pts.length - 1)))
  const cursorMark = activeSlot >= 0
    ? {
        silent: true,
        symbol: 'none',
        lineStyle: { color: isDark ? '#94a3b8' : '#64748b', type: 'dashed', width: 1 },
        label: { show: false },
        data: [{ xAxis: activeSlot }],
      }
    : undefined

  const lunchArea = lunchSlotIdx >= 0
    ? {
        silent: true,
        itemStyle: { color: gapFill },
        label: { show: true, position: 'insideTop', formatter: '午休', color: theme.textColor, fontSize: 10, opacity: 0.7 },
        data: [[{ xAxis: lunchSlotIdx }, { xAxis: lunchSlotIdx }]],
      }
    : undefined

  const grids = showBars
    ? [
        { left: 52, right: 24, top: 24, height: '56%' },
        { left: 52, right: 24, top: '74%', bottom: 26 },
      ]
    : [{ left: 52, right: 24, top: 24, bottom: 28 }]

  const xAxes = showBars
    ? [
        {
          type: 'category',
          gridIndex: 0,
          data: labels,
          boundaryGap: pts.length <= 2,
          axisLine: { lineStyle: { color: lineCol } },
          axisTick: { show: false },
          axisLabel: { show: false },
        },
        {
          type: 'category',
          gridIndex: 1,
          data: labels,
          boundaryGap: pts.length <= 2,
          axisLine: { lineStyle: { color: lineCol } },
          axisTick: { show: false },
          axisLabel: { color: theme.textColor, fontSize: 10, hideOverlap: true },
        },
      ]
    : [
        {
          type: 'category',
          gridIndex: 0,
          data: labels,
          boundaryGap: pts.length <= 2,
          axisLine: { lineStyle: { color: lineCol } },
          axisTick: { show: false },
          axisLabel: { color: theme.textColor, fontSize: 10, hideOverlap: true },
        },
      ]

  const yAxes = showBars
    ? [
        {
          type: 'value',
          gridIndex: 0,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: theme.textColor, fontSize: 10 },
          splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
        },
        {
          type: 'value',
          gridIndex: 1,
          name: '暗盘区间',
          nameTextStyle: { color: theme.textColor, fontSize: 10, opacity: 0.72 },
          splitNumber: 2,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: theme.textColor, fontSize: 9 },
          splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
        },
      ]
    : [
        {
          type: 'value',
          gridIndex: 0,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: theme.textColor, fontSize: 10 },
          splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
        },
      ]

  const series = []
  if (intraVisible.total) {
    series.push({
      name: '主力（含暗盘）',
      type: 'line',
      xAxisIndex: 0,
      yAxisIndex: 0,
      connectNulls: false,
      showSymbol: pts.length <= 3,
      symbolSize: 6,
      smooth: false,
      lineStyle: { color: colors.total, width: 1.8, type: 'dashed' },
      itemStyle: { color: colors.total },
      data: totalData,
      markLine: cursorMark,
      markArea: lunchArea,
    })
  }
  if (intraVisible.regular) {
    series.push({
      name: '明盘资金',
      type: 'line',
      xAxisIndex: 0,
      yAxisIndex: 0,
      connectNulls: false,
      showSymbol: pts.length <= 3,
      symbolSize: 6,
      smooth: false,
      lineStyle: { color: colors.regular, width: 2 },
      itemStyle: { color: colors.regular },
      data: regData,
      markLine: !intraVisible.total ? cursorMark : undefined,
      markArea: !intraVisible.total ? lunchArea : undefined,
    })
  }
  if (intraVisible.dark) {
    series.push({
      name: '暗盘资金',
      type: 'line',
      xAxisIndex: 0,
      yAxisIndex: 0,
      connectNulls: false,
      showSymbol: pts.length <= 3,
      symbolSize: 7,
      smooth: false,
      lineStyle: { color: colors.dark, width: 2.5 },
      itemStyle: { color: colors.dark },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: isDark ? 'rgba(251,120,140,0.22)' : 'rgba(215,78,97,0.16)' },
          { offset: 1, color: isDark ? 'rgba(251,120,140,0.01)' : 'rgba(215,78,97,0.01)' },
        ]),
      },
      data: darkData,
      markLine: !intraVisible.total && !intraVisible.regular ? cursorMark : undefined,
      markArea: !intraVisible.total && !intraVisible.regular ? lunchArea : undefined,
    })
  }
  if (showBars) {
    series.push({
      name: '暗盘区间变化',
      type: 'bar',
      xAxisIndex: 1,
      yAxisIndex: 1,
      barMaxWidth: 10,
      data: deltaData,
      markLine: cursorMark,
    })
  }

  intradayChart.setOption({
    animationDuration: 220,
    axisPointer: { link: showBars ? [{ xAxisIndex: 'all' }] : undefined },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: theme.backgroundColor,
      borderColor: theme.axisLineColor,
      borderWidth: 1,
      textStyle: { color: theme.textColor, fontSize: 12 },
      formatter: (items) => {
        if (!Array.isArray(items) || !items.length) return ''
        const idx = items[0].dataIndex
        const origIdx = slotToPt[idx]
        if (origIdx === undefined || origIdx < 0) return ''
        const p = pts[origIdx]
        const lines = [`<strong>${p.time}</strong> <span style="opacity:.7">${intraMode.value === 'cumulative' ? '累计净额' : '区间净额'}</span>`]
        const mapVal = (k) => (intraMode.value === 'cumulative' ? p[`${k}Yi`] : p[`delta${k[0].toUpperCase()}${k.slice(1)}Yi`])
        if (intraVisible.dark) lines.push(`暗盘：${formatYi(mapVal('darkNet'))}`)
        if (intraVisible.regular) lines.push(`明盘：${formatYi(mapVal('regularNet'))}`)
        if (intraVisible.total) lines.push(`主力(含暗盘)：${formatYi(mapVal('mainNet'))}`)
        if (showBars) lines.push(`暗盘区间变化：${formatYi(p.deltaDarkNetYi)}`)
        if (p.gapBefore && (intraMode.value === 'interval' || showBars)) {
          lines.push('<span style="opacity:.7">前序存在采样缺口，不做区间差值</span>')
        }
        return lines.join('<br/>')
      },
    },
    grid: grids,
    xAxis: xAxes,
    yAxis: yAxes,
    series,
  }, true)
  intradayChart.resize()
}

function renderHistoryChart() {
  const el = historyChartRef.value
  const list = detailData.value?.history || []
  if (!el || el.clientWidth <= 0 || el.clientHeight <= 0 || !list.length) return
  if (historyChart && historyChart.getDom() !== el) {
    historyChart.dispose()
    historyChart = null
  }
  if (!historyChart) {
    historyChart = echarts.init(el)
  }
  const theme = getChartTheme()
  const isDark = document.documentElement.classList.contains('dark')
  const darkCol = isDark ? '#5f9cf6' : '#2563eb'
  const regCol = isDark ? '#94a3b8' : '#64748b'
  const lineCol = theme.splitLineColor || (isDark ? 'rgba(148,163,184,0.2)' : '#e2e8f0')

  historyChart.setOption({
    animationDuration: 240,
    grid: { left: 46, right: 14, top: 16, bottom: 26 },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: theme.backgroundColor,
      borderColor: theme.axisLineColor,
      borderWidth: 1,
      textStyle: { color: theme.textColor, fontSize: 12 },
    },
    xAxis: {
      type: 'category',
      data: list.map(h => h.tradeDate.slice(5)),
      axisLine: { lineStyle: { color: lineCol } },
      axisTick: { show: false },
      axisLabel: { color: theme.textColor, fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: theme.textColor, fontSize: 10 },
      splitLine: { lineStyle: { color: lineCol, type: 'dashed' } },
    },
    series: [
      {
        name: '暗盘净额(亿)',
        type: 'bar',
        barMaxWidth: 18,
        itemStyle: { color: darkCol, borderRadius: [2, 2, 0, 0] },
        data: list.map(h => h.darkNetYi),
      },
      {
        name: '明盘净额(亿)',
        type: 'bar',
        barMaxWidth: 18,
        itemStyle: { color: regCol, borderRadius: [2, 2, 0, 0], opacity: 0.72 },
        data: list.map(h => h.regularNetYi),
      },
    ],
  }, true)
  historyChart.resize()
}

// ── 数据请求（含竞态取消与按榜单/日期隔离） ──────────────────────

function extractErrorMessage(err, fallback = '请求失败，请稍后重试') {
  return err?.response?.data?.message || err?.response?.data?.detail || err?.message || fallback
}

function matchesScope(scope, reqTab, reqDate) {
  if (!scope.tab || scope.tab !== reqTab) return false
  if (!reqDate) return true
  return scope.date === reqDate
}

function resetOverviewState() {
  overviewScope.tab = ''
  overviewScope.date = ''
  overviewMeta.tradeDate = ''
  overviewMeta.sourceTime = ''
  overviewMeta.fetchedAt = ''
  overviewMeta.totalExpected = 0
  overviewMeta.totalSaved = 0
  overviewMeta.isFinal = false
  overviewMeta.degraded = false
  overviewMeta.notice = null
  Object.assign(kpis, {
    totalCount: 0,
    inflowCount: 0,
    outflowCount: 0,
    flatCount: 0,
    divergeCount: 0,
    highActivityCount: 0,
    darkSumYi: null,
    regularSumYi: null,
    topInflow: null,
    topOutflow: null,
  })
  bars.value = []
  Object.assign(scatter, {
    counts: { pp: 0, pn: 0, np: 0, nn: 0, zero: 0, unknown: 0 },
    points: [],
    plottedCount: 0,
    totalPlottable: 0,
    scope: activeTab.value === 'stock' ? scatterScope.value : 'all',
  })
  scatterChart?.clear()
}

function resetRankingState() {
  rankingScope.tab = ''
  rankingScope.date = ''
  ranking.items = []
  ranking.total = 0
  ranking.allTotal = 0
  ranking.page = 1
  ranking.pageSize = pageSize.value
  ranking.totalPages = 1
}

function resetIntradayState() {
  intradayScope.tab = ''
  intradayScope.date = ''
  intraday.code = ''
  intraday.name = ''
  intraday.tradeDate = ''
  intraday.collectorStatus = null
  intraday.symbols = []
  intraday.points = []
  intraCursorIdx.value = 0
  if (intradayChart) {
    intradayChart.dispose()
    intradayChart = null
  }
}

async function loadDates() {
  const seq = ++datesSeq
  datesCtrl?.abort()
  datesCtrl = new AbortController()
  try {
    const res = await getDarkPoolDates({
      signal: datesCtrl.signal,
      _silent: true,
    })
    if (seq !== datesSeq) return { ok: false, canceled: true }
    if (!res?.success || !res.data) {
      throw new Error(res?.message || '获取暗盘交易日列表失败')
    }
    availableDates.value = res.data.dates || []
    if (!selectedDate.value && res.data.latestDate) {
      selectedDate.value = res.data.latestDate
    }
    return { ok: true }
  } catch (err) {
    if (isRequestCanceled(err) || seq !== datesSeq) return { ok: false, canceled: true }
    console.warn('获取暗盘交易日列表失败', err)
    return { ok: false, error: extractErrorMessage(err, '获取交易日列表失败') }
  }
}

async function fetchOverview(silent = false, forceRefresh = false) {
  const reqTab = activeTab.value
  const reqDate = selectedDate.value
  const seq = ++overviewSeq
  overviewCtrl?.abort()
  overviewCtrl = new AbortController()
  if (!silent) overviewLoading.value = true
  try {
    const params = {
      tab: reqTab,
      bar_mode: barMode.value,
      scatter_scope: reqTab === 'stock' ? scatterScope.value : 'all',
    }
    if (reqDate) params.trade_date = reqDate
    if (forceRefresh) params.force_refresh = true

    const res = await getDarkPoolOverview(params, {
      signal: overviewCtrl.signal,
      _silent: silent,
    })
    if (seq !== overviewSeq) return { ok: false, canceled: true }
    if (!res?.success || !res.data) {
      throw new Error(res?.message || '获取暗盘概览失败')
    }
    const d = res.data
    errorMsg.value = ''
    overviewError.value = ''
    overviewScope.tab = reqTab
    overviewScope.date = d.tradeDate || reqDate || ''
    overviewMeta.tradeDate = d.tradeDate || ''
    overviewMeta.sourceTime = d.sourceTime || ''
    overviewMeta.fetchedAt = d.fetchedAt || ''
    overviewMeta.totalExpected = d.totalExpected || 0
    overviewMeta.totalSaved = d.totalSaved || 0
    overviewMeta.isFinal = Boolean(d.isFinal)
    overviewMeta.degraded = Boolean(d.degraded)
    overviewMeta.notice = d.notice || null

    if (d.tradeDate && !selectedDate.value) {
      selectedDate.value = d.tradeDate
    }

    Object.assign(kpis, d.kpis || {})
    bars.value = d.bars?.items || []
    Object.assign(scatter, d.scatter || {
      counts: { pp: 0, pn: 0, np: 0, nn: 0, zero: 0, unknown: 0 },
      points: [],
      plottedCount: 0,
      totalPlottable: 0,
      scope: 'top200',
    })

    await nextTick()
    renderScatterChart()
    return { ok: true }
  } catch (err) {
    if (isRequestCanceled(err) || seq !== overviewSeq) return { ok: false, canceled: true }
    const msg = extractErrorMessage(err, '暗盘资金概览暂不可用')
    overviewError.value = msg
    if (!matchesScope(overviewScope, reqTab, reqDate)) {
      resetOverviewState()
      errorMsg.value = msg
    }
    return { ok: false, error: msg }
  } finally {
    if (seq === overviewSeq) overviewLoading.value = false
  }
}

async function fetchRanking(silent = false) {
  const reqTab = activeTab.value
  const reqDate = selectedDate.value
  const seq = ++rankingSeq
  rankingCtrl?.abort()
  rankingCtrl = new AbortController()
  if (!silent) rankingLoading.value = true
  try {
    const params = {
      tab: reqTab,
      dir: dirFilter.value,
      quad: quadFilter.value,
      q: searchQuery.value.trim(),
      sort_by: sortBy.value,
      sort_order: sortOrder.value,
      page: page.value,
      page_size: pageSize.value,
    }
    if (reqDate) params.trade_date = reqDate

    const res = await getDarkPoolRanking(params, {
      signal: rankingCtrl.signal,
      _silent: silent,
    })
    if (seq !== rankingSeq) return { ok: false, canceled: true }
    if (!res?.success || !res.data) {
      throw new Error(res?.message || '获取暗盘榜单失败')
    }
    const d = res.data
    rankingError.value = ''
    rankingScope.tab = reqTab
    rankingScope.date = d.tradeDate || reqDate || ''
    ranking.items = d.items || []
    ranking.total = d.total || 0
    ranking.allTotal = d.allTotal || 0
    ranking.page = d.page || 1
    ranking.pageSize = d.pageSize || pageSize.value
    ranking.totalPages = d.totalPages || 1
    return { ok: true }
  } catch (err) {
    if (isRequestCanceled(err) || seq !== rankingSeq) return { ok: false, canceled: true }
    const msg = extractErrorMessage(err, '暗盘资金榜单暂不可用')
    rankingError.value = msg
    if (!matchesScope(rankingScope, reqTab, reqDate)) {
      resetRankingState()
    }
    return { ok: false, error: msg }
  } finally {
    if (seq === rankingSeq) rankingLoading.value = false
  }
}

async function fetchIntraday(silent = false, targetCode = '') {
  const reqTab = activeTab.value
  const reqDate = selectedDate.value
  const seq = ++intradaySeq
  intradayCtrl?.abort()
  intradayCtrl = new AbortController()
  if (!silent) intradayLoading.value = true
  try {
    const params = { tab: reqTab }
    if (reqDate) params.trade_date = reqDate
    const code = targetCode || intraday.code
    if (code) params.code = code
    const res = await getDarkPoolIntraday(params, {
      signal: intradayCtrl.signal,
      _silent: true,
    })
    if (seq !== intradaySeq) return { ok: false, canceled: true }
    if (!res?.success || !res.data) {
      throw new Error(res?.message || '获取盘中分时数据失败')
    }
    const d = res.data
    intradayError.value = ''
    intradayScope.tab = reqTab
    intradayScope.date = d.tradeDate || reqDate || ''
    intraday.code = d.code || ''
    intraday.name = d.name || ''
    intraday.tradeDate = d.tradeDate || ''
    intraday.intervalLabel = d.intervalLabel || (reqTab === 'stock' ? '5分钟采样' : '1分钟采样')
    intraday.collectorStatus = d.collectorStatus || null
    intraday.symbols = d.symbols || []
    intraday.points = d.points || []
    intraCursorIdx.value = Math.max(0, intraday.points.length - 1)

    await nextTick()
    if (intraday.points.length) {
      renderIntradayChart()
    } else if (intradayChart) {
      intradayChart.dispose()
      intradayChart = null
    }
    return { ok: true }
  } catch (err) {
    if (isRequestCanceled(err) || seq !== intradaySeq) return { ok: false, canceled: true }
    const msg = extractErrorMessage(err, '盘中分时采样暂不可用')
    intradayError.value = msg
    if (!matchesScope(intradayScope, reqTab, reqDate)) {
      resetIntradayState()
    }
    return { ok: false, error: msg }
  } finally {
    if (seq === intradaySeq) intradayLoading.value = false
  }
}

function chooseIntraday(code, scroll = false) {
  if (!code) return
  if (scroll) detailVisible.value = false
  fetchIntraday(false, code)
  if (scroll && intradaySectionRef.value) {
    nextTick(() => {
      intradaySectionRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }
}

function handleIntraModeChange(mode) {
  if (intraMode.value === mode) return
  intraMode.value = mode
  nextTick(() => renderIntradayChart())
}

function toggleIntraSeries(key) {
  const visibleCount = Object.values(intraVisible).filter(Boolean).length
  if (intraVisible[key] && visibleCount <= 1) {
    ElMessage.warning('至少保留一条资金曲线')
    return
  }
  intraVisible[key] = !intraVisible[key]
  nextTick(() => renderIntradayChart())
}

function resetIntraCursor() {
  intraCursorIdx.value = Math.max(0, intraday.points.length - 1)
  renderIntradayChart()
}

function handleIntraKeydown(e) {
  if (!intraday.points.length) return
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight' || e.key === 'Home' || e.key === 'End') {
    e.preventDefault()
    if (e.key === 'Home') intraCursorIdx.value = 0
    else if (e.key === 'End') intraCursorIdx.value = intraday.points.length - 1
    else intraCursorIdx.value = Math.max(0, Math.min(intraday.points.length - 1, intraCursorIdx.value + (e.key === 'ArrowRight' ? 1 : -1)))
    renderIntradayChart()
  }
}

async function loadAll(silent = false, forceRefresh = false) {
  const results = await Promise.all([
    fetchOverview(silent, forceRefresh),
    fetchRanking(silent),
    fetchIntraday(silent),
  ])
  const total = results.length
  const okCount = results.filter(r => r?.ok).length
  const canceledCount = results.filter(r => r?.canceled).length
  const failedCount = total - okCount - canceledCount
  if (canceledCount === total) {
    return { ok: false, partial: false, failed: false, canceled: true, interrupted: false }
  }
  if (okCount === total) {
    return { ok: true, partial: false, failed: false, canceled: false, interrupted: false }
  }
  if (failedCount === total) {
    return { ok: false, partial: false, failed: true, canceled: false, interrupted: false }
  }
  return {
    ok: false,
    partial: okCount > 0 || failedCount > 0,
    failed: false,
    canceled: false,
    interrupted: canceledCount > 0,
  }
}

async function handleManualRefresh() {
  if (!isPageActive) return
  const seq = ++refreshSeq
  refreshing.value = true
  try {
    const datesRes = await loadDates()
    if (datesRes?.canceled || !isPageActive || seq !== refreshSeq) return
    const loadRes = await loadAll(false, false)
    if (loadRes?.canceled || loadRes?.interrupted || !isPageActive || seq !== refreshSeq) return
    if (datesRes.ok && loadRes.ok) {
      ElMessage.success('已同步最新暗盘快照')
    } else if (loadRes.failed && !datesRes.ok) {
      ElMessage.error('暗盘数据刷新失败，请稍后重试')
    } else if (loadRes.failed) {
      ElMessage.error('暗盘快照刷新失败，请检查接口状态后重试')
    } else {
      ElMessage.warning('部分暗盘数据刷新失败，已展示最新可用状态')
    }
  } finally {
    if (seq === refreshSeq) refreshing.value = false
  }
}

function handleTabChange(tab) {
  if (activeTab.value === tab) return
  refreshSeq += 1
  refreshing.value = false
  activeTab.value = tab
  dirFilter.value = 'all'
  quadFilter.value = 'all'
  searchInput.value = ''
  searchQuery.value = ''
  sortBy.value = 'darkNet'
  sortOrder.value = 'desc'
  page.value = 1
  detailVisible.value = false
  errorMsg.value = ''
  overviewError.value = ''
  rankingError.value = ''
  intradayError.value = ''
  intraday.code = ''
  loadAll(false)
}

function handleDateChange() {
  refreshSeq += 1
  refreshing.value = false
  page.value = 1
  detailVisible.value = false
  errorMsg.value = ''
  overviewError.value = ''
  rankingError.value = ''
  intradayError.value = ''
  intraday.code = ''
  loadAll(false)
}

function handleBarModeChange(mode) {
  if (barMode.value === mode) return
  barMode.value = mode
  fetchOverview(false)
}

function handleScatterScopeChange(scope) {
  if (scatterScope.value === scope) return
  scatterScope.value = scope
  fetchOverview(false)
}

function toggleQuadFilter(q) {
  quadFilter.value = quadFilter.value === q ? 'all' : q
  page.value = 1
  renderScatterChart()
  fetchRanking(false)
}

function handleDirFilterChange(d) {
  dirFilter.value = d
  page.value = 1
  fetchRanking(false)
}

function handleSearchInput() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    searchQuery.value = searchInput.value
    page.value = 1
    fetchRanking(false)
  }, 260)
}

function handlePageSizeChange() {
  page.value = 1
  fetchRanking(false)
}

function handleSort(field) {
  if (sortBy.value === field) {
    sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortBy.value = field
    sortOrder.value = field === 'name' ? 'asc' : 'desc'
  }
  page.value = 1
  fetchRanking(false)
}

function goPage(p) {
  if (p < 1 || p > ranking.totalPages || p === page.value) return
  page.value = p
  fetchRanking(false)
}

function resetFilters() {
  dirFilter.value = 'all'
  quadFilter.value = 'all'
  searchInput.value = ''
  searchQuery.value = ''
  sortBy.value = 'darkNet'
  sortOrder.value = 'desc'
  page.value = 1
  renderScatterChart()
  fetchRanking(false)
}

async function openDetail(code) {
  if (!code) return
  const seq = ++detailSeq
  detailCtrl?.abort()
  detailCtrl = new AbortController()
  detailCode.value = code
  detailLoadingName.value =
    ranking.items.find(r => r.code === code)?.name ||
    bars.value.find(r => r.code === code)?.name ||
    ''
  detailVisible.value = true
  detailLoading.value = true
  detailError.value = ''
  detailData.value = null
  try {
    const params = { tab: activeTab.value }
    if (selectedDate.value) params.trade_date = selectedDate.value
    const res = await getDarkPoolDetail(code, params, {
      signal: detailCtrl.signal,
      _silent: true,
    })
    if (seq !== detailSeq) return
    if (!res?.success || !res.data) {
      detailError.value = res?.message || '未找到该标的详情'
      return
    }
    detailData.value = res.data
    detailLoading.value = false
    await nextTick()
    renderHistoryChart()
  } catch (err) {
    if (isRequestCanceled(err) || seq !== detailSeq) return
    detailError.value = '获取详情失败，请稍后重试'
  } finally {
    if (seq === detailSeq) detailLoading.value = false
  }
}

function handleDrawerOpened() {
  stopHistoryObserver?.()
  stopHistoryObserver = observeChartContainer(historyChartRef, {
    onEnsure: () => {
      if (!historyChart && detailData.value?.history?.length) {
        renderHistoryChart()
        return true
      }
      return false
    },
    onResize: () => historyChart?.resize(),
  })
  if (detailData.value?.history?.length) {
    nextTick(() => renderHistoryChart())
  }
}

watch(detailDrawerWidth, () => {
  if (!detailVisible.value || !historyChart) return
  nextTick(() => historyChart?.resize())
  setTimeout(() => historyChart?.resize(), 320)
})

function handleDrawerClosed() {
  detailCtrl?.abort()
  stopHistoryObserver?.()
  stopHistoryObserver = null
  historyChart?.dispose()
  historyChart = null
}

async function handleExport() {
  if (exporting.value) return
  exporting.value = true
  try {
    const params = {
      tab: activeTab.value,
      dir: dirFilter.value,
      quad: quadFilter.value,
      q: searchQuery.value.trim(),
      sort_by: sortBy.value,
      sort_order: sortOrder.value,
    }
    if (selectedDate.value) params.trade_date = selectedDate.value
    const blob = await exportDarkPoolCsv(params)
    const url = URL.createObjectURL(new Blob([blob], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `暗盘资金_${currentTabLabel.value}_${overviewMeta.tradeDate || selectedDate.value || 'latest'}.csv`
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success('已开始下载暗盘资金 CSV')
  } catch (err) {
    if (!isRequestCanceled(err)) {
      ElMessage.warning('导出失败，请稍后重试')
    }
  } finally {
    exporting.value = false
  }
}

function attachListeners() {
  if (listenersActive) return
  listenersActive = true
  stopIntradayObserver = observeChartContainer(intradayChartRef, {
    onEnsure: () => {
      if (!intradayChart && intraday.points.length) {
        renderIntradayChart()
        return true
      }
      return false
    },
    onResize: () => intradayChart?.resize(),
  })
  stopScatterObserver = observeChartContainer(scatterChartRef, {
    onEnsure: () => {
      if (!scatterChart && scatter.points.length) {
        renderScatterChart()
        return true
      }
      return false
    },
    onResize: () => scatterChart?.resize(),
  })
  stopThemeListener = onChartThemeChange(() => {
    renderScatterChart()
    if (intraday.points.length) renderIntradayChart()
    if (detailVisible.value && detailData.value?.history?.length) {
      renderHistoryChart()
    }
  })
}

function detachListeners() {
  if (!listenersActive) return
  listenersActive = false
  stopIntradayObserver?.()
  stopIntradayObserver = null
  stopScatterObserver?.()
  stopScatterObserver = null
  stopThemeListener?.()
  stopThemeListener = null
}

function cancelAllPending() {
  clearTimeout(searchTimer)
  searchTimer = null
  datesCtrl?.abort()
  overviewCtrl?.abort()
  rankingCtrl?.abort()
  intradayCtrl?.abort()
  detailCtrl?.abort()
}

// 接入全局自动刷新（60 秒静默读库，不传 force_refresh）
useAutoRefresh('CapitalDarkPool', () => {
  if (isPageActive) return loadAll(true, false)
})

async function activatePage() {
  // KeepAlive 首次进入会同时调用 mounted 和 activated。
  if (isPageActive) return
  isPageActive = true
  attachListeners()
  nextTick(() => {
    intradayChart?.resize()
    scatterChart?.resize()
    historyChart?.resize()
  })
  const hasDates = availableDates.value.length > 0
  if (!hasDates) {
    const datesRes = await loadDates()
    if (datesRes?.canceled || !isPageActive) return
  }
  await loadAll(hasDates, false)
}

onMounted(activatePage)
onActivated(activatePage)

onDeactivated(() => {
  isPageActive = false
  refreshSeq += 1
  refreshing.value = false
  cancelAllPending()
  detachListeners()
})

onUnmounted(() => {
  isPageActive = false
  refreshSeq += 1
  refreshing.value = false
  cancelAllPending()
  detachListeners()
  stopHistoryObserver?.()
  stopHistoryObserver = null
  intradayChart?.dispose()
  intradayChart = null
  scatterChart?.dispose()
  scatterChart = null
  historyChart?.dispose()
  historyChart = null
})
</script>

<style scoped lang="scss">
.dark-pool-page {
  --dp-bg: var(--bg-color-page, var(--el-bg-color-page));
  --dp-surface: var(--card-bg-color, var(--dash-metric-bg));
  --dp-surface2: var(--dash-box-bg);
  --dp-surface3: var(--dash-tab-hover);
  --dp-line: var(--dash-panel-border-color, var(--border-color-light));
  --dp-grid: var(--dash-grid-border);
  --dp-hover: var(--dash-row-hover);
  --dp-text: var(--dash-text-label, var(--text-color-primary));
  --dp-sub: var(--dash-text-sub, var(--text-color-regular));
  --dp-muted: var(--text-color-secondary, #64748b);
  --dp-accent: var(--el-color-primary, #2563eb);
  --dp-accent-bg: color-mix(in srgb, var(--dp-accent) 14%, transparent);
  --dp-rise: var(--color-rise, #ef4444);
  --dp-fall: var(--color-fall, #10b981);
  --dp-amber: var(--el-color-warning, #d97706);
  --dp-bar-dark: var(--el-color-primary, #3b82f6);
  --dp-bar-reg: var(--dash-text-sub, #94a3b8);

  min-height: 100%;
  background: var(--dp-bg);
  color: var(--dp-text);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.dp-wrap {
  max-width: 1700px;
  margin: 0 auto;
  padding: 20px 24px 36px;
}

.dp-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  margin-bottom: 14px;
}

.dp-eyebrow {
  font-size: 12px;
  color: var(--dp-muted);
  margin-bottom: 4px;
}

.dp-title {
  margin: 0 0 4px;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--dp-text);
}

.dp-subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--dp-muted);
}

.dp-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.dp-datebox {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--dp-muted);
}

.dp-date-select {
  width: 186px;
}

.dp-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 13px;
  border-radius: 7px;
  border: 1px solid var(--dp-line);
  background: var(--dp-surface2);
  color: var(--dp-text);
  font-size: 13px;
  font-weight: 500;
  font-family: var(--font-family-sans);
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s, background-color 0.15s;

  &:hover:not(:disabled) {
    background: var(--dp-hover);
    border-color: var(--dp-accent);
  }

  &:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  &.dp-btn-primary {
    background: var(--dp-accent-bg);
    color: var(--dp-accent);
    border-color: color-mix(in srgb, var(--dp-accent) 32%, transparent);
    font-weight: 600;
  }

  &.dp-btn-ghost {
    background: transparent;
  }

  &.dp-btn-small {
    font-size: 12px;
    padding: 5px 10px;
  }
}

.is-spinning {
  animation: dp-spin 0.9s linear infinite;
}

@keyframes dp-spin {
  to {
    transform: rotate(360deg);
  }
}

.dp-notice {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 13px;
  margin-bottom: 14px;
  border-radius: 8px;
  font-size: 12px;
  color: var(--dp-amber);
  background: color-mix(in srgb, var(--dp-amber) 8%, var(--dp-surface));
  border: 1px solid color-mix(in srgb, var(--dp-amber) 24%, var(--dp-line));

  &.is-degraded {
    border-color: color-mix(in srgb, var(--dp-amber) 50%, var(--dp-line));
    background: color-mix(in srgb, var(--dp-amber) 14%, var(--dp-surface));
  }
}

.dp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--dp-amber);
  flex: none;
}

.dp-notice-text {
  line-height: 1.5;
}

.dp-notice-link {
  margin-left: auto;
  color: var(--dp-accent);
  white-space: nowrap;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

.dp-error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  margin-bottom: 14px;
  border-radius: 8px;
  background: color-mix(in srgb, var(--dp-rise) 10%, var(--dp-surface));
  border: 1px solid color-mix(in srgb, var(--dp-rise) 30%, var(--dp-line));
  color: var(--dp-rise);
  font-size: 13px;
}

.dp-inline-warn {
  margin: 8px 16px 0;
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--dp-amber);
  background: color-mix(in srgb, var(--dp-amber) 10%, var(--dp-surface));
  border: 1px solid color-mix(in srgb, var(--dp-amber) 28%, var(--dp-line));
}

.dp-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.dp-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 9px;
  background: var(--dp-surface);
  border: 1px solid var(--dp-line);
}

.dp-tab {
  border: 0;
  background: transparent;
  color: var(--dp-muted);
  font-size: 13px;
  font-weight: 600;
  font-family: var(--font-family-sans);
  padding: 8px 20px;
  border-radius: 6px;
  cursor: pointer;
  transition: background-color 0.15s, color 0.15s;

  &.active {
    background: var(--dp-accent-bg);
    color: var(--dp-accent);
  }
}

.dp-scope {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--dp-muted);
}

.dp-status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--dp-muted);

  &.is-live {
    background: var(--dp-fall);
  }

  &.is-final {
    background: var(--dp-accent);
  }

  &.is-warn {
    background: var(--dp-amber);
  }
}

.dp-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.dp-metric {
  background: var(--dp-surface);
  border: 1px solid var(--dp-line);
  border-radius: 10px;
  padding: 15px 17px;
  min-height: 100px;
  box-shadow: var(--dash-panel-shadow, none);
}

.dp-metric-label {
  font-size: 12px;
  color: var(--dp-muted);
}

.dp-metric-value {
  margin-top: 7px;
  font-size: 26px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--dp-text);
  font-variant-numeric: tabular-nums;
}

.dp-unit {
  font-size: 13px;
  font-weight: 500;
  margin-left: 3px;
}

.dp-metric-hint {
  margin-top: 6px;
  font-size: 11px;
  color: var(--dp-muted);
}

.dp-pos {
  color: var(--color-rise, #ef4444) !important;
}

.dp-neg {
  color: var(--color-fall, #10b981) !important;
}

.dp-muted {
  color: var(--text-color-secondary, #64748b) !important;
}

.dp-sep {
  color: var(--dp-muted);
  font-weight: 400;
}

/* ── V3.0 暗盘资金分时流向面板 ── */
.dp-intraday {
  margin-bottom: 14px;
  scroll-margin-top: 76px;
}

.dp-intra-head {
  align-items: flex-start;
  padding-bottom: 12px;
}

.dp-intra-title {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
}

.dp-sample-tag {
  font-size: 11px;
  font-weight: 500;
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--dp-surface3);
  color: var(--dp-muted);
  white-space: nowrap;

  &.is-throttled {
    color: var(--dp-amber);
    background: color-mix(in srgb, var(--dp-amber) 14%, transparent);
  }

  &.is-cooldown {
    color: var(--dp-rise);
    background: color-mix(in srgb, var(--dp-rise) 14%, transparent);
  }
}

.dp-intra-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.dp-intra-select {
  width: 176px;
}

.dp-intra-summary {
  margin: 0 18px 12px;
  border: 1px solid var(--dp-line);
  border-radius: 9px;
  background: var(--dp-surface2);
  display: grid;
  grid-template-columns: 1fr 1fr 1.05fr minmax(140px, 0.78fr);
  overflow: hidden;
}

.dp-intra-stat {
  padding: 11px 14px;
  border-right: 1px solid var(--dp-line);
  min-width: 0;

  &:last-child {
    border-right: 0;
  }

  &.is-info {
    background: color-mix(in srgb, var(--dp-accent) 5%, var(--dp-surface2));
  }
}

.dp-intra-stat-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--dp-muted);
  white-space: nowrap;
}

.dp-intra-swatch {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;

  &.is-dark {
    background: #fb788c;
  }

  &.is-reg {
    background: #60a9fa;
  }

  &.is-total {
    background: #eab95f;
  }
}

.dp-intra-value {
  margin: 4px 0 2px;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--dp-text);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.dp-intra-note {
  font-size: 11px;
  color: var(--dp-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dp-intra-plot {
  margin: 0 18px;
  border: 1px solid var(--dp-line);
  border-radius: 9px;
  background: var(--dp-surface2);
  padding: 0 10px 8px;
  overflow: hidden;
}

.dp-plot-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 4px 2px;
  flex-wrap: wrap;
}

.dp-plot-caption {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--dp-sub);
  white-space: nowrap;

  strong {
    color: var(--dp-text);
    font-weight: 600;
  }
}

.dp-session-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--dp-accent);
}

.dp-series-list {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.dp-series-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 0;
  background: transparent;
  color: var(--dp-sub);
  font-size: 12px;
  font-family: var(--font-family-sans);
  cursor: pointer;
  padding: 4px 0;
  white-space: nowrap;

  i {
    display: inline-block;
    width: 16px;
    height: 0;
    border-top: 2px solid #fb788c;
  }

  &.is-reg i {
    border-top-color: #60a9fa;
  }

  &.is-total i {
    border-top-color: #eab95f;
    border-top-style: dashed;
  }

  &[aria-pressed='false'] {
    opacity: 0.38;
    text-decoration: line-through;
  }

  &:hover {
    color: var(--dp-text);
  }
}

.dp-intraday-chart {
  width: 100%;
  height: 310px;
  outline: none;

  &:focus-visible {
    outline: 2px solid var(--dp-accent);
    outline-offset: -2px;
    border-radius: 6px;
  }
}

.dp-intra-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 18px 13px;
  flex-wrap: wrap;
}

.dp-intra-slider {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: var(--dp-muted);
  white-space: nowrap;

  input {
    width: 138px;
    accent-color: var(--dp-accent);
    cursor: pointer;
  }
}

.dp-timeline-note {
  font-size: 11px;
  color: var(--dp-muted);
}

.dp-intra-empty {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 18px;
  font-size: 12px;
  color: var(--dp-muted);

  strong {
    color: var(--dp-text);
  }
}

.dp-name-line {
  display: flex;
  align-items: center;
  gap: 7px;
}

.dp-intra-pick {
  border: 1px solid var(--dp-line);
  background: var(--dp-surface2);
  color: var(--dp-accent);
  border-radius: 4px;
  font-size: 10px;
  font-family: var(--font-family-sans);
  padding: 1px 5px;
  line-height: 15px;
  cursor: pointer;
  opacity: 0.78;
  white-space: nowrap;

  &:hover,
  &.selected {
    opacity: 1;
    border-color: var(--dp-accent);
    background: var(--dp-accent-bg);
  }
}

.dp-detail-intra-bar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 10px;
}

.dp-analysis {
  display: grid;
  grid-template-columns: 1.08fr 1fr;
  gap: 14px;
  margin-bottom: 16px;
}

.dp-panel {
  background: var(--dp-surface);
  border: 1px solid var(--dp-line);
  border-radius: 10px;
  min-width: 0;
  overflow: hidden;
  box-shadow: var(--dash-panel-shadow, none);
}

.dp-panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 15px 18px 10px;

  h2 {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--dp-text);
  }
}

.dp-panel-desc {
  margin-top: 4px;
  font-size: 11px;
  color: var(--dp-muted);
}

.dp-head-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dp-seg {
  display: inline-flex;
  padding: 2px;
  gap: 2px;
  border-radius: 6px;
  border: 1px solid var(--dp-line);
  background: var(--dp-surface2);

  button {
    border: 0;
    background: transparent;
    color: var(--dp-muted);
    font-size: 11px;
    font-family: var(--font-family-sans);
    padding: 5px 9px;
    border-radius: 4px;
    cursor: pointer;
    white-space: nowrap;

    &.active {
      background: var(--dp-accent-bg);
      color: var(--dp-accent);
      font-weight: 600;
    }
  }
}

.dp-legend {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  font-size: 11px;
  color: var(--dp-muted);
  white-space: nowrap;

  span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }

  i {
    display: inline-block;
    width: 9px;
    height: 9px;
    border-radius: 2px;
  }

  .dp-dot-dark {
    background: var(--dp-bar-dark);
  }

  .dp-dot-out {
    background: var(--dp-fall);
  }

  .dp-dot-reg {
    background: var(--dp-bar-reg);
  }
}

.dp-bars-body {
  padding: 6px 18px 14px;
  min-height: 270px;
}

.dp-barrow {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 64px;
  align-items: center;
  gap: 10px;
  min-height: 30px;
  padding: 2px 4px;
  border-radius: 5px;
  cursor: pointer;

  &:hover {
    background: var(--dp-hover);
  }
}

.dp-barname {
  font-size: 12px;
  color: var(--dp-sub);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dp-bararea {
  position: relative;
  height: 22px;
  border-left: 1px solid var(--dp-grid);
  border-right: 1px solid var(--dp-grid);
  background: linear-gradient(
    90deg,
    transparent calc(50% - 0.5px),
    var(--dp-grid) calc(50% - 0.5px),
    var(--dp-grid) calc(50% + 0.5px),
    transparent calc(50% + 0.5px)
  );
}

.dp-flowbar {
  position: absolute;
  top: 2px;
  height: 8px;
  border-radius: 2px;
  background: var(--dp-bar-dark);
  min-width: 1px;

  &.is-reg {
    top: 12px;
    height: 7px;
    background: transparent;
    border: 1.5px solid var(--dp-bar-reg);
  }
}

.dp-barval {
  text-align: right;
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.dp-bar-axis {
  display: flex;
  justify-content: space-between;
  margin: 6px 74px 0 106px;
  font-size: 10px;
  color: var(--dp-muted);
}

.dp-panel-empty {
  height: 240px;
  display: grid;
  place-items: center;
  color: var(--dp-muted);
  font-size: 13px;
}

.dp-scatter-wrap {
  padding: 2px 18px 14px;
}

.dp-quad-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
  margin-bottom: 6px;
}

.dp-quad-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 3px;
  padding: 5px 6px;
  border-radius: 6px;
  border: 1px solid var(--dp-line);
  background: var(--dp-surface2);
  color: var(--dp-sub);
  font-size: 11px;
  font-family: var(--font-family-sans);
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s, background-color 0.15s;

  strong {
    font-size: 12px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--dp-text);
  }

  &.is-tr strong {
    color: var(--dp-rise);
  }

  &.is-bl strong {
    color: var(--dp-fall);
  }

  &.is-tl strong,
  &.is-br strong {
    color: var(--dp-amber);
  }

  &:hover,
  &.selected {
    border-color: var(--dp-accent);
    background: var(--dp-accent-bg);
  }
}

.dp-scatter-chart {
  width: 100%;
  height: 222px;
}

.dp-scatter-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  font-size: 11px;
  color: var(--dp-muted);
  flex-wrap: wrap;
}

.dp-quad-active-tag {
  color: var(--dp-accent);
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.dp-link-btn {
  border: 0;
  background: transparent;
  color: var(--dp-accent);
  font-size: 11px;
  cursor: pointer;
  padding: 0;
  text-decoration: underline;
}

.dp-rank-tools {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 0 18px 14px;
}

.dp-filters,
.dp-right-filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.dp-filterbtn {
  background: var(--dp-surface2);
  border: 1px solid var(--dp-line);
  color: var(--dp-muted);
  border-radius: 6px;
  font-size: 12px;
  font-family: var(--font-family-sans);
  padding: 6px 10px;
  cursor: pointer;
  white-space: nowrap;

  &:hover {
    border-color: var(--dp-accent);
    color: var(--dp-text);
  }

  &.active {
    background: var(--dp-accent-bg);
    color: var(--dp-accent);
    border-color: transparent;
    font-weight: 600;
  }
}

.dp-search,
.dp-select {
  border: 1px solid var(--dp-line);
  border-radius: 7px;
  background: var(--dp-surface2);
  color: var(--dp-text);
  padding: 6px 10px;
  font-size: 12px;
  font-family: var(--font-family-sans);
  outline: none;

  &:focus {
    border-color: var(--dp-accent);
  }
}

.dp-search {
  width: 210px;
}

.dp-table-scroll {
  overflow-x: auto;
}

.dp-table {
  width: 100%;
  min-width: 840px;
  border-collapse: collapse;
  white-space: nowrap;
  font-size: 12px;

  th {
    background: var(--dp-surface2);
    color: var(--dp-muted);
    font-weight: 500;
    padding: 10px 7px;
    text-align: right;
    border-top: 1px solid var(--dp-line);
    border-bottom: 1px solid var(--dp-line);
    user-select: none;

    &.is-sortable {
      cursor: pointer;

      &:hover {
        color: var(--dp-accent);
      }
    }

    &.active {
      color: var(--dp-accent);
      font-weight: 600;
    }
  }

  td {
    padding: 10px 7px;
    text-align: right;
    border-bottom: 1px solid var(--dp-line);
    color: var(--dp-text);
  }

  tbody tr {
    cursor: pointer;

    &:hover {
      background: var(--dp-hover);
    }
  }

  .col-rank {
    text-align: center;
    width: 46px;
  }

  .col-name {
    text-align: left;
    min-width: 112px;
  }

  .col-leader,
  .col-quad {
    text-align: left;
    padding-right: 10px;
  }
}

.dp-sort-arrow {
  margin-left: 3px;
  opacity: 0.65;
  font-size: 11px;
}

.dp-ranknum {
  color: var(--dp-muted);
  font-variant-numeric: tabular-nums;
}

.dp-stock-link {
  border: 0;
  background: transparent;
  padding: 0;
  margin: 0;
  text-align: left;
  cursor: pointer;
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;

  &:hover .dp-item-name {
    color: var(--dp-accent);
    text-decoration: underline;
  }
}

.dp-leader-link {
  border: 0;
  background: transparent;
  padding: 0;
  color: var(--dp-accent);
  font-size: 12px;
  font-family: var(--font-family-sans);
  cursor: pointer;

  &:hover {
    text-decoration: underline;
  }
}

.dp-item-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--dp-text);
}

.dp-item-code {
  margin-top: 2px;
  font-size: 11px;
  color: var(--dp-muted);
  font-variant-numeric: tabular-nums;
}

.dp-num {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.dp-cell-unit {
  font-size: 10px;
  font-weight: 400;
  color: var(--dp-muted);
  margin-left: 2px;
}

.dp-activity {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.dp-track {
  width: 56px;
  height: 5px;
  border-radius: 5px;
  background: var(--dp-surface3);
  overflow: hidden;

  i {
    display: block;
    height: 100%;
    border-radius: 5px;
    background: var(--dp-accent);
  }
}

.dp-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 7px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  background: var(--dash-tab-hover, var(--el-fill-color));
  color: var(--dash-text-sub, var(--el-text-color-regular));

  &.is-red {
    color: var(--color-rise, #ef4444);
    background: color-mix(in srgb, var(--color-rise, #ef4444) 12%, transparent);
  }

  &.is-green {
    color: var(--color-fall, #10b981);
    background: color-mix(in srgb, var(--color-fall, #10b981) 12%, transparent);
  }

  &.is-amber {
    color: var(--el-color-warning, #d97706);
    background: color-mix(in srgb, var(--el-color-warning, #d97706) 14%, transparent);
  }
}

.dp-empty {
  text-align: center !important;
  padding: 40px 16px !important;
  color: var(--dp-muted) !important;
}

.dp-table-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 13px 18px;
  font-size: 12px;
  color: var(--dp-muted);
  flex-wrap: wrap;
  gap: 8px;
}

.dp-pages {
  display: flex;
  align-items: center;
  gap: 6px;
}

.dp-pg {
  min-width: 30px;
  height: 30px;
  padding: 0 9px;
  border-radius: 6px;
  border: 1px solid var(--dp-line);
  background: var(--dp-surface2);
  color: var(--dp-text);
  font-size: 12px;
  font-family: var(--font-family-sans);
  cursor: pointer;

  &.sel {
    background: var(--dp-accent-bg);
    color: var(--dp-accent);
    border-color: transparent;
    font-weight: 600;
  }

  &:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
}

.dp-foot {
  margin: 14px 2px 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--dp-muted);
}

/* 抽屉内容（teleport 到 body，使用全站主题变量） */
.dp-drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  padding-right: 12px;

  h2 {
    margin: 0;
    font-size: 18px;
    color: var(--dash-text-label, var(--el-text-color-primary));
  }
}

.dp-drawer-code {
  margin-top: 3px;
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  font-variant-numeric: tabular-nums;
}

.dp-detail-loading {
  padding: 40px 12px;
  text-align: center;
  font-size: 13px;
  color: var(--dash-text-sub, var(--el-text-color-regular));
}

.dp-detail {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.dp-detail-summary {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.dp-detail-box {
  background: var(--dash-box-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-panel-border-color, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 13px 14px;

  .dp-label {
    font-size: 12px;
    color: var(--text-color-secondary, var(--el-text-color-secondary));
  }

  .dp-val {
    margin-top: 5px;
    font-size: 21px;
    font-weight: 700;
    color: var(--dash-text-label, var(--el-text-color-primary));
  }
}

.dp-detail-section {
  margin-top: 20px;

  h3 {
    margin: 0 0 10px;
    font-size: 14px;
    font-weight: 600;
    color: var(--dash-text-label, var(--el-text-color-primary));
  }
}

.dp-detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 9px 0;
  border-bottom: 1px solid var(--dash-table-border, var(--el-border-color-lighter));
  font-size: 13px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));

  > span:first-child {
    flex: none;
    white-space: nowrap;
  }

  strong:not(.dp-pill):not(.dp-pos):not(.dp-neg):not(.dp-muted) {
    color: var(--dash-text-label, var(--el-text-color-primary));
  }

  &.is-wrap {
    align-items: flex-start;
  }
}

.dp-tag-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 5px;
}

.dp-tag {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--dash-box-bg, var(--el-fill-color));
  border: 1px solid var(--dash-panel-border-color, var(--el-border-color-lighter));
  color: var(--dash-text-sub, var(--el-text-color-regular));
  font-family: var(--font-family-sans);
}

.dp-tag-link {
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background-color 0.15s;

  &:hover {
    color: var(--el-color-primary, #2563eb);
    border-color: var(--el-color-primary, #2563eb);
    background: color-mix(in srgb, var(--el-color-primary, #2563eb) 10%, transparent);
  }
}

.dp-history-chart {
  width: 100%;
  height: 168px;
  background: var(--dash-box-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-panel-border-color, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 6px;
}

.dp-history-table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 8px;
  font-size: 12px;

  th,
  td {
    padding: 8px 6px;
    text-align: right;
    border-bottom: 1px solid var(--dash-table-border, var(--el-border-color-lighter));
  }

  th {
    font-weight: 500;
    color: var(--text-color-secondary, var(--el-text-color-secondary));
  }

  th:first-child,
  td:first-child {
    text-align: left;
  }
}

.dp-history-note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}

.dp-detail-desc {
  font-size: 12px;
  line-height: 1.75;
  padding: 12px;
  border-radius: 8px;
  background: var(--dash-box-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-panel-border-color, var(--el-border-color-lighter));
  color: var(--dash-text-sub, var(--el-text-color-regular));
}

@media (max-width: 1100px) {
  .dp-analysis {
    grid-template-columns: 1fr;
  }
  .dp-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dp-intra-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dp-intra-stat {
    border-bottom: 1px solid var(--dp-line);
  }
}

@media (max-width: 720px) {
  .dp-wrap {
    padding: 14px 12px 24px;
  }
  .dp-head {
    flex-direction: column;
    align-items: flex-start;
  }
  .dp-actions {
    justify-content: flex-start;
  }
  .dp-quad-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dp-search {
    width: 100%;
  }
  .dp-notice-link {
    display: none;
  }
}
</style>
