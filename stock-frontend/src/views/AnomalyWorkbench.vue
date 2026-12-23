<template>
  <div class="anomaly-workbench">
    <!-- 顶部工作台工具栏 -->
    <header class="wb-topbar">
      <div class="wb-topbar-left">
        <h1 class="wb-title">实时异动追踪</h1>
        <el-tag
          size="small"
          :type="overview.isPlaceholder ? 'info' : 'success'"
          effect="plain"
          class="wb-placeholder-tag"
        >
          {{ overview.isPlaceholder ? '预留接口示例' : '实时数据源' }}
        </el-tag>
        <el-select
          v-model="filters.market"
          size="small"
          class="wb-market-select"
          @change="handleFilterChange"
        >
          <el-option label="A股" value="A" />
          <el-option label="沪市" value="SH" />
          <el-option label="深市" value="SZ" />
          <el-option label="北交所" value="BJ" />
        </el-select>
        <span class="wb-trade-time">{{ overview.tradeTime || '--' }}</span>
        <span class="wb-status-pill">
          <span class="status-dot" />
          {{ overview.tradingStatus || '交易中' }}
        </span>
      </div>

      <div class="wb-topbar-right">
        <el-input
          v-model="filters.keyword"
          size="small"
          clearable
          placeholder="搜索股票代码 / 名称（如: 688256 / 寒武纪）"
          class="wb-search-input"
          @keyup.enter="handleFilterChange"
          @clear="handleFilterChange"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button
          size="small"
          :icon="Refresh"
          :loading="loadingOverview"
          @click="refreshAll(false)"
        >
          刷新
        </el-button>
      </div>
    </header>

    <!-- 快速筛选条 -->
    <section class="wb-filter-bar">
      <span class="wb-filter-label">快速筛选：</span>
      <div class="wb-filter-pills">
        <button
          v-for="item in QUICK_FILTERS"
          :key="item.key"
          type="button"
          class="wb-filter-pill"
          :class="{ active: filters.quickFilter === item.key && !hasCustomFilter }"
          @click="selectQuickFilter(item.key)"
        >
          {{ item.label }}
        </button>
        <button
          type="button"
          class="wb-filter-pill custom-btn"
          :class="{ active: hasCustomFilter }"
          @click="customFilterVisible = true"
        >
          + 自定义筛选
        </button>
        <el-button
          v-if="hasCustomFilter"
          link
          type="primary"
          size="small"
          @click="resetCustomFilter"
        >
          清除自定义
        </el-button>
      </div>
    </section>

    <!-- 6步工作流导航条 -->
    <nav class="wb-steps-banner" aria-label="异动分析流程">
      <button
        v-for="step in WORKFLOW_STEPS"
        :key="step.id"
        type="button"
        class="wb-step-item"
        :class="{ active: activeStepId === step.id }"
        @click="focusPanel(step.id)"
      >
        <span class="wb-step-num">{{ step.num }}</span>
        <span class="wb-step-text">
          <span class="wb-step-title">{{ step.title }}</span>
          <span class="wb-step-desc">{{ step.desc }}</span>
        </span>
      </button>
    </nav>

    <!-- 6大核心联动模块 -->
    <main class="wb-grid">
      <!-- 1. 异动发现 -->
      <section
        id="wb-panel-1"
        class="wb-card wb-card-discovery"
        :class="{ 'is-highlighted': activeStepId === 1 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">1</span>
            <h2 class="wb-card-title">异动发现</h2>
            <span class="wb-card-subtitle">实时监控 · 异动事件</span>
          </div>
          <span class="wb-live-badge">
            <span class="live-dot" />
            实时更新
          </span>
        </div>

        <div class="wb-discovery-body">
          <!-- 左侧分时与异动标记图 -->
          <div class="wb-discovery-chart-pane">
            <div v-if="detail?.stock" class="wb-stock-headline">
              <button
                type="button"
                class="wb-stock-link"
                @click="handleOpenDiagnosis(detail.stock.code, detail.stock.name)"
              >
                {{ detail.stock.name }} ({{ detail.stock.code }})
              </button>
              <span class="wb-pct" :class="pctClass(detail.stock.changePct)">
                {{ formatPct(detail.stock.changePct) }}
              </span>
              <span class="wb-price">{{ formatNum(detail.stock.price) }}</span>
              <span class="wb-chg-amt" :class="pctClass(detail.stock.changeAmount)">
                {{ formatSignedNum(detail.stock.changeAmount) }}
              </span>
            </div>
            <div ref="intradayChartRef" class="wb-intraday-chart" />
          </div>

          <!-- 右侧当日异动事件排行 -->
          <div class="wb-discovery-table-pane">
            <div class="wb-pane-title-row">
              <span class="wb-pane-title">当日异动事件排行（实时）</span>
              <span class="wb-pane-count">
                共 {{ overview.totalCount }} 家 · 已加载 {{ overview.events.length }}
              </span>
            </div>
            <div class="wb-table-wrap">
              <table class="wb-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>时间</th>
                    <th>股票</th>
                    <th>异动类型</th>
                    <th>涨跌幅</th>
                    <th>成交额</th>
                    <th>触发规则</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in overview.events"
                    :key="row.id"
                    :class="{ 'is-selected': row.code === selectedCode }"
                    @click="selectEvent(row)"
                  >
                    <td class="col-rank">{{ row.rank }}</td>
                    <td class="col-time">{{ row.time }}</td>
                    <td>
                      <button
                        type="button"
                        class="wb-inline-stock"
                        @click.stop="handleOpenDiagnosis(row.code, row.name)"
                      >
                        {{ row.name }}
                      </button>
                    </td>
                    <td>
                      <span class="wb-type-tag" :class="`type-${row.anomalyTypeKey}`">
                        {{ row.anomalyType }}
                      </span>
                    </td>
                    <td class="col-num" :class="pctClass(row.changePct)">
                      {{ formatPct(row.changePct) }}
                    </td>
                    <td class="col-num">{{ formatNum(row.amountYi) }}亿</td>
                    <td class="col-rule">{{ row.triggerRule }}</td>
                  </tr>
                  <tr v-if="!loadingOverview && overview.events.length === 0">
                    <td colspan="7" class="wb-empty-cell">暂无符合条件的异动事件</td>
                  </tr>
                </tbody>
              </table>
              <div v-if="overview.hasMore" class="wb-load-more-bar">
                <el-button
                  link
                  type="primary"
                  size="small"
                  :loading="loadingMore"
                  @click="loadMoreEvents"
                >
                  加载更多（剩余 {{ overview.totalCount - overview.events.length }} 家）
                </el-button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 2. 异动归类 -->
      <section
        id="wb-panel-2"
        class="wb-card"
        :class="{ 'is-highlighted': activeStepId === 2 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">2</span>
            <h2 class="wb-card-title">异动归类</h2>
            <span class="wb-card-subtitle">异动类型识别与标签</span>
          </div>
        </div>

        <div v-if="detail?.classification" class="wb-card-body">
          <div class="wb-classify-meta">
            <span>
              选中股票：
              <button
                type="button"
                class="wb-inline-stock strong"
                @click="handleOpenDiagnosis(detail.stock.code, detail.stock.name)"
              >
                {{ detail.stock.name }} ({{ detail.stock.code }})
              </button>
            </span>
            <span>
              最新价：<strong>{{ formatNum(detail.stock.price) }}</strong>
              <span :class="pctClass(detail.stock.changePct)">
                {{ formatPct(detail.stock.changePct) }}
              </span>
            </span>
          </div>

          <div class="wb-classify-result">
            <span class="wb-result-label">异动归类结果：</span>
            <span class="wb-result-pill">{{ detail.classification.resultLabel }}</span>
            <span class="wb-attention-pill">{{ detail.classification.attentionLevel }}</span>
          </div>

          <div class="wb-classify-grid">
            <div
              v-for="item in detail.classification.types"
              :key="item.key"
              class="wb-classify-tile"
              :class="{ 'is-active': item.active, 'is-primary': item.primary }"
            >
              <WorkbenchIcon :name="item.key" :size="18" badge />
              <div class="tile-content">
                <div class="tile-top">
                  <span class="tile-name">{{ item.name }}</span>
                  <el-icon v-if="item.active" class="tile-check"><CircleCheckFilled /></el-icon>
                </div>
                <div class="tile-desc">{{ item.desc }}</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 3. 原因分析 -->
      <section
        id="wb-panel-3"
        class="wb-card"
        :class="{ 'is-highlighted': activeStepId === 3 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">3</span>
            <h2 class="wb-card-title">原因分析</h2>
            <span class="wb-card-subtitle">异动原因与逻辑研判</span>
          </div>
        </div>

        <div v-if="detail?.reasonAnalysis" class="wb-card-body wb-reason-list">
          <div class="wb-reason-row">
            <div class="wb-reason-label">
              <WorkbenchIcon name="trigger" :size="15" badge />
              <span>触发原因</span>
            </div>
            <div class="wb-reason-content">{{ detail.reasonAnalysis.triggerReason }}</div>
          </div>
          <div class="wb-reason-row">
            <div class="wb-reason-label">
              <WorkbenchIcon name="news_doc" :size="15" badge />
              <span>新闻/公告摘要</span>
            </div>
            <div class="wb-reason-content">
              <div v-if="detail.reasonAnalysis.newsItems?.length" class="wb-news-list">
                <div
                  v-for="(item, idx) in detail.reasonAnalysis.newsItems"
                  :key="idx"
                  class="wb-news-item"
                >
                  <span class="wb-news-kind" :class="item.kind === '公告' ? 'is-notice' : 'is-news'">
                    {{ item.kind }}
                  </span>
                  <a
                    v-if="item.url"
                    :href="item.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="wb-news-link"
                    :title="item.title"
                  >
                    {{ item.title }}
                  </a>
                  <span v-else class="wb-news-text">{{ item.title }}</span>
                  <span v-if="item.meta" class="wb-news-meta">{{ item.meta }}</span>
                </div>
              </div>
              <span v-else>{{ detail.reasonAnalysis.newsSummary }}</span>
            </div>
          </div>
          <div class="wb-reason-row">
            <div class="wb-reason-label">
              <WorkbenchIcon name="capital_flow" :size="15" badge />
              <span>资金行为</span>
            </div>
            <div class="wb-reason-content">
              <div>
                • 主力净流入：
                <strong :class="pctClass(detail.reasonAnalysis.capitalBehavior.mainNetInflowYi)">
                  {{ formatSignedNum(detail.reasonAnalysis.capitalBehavior.mainNetInflowYi) }} 亿元
                </strong>
                ，净流入占比：<strong>{{ detail.reasonAnalysis.capitalBehavior.mainInflowRatioPct }}%</strong>
              </div>
              <div>• {{ detail.reasonAnalysis.capitalBehavior.largeOrderSummary }}</div>
            </div>
          </div>
          <div class="wb-reason-row">
            <div class="wb-reason-label">
              <WorkbenchIcon name="credibility" :size="15" badge />
              <span>可信度</span>
            </div>
            <div class="wb-reason-content wb-credibility-wrap">
              <div class="wb-credibility">
                <div class="cred-bar-track">
                  <div
                    class="cred-bar-fill"
                    :style="{ width: `${detail.reasonAnalysis.credibilityScore}%` }"
                  />
                </div>
                <span class="cred-score">
                  {{ detail.reasonAnalysis.credibilityScore }}%（{{ detail.reasonAnalysis.credibilityLevel }}）
                </span>
              </div>
              <div v-if="detail.reasonAnalysis.credibilityDetail" class="cred-detail-sub">
                {{ detail.reasonAnalysis.credibilityDetail }}
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 4. 关联板块 -->
      <section
        id="wb-panel-4"
        class="wb-card wb-card-linkage"
        :class="{ 'is-highlighted': activeStepId === 4 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">4</span>
            <h2 class="wb-card-title">关联板块</h2>
            <span class="wb-card-subtitle">板块联动与相关标的</span>
          </div>
        </div>

        <div v-if="detail?.sectorLinkage" class="wb-card-body wb-linkage-body">
          <div v-if="detail.sectorLinkage.topSectors?.length" class="wb-sector-pills">
            <button
              v-for="sec in detail.sectorLinkage.topSectors"
              :key="sec.name"
              type="button"
              class="wb-sector-pill is-clickable"
              :class="{ 'is-primary': selectedSectorName === sec.name }"
              @click="selectSectorPill(sec.name)"
            >
              <span class="sec-name">{{ sec.name }}</span>
              <span class="sec-pct" :class="pctClass(sec.changePct)">
                {{ formatPct(sec.changePct) }}
              </span>
            </button>
          </div>

          <div class="wb-linkage-diagram">
            <!-- 左：关联板块 -->
            <div class="linkage-col">
              <div class="linkage-col-title">关联板块（联动强度）</div>
              <button
                v-for="sec in detail.sectorLinkage.relatedSectors"
                :key="sec.name"
                type="button"
                class="linkage-node is-clickable"
                :class="{ 'is-active-sector': selectedSectorName === sec.name }"
                @click="selectSectorPill(sec.name)"
              >
                <span class="node-title-wrap">
                  <WorkbenchIcon :name="getSectorIcon(sec.name)" :size="14" badge />
                  <span class="node-name">{{ sec.name }}</span>
                </span>
                <span class="node-score">
                  {{ sec.totalChanges ? `异动 ${sec.totalChanges}次` : `联动度 ${sec.linkageScore.toFixed(2)}` }}
                </span>
              </button>
            </div>

            <!-- 中：当前核心标的 + 联动连线 -->
            <div class="linkage-center">
              <svg class="linkage-svg" viewBox="0 0 180 180" preserveAspectRatio="none" aria-hidden="true">
                <path d="M0 24 C 38 24, 32 90, 52 90" />
                <path d="M0 57 C 34 57, 34 90, 52 90" />
                <path d="M0 90 L 52 90" />
                <path d="M0 123 C 34 123, 34 90, 52 90" />
                <path d="M0 156 C 38 156, 32 90, 52 90" />
                <path d="M128 90 C 148 90, 142 38, 180 38" />
                <path d="M128 90 L 180 90" />
                <path d="M128 90 C 148 90, 142 142, 180 142" />
              </svg>
              <button
                type="button"
                class="linkage-center-card"
                @click="handleOpenDiagnosis(detail.stock.code, detail.stock.name)"
              >
                <span class="center-name">{{ detail.stock.name }}</span>
                <span class="center-code">({{ detail.stock.code }})</span>
                <span class="center-pct">{{ formatPct(detail.stock.changePct) }}</span>
              </button>
            </div>

            <!-- 右：同板块联动个股 -->
            <div class="linkage-col">
              <div class="linkage-col-title">相关个股（{{ selectedSectorName || '同板块' }}联动）</div>
              <button
                v-for="stk in detail.sectorLinkage.relatedStocks"
                :key="stk.code"
                type="button"
                class="linkage-node is-clickable"
                @click="handleOpenDiagnosis(stk.code, stk.name)"
              >
                <span class="node-name">{{ stk.name }}</span>
                <span class="node-pct" :class="pctClass(stk.changePct)">
                  {{ formatPct(stk.changePct) }}
                </span>
              </button>
              <div v-if="!detail.sectorLinkage.relatedStocks?.length" class="linkage-empty">
                暂无同板块联动标的
              </div>
            </div>
          </div>

          <!-- 底部东财板块异动实况摘要栏 -->
          <div class="wb-linkage-footer">
            <span>所属主行业：<strong>{{ detail.stock.sector || 'A股' }}</strong></span>
            <template v-if="detail.sectorLinkage.sectorAnomalyStats">
              <span>
                板块异动：<strong>{{ detail.sectorLinkage.sectorAnomalyStats.totalChanges }} 次</strong>
              </span>
              <span>
                板块主力：
                <strong :class="pctClass(detail.sectorLinkage.sectorAnomalyStats.mainNetInflowWan)">
                  {{ formatSignedNum(detail.sectorLinkage.sectorAnomalyStats.mainNetInflowWan / 10000) }} 亿
                </strong>
              </span>
              <span v-if="detail.sectorLinkage.sectorAnomalyStats.topStock?.name">
                高频异动股：
                <button
                  type="button"
                  class="wb-inline-stock"
                  @click="handleOpenDiagnosis(detail.sectorLinkage.sectorAnomalyStats.topStock.code, detail.sectorLinkage.sectorAnomalyStats.topStock.name)"
                >
                  {{ detail.sectorLinkage.sectorAnomalyStats.topStock.name }}
                </button>
              </span>
            </template>
            <span>
              同业联动均值：
              <strong :class="pctClass(peerAvgChangePct)">
                {{ peerAvgChangePct === null ? '--' : formatPct(peerAvgChangePct) }}
              </strong>
            </span>
          </div>
        </div>
      </section>

      <!-- 5. 历史追踪 -->
      <section
        id="wb-panel-5"
        class="wb-card wb-card-history"
        :class="{ 'is-highlighted': activeStepId === 5 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">5</span>
            <h2 class="wb-card-title">历史追踪</h2>
            <span class="wb-card-subtitle">历史相似异动与后续表现</span>
          </div>
        </div>

        <div v-if="detail?.historyTracking" class="wb-card-body">
          <div class="wb-history-tabs">
            <button
              v-for="tab in HISTORY_TABS"
              :key="tab.key"
              type="button"
              class="wb-history-tab"
              :class="{ active: historyTab === tab.key }"
              @click="switchHistoryTab(tab.key)"
            >
              {{ tab.label }}
            </button>
          </div>

          <div class="wb-history-top">
            <div class="wb-history-chart-box">
              <div class="wb-history-chart-title">
                {{ detail.historyTracking.subjectName || detail.stock.name }} |
                {{ detail.historyTracking.titleSuffix || '历史类似异动后走势表现' }}
                （{{ detail.historyTracking.periodLabel }}）
              </div>
              <div ref="historyChartRef" class="wb-history-chart" />
            </div>

            <div class="wb-history-stats">
              <div class="stats-title">后续平均表现</div>
              <div class="stats-row">
                <span>次日表现</span>
                <strong :class="pctClass(detail.historyTracking.avgPerformance.nextDayPct)">
                  {{ formatPct(detail.historyTracking.avgPerformance.nextDayPct) }}
                </strong>
              </div>
              <div class="stats-row">
                <span>3日表现</span>
                <strong :class="pctClass(detail.historyTracking.avgPerformance.day3Pct)">
                  {{ formatPct(detail.historyTracking.avgPerformance.day3Pct) }}
                </strong>
              </div>
              <div class="stats-row">
                <span>5日表现</span>
                <strong :class="pctClass(detail.historyTracking.avgPerformance.day5Pct)">
                  {{ formatPct(detail.historyTracking.avgPerformance.day5Pct) }}
                </strong>
              </div>
              <div class="stats-divider" />
              <div class="stats-count">
                <span>{{ detail.historyTracking.countLabel || '相似案例' }}（近半年）</span>
                <strong>共 {{ detail.historyTracking.similarCount }} 例</strong>
              </div>
            </div>
          </div>

          <div class="wb-pane-title">{{ detail.historyTracking.casesTitle || '历史相似案例（部分）' }}</div>
          <div class="wb-table-wrap compact">
            <table class="wb-table">
              <thead>
                <tr>
                  <th>异动日期</th>
                  <th>异动类型</th>
                  <th>当日涨跌幅</th>
                  <th>次日表现</th>
                  <th>3日表现</th>
                  <th>备注</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in detail.historyTracking.cases" :key="c.date + c.anomalyType">
                  <td>{{ c.date }}</td>
                  <td>{{ c.anomalyType }}</td>
                  <td class="col-num" :class="pctClass(c.dayPct)">{{ formatPct(c.dayPct) }}</td>
                  <td class="col-num" :class="pctClass(c.nextDayPct)">{{ formatPct(c.nextDayPct) }}</td>
                  <td class="col-num" :class="pctClass(c.day3Pct)">{{ formatPct(c.day3Pct) }}</td>
                  <td>{{ c.remark }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 6. AI复盘 -->
      <section
        id="wb-panel-6"
        class="wb-card wb-card-ai"
        :class="{ 'is-highlighted': activeStepId === 6 }"
      >
        <div class="wb-card-header">
          <div class="wb-card-title-group">
            <span class="wb-card-badge">6</span>
            <h2 class="wb-card-title">AI复盘</h2>
            <span class="wb-card-subtitle">AI事件复盘与投资观察</span>
          </div>
          <div class="wb-ai-actions">
            <el-button
              size="small"
              type="primary"
              plain
              :loading="loadingAiReview"
              @click="handleRunDeepAiReview"
            >
              AI深度研判
            </el-button>
            <el-button size="small" :icon="Download" @click="handleOpenReport('download')">
              导出
            </el-button>
            <el-button size="small" :icon="Share" @click="handleShareSummary">
              分享
            </el-button>
          </div>
        </div>

        <div v-if="detail?.aiReview" class="wb-card-body wb-ai-body">
          <div class="wb-ai-conclusion-head">
            <WorkbenchIcon name="ai_bot" :size="16" badge />
            <strong>{{ detail.aiReview.isDeepAi ? 'AI复盘结论' : '异动数据摘要' }}</strong>
            <el-tag
              size="small"
              :type="detail.aiReview.isDeepAi ? 'success' : 'warning'"
              effect="plain"
            >
              {{ detail.aiReview.isDeepAi ? 'AI深度研判结果' : '数据速览（非AI生成）' }}
            </el-tag>
            <span>
              {{
                detail.aiReview.isDeepAi
                  ? '由大模型结合异动数据、消息面、资金与历史案例深度研判生成'
                  : '当前为基于真实数据即时合成的客观摘要，点击上方「AI深度研判」获取AI分析结果'
              }}
            </span>
          </div>

          <div class="wb-ai-sections">
            <div class="wb-ai-block">
              <div class="ai-block-tag tag-summary">
                <WorkbenchIcon name="summary" :size="14" />
                <span>事件总结</span>
              </div>
              <p class="ai-block-text">{{ detail.aiReview.summary }}</p>
            </div>
            <div class="wb-ai-block">
              <div class="ai-block-tag tag-driver">
                <WorkbenchIcon name="driver" :size="14" />
                <span>核心驱动</span>
              </div>
              <ul class="ai-block-list">
                <li v-for="(d, i) in detail.aiReview.coreDrivers" :key="i">{{ d }}</li>
              </ul>
            </div>
            <div class="wb-ai-block">
              <div class="ai-block-tag tag-risk">
                <WorkbenchIcon name="risk" :size="14" />
                <span>风险提示</span>
              </div>
              <ul class="ai-block-list">
                <li v-for="(r, i) in detail.aiReview.riskWarnings" :key="i">{{ r }}</li>
              </ul>
            </div>
            <div class="wb-ai-block">
              <div class="ai-block-tag tag-ops">
                <WorkbenchIcon name="ops" :size="14" />
                <span>操作观察</span>
              </div>
              <ul class="ai-block-list">
                <li v-for="(o, i) in detail.aiReview.operationNotes" :key="i">{{ o }}</li>
              </ul>
            </div>
          </div>

          <div class="wb-ai-cta-row">
            <el-button
              type="primary"
              class="wb-report-btn"
              :loading="loadingReport"
              @click="handleOpenReport('preview')"
            >
              <WorkbenchIcon name="sparkle" :size="15" style="margin-right: 6px" />
              生成复盘报告
            </el-button>
            <span class="wb-report-hint">（含事件脉络、数据图表、投资要点，支持导出 Markdown / 打印）</span>
          </div>

          <div class="wb-ai-disclaimer">
            {{ detail.aiReview.disclaimer }}
          </div>
        </div>
      </section>
    </main>

    <!-- 自定义筛选弹窗 -->
    <el-dialog v-model="customFilterVisible" title="自定义异动筛选" width="440px">
      <el-form label-width="110px" size="small">
        <el-form-item label="最小涨跌幅(%)">
          <el-input-number v-model="customForm.minPct" :min="-30" :max="30" :step="1" controls-position="right" />
        </el-form-item>
        <el-form-item label="最大涨跌幅(%)">
          <el-input-number v-model="customForm.maxPct" :min="-30" :max="30" :step="1" controls-position="right" />
        </el-form-item>
        <el-form-item label="最小成交额(亿)">
          <el-input-number v-model="customForm.minAmountYi" :min="0" :max="5000" :step="5" controls-position="right" />
        </el-form-item>
        <el-form-item label="最小量比(倍)">
          <el-input-number v-model="customForm.minVolRatio" :min="0" :max="50" :step="0.5" controls-position="right" />
        </el-form-item>
        <el-form-item label="异动类型">
          <el-select v-model="customForm.anomalyType" style="width: 100%">
            <el-option label="全部类型" value="all" />
            <el-option label="价格异动" value="price" />
            <el-option label="成交量异动" value="volume" />
            <el-option label="涨停异动" value="limit_up" />
            <el-option label="资金异动" value="capital" />
            <el-option label="消息驱动" value="news" />
            <el-option label="竞价异动" value="auction" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetCustomFilter">重置</el-button>
        <el-button type="primary" @click="applyCustomFilter">应用筛选</el-button>
      </template>
    </el-dialog>

    <!-- 复盘报告预览/导出弹窗 -->
    <el-dialog v-model="reportDialogVisible" title="AI 异动复盘报告" width="680px">
      <pre class="wb-report-pre">{{ reportContent }}</pre>
      <template #footer>
        <el-button @click="copyReport">复制内容</el-button>
        <el-button @click="printReport">打印 / 另存PDF</el-button>
        <el-button type="primary" @click="downloadReport">下载 Markdown</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, inject, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { Search, Refresh, CircleCheckFilled, Download, Share } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { normalizeStockCode } from '@/utils/stockUtils'
import WorkbenchIcon from '@/components/anomaly/WorkbenchIcon.vue'
import {
  getAnomalyWorkbenchOverview,
  getAnomalyWorkbenchDetail,
  getAnomalyWorkbenchSectorStocks,
  runAnomalyWorkbenchAiReview,
  exportAnomalyWorkbenchReport,
} from '@/api/anomalyWorkbench'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const route = useRoute()

const QUICK_FILTERS = [
  { key: 'all', label: '全部异动' },
  { key: 'pct_gte_5', label: '涨幅 ≥ 5%' },
  { key: 'pct_lte_neg5', label: '跌幅 ≤ -5%' },
  { key: 'amount_gte_10y', label: '成交额 ≥ 10亿' },
  { key: 'limit_up', label: '涨停' },
  { key: 'vol_ratio_3', label: '放量 ≥ 3倍' },
  { key: 'news_driven', label: '消息驱动' },
  { key: 'last_1h', label: '近1小时' },
]

const WORKFLOW_STEPS = [
  { id: 1, num: 1, title: '异动发现', desc: '实时发现市场异常波动' },
  { id: 2, num: 2, title: '异动归类', desc: '识别异动类型与特征' },
  { id: 3, num: 3, title: '原因分析', desc: '解析触发原因与逻辑' },
  { id: 4, num: 4, title: '关联板块', desc: '定位相关板块与联动标的' },
  { id: 5, num: 5, title: '历史追踪', desc: '回溯历史类似案例与表现' },
  { id: 6, num: 6, title: 'AI复盘', desc: '生成事件复盘与风险观察要点' },
]

const HISTORY_TABS = [
  { key: 'similar', label: '相似异动历史' },
  { key: 'stock', label: '个股历史异动' },
  { key: 'sector', label: '板块历史表现' },
]

const filters = reactive({
  market: 'A',
  quickFilter: 'all',
  keyword: '',
})

const customFilterVisible = ref(false)
const customForm = reactive({
  minPct: null,
  maxPct: null,
  minAmountYi: null,
  minVolRatio: null,
  anomalyType: 'all',
})

const activeCustom = reactive({
  minPct: null,
  maxPct: null,
  minAmountYi: null,
  minVolRatio: null,
  anomalyType: 'all',
})

const hasCustomFilter = computed(() => {
  return (
    activeCustom.minPct !== null ||
    activeCustom.maxPct !== null ||
    activeCustom.minAmountYi !== null ||
    activeCustom.minVolRatio !== null ||
    (activeCustom.anomalyType && activeCustom.anomalyType !== 'all')
  )
})

const peerAvgChangePct = computed(() => {
  const peers = detail.value?.sectorLinkage?.relatedStocks || []
  if (!peers.length) return null
  const sum = peers.reduce((acc, item) => acc + (Number(item.changePct) || 0), 0)
  return Number((sum / peers.length).toFixed(2))
})

const loadingOverview = ref(false)
const loadingMore = ref(false)
const loadingDetail = ref(false)
const loadingReport = ref(false)
const loadingAiReview = ref(false)
const activeStepId = ref(1)
const selectedCode = ref('')
const selectedSectorName = ref('')
const historyTab = ref('similar')

const overview = reactive({
  market: 'A股',
  tradeTime: '',
  tradingStatus: '交易中',
  isPlaceholder: false,
  totalCount: 0,
  page: 1,
  pageSize: 50,
  hasMore: false,
  events: [],
})

const detail = ref(null)

const reportDialogVisible = ref(false)
const reportContent = ref('')
const reportFilename = ref('异动复盘报告.md')

const intradayChartRef = ref(null)
const historyChartRef = ref(null)
let intradayChart = null
let historyChart = null
let themeObserver = null
let chartResizeObserver = null

let overviewSeq = 0
let detailSeq = 0
let sectorSeq = 0
let overviewAbort = null
let detailAbort = null

function handleOpenDiagnosis(rawCode, name = '') {
  const code = normalizeStockCode(rawCode)
  if (!code) return
  if (typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, name)
  }
}

function getSectorIcon(sectorName = '') {
  if (/算力|云|数据|AI/i.test(sectorName)) return 'compute'
  if (/CPO|光|通信/i.test(sectorName)) return 'cpo'
  if (/半导体|芯片|封装/i.test(sectorName)) return 'chip'
  if (/储能|锂电|电池|新能源|光伏|风电|电网/i.test(sectorName)) return 'battery'
  if (/医药|药|医疗/i.test(sectorName)) return 'medical'
  return 'sector_default'
}

function formatNum(val, digits = 2) {
  const n = Number(val)
  return Number.isFinite(n) ? n.toFixed(digits) : '--'
}

function formatSignedNum(val, digits = 2) {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  const sign = n > 0 ? '+' : ''
  return `${sign}${n.toFixed(digits)}`
}

function formatPct(val) {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  const sign = n > 0 ? '+' : ''
  return `${sign}${n.toFixed(2)}%`
}

function pctClass(val) {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'is-flat'
  return n > 0 ? 'is-up' : 'is-down'
}

function isCanceledError(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError'
}

async function fetchOverview(silent = false) {
  const seq = ++overviewSeq
  overviewAbort?.abort()
  overviewAbort = new AbortController()
  if (!silent) loadingOverview.value = true

  try {
    const params = {
      market: filters.market,
      quick_filter: filters.quickFilter,
      keyword: filters.keyword || undefined,
      min_pct: activeCustom.minPct ?? undefined,
      max_pct: activeCustom.maxPct ?? undefined,
      min_amount_yi: activeCustom.minAmountYi ?? undefined,
      min_vol_ratio: activeCustom.minVolRatio ?? undefined,
      anomaly_type: activeCustom.anomalyType !== 'all' ? activeCustom.anomalyType : undefined,
      page: 1,
      page_size: overview.pageSize,
    }
    const res = await getAnomalyWorkbenchOverview(params, { signal: overviewAbort.signal })
    if (seq !== overviewSeq || !res?.success) return

    const d = res.data || {}
    overview.market = d.market || 'A股'
    overview.tradeTime = d.tradeTime || ''
    overview.tradingStatus = d.tradingStatus || '交易中'
    overview.isPlaceholder = Boolean(d.isPlaceholder)
    overview.totalCount = Number(d.totalCount || 0)
    overview.page = Number(d.page || 1)
    overview.hasMore = Boolean(d.hasMore)
    overview.events = Array.isArray(d.events) ? d.events : []

    const hasCurrent = overview.events.some((e) => e.code === selectedCode.value)
    const nextCode = hasCurrent ? selectedCode.value : (d.defaultCode || overview.events[0]?.code || '')
    if (nextCode) {
      selectedCode.value = nextCode
      await fetchDetail(nextCode, silent)
    } else {
      detail.value = null
      disposeCharts()
    }
  } catch (err) {
    if (!isCanceledError(err) && !silent) {
      ElMessage.error('获取异动事件排行失败')
    }
  } finally {
    if (seq === overviewSeq) loadingOverview.value = false
  }
}

async function loadMoreEvents() {
  if (loadingMore.value || !overview.hasMore) return
  loadingMore.value = true
  const seq = overviewSeq
  try {
    const nextPage = overview.page + 1
    const params = {
      market: filters.market,
      quick_filter: filters.quickFilter,
      keyword: filters.keyword || undefined,
      min_pct: activeCustom.minPct ?? undefined,
      max_pct: activeCustom.maxPct ?? undefined,
      min_amount_yi: activeCustom.minAmountYi ?? undefined,
      min_vol_ratio: activeCustom.minVolRatio ?? undefined,
      anomaly_type: activeCustom.anomalyType !== 'all' ? activeCustom.anomalyType : undefined,
      page: nextPage,
      page_size: overview.pageSize,
    }
    const res = await getAnomalyWorkbenchOverview(params)
    if (seq !== overviewSeq || !res?.success) return
    const d = res.data || {}
    const nextItems = Array.isArray(d.events) ? d.events : []
    overview.events = [...overview.events, ...nextItems]
    overview.page = Number(d.page || nextPage)
    overview.totalCount = Number(d.totalCount || overview.events.length)
    overview.hasMore = Boolean(d.hasMore)
  } catch {
    ElMessage.warning('加载更多异动事件失败')
  } finally {
    loadingMore.value = false
  }
}

async function fetchDetail(code, silent = false) {
  if (!code) return
  const seq = ++detailSeq
  detailAbort?.abort()
  detailAbort = new AbortController()
  if (!silent) loadingDetail.value = true

  try {
    const res = await getAnomalyWorkbenchDetail(
      { code, history_tab: historyTab.value },
      { signal: detailAbort.signal }
    )
    if (seq !== detailSeq || !res?.success) return
    detail.value = res.data || null
    selectedSectorName.value =
      detail.value?.sectorLinkage?.topSectors?.[0]?.name ||
      detail.value?.stock?.sector ||
      ''
    await nextTick()
    renderAllCharts()
  } catch (err) {
    if (!isCanceledError(err) && !silent) {
      ElMessage.error('获取标的工作台详情失败')
    }
  } finally {
    if (seq === detailSeq) loadingDetail.value = false
  }
}

async function refreshAll(silent = false) {
  await fetchOverview(silent)
}

function handleFilterChange() {
  fetchOverview(false)
}

function selectQuickFilter(key) {
  filters.quickFilter = key
  resetCustomState()
  fetchOverview(false)
}

function resetCustomState() {
  activeCustom.minPct = null
  activeCustom.maxPct = null
  activeCustom.minAmountYi = null
  activeCustom.minVolRatio = null
  activeCustom.anomalyType = 'all'
  customForm.minPct = null
  customForm.maxPct = null
  customForm.minAmountYi = null
  customForm.minVolRatio = null
  customForm.anomalyType = 'all'
}

function resetCustomFilter() {
  resetCustomState()
  customFilterVisible.value = false
  fetchOverview(false)
}

function applyCustomFilter() {
  activeCustom.minPct = customForm.minPct
  activeCustom.maxPct = customForm.maxPct
  activeCustom.minAmountYi = customForm.minAmountYi
  activeCustom.minVolRatio = customForm.minVolRatio
  activeCustom.anomalyType = customForm.anomalyType
  customFilterVisible.value = false
  fetchOverview(false)
}

function selectEvent(row) {
  if (!row?.code || row.code === selectedCode.value) return
  selectedCode.value = row.code
  fetchDetail(row.code, false)
}

async function selectSectorPill(sectorName) {
  if (!sectorName || sectorName === selectedSectorName.value) return
  selectedSectorName.value = sectorName
  const seq = ++sectorSeq
  try {
    const res = await getAnomalyWorkbenchSectorStocks({
      sector: sectorName,
      exclude_code: selectedCode.value || undefined,
    })
    if (seq !== sectorSeq || !res?.success || !detail.value?.sectorLinkage) return
    detail.value.sectorLinkage.relatedStocks = res.data?.relatedStocks || []
    detail.value.sectorLinkage.sectorAnomalyStats = res.data?.sectorAnomalyStats || null
  } catch {
    ElMessage.warning('加载板块联动个股失败')
  }
}

function switchHistoryTab(tabKey) {
  if (historyTab.value === tabKey) return
  historyTab.value = tabKey
  if (selectedCode.value) {
    fetchDetail(selectedCode.value, false)
  }
}

function focusPanel(stepId) {
  activeStepId.value = stepId
  const el = document.getElementById(`wb-panel-${stepId}`)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }
}

function getThemeColors() {
  const cs = getComputedStyle(document.documentElement)
  const isDark = document.documentElement.classList.contains('dark')
  return {
    isDark,
    textSub: cs.getPropertyValue('--dash-text-sub').trim() || (isDark ? '#94a3b8' : '#4a5568'),
    textMain: cs.getPropertyValue('--dash-text-label').trim() || (isDark ? '#f1f5f9' : '#303133'),
    gridLine: cs.getPropertyValue('--dash-grid-border').trim() || (isDark ? 'rgba(56,189,248,0.16)' : '#e4e7ed'),
    tooltipBg: isDark ? 'rgba(13, 19, 36, 0.94)' : 'rgba(255, 255, 255, 0.96)',
    lineBlue: isDark ? '#38bdf8' : '#2563eb',
    lineRed: '#ef4444',
    lineOrange: '#f59e0b',
  }
}

function renderIntradayChart() {
  if (!intradayChartRef.value || !detail.value?.intraday) return
  if (!intradayChart) {
    intradayChart = echarts.init(intradayChartRef.value)
  }
  const { times, prices, volumes, preClose, markers } = detail.value.intraday
  const c = getThemeColors()
  const isUp = (detail.value.stock?.changePct ?? 0) >= 0
  const lineColor = isUp ? c.lineBlue : '#10b981'

  const markPoints = (markers || []).map((m) => ({
    name: m.label,
    coord: [m.index, m.price],
    value: m.label,
    symbol: 'circle',
    symbolSize: 8,
    itemStyle: { color: c.lineRed, borderColor: '#fff', borderWidth: 1.5 },
    label: {
      show: true,
      formatter: m.label,
      position: 'top',
      fontSize: 10,
      color: '#fff',
      backgroundColor: 'rgba(239, 68, 68, 0.9)',
      padding: [2, 6],
      borderRadius: 10,
    },
  }))

  intradayChart.setOption({
    animationDuration: 300,
    tooltip: {
      trigger: 'axis',
      backgroundColor: c.tooltipBg,
      borderColor: c.gridLine,
      textStyle: { color: c.textMain, fontSize: 12 },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 46, right: 28, top: 28, height: '56%' },
      { left: 46, right: 28, top: '76%', height: '16%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: times,
        boundaryGap: false,
        axisLine: { lineStyle: { color: c.gridLine } },
        axisLabel: { show: false },
      },
      {
        type: 'category',
        gridIndex: 1,
        data: times,
        boundaryGap: false,
        axisLine: { lineStyle: { color: c.gridLine } },
        axisLabel: {
          color: c.textSub,
          fontSize: 10,
          interval: Math.max(1, Math.floor(times.length / 4)),
        },
      },
    ],
    yAxis: [
      {
        type: 'value',
        scale: true,
        splitNumber: 4,
        axisLabel: { color: c.textSub, fontSize: 10 },
        splitLine: { lineStyle: { color: c.gridLine, type: 'dashed' } },
      },
      {
        type: 'value',
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: { show: false },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '分时价格',
        type: 'line',
        data: prices,
        showSymbol: false,
        smooth: 0.2,
        lineStyle: { width: 2, color: lineColor },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: isUp ? 'rgba(37, 99, 235, 0.22)' : 'rgba(16, 185, 129, 0.22)' },
            { offset: 1, color: 'rgba(37, 99, 235, 0.01)' },
          ]),
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: c.textSub, type: 'dotted', width: 1 },
          label: { show: false },
          data: [{ yAxis: preClose }],
        },
        markPoint: { data: markPoints },
      },
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumes.map((v, i) => ({
          value: v,
          itemStyle: {
            color: i > 0 && prices[i] >= prices[i - 1] ? 'rgba(239,68,68,0.7)' : 'rgba(16,185,129,0.7)',
          },
        })),
      },
    ],
  }, true)
}

function renderHistoryChart() {
  if (!historyChartRef.value || !detail.value?.historyTracking?.chart) return
  if (!historyChart) {
    historyChart = echarts.init(historyChartRef.value)
  }
  const ht = detail.value.historyTracking
  const { xLabels, currentSeries, avgSeries } = ht.chart
  const currentLabel = ht.currentSeriesLabel || '本次走势(参考)'
  const avgLabel = ht.avgSeriesLabel || '历史相似均值'
  const c = getThemeColors()

  historyChart.setOption({
    animationDuration: 300,
    tooltip: {
      trigger: 'axis',
      backgroundColor: c.tooltipBg,
      borderColor: c.gridLine,
      textStyle: { color: c.textMain, fontSize: 12 },
      valueFormatter: (v) =>
        v === null || v === undefined || Number.isNaN(Number(v))
          ? '--（未到交易日）'
          : `${v > 0 ? '+' : ''}${v}%`,
    },
    legend: {
      top: 0,
      right: 6,
      itemWidth: 14,
      itemHeight: 8,
      textStyle: { color: c.textSub, fontSize: 11 },
    },
    grid: { left: 42, right: 16, top: 28, bottom: 24 },
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLine: { lineStyle: { color: c.gridLine } },
      axisLabel: { color: c.textSub, fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: c.textSub, fontSize: 10, formatter: '{value}%' },
      splitLine: { lineStyle: { color: c.gridLine, type: 'dashed' } },
    },
    series: [
      {
        name: currentLabel,
        type: 'line',
        data: currentSeries,
        smooth: 0.25,
        symbolSize: 8,
        lineStyle: { width: 2, color: c.lineBlue },
        itemStyle: { color: c.lineBlue },
      },
      {
        name: avgLabel,
        type: 'line',
        data: avgSeries,
        smooth: 0.25,
        symbolSize: 6,
        lineStyle: { width: 2, color: c.lineRed },
        itemStyle: { color: c.lineRed },
      },
    ],
  }, true)
}

function renderAllCharts() {
  renderIntradayChart()
  renderHistoryChart()
}

function disposeCharts() {
  intradayChart?.dispose()
  intradayChart = null
  historyChart?.dispose()
  historyChart = null
}

function handleResize() {
  intradayChart?.resize()
  historyChart?.resize()
}

async function handleRunDeepAiReview() {
  if (!selectedCode.value || !detail.value) return
  loadingAiReview.value = true
  try {
    const res = await runAnomalyWorkbenchAiReview({ code: selectedCode.value })
    if (res?.success && res.data && detail.value) {
      detail.value.aiReview = res.data
      ElMessage.success(res.data.isDeepAi ? 'AI 深度研判已更新' : '已刷新客观数据复盘')
    }
  } catch {
    ElMessage.error('AI 深度研判请求失败')
  } finally {
    loadingAiReview.value = false
  }
}

async function handleOpenReport(mode = 'preview') {
  if (!selectedCode.value) return
  loadingReport.value = true
  try {
    const res = await exportAnomalyWorkbenchReport({ code: selectedCode.value, format: 'markdown' })
    if (!res?.success || !res.data) {
      ElMessage.error('生成复盘报告失败')
      return
    }
    reportContent.value = res.data.content || ''
    reportFilename.value = res.data.filename || '异动复盘报告.md'
    if (mode === 'download') {
      downloadReport()
    } else {
      reportDialogVisible.value = true
    }
  } catch {
    ElMessage.error('生成复盘报告失败')
  } finally {
    loadingReport.value = false
  }
}

async function handleShareSummary() {
  if (!detail.value?.stock || !detail.value?.aiReview) return
  const s = detail.value.stock
  const r = detail.value.aiReview
  const text = `【异动复盘】${s.name}(${s.code}) ${formatPct(s.changePct)}\n${r.summary}\n${r.disclaimer}`
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制复盘摘要到剪贴板')
  } catch {
    ElMessage.info('请使用“生成复盘报告”导出查看')
  }
}

async function copyReport() {
  try {
    await navigator.clipboard.writeText(reportContent.value)
    ElMessage.success('报告已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选中复制')
  }
}

function downloadReport() {
  const blob = new Blob([reportContent.value], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = reportFilename.value
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
  ElMessage.success('报告已开始下载')
}

function printReport() {
  window.print()
}

useAutoRefresh('AnomalyWorkbench', async (silent = true) => {
  await refreshAll(silent)
})

onMounted(() => {
  const queryCode = normalizeStockCode(route.query?.code)
  if (queryCode) {
    selectedCode.value = queryCode
  }
  fetchOverview(false)
  window.addEventListener('resize', handleResize)
  themeObserver = new MutationObserver(() => renderAllCharts())
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme', 'class'],
  })
  if (typeof ResizeObserver !== 'undefined') {
    chartResizeObserver = new ResizeObserver(() => handleResize())
    if (intradayChartRef.value) chartResizeObserver.observe(intradayChartRef.value)
    if (historyChartRef.value) chartResizeObserver.observe(historyChartRef.value)
  }
})

onBeforeUnmount(() => {
  overviewAbort?.abort()
  detailAbort?.abort()
  window.removeEventListener('resize', handleResize)
  themeObserver?.disconnect()
  chartResizeObserver?.disconnect()
  disposeCharts()
})
</script>

<style scoped lang="scss">
.anomaly-workbench {
  padding: 14px 18px 24px;
  color: var(--dash-text-label);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.wb-topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  background: var(--dash-metric-bg);
  border: var(--dash-panel-border-width) solid var(--dash-panel-border-color);
  border-radius: 10px;
  box-shadow: var(--dash-panel-shadow);
}

.wb-topbar-left,
.wb-topbar-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.wb-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-number);
}

.wb-market-select {
  width: 92px;
}

.wb-trade-time {
  font-size: 12px;
  color: var(--dash-text-sub);
  font-variant-numeric: tabular-nums;
}

.wb-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #10b981;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(16, 185, 129, 0.12);

  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #10b981;
  }
}

.wb-search-input {
  width: 260px;
}

.wb-filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  background: var(--dash-metric-bg);
  border: var(--dash-panel-border-width) solid var(--dash-panel-border-color);
  border-radius: 10px;
}

.wb-filter-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-sub);
}

.wb-filter-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.wb-filter-pill {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);
  font-size: 12px;
  padding: 4px 12px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.18s ease;

  &:hover {
    background: var(--dash-tab-hover);
  }

  &.active {
    background: var(--dash-link);
    border-color: var(--dash-link);
    color: #fff;
    font-weight: 600;
  }

  &.custom-btn {
    border-style: dashed;
    color: var(--dash-link);
    &.active {
      color: #fff;
      border-style: solid;
    }
  }
}

.wb-steps-banner {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 4px;
}

.wb-step-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px 10px 22px;
  border-radius: 6px;
  border: 1px solid var(--dash-panel-border-color);
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  cursor: pointer;
  text-align: left;
  transition: all 0.2s ease;
  clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 50%, calc(100% - 12px) 100%, 0 100%, 10px 50%);

  &:first-child {
    padding-left: 14px;
    clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 50%, calc(100% - 12px) 100%, 0 100%);
  }

  &:last-child {
    clip-path: polygon(0 0, 100% 0, 100% 100%, 0 100%, 10px 50%);
  }

  &:hover {
    background: var(--dash-box-hover);
  }

  &.active {
    background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
    border-color: #2563eb;
    color: #fff;

    .wb-step-num {
      background: #fff;
      color: #2563eb;
    }

    .wb-step-desc {
      color: rgba(255, 255, 255, 0.85);
    }
  }
}

.wb-step-num {
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: rgba(59, 130, 246, 0.16);
  color: var(--dash-link);
}

.wb-step-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.wb-step-title {
  font-size: 13px;
  font-weight: 700;
}

.wb-step-desc {
  font-size: 11px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.wb-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 14px;
}

.wb-card {
  grid-column: span 4;
  background: var(--dash-metric-bg);
  border: var(--dash-panel-border-width) solid var(--dash-panel-border-color);
  border-radius: 12px;
  box-shadow: var(--dash-panel-shadow);
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;

  &.wb-card-discovery {
    grid-column: span 6;
  }

  &.is-highlighted {
    border-color: var(--dash-control-focus-border);
  }
}

#wb-panel-2,
#wb-panel-3 {
  grid-column: span 3;
}

.wb-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--dash-grid-border-accent);
}

.wb-card-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.wb-card-badge {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--dash-link);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.wb-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-number);
}

.wb-card-subtitle {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.wb-live-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #ef4444;
  font-weight: 600;

  .live-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #ef4444;
  }
}

.wb-discovery-body {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1.25fr;
  gap: 12px;
  min-width: 0;
  min-height: 0;
}

.wb-discovery-chart-pane,
.wb-discovery-table-pane {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wb-stock-headline {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
  font-size: 13px;
}

.wb-stock-link,
.wb-inline-stock {
  background: none;
  border: none;
  padding: 0;
  color: var(--dash-link);
  font-weight: 700;
  cursor: pointer;
  font-size: inherit;

  &:hover {
    text-decoration: underline;
  }
}

.wb-intraday-chart {
  flex: 1;
  width: 100%;
  min-height: 260px;
}

.wb-pane-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.wb-pane-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.wb-pane-count {
  font-size: 11px;
  color: var(--dash-text-sub);
}

.wb-load-more-bar {
  padding: 8px 0;
  text-align: center;
  background: var(--dash-table-bg);
  border-top: 1px solid var(--dash-table-border);
}

.wb-table-wrap {
  flex: 1;
  overflow: auto;
  min-height: 260px;
  max-height: 380px;
  border: 1px solid var(--dash-table-border);
  border-radius: 8px;
  background: var(--dash-table-bg);

  &.compact {
    flex: 1;
    min-height: 150px;
    max-height: 240px;
  }
}

.wb-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 11.5px;

  th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--dash-table-sticky-bg);
    color: var(--dash-text-sub);
    font-weight: 600;
    text-align: left;
    padding: 6px 6px;
    border-bottom: 1px solid var(--dash-table-border);
    white-space: nowrap;
  }

  td {
    padding: 6px 6px;
    border-bottom: 1px solid var(--dash-table-border);
    vertical-align: middle;
  }

  tbody tr {
    cursor: pointer;
    background: var(--dash-table-cell-bg);

    &:hover {
      background: var(--dash-table-sticky-hover-bg);
    }

    &.is-selected {
      background: var(--dash-table-sticky-selected-bg);
    }
  }
}

.col-num {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  white-space: nowrap;
}

.col-rule {
  font-size: 11px;
  color: var(--dash-text-sub);
  white-space: pre-line;
}

.wb-empty-cell {
  text-align: center;
  padding: 24px 0;
  color: var(--dash-text-sub);
}

.wb-type-tag {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  background: rgba(59, 130, 246, 0.14);
  color: var(--dash-link);

  &.type-limit_up {
    background: rgba(239, 68, 68, 0.14);
    color: #ef4444;
  }
  &.type-capital {
    background: rgba(245, 158, 11, 0.15);
    color: #d97706;
  }
}

.is-up {
  color: #ef4444;
}

.is-down {
  color: #10b981;
}

.is-flat {
  color: var(--dash-text-sub);
}

/* 2. 异动归类 */
.wb-card-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.wb-classify-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  color: var(--dash-text-sub);
}

.wb-classify-result {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
}

.wb-result-pill {
  padding: 3px 10px;
  border-radius: 6px;
  background: rgba(239, 68, 68, 0.14);
  color: #ef4444;
  font-weight: 700;
}

.wb-attention-pill {
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(245, 158, 11, 0.15);
  color: #d97706;
  font-weight: 600;
  font-size: 11.5px;
}

.wb-classify-grid {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  grid-auto-rows: 1fr;
  gap: 10px;
}

.wb-classify-tile {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  transition: all 0.15s ease;

  .tile-content {
    flex: 1;
    min-width: 0;
  }

  &.is-active {
    border-color: var(--dash-link);
    background: var(--dash-tab-bg);
  }

  &.is-primary {
    box-shadow: 0 0 0 1px var(--dash-link);
  }

  .tile-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 3px;
  }

  .tile-name {
    font-size: 13px;
    font-weight: 700;
    color: var(--dash-number);
  }

  .tile-check {
    color: var(--dash-link);
    font-size: 15px;
  }

  .tile-desc {
    font-size: 11.5px;
    color: var(--dash-text-sub);
  }
}

/* 3. 原因分析 */
.wb-reason-list {
  gap: 8px;
}

.wb-reason-row {
  display: grid;
  grid-template-columns: 118px 1fr;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border-accent);
  align-items: center;
}

.wb-reason-label {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.wb-reason-content {
  font-size: 12px;
  line-height: 1.55;
  color: var(--dash-text-label);
  min-width: 0;
}

.wb-news-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 112px;
  overflow-y: auto;
  padding-right: 4px;
}

.wb-news-item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 5px;
  line-height: 1.45;
}

.wb-news-kind {
  font-size: 10.5px;
  font-weight: 700;
  padding: 0 5px;
  border-radius: 4px;
  flex-shrink: 0;

  &.is-notice {
    background: rgba(139, 92, 246, 0.14);
    color: #8b5cf6;
  }
  &.is-news {
    background: rgba(59, 130, 246, 0.14);
    color: var(--dash-link);
  }
}

.wb-news-link {
  color: var(--dash-link);
  text-decoration: none;
  font-weight: 500;

  &:hover {
    text-decoration: underline;
  }
}

.wb-news-meta {
  font-size: 11px;
  color: var(--dash-text-sub);
}

.wb-credibility-wrap {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.wb-credibility {
  display: flex;
  align-items: center;
  gap: 10px;
}

.cred-detail-sub {
  font-size: 11px;
  color: var(--dash-text-sub);
}

.cred-bar-track {
  flex: 1;
  height: 10px;
  border-radius: 999px;
  background: var(--dash-grid-border);
  overflow: hidden;
}

.cred-bar-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #3b82f6 0%, #10b981 100%);
}

.cred-score {
  font-size: 12px;
  font-weight: 700;
  color: #10b981;
  white-space: nowrap;
}

/* 4. 关联板块 */
.wb-sector-pills {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
}

.wb-sector-pill {
  padding: 6px 4px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 2px;
  transition: all 0.16s ease;

  &.is-clickable {
    cursor: pointer;
    &:hover {
      border-color: var(--dash-link);
      background: var(--dash-tab-bg);
    }
  }

  &.is-primary {
    border-color: var(--dash-link);
    background: rgba(59, 130, 246, 0.14);
    box-shadow: 0 0 0 1px rgba(59, 130, 246, 0.25);
  }

  .sec-name {
    font-size: 12px;
    font-weight: 700;
  }

  .sec-pct {
    font-size: 11.5px;
    font-weight: 600;
  }
}

.wb-linkage-body {
  flex: 1;
  justify-content: space-between;
}

.wb-linkage-diagram {
  flex: 1;
  display: grid;
  grid-template-columns: 1.15fr 0.9fr 1.15fr;
  gap: 10px;
  align-items: center;
  padding: 12px 10px;
  min-height: 220px;
  border-radius: 8px;
  background: var(--dash-box-bg);
}

.linkage-empty {
  text-align: center;
  font-size: 11.5px;
  color: var(--dash-text-sub);
  padding: 12px 0;
}

.wb-linkage-footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border-accent);
  font-size: 11.5px;
  color: var(--dash-text-sub);

  strong {
    color: var(--dash-text-label);
  }
}

.linkage-col {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.linkage-col-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--dash-text-sub);
  text-align: center;
}

.linkage-node {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 5px 8px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  font-size: 11.5px;
  color: var(--dash-text-label);

  .node-title-wrap {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }

  &.is-clickable {
    cursor: pointer;
    &:hover {
      border-color: var(--dash-link);
    }
  }

  &.is-active-sector {
    border-color: var(--dash-link);
    background: rgba(59, 130, 246, 0.12);
  }

  .node-score {
    font-size: 11px;
    color: var(--dash-link);
    white-space: nowrap;
  }
}

.linkage-center {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 168px;
}

.linkage-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;

  path {
    fill: none;
    stroke: var(--dash-link);
    stroke-width: 1.5;
    stroke-opacity: 0.4;
  }
}

.linkage-center-card {
  position: relative;
  z-index: 1;
  width: 78%;
  padding: 14px 8px;
  border-radius: 12px;
  border: none;
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.25);

  .center-name {
    font-size: 14px;
    font-weight: 700;
  }
  .center-code {
    font-size: 11.5px;
    opacity: 0.9;
  }
  .center-pct {
    font-size: 14px;
    font-weight: 700;
  }
}

/* 5. 历史追踪 */
.wb-card-history .wb-card-body {
  flex: 1;
}

.wb-history-tabs {
  display: flex;
  gap: 6px;
}

.wb-history-tab {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;

  &.active {
    background: var(--dash-link);
    border-color: var(--dash-link);
    color: #fff;
    font-weight: 600;
  }
}

.wb-history-top {
  display: grid;
  grid-template-columns: 1.35fr 0.9fr;
  gap: 10px;
}

.wb-history-chart-title {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--dash-text-sub);
  margin-bottom: 4px;
}

.wb-history-chart {
  width: 100%;
  height: 155px;
}

.wb-history-stats {
  padding: 10px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border-accent);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  font-size: 12px;

  .stats-title {
    font-size: 11px;
    color: var(--dash-text-sub);
    font-weight: 600;
  }

  .stats-row,
  .stats-count {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .stats-divider {
    height: 1px;
    background: var(--dash-grid-border-accent);
    margin: 4px 0;
  }
}

/* 6. AI复盘 */
.wb-ai-actions {
  display: flex;
  gap: 6px;
}

.wb-ai-conclusion-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;

  span {
    font-size: 11.5px;
    color: var(--dash-text-sub);
  }
}

.wb-ai-sections {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wb-ai-block {
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--dash-ai-bg);
  border: 1px solid var(--dash-grid-border-accent);
}

.ai-block-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 700;
  margin-bottom: 4px;

  &.tag-summary { color: var(--dash-link); }
  &.tag-driver { color: #6366f1; }
  &.tag-risk { color: #ef4444; }
  &.tag-ops { color: #10b981; }
}

.ai-block-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--dash-ai-text);
}

.ai-block-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--dash-ai-text);
}

.wb-ai-cta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.wb-report-hint {
  font-size: 11px;
  color: var(--dash-text-sub);
}

.wb-ai-disclaimer {
  font-size: 11px;
  color: var(--dash-text-sub);
  padding-top: 6px;
  border-top: 1px dashed var(--dash-grid-border-accent);
}

.wb-report-pre {
  margin: 0;
  max-height: 440px;
  overflow: auto;
  padding: 12px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.6;
  white-space: pre-wrap;
}

@media (max-width: 1440px) {
  .wb-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .wb-card,
  .wb-card.wb-card-discovery,
  #wb-panel-2,
  #wb-panel-3 {
    grid-column: span 1;
  }
  .wb-card.wb-card-discovery {
    grid-column: span 2;
  }
  .wb-steps-banner {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }
  .wb-step-item,
  .wb-step-item:first-child,
  .wb-step-item:last-child {
    clip-path: none;
    padding: 10px 12px;
  }
}

@media (max-width: 900px) {
  .wb-grid {
    grid-template-columns: 1fr;
  }
  .wb-card.wb-card-discovery {
    grid-column: span 1;
  }
  .wb-discovery-body,
  .wb-history-top,
  .wb-linkage-diagram {
    grid-template-columns: 1fr;
  }
  .linkage-center {
    min-height: auto;
  }
  .linkage-svg {
    display: none;
  }
  .wb-steps-banner {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
