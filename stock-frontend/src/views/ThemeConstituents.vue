<template>
  <div class="tc-page">
    <div class="tc-workspace">
      <!-- 左侧题材清单 -->
      <aside class="tc-panel tc-catalog" aria-label="题材清单">
        <div class="tc-catalog-head">
          <div class="tc-catalog-title">
            <h2>题材清单</h2>
            <span class="tabular">{{ filteredTopics.length }} 个题材</span>
          </div>

          <label class="tc-search">
            <el-icon :size="14"><Search /></el-icon>
            <input
              v-model="topicQuery"
              type="search"
              placeholder="搜索题材名 / 代码 / 领涨股"
              autocomplete="off"
            />
          </label>

          <div class="tc-sort-row" role="group" aria-label="题材排序">
            <button
              v-for="opt in topicSortOptions"
              :key="opt.value"
              type="button"
              :class="{ active: topicSort === opt.value }"
              @click="topicSort = opt.value"
            >
              {{ opt.label }}
            </button>
          </div>

          <div class="tc-catalog-note">
            <span>{{ catalogMeta.tradeDate ? `归档 ${catalogMeta.tradeDate}` : '按归档快照排序' }}</span>
            <span><i class="rise-dot">■</i> 涨 <i class="fall-dot">■</i> 跌</span>
          </div>
        </div>

        <div class="tc-catalog-list">
          <div v-if="catalogLoading && !topics.length" class="tc-catalog-state">
            <el-skeleton :rows="7" animated />
          </div>

          <div v-else-if="catalogError && !topics.length" class="tc-empty tc-empty--compact">
            <strong>题材清单加载失败</strong>
            <p>{{ catalogError }}</p>
            <el-button size="small" @click="loadCatalog({ manual: true })">重新加载</el-button>
          </div>

          <div v-else-if="!filteredTopics.length" class="tc-empty tc-empty--compact">
            <strong>{{ topics.length ? '未匹配到题材' : '暂无题材归档数据' }}</strong>
            <p>{{ topics.length ? '可尝试题材名、BK 代码或领涨股简称/代码' : '请确认已完成概念板块归档采集' }}</p>
            <el-button v-if="topicQuery" size="small" @click="topicQuery = ''">清空搜索</el-button>
          </div>

          <template v-else>
            <button
              v-for="t in filteredTopics"
              :key="t.sectorCode"
              type="button"
              class="tc-topic"
              :class="{ selected: t.sectorCode === selectedBoardCode }"
              @click="selectTopic(t.sectorCode)"
            >
              <div class="tc-topic-top">
                <span class="tc-topic-name">{{ t.sectorName }}</span>
                <span class="tc-topic-pct tabular" :class="valueToneClass(t.changePct)">
                  {{ fmtSignedPct(t.changePct) }}
                </span>
              </div>
              <div class="tc-topic-data tabular">
                <span>{{ t.resolvedStockCount > 0 ? `${t.resolvedStockCount} 只` : '— 只' }}</span>
                <span :class="(t.limitUpCount ?? 0) > 0 ? 'rise' : 'sub'">
                  涨停 {{ t.limitUpCount ?? '—' }}
                </span>
                <span class="tc-topic-ud">
                  <span class="rise">{{ t.upCount ?? '—' }}</span>
                  <span class="sub"> / </span>
                  <span class="fall">{{ t.downCount ?? '—' }}</span>
                </span>
              </div>
              <div class="tc-breadth-line" aria-hidden="true">
                <template v-if="t.resolvedStockCount > 0">
                  <span v-if="(t.upCount ?? 0) > 0" class="up-bar" :style="{ flex: t.upCount }"></span>
                  <span v-if="t.flatCount > 0" class="flat-bar" :style="{ flex: t.flatCount }"></span>
                  <span v-if="(t.downCount ?? 0) > 0" class="down-bar" :style="{ flex: t.downCount }"></span>
                </template>
                <span v-else class="flat-bar" style="width: 100%"></span>
              </div>
            </button>
          </template>
        </div>

        <div class="tc-catalog-footer">
          <span>来源：概念板块日归档</span>
          <span v-if="catalogError && topics.length" class="tc-warn-text">刷新失败，显示上次成功数据</span>
          <span v-else class="tabular">{{ topics.length }} 个板块</span>
        </div>
      </aside>

      <!-- 右侧主工作区 -->
      <section class="tc-main">
        <!-- 行情概览卡片 -->
        <section class="tc-panel tc-summary" aria-label="题材行情概览">
          <div v-if="catalogLoading && !overview" class="tc-summary-skeleton">
            <el-skeleton :rows="3" animated />
          </div>

          <div v-else-if="!overview" class="tc-empty tc-empty--compact">
            <strong>未选中题材</strong>
            <p>请从左侧题材清单选择一个概念板块查看详情。</p>
          </div>

          <template v-else>
            <div class="tc-summary-top">
              <div class="tc-topic-head">
                <h2>{{ overview.sectorName }}</h2>
                <span class="tc-code-tag tabular">{{ overview.sectorCode }}</span>
                <span class="tc-big-pct tabular" :class="valueToneClass(overview.changePct)">
                  {{ fmtSignedPct(overview.changePct) }}
                </span>
                <span v-if="(overview.limitUpCount ?? 0) > 0" class="tc-limit-tag tabular">
                  {{ overview.limitUpCount }} 涨停
                </span>
                <span v-if="overview.partial" class="tc-pill tc-pill--warn tabular">
                  部分样本 {{ overview.loadedCount ?? '—' }} / {{ overview.expectedTotal ?? '—' }}
                </span>
                <button type="button" class="tc-btn tc-btn--outline" @click="openNewsDrawer">
                  相关新闻
                  <span v-if="themeNewsData?.total" class="tc-btn-badge tabular">{{ themeNewsData.total }}</span>
                </button>
                <button type="button" class="tc-btn tc-btn--outline" @click="materialsDrawerOpen = true">
                  资料
                </button>
              </div>
              <div class="tc-overview-actions">
                <el-button
                  size="small"
                  class="tc-btn"
                  :loading="refreshing"
                  @click="handleManualRefresh"
                >
                  <el-icon v-if="!refreshing"><Refresh /></el-icon>
                  刷新
                </el-button>
              </div>
            </div>

            <div class="tc-brief-callout" :class="`tc-brief-callout--${themeFactBrief.tone}`">
              <p class="tc-brief-text">
                {{ newsLoading && !themeNewsData ? '正在检索近 14 日本地关联新闻与题材实况…' : themeFactBrief.text }}
              </p>
              <div class="tc-brief-meta tabular">
                <span>{{ themeFactBrief.footer }}</span>
                <span v-if="catalogMeta.isFallback" class="tc-pill tc-pill--warn">
                  休市/归档回退 · {{ catalogMeta.requestedDate }} → {{ catalogMeta.tradeDate }}
                </span>
              </div>
            </div>

            <div v-if="constituentsNotice" class="tc-alert" :class="constituentsNotice.tone">
              <span>{{ constituentsNotice.text }}</span>
              <el-button
                v-if="constituentsError && selectedBoardCode"
                size="small"
                text
                type="primary"
                @click="retryConstituents"
              >
                重试
              </el-button>
            </div>

            <div class="tc-summary-stats">
              <div class="tc-metric">
                <p class="tc-metric-label">成分股数量</p>
                <div class="tc-metric-value tabular">
                  {{ overview.totalCount > 0 ? overview.totalCount : '—' }}<small>只</small>
                </div>
              </div>
              <div class="tc-metric">
                <p class="tc-metric-label">涨停数量</p>
                <div class="tc-metric-value tabular" :class="(overview.limitUpCount ?? 0) > 0 ? 'rise' : 'neutral'">
                  {{ overview.limitUpCount ?? '—' }}<small>只</small>
                </div>
              </div>
              <div class="tc-metric">
                <p class="tc-metric-label">主力净流入</p>
                <div class="tc-metric-value tabular" :class="valueToneClass(overview.netMoneyFlowYi)">
                  {{ fmtYi(overview.netMoneyFlowYi, 2, true) }}<small v-if="overview.netMoneyFlowYi !== null">亿</small>
                </div>
              </div>
              <div class="tc-metric">
                <p class="tc-metric-label">上涨占比</p>
                <div
                  class="tc-metric-value tabular"
                  :class="(overview.upCount ?? 0) > (overview.downCount ?? 0) ? 'rise' : (overview.downCount ?? 0) > (overview.upCount ?? 0) ? 'fall' : 'neutral'"
                >
                  {{ overview.upRatioPct !== null ? `${overview.upRatioPct}%` : '—' }}
                </div>
              </div>
              <div class="tc-metric">
                <p class="tc-metric-label">涨跌家数</p>
                <div class="tc-breadth-metric tabular">
                  <strong class="rise">{{ overview.upCount ?? '—' }} 涨</strong>
                  <span v-if="(overview.flatCount ?? 0) > 0" class="sub">{{ overview.flatCount }} 平</span>
                  <strong class="fall">{{ overview.downCount ?? '—' }} 跌</strong>
                </div>
                <div class="tc-breadth-line tc-breadth-line--lg" aria-hidden="true">
                  <template v-if="overview.totalCount > 0">
                    <span v-if="(overview.upCount ?? 0) > 0" class="up-bar" :style="{ flex: overview.upCount }"></span>
                    <span v-if="overview.flatCount > 0" class="flat-bar" :style="{ flex: overview.flatCount }"></span>
                    <span v-if="(overview.downCount ?? 0) > 0" class="down-bar" :style="{ flex: overview.downCount }"></span>
                  </template>
                  <span v-else class="flat-bar" style="width: 100%"></span>
                </div>
              </div>
            </div>
          </template>
        </section>

        <!-- 成分股双视图工作区（题材小表格 / 成分股列表） -->
        <section class="tc-panel tc-content" aria-label="成分股工作区">
          <div class="tc-content-head">
            <div class="tc-tabs" role="tablist" aria-label="成分股视图切换">
              <button
                type="button"
                role="tab"
                class="tc-tab"
                :class="{ 'tc-tab--on': viewMode === 'grid' }"
                :aria-selected="viewMode === 'grid'"
                @click="switchViewMode('grid')"
              >
                <span>▦</span> 题材小表格
              </button>
              <button
                type="button"
                role="tab"
                class="tc-tab"
                :class="{ 'tc-tab--on': viewMode === 'table' }"
                :aria-selected="viewMode === 'table'"
                @click="switchViewMode('table')"
              >
                <span>☷</span> 成分股列表
              </button>
              <div class="tc-tabs-right tabular">
                <template v-if="constituentsLoading">正在同步当前题材成分股…</template>
                <template v-else-if="constituentsData">
                  {{ viewMode === 'grid' ? '按所属行业分组 · 点击分组头可收起/展开' : '点击表头指标可切换排序' }}
                </template>
              </div>
            </div>

            <div v-if="constituentsData" class="tc-toolbar">
              <label class="tc-search tc-toolbar-search">
                <el-icon :size="14"><Search /></el-icon>
                <input
                  v-model="stockQuery"
                  type="search"
                  placeholder="搜索当前题材成分股 / 代码 / 行业"
                  autocomplete="off"
                />
              </label>

              <div class="tc-filters" role="group" aria-label="状态筛选">
                <button
                  v-for="opt in statusFilterOptions"
                  :key="opt.value"
                  type="button"
                  :class="{ active: statusFilter === opt.value }"
                  @click="setStatusFilter(opt.value)"
                >
                  {{ opt.label }}
                </button>
              </div>

              <select v-model="stockSort" class="tc-sort-select" aria-label="个股排序" @change="tablePage = 1">
                <option value="pct">涨跌幅 ↓</option>
                <option value="pctAsc">涨跌幅 ↑</option>
                <option value="turnover">换手率 ↓</option>
                <option value="floatCap">流通市值 ↓</option>
                <option value="totalCap">总市值 ↓</option>
                <option value="code">股票代码 ↑</option>
              </select>
            </div>

            <div v-if="constituentsData && allNormalizedStocks.length" class="tc-subgroup-bar" aria-label="所属行业筛选">
              <span class="tc-subgroup-label">所属行业</span>
              <button
                type="button"
                class="tc-subgroup-all"
                :class="{ active: industryFilter === 'all' }"
                @click="setIndustryFilter('all')"
              >
                全部 {{ allNormalizedStocks.length }}
              </button>

              <!-- 隐藏单行测量容器，按实时主题字号精确测算完整可容纳芯片数量 -->
              <div ref="industryMeasureRef" class="tc-subgroup-measure" aria-hidden="true">
                <button
                  v-for="chip in industryChips"
                  :key="`m-${chip.name}`"
                  type="button"
                  tabindex="-1"
                >
                  {{ chip.name }} {{ chip.count }}
                </button>
              </div>

              <div
                v-if="!industryChipsExpanded"
                ref="industryStripRef"
                class="tc-subgroup-chips"
              >
                <button
                  v-for="chip in collapsedIndustryState.visibleChips"
                  :key="chip.name"
                  type="button"
                  :class="{ active: industryFilter === chip.name }"
                  @click="setIndustryFilter(chip.name)"
                >
                  {{ chip.name }} {{ chip.count }}
                </button>
              </div>

              <div v-else class="tc-subgroup-chips tc-subgroup-chips--expanded">
                <button
                  v-for="chip in industryChips"
                  :key="chip.name"
                  type="button"
                  :class="{ active: industryFilter === chip.name }"
                  @click="setIndustryFilter(chip.name)"
                >
                  {{ chip.name }} {{ chip.count }}
                </button>
              </div>

              <button
                v-if="industryChipsExpanded || collapsedIndustryState.hiddenCount > 0"
                type="button"
                class="tc-subgroup-toggle"
                :aria-expanded="industryChipsExpanded"
                @click="toggleIndustryExpand"
              >
                {{ industryChipsExpanded ? '收起' : `展开 (${collapsedIndustryState.hiddenCount})` }}
              </button>
            </div>

            <div v-if="constituentsData" class="tc-resultbar tabular">
              <span>
                筛选结果 <b>{{ filteredStocks.length }}</b> / {{ allNormalizedStocks.length }} 只
                <template v-if="viewMode === 'grid'"> · {{ groupedStocks.length }} 个行业分组</template>
                <template v-if="constituentsData.limitUpAvailable && filteredLimitUpCount > 0">
                  · <span class="rise">{{ filteredLimitUpCount }} 只涨停</span>
                </template>
                <template v-else-if="constituentsData.limitUpAvailable === false">
                  · <span class="sub">当日涨停池未就绪</span>
                </template>
              </span>
              <span class="tc-result-actions">
                <button
                  v-if="viewMode === 'grid' && groupedStocks.length"
                  type="button"
                  class="tc-mini-btn"
                  @click="toggleCollapseAll"
                >
                  {{ collapsedGroups.size ? '展开全部' : '收起全部' }}
                </button>
                <span v-else-if="viewMode === 'table'">
                  每页 {{ tablePageSize }} 只 · 第 {{ pagedTable.page }} / {{ pagedTable.totalPages }} 页
                  <template v-if="miniKlineError">
                    · <span class="tc-warn-text" role="status">{{ miniKlineError }}</span>
                    <button type="button" class="tc-inline-retry" @click="loadMiniKlinesForRows(pagedTable.rows)">
                      重试
                    </button>
                  </template>
                  <template v-else-if="miniKlineLatestDate"> · 本地日线 {{ miniKlineLatestDate }}</template>
                </span>
              </span>
            </div>
          </div>

          <div ref="resultsScrollRef" class="tc-scroll-content" :class="{ 'tc-scroll-content--table': viewMode === 'table' && constituentsData && filteredStocks.length }">
            <div v-if="constituentsLoading && !constituentsData" class="tc-stage2-skeleton">
              <el-skeleton :rows="7" animated />
            </div>

            <div v-else-if="constituentsError && !constituentsData" class="tc-empty">
              <strong>当前题材成分股加载失败</strong>
              <p>{{ constituentsError }}</p>
              <el-button size="small" type="primary" plain @click="retryConstituents">重试拉取</el-button>
            </div>

            <template v-else-if="constituentsData">
              <div v-if="!filteredStocks.length" class="tc-empty">
                <strong>{{ emptyResultTitle }}</strong>
                <p>{{ emptyResultDesc }}</p>
                <el-button v-if="hasActiveStockFilters" size="small" @click="resetStockFilters">清除筛选</el-button>
              </div>

              <!-- 题材小表格视图 -->
              <template v-else-if="viewMode === 'grid'">
                <section
                  v-for="grp in groupedStocks"
                  :key="grp.groupName"
                  class="tc-group"
                  :class="{ collapsed: collapsedGroups.has(grp.groupName) }"
                >
                  <div
                    class="tc-group-head"
                    role="button"
                    tabindex="0"
                    :aria-expanded="!collapsedGroups.has(grp.groupName)"
                    @click="toggleGroupCollapse(grp.groupName)"
                    @keydown.enter.prevent="toggleGroupCollapse(grp.groupName)"
                    @keydown.space.prevent="toggleGroupCollapse(grp.groupName)"
                  >
                    <div class="tc-group-name">
                      <span class="tc-chevron">{{ collapsedGroups.has(grp.groupName) ? '›' : '⌄' }}</span>
                      <span>{{ grp.groupName }}</span>
                      <span class="tc-group-tag tabular">{{ grp.count }} 只</span>
                    </div>
                    <div class="tc-group-meta tabular">
                      <span>
                        均涨
                        <b :class="valueToneClass(grp.avgChangePct)">{{ fmtSignedPct(grp.avgChangePct) }}</b>
                      </span>
                      <span v-if="(grp.limitUpCount ?? 0) > 0" class="rise">涨停 {{ grp.limitUpCount }}</span>
                      <span class="tc-group-count">
                        <span class="rise">{{ grp.upCount }} 涨</span>
                        <span class="sub"> / </span>
                        <span class="fall">{{ grp.downCount }} 跌</span>
                      </span>
                    </div>
                  </div>

                  <div v-if="!collapsedGroups.has(grp.groupName)" class="tc-stocks-grid">
                    <div
                      v-for="s in grp.stocks"
                      :key="s.stockCode"
                      role="button"
                      tabindex="0"
                      class="tc-stock-tile"
                      :class="{ pos: (s.changePct ?? 0) > 0, neg: (s.changePct ?? 0) < 0 }"
                      :aria-label="`${s.stockName} ${fmtSignedPct(s.changePct)}，查看个股诊断`"
                      @click="handleOpenStock(s)"
                      @keydown.enter.self.prevent="handleOpenStock(s)"
                      @keydown.space.self.prevent="handleOpenStock(s)"
                    >
                      <div class="tc-tile-top">
                        <span class="tc-tile-name" :title="s.stockName">{{ s.stockName }}</span>
                        <span v-if="s.isLimitUp === true" class="tc-limit-tag tc-limit-tag--sm">涨停</span>
                      </div>
                      <span class="tc-tile-pct tabular" :class="valueToneClass(s.changePct)">
                        {{ fmtSignedPct(s.changePct) }}
                      </span>
                      <div class="tc-tile-bottom tabular">
                        <span>{{ s.stockCode }}</span>
                        <span class="tc-tile-right">
                          <span v-if="s.turnoverRate !== null" class="tc-tile-turn">换 {{ fmtFixed(s.turnoverRate) }}%</span>
                          <button
                            type="button"
                            class="tc-tile-star"
                            :class="{ fav: watchlistStore.has(s.stockCode) }"
                            :title="watchlistStore.has(s.stockCode) ? '移除自选' : '加入自选'"
                            :aria-label="watchlistStore.has(s.stockCode) ? '移除自选' : '加入自选'"
                            @click.stop="handleToggleWatchlist(s)"
                          >
                            {{ watchlistStore.has(s.stockCode) ? '★' : '☆' }}
                          </button>
                        </span>
                      </div>
                    </div>
                  </div>
                </section>
              </template>

              <!-- 成分股列表视图 -->
              <div v-else ref="tableWrapRef" class="tc-table-wrap">
                <table class="tc-table">
                  <thead>
                    <tr>
                      <th class="left rank">序号</th>
                      <th class="left">个股</th>
                      <th class="left">所属行业</th>
                      <th>最新价</th>
                      <th class="sortable" @click="toggleTableSort('pct')">
                        涨跌幅{{ sortIndicator('pct') }}
                      </th>
                      <th class="sortable" @click="toggleTableSort('turnover')">
                        换手率{{ sortIndicator('turnover') }}
                      </th>
                      <th class="sortable" @click="toggleTableSort('floatCap')">
                        流通市值{{ sortIndicator('floatCap') }}
                      </th>
                      <th class="sortable" @click="toggleTableSort('totalCap')">
                        总市值{{ sortIndicator('totalCap') }}
                      </th>
                      <th>近 15 日 K 线</th>
                      <th>自选</th>
                    </tr>
                  </thead>
                  <tbody class="tabular">
                    <tr
                      v-for="(s, idx) in pagedTable.rows"
                      :key="s.stockCode"
                      tabindex="0"
                      class="tc-table-row"
                      @click="handleOpenStock(s)"
                      @keydown.enter.self.prevent="handleOpenStock(s)"
                    >
                      <td class="left rank">{{ (pagedTable.page - 1) * pagedTable.pageSize + idx + 1 }}</td>
                      <td class="left">
                        <div class="tc-stock-name">
                          <span>{{ s.stockName }}</span>
                          <span v-if="s.isLimitUp === true" class="tc-limit-tag tc-limit-tag--sm">涨停</span>
                        </div>
                        <div class="tc-stock-code">{{ s.stockCode }}</div>
                      </td>
                      <td class="left">
                        <span class="tc-industry-pill" :title="s.industry">{{ s.industry }}</span>
                      </td>
                      <td>{{ fmtFixed(s.latestPrice) }}</td>
                      <td :class="valueToneClass(s.changePct)" style="font-weight: 700">
                        {{ fmtSignedPct(s.changePct) }}
                      </td>
                      <td>{{ s.turnoverRate !== null ? `${fmtFixed(s.turnoverRate)}%` : '—' }}</td>
                      <td>{{ s.floatMarketCap !== null ? `${fmtFixed(s.floatMarketCap)} 亿` : '—' }}</td>
                      <td>{{ s.totalMarketCap !== null ? `${fmtFixed(s.totalMarketCap)} 亿` : '—' }}</td>
                      <td>
                        <MiniKlineCanvas
                          :bars="miniKlineCache.get(s.stockCode) || null"
                          :loading="miniKlineLoading && !miniKlineCache.has(s.stockCode)"
                          :stock-name="s.stockName"
                        />
                      </td>
                      <td>
                        <button
                          type="button"
                          class="tc-star-btn"
                          :class="{ fav: watchlistStore.has(s.stockCode) }"
                          :title="watchlistStore.has(s.stockCode) ? '移除自选' : '加入自选'"
                          :aria-label="watchlistStore.has(s.stockCode) ? '移除自选' : '加入自选'"
                          @click.stop="handleToggleWatchlist(s)"
                        >
                          {{ watchlistStore.has(s.stockCode) ? '★' : '☆' }}
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div class="tc-table-foot tabular">
                  <span>共 {{ filteredStocks.length }} 只 · 每页 {{ pagedTable.pageSize }} 只</span>
                  <div class="tc-pages">
                    <button
                      type="button"
                      class="tc-mini-btn"
                      :disabled="pagedTable.page <= 1"
                      @click="goTablePage(pagedTable.page - 1)"
                    >
                      上一页
                    </button>
                    <span class="tc-page-num">{{ pagedTable.page }} / {{ pagedTable.totalPages }}</span>
                    <button
                      type="button"
                      class="tc-mini-btn"
                      :disabled="pagedTable.page >= pagedTable.totalPages"
                      @click="goTablePage(pagedTable.page + 1)"
                    >
                      下一页
                    </button>
                  </div>
                </div>
              </div>
            </template>

            <div v-else class="tc-empty">
              <strong>等待选择题材</strong>
              <p>从左侧清单选择概念板块即可查看概览与成分股。</p>
            </div>
          </div>

          <div class="tc-footer-note tabular">
            数据源：概念板块日归档（{{ catalogMeta.tradeDate || '--' }}） · 东方财富成分快照
            <template v-if="constituentsData?.snapshotTradeDate">（{{ constituentsData.snapshotTradeDate }}）</template>
            <template v-if="constituentsData?.cachedAt">（更新于 {{ constituentsData.cachedAt }}）</template>
            · 流通/总市值单位为亿元，缺失显示 —。
          </div>
        </section>
      </section>
    </div>

    <!-- 相关新闻抽屉 -->
    <el-drawer
      v-model="newsDrawerOpen"
      :title="`相关新闻 · ${overview?.sectorName || ''}`"
      size="520px"
      append-to-body
      class="tc-drawer"
    >
      <div v-if="overview" class="tc-drawer-body">
        <div class="tc-news-tabs" role="tablist" aria-label="新闻匹配分类">
          <button
            type="button"
            class="tc-news-tab"
            :class="{ active: newsTab === 'all' }"
            @click="newsTab = 'all'"
          >
            全部 ({{ themeNewsData?.total || 0 }})
          </button>
          <button
            type="button"
            class="tc-news-tab"
            :class="{ active: newsTab === 'theme' }"
            @click="newsTab = 'theme'"
          >
            题材匹配 ({{ themeNewsData?.themeMatchedCount || 0 }})
          </button>
          <button
            type="button"
            class="tc-news-tab"
            :class="{ active: newsTab === 'constituent' }"
            @click="newsTab = 'constituent'"
          >
            成分股关联 ({{ themeNewsData?.constituentMatchedCount || 0 }})
          </button>
        </div>

        <div v-if="newsLoading && !themeNewsData" class="tc-catalog-state">
          <el-skeleton :rows="6" animated />
        </div>

        <div v-else-if="newsError" class="tc-empty tc-empty--compact">
          <strong>相关新闻读取失败</strong>
          <p>{{ newsError }}</p>
          <el-button size="small" @click="reloadThemeNews">重新获取</el-button>
        </div>

        <div v-else-if="!filteredThemeNews.length" class="tc-empty tc-empty--compact">
          <strong>暂无匹配新闻</strong>
          <p>近 14 日本地资讯库未命中该分类下的相关记录。</p>
        </div>

        <div v-else class="tc-news-list">
          <article
            v-for="item in filteredThemeNews"
            :key="item.titleHash || `${item.publishTime}-${item.title}`"
            class="tc-news-card"
          >
            <div class="tc-news-meta tabular">
              <span
                class="tc-news-match"
                :class="item.matchType === 'theme' ? 'is-theme' : 'is-constituent'"
              >
                {{ item.matchLabel }}
              </span>
              <span class="tc-news-src">{{ formatNewsSourceLabel(item.source) }}</span>
              <span
                v-if="item.sentiment && item.sentiment !== 'neutral'"
                class="tc-news-sent"
                :class="item.sentiment === 'bullish' ? 'rise' : 'fall'"
              >
                {{ item.sentiment === 'bullish' ? '偏多' : '偏空' }}
              </span>
              <span class="tc-news-time">{{ formatNewsShortTime(item.publishTime) }}</span>
            </div>
            <h4 class="tc-news-title">
              <a
                v-if="item.url"
                :href="item.url"
                target="_blank"
                rel="noopener noreferrer"
              >
                {{ item.title }}
              </a>
              <span v-else>{{ item.title }}</span>
            </h4>
            <p v-if="item.summary && item.summary !== item.title" class="tc-news-summary">
              {{ item.summary }}
            </p>
          </article>
        </div>
      </div>
    </el-drawer>

    <!-- 题材资料抽屉 -->
    <el-drawer
      v-model="materialsDrawerOpen"
      :title="`题材资料 · ${overview?.sectorName || ''}`"
      size="460px"
      append-to-body
      class="tc-drawer"
    >
      <div v-if="overview" class="tc-drawer-body">
        <div class="tc-source-item">
          <h3>题材基础信息</h3>
          <p class="tabular">
            题材名称：{{ overview.sectorName }}<br />
            板块代码：{{ overview.sectorCode }}<br />
            归档交易日：{{ overview.tradeDate || '--' }}<br />
            板块口径家数：{{ overview.totalCount > 0 ? `${overview.totalCount} 只` : '—' }}<br />
            涨停数量：{{ overview.limitUpCount !== null ? `${overview.limitUpCount} 只` : '—' }}<br />
            上涨占比：{{ overview.upRatioPct !== null ? `${overview.upRatioPct}%` : '—' }}<br />
            主力净流入：{{ overview.netMoneyFlowYi !== null ? `${fmtYi(overview.netMoneyFlowYi, 2, true)} 亿元` : '—' }}
          </p>
        </div>
        <div class="tc-source-item">
          <h3>核心涨停与领涨股（点击查看个股诊断）</h3>
          <p v-if="!materialCoreStocks.length" class="tc-muted">
            当前暂无可核实的核心个股实况。
          </p>
          <div v-else class="tc-drawer-leaders tabular">
            <button
              v-for="s in materialCoreStocks"
              :key="s.stockCode"
              type="button"
              class="tc-drawer-leader-btn"
              @click="handleOpenStock(s)"
            >
              <span class="tc-drawer-leader-name">
                {{ s.stockName }}
                <small>{{ s.stockCode }}</small>
                <span v-if="s.isLimitUp === true" class="tc-limit-tag tc-limit-tag--sm">涨停</span>
              </span>
              <span :class="valueToneClass(s.changePct)">{{ fmtSignedPct(s.changePct) }}</span>
            </button>
          </div>
        </div>
        <div class="tc-source-item">
          <h3>行业结构（{{ constituentsData?.stockGroups?.length || 0 }} 个分组）</h3>
          <p v-if="!constituentsData?.stockGroups?.length" class="tc-muted">
            暂无已加载的行业分布数据。
          </p>
          <div v-else class="tc-drawer-groups tabular">
            <div v-for="grp in constituentsData.stockGroups" :key="grp.groupName" class="tc-drawer-group-row">
              <span>{{ grp.groupName }}</span>
              <span>
                {{ grp.count }} 只
                <template v-if="grp.avgChangePct !== null">
                  · <em :class="valueToneClass(grp.avgChangePct)">{{ fmtSignedPct(grp.avgChangePct) }}</em>
                </template>
              </span>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, onActivated, onDeactivated, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import MiniKlineCanvas from '@/components/theme/MiniKlineCanvas.vue'
import { getSectorDates, getSectorsRealtime } from '@/api/hotSectors'
import { getThemeConstituents, getThemeMiniKlines, getThemeNews } from '@/api/themeConstituents'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { useWatchlistStore } from '@/stores/watchlist'
import { isRequestCanceled } from '@/utils/request'
import { normalizeStockCode } from '@/utils/stockUtils'
import {
  buildIndustryChips,
  buildScopeKey,
  buildThemeFactBrief,
  computeCollapsedChipSlice,
  computeTopicOverview,
  filterAndSortConstituents,
  filterAndSortTopics,
  filterThemeNews,
  fmtFixed,
  fmtSignedPct,
  fmtYi,
  formatNewsShortTime,
  formatNewsSourceLabel,
  getMissingMiniKlineCodes,
  groupConstituentsByIndustry,
  mergeMiniKlineCache,
  normalizeConstituentItem,
  normalizeTopicCatalogItem,
  paginateConstituents,
  pickFittingChipCount,
  resolveConstituentsFailureState,
  resolveInitialTopicCode,
  valueToneClass,
} from '@/utils/themeConstituentsUtils'

defineOptions({ name: 'ThemeConstituents' })

const route = useRoute()
const router = useRouter()
const watchlistStore = useWatchlistStore()
const openStockDiagnosis = inject('openStockDiagnosis', null)

const topicSortOptions = [
  { value: 'limit', label: '涨停数' },
  { value: 'pct', label: '涨跌幅' },
  { value: 'count', label: '成分数' },
  { value: 'money', label: '主力资金' },
]

const statusFilterOptions = [
  { value: 'all', label: '全部' },
  { value: 'limit', label: '涨停' },
  { value: 'up', label: '上涨' },
  { value: 'down', label: '下跌' },
  { value: 'fav', label: '自选' },
]

const topics = ref([])
const topicQuery = ref('')
const topicSort = ref('limit')
const selectedBoardCode = ref('')

const viewMode = ref('grid')
const stockQuery = ref('')
const statusFilter = ref('all')
const industryFilter = ref('all')
const stockSort = ref('pct')
const tablePage = ref(1)
const tablePageSize = 18
const collapsedGroups = ref(new Set())
const resultsScrollRef = ref(null)
const tableWrapRef = ref(null)

const catalogLoading = ref(false)
const catalogError = ref('')
const refreshing = ref(false)
const catalogMeta = ref({
  tradeDate: '',
  requestedDate: '',
  cachedAt: '',
  isFallback: false,
})

const constituentsLoading = ref(false)
const constituentsError = ref('')
const constituentsData = ref(null)
const loadedScopeKey = ref('')
const sameTopicRefreshFailed = ref(false)

const materialsDrawerOpen = ref(false)
const newsDrawerOpen = ref(false)
const newsTab = ref('all')
const newsLoading = ref(false)
const newsError = ref('')
const themeNewsData = ref(null)

const industryChipsExpanded = ref(false)
const industryStripRef = ref(null)
const industryMeasureRef = ref(null)
const collapsedChipCount = ref(0)

const miniKlineCache = ref(new Map())
const miniKlineLoading = ref(false)
const miniKlineError = ref('')

let isPageActive = true
let catalogSeq = 0
let constituentsSeq = 0
let miniKlineSeq = 0
let newsSeq = 0
let catalogAbort = null
let constituentsAbort = null
let miniKlineAbort = null
let newsAbort = null
let industryResizeObserver = null

const topicsWithCurrentCounts = computed(() => {
  const detail = constituentsData.value
  const scope = buildScopeKey(selectedBoardCode.value, catalogMeta.value.tradeDate)
  if (!detail || !Object.hasOwn(detail, 'limitUpCount') || loadedScopeKey.value !== scope) return topics.value
  return topics.value.map(topic => topic.sectorCode === selectedBoardCode.value
    ? { ...topic, limitUpCount: detail.limitUpCount }
    : topic)
})

const filteredTopics = computed(() =>
  filterAndSortTopics(topicsWithCurrentCounts.value, { query: topicQuery.value, sortBy: topicSort.value }),
)

const selectedTopic = computed(
  () => topicsWithCurrentCounts.value.find((t) => t.sectorCode === selectedBoardCode.value) || null,
)

const overview = computed(() => computeTopicOverview(selectedTopic.value, constituentsData.value))

const allNormalizedStocks = computed(() => {
  const raw = constituentsData.value?.stocks
  if (!Array.isArray(raw)) return []
  return raw.map(normalizeConstituentItem)
})

const industryChips = computed(() => buildIndustryChips(allNormalizedStocks.value))

const collapsedIndustryState = computed(() =>
  computeCollapsedChipSlice(industryChips.value, collapsedChipCount.value, industryFilter.value),
)

const themeFactBrief = computed(() =>
  buildThemeFactBrief(overview.value, constituentsData.value, themeNewsData.value),
)

const filteredThemeNews = computed(() =>
  filterThemeNews(themeNewsData.value?.items || [], newsTab.value),
)

const materialCoreStocks = computed(() => {
  if (allNormalizedStocks.value.length > 0) {
    return [...allNormalizedStocks.value]
      .sort((a, b) => {
        const la = a.isLimitUp === true ? 1 : 0
        const lb = b.isLimitUp === true ? 1 : 0
        if (la !== lb) return lb - la
        return (b.changePct ?? -999) - (a.changePct ?? -999)
      })
      .slice(0, 8)
  }
  const leaders = Array.isArray(selectedTopic.value?.leaderStocks) ? selectedTopic.value.leaderStocks : []
  return leaders.slice(0, 8).map((s) => normalizeConstituentItem({
    stockCode: s.code || s.stockCode,
    stockName: s.name || s.stockName,
    changePct: s.changePct,
  })).filter((s) => s.stockCode)
})

const filteredStocks = computed(() =>
  filterAndSortConstituents(allNormalizedStocks.value, {
    query: stockQuery.value,
    industry: industryFilter.value,
    status: statusFilter.value,
    sortBy: stockSort.value,
    isFavorite: (code) => watchlistStore.has(code),
  }),
)

const filteredLimitUpCount = computed(() =>
  filteredStocks.value.reduce((cnt, s) => cnt + (s.isLimitUp === true ? 1 : 0), 0),
)

const groupedStocks = computed(() =>
  groupConstituentsByIndustry(filteredStocks.value, {
    limitUpAvailable: Boolean(constituentsData.value?.limitUpAvailable),
  }),
)

const pagedTable = computed(() =>
  paginateConstituents(filteredStocks.value, tablePage.value, tablePageSize),
)

const miniKlineLatestDate = computed(() => {
  let latest = ''
  for (const { stockCode } of pagedTable.value.rows) {
    const date = miniKlineCache.value.get(stockCode)?.at(-1)?.date || ''
    if (date > latest) latest = date
  }
  return latest
})

const hasActiveStockFilters = computed(
  () =>
    Boolean(stockQuery.value.trim()) ||
    industryFilter.value !== 'all' ||
    statusFilter.value !== 'all',
)

const emptyResultTitle = computed(() => {
  if (!allNormalizedStocks.value.length) return '当前题材暂无成分股数据'
  if (statusFilter.value === 'limit' && constituentsData.value?.limitUpAvailable === false) {
    return '当前快照的涨停状态待核验'
  }
  return '暂无符合条件的成分股'
})

const emptyResultDesc = computed(() => {
  if (!allNormalizedStocks.value.length) return '上游未返回成分股记录，可稍后重试刷新。'
  if (statusFilter.value === 'limit' && constituentsData.value?.limitUpAvailable === false) {
    return '当日涨停池和成分快照均可用时才能核验，请切换其他筛选条件。'
  }
  return '尝试切换所属行业、状态筛选或清空搜索关键词。'
})

const constituentsNotice = computed(() => {
  if (sameTopicRefreshFailed.value) {
    return { tone: 'warn', text: '成分股刷新失败，当前继续展示上次成功快照。' }
  }
  if (constituentsData.value?.degraded && constituentsData.value?.notice) {
    return { tone: 'warn', text: constituentsData.value.notice }
  }
  return null
})

function abortCatalogRequest() {
  if (catalogAbort) {
    catalogAbort.abort()
    catalogAbort = null
  }
}

function abortConstituentsRequest() {
  if (constituentsAbort) {
    constituentsAbort.abort()
    constituentsAbort = null
  }
}

function abortMiniKlineRequest() {
  miniKlineSeq += 1
  if (miniKlineAbort) {
    miniKlineAbort.abort()
    miniKlineAbort = null
  }
  miniKlineLoading.value = false
  miniKlineError.value = ''
}

function abortNewsRequest() {
  newsSeq += 1
  if (newsAbort) {
    newsAbort.abort()
    newsAbort = null
  }
  newsLoading.value = false
  newsError.value = ''
}

function cancelAllPending() {
  catalogSeq += 1
  constituentsSeq += 1
  abortCatalogRequest()
  abortConstituentsRequest()
  abortMiniKlineRequest()
  abortNewsRequest()
  catalogLoading.value = false
  constituentsLoading.value = false
  refreshing.value = false
}

async function fetchCatalogSnapshot(signal, silent) {
  const res = await getSectorsRealtime(
    { from_db: true, constituent_counts: true, window: '今日', page_size: 1000 },
    { signal, silent },
  )
  const payload = res?.data || {}
  const items = Array.isArray(payload.items) ? payload.items : []
  if (items.length > 0) {
    return {
      items,
      tradeDate: payload.tradeDate || '',
      requestedDate: payload.requestedDate || '',
      cachedAt: payload.cachedAt || '',
      isFallback: Boolean(payload.isFallback),
    }
  }

  // 当日 DB 无归档时（如休市/盘前），仅从 DB 历史日期回退，绝不触发全市场抓取
  if (signal.aborted) return null
  const datesRes = await getSectorDates({ limit: 5 }, { signal, silent })
  if (signal.aborted) return null
  const dates = Array.isArray(datesRes?.data) ? datesRes.data : []
  if (!dates.length) {
    return {
      items: [],
      tradeDate: '',
      requestedDate: payload.requestedDate || '',
      cachedAt: payload.cachedAt || '',
      isFallback: false,
    }
  }

  const latestDate = String(dates[0]).slice(0, 10)
  const fallbackRes = await getSectorsRealtime(
    { from_db: true, constituent_counts: true, window: '今日', trade_date: latestDate, page_size: 1000 },
    { signal, silent },
  )
  const fbPayload = fallbackRes?.data || {}
  return {
    items: Array.isArray(fbPayload.items) ? fbPayload.items : [],
    tradeDate: fbPayload.tradeDate || latestDate,
    requestedDate: payload.requestedDate || '',
    cachedAt: fbPayload.cachedAt || '',
    isFallback: Boolean(latestDate && latestDate !== payload.requestedDate),
  }
}

async function loadCatalog({ silent = false, manual = false } = {}) {
  if (!isPageActive) return false
  const reqSeq = ++catalogSeq
  abortCatalogRequest()
  const controller = new AbortController()
  catalogAbort = controller

  if (!silent && !topics.value.length) catalogLoading.value = true
  if (manual) catalogError.value = ''

  try {
    const snap = await fetchCatalogSnapshot(controller.signal, true)
    if (!snap || !isPageActive || controller.signal.aborted || reqSeq !== catalogSeq) {
      return false
    }

    const normalized = snap.items.map(normalizeTopicCatalogItem).filter((t) => t.sectorCode)
    topics.value = normalized
    catalogMeta.value = {
      tradeDate: snap.tradeDate,
      requestedDate: snap.requestedDate,
      cachedAt: snap.cachedAt,
      isFallback: snap.isFallback,
    }
    catalogError.value = ''

    const sortedList = filterAndSortTopics(normalized, { query: '', sortBy: topicSort.value })
    const queryBoard = typeof route.query.board === 'string' ? route.query.board : ''
    const hasCurrent = normalized.some((t) => t.sectorCode === selectedBoardCode.value)
    const nextCode = hasCurrent
      ? selectedBoardCode.value
      : resolveInitialTopicCode(sortedList, queryBoard)

    if (nextCode && nextCode !== selectedBoardCode.value) {
      selectedBoardCode.value = nextCode
      resetStockFilters()
      syncBoardQuery(nextCode)
    }
    if (nextCode) {
      return await loadConstituents(nextCode, snap.tradeDate, { silent })
    }
    constituentsSeq += 1
    abortConstituentsRequest()
    selectedBoardCode.value = ''
    loadedScopeKey.value = ''
    constituentsData.value = null
    constituentsLoading.value = false
    constituentsError.value = ''
    sameTopicRefreshFailed.value = false
    return true
  } catch (err) {
    if (isRequestCanceled(err) || !isPageActive || reqSeq !== catalogSeq) {
      return false
    }
    catalogError.value = err?.response?.data?.detail || err?.message || '题材清单获取失败，请稍后重试'
    return false
  } finally {
    if (catalogAbort === controller) catalogAbort = null
    if (isPageActive && reqSeq === catalogSeq) {
      catalogLoading.value = false
    }
  }
}

async function loadConstituents(boardCode, tradeDate = catalogMeta.value.tradeDate, { silent = false } = {}) {
  if (!isPageActive || !boardCode) return false
  const reqSeq = ++constituentsSeq
  abortConstituentsRequest()
  const controller = new AbortController()
  constituentsAbort = controller

  const targetScope = buildScopeKey(boardCode, tradeDate)
  const isCrossTopic = loadedScopeKey.value && loadedScopeKey.value !== targetScope
  if (isCrossTopic) {
    constituentsData.value = null
  }
  constituentsLoading.value = true
  constituentsError.value = ''
  sameTopicRefreshFailed.value = false

  try {
    const res = await getThemeConstituents(
      {
        board_code: boardCode,
        ...(tradeDate ? { trade_date: tradeDate } : {}),
      },
      { signal: controller.signal, silent: true },
    )
    if (!isPageActive || controller.signal.aborted || reqSeq !== constituentsSeq ||
        targetScope !== buildScopeKey(selectedBoardCode.value, catalogMeta.value.tradeDate)) {
      return false
    }
    if (!res?.success || !res?.data) {
      throw new Error(res?.message || '获取成分股失败')
    }
    constituentsData.value = res.data
    loadedScopeKey.value = targetScope
    constituentsError.value = ''
    sameTopicRefreshFailed.value = false
    void loadThemeNews(
      boardCode,
      selectedTopic.value?.sectorName || res.data.boardName || '',
      tradeDate,
    )
    return true
  } catch (err) {
    if (isRequestCanceled(err) || !isPageActive || reqSeq !== constituentsSeq) {
      return false
    }
    const currentScope = buildScopeKey(selectedBoardCode.value, catalogMeta.value.tradeDate)
    const decision = resolveConstituentsFailureState({
      currentScopeKey: currentScope,
      failedScopeKey: targetScope,
      hasExistingData: Boolean(constituentsData.value),
      loadedScopeKey: loadedScopeKey.value,
    })
    const errMsg = err?.response?.data?.detail || err?.message || '成分股接口暂不可用，请稍后重试'
    if (decision.clearData) {
      constituentsData.value = null
      loadedScopeKey.value = ''
    }
    if (decision.retainStale) {
      sameTopicRefreshFailed.value = true
      constituentsError.value = errMsg
    } else {
      constituentsError.value = errMsg
    }
    return false
  } finally {
    if (constituentsAbort === controller) constituentsAbort = null
    if (isPageActive && reqSeq === constituentsSeq) {
      constituentsLoading.value = false
    }
  }
}

function syncBoardQuery(boardCode) {
  const cur = typeof route.query.board === 'string' ? route.query.board.toUpperCase() : ''
  if (boardCode && cur !== boardCode) {
    router.replace({ query: { ...route.query, board: boardCode } }).catch(() => {})
  }
}

function resetStockFilters() {
  stockQuery.value = ''
  statusFilter.value = 'all'
  industryFilter.value = 'all'
  industryChipsExpanded.value = false
  tablePage.value = 1
  collapsedGroups.value = new Set()
  abortNewsRequest()
  themeNewsData.value = null
  newsTab.value = 'all'
}

function scrollResultsTop() {
  if (resultsScrollRef.value) {
    resultsScrollRef.value.scrollTop = 0
  }
  if (tableWrapRef.value) {
    tableWrapRef.value.scrollTop = 0
  }
}

function switchViewMode(mode) {
  if (mode === viewMode.value) return
  viewMode.value = mode
  tablePage.value = 1
  scrollResultsTop()
}

function setStatusFilter(val) {
  statusFilter.value = val
  tablePage.value = 1
  scrollResultsTop()
}

function setIndustryFilter(val) {
  industryFilter.value = val
  tablePage.value = 1
  scrollResultsTop()
}

function toggleGroupCollapse(groupName) {
  const next = new Set(collapsedGroups.value)
  if (next.has(groupName)) next.delete(groupName)
  else next.add(groupName)
  collapsedGroups.value = next
}

function toggleCollapseAll() {
  if (collapsedGroups.value.size > 0) {
    collapsedGroups.value = new Set()
    return
  }
  collapsedGroups.value = new Set(groupedStocks.value.map((g) => g.groupName))
}

function toggleTableSort(field) {
  if (field === 'pct') {
    stockSort.value = stockSort.value === 'pct' ? 'pctAsc' : 'pct'
  } else {
    stockSort.value = field
  }
  tablePage.value = 1
  scrollResultsTop()
}

function sortIndicator(field) {
  if (field === 'pct') {
    if (stockSort.value === 'pct') return ' ↓'
    if (stockSort.value === 'pctAsc') return ' ↑'
    return ''
  }
  return stockSort.value === field ? ' ↓' : ''
}

function goTablePage(nextPage) {
  tablePage.value = Math.max(1, Math.min(nextPage, pagedTable.value.totalPages))
  scrollResultsTop()
}

function selectTopic(boardCode) {
  if (!boardCode || boardCode === selectedBoardCode.value) return
  selectedBoardCode.value = boardCode
  resetStockFilters()
  syncBoardQuery(boardCode)
  loadConstituents(boardCode, catalogMeta.value.tradeDate)
}

function retryConstituents() {
  if (!selectedBoardCode.value) return
  loadConstituents(selectedBoardCode.value, catalogMeta.value.tradeDate)
}

async function loadMiniKlinesForRows(rows) {
  if (!isPageActive || viewMode.value !== 'table') return false
  abortMiniKlineRequest()
  const missing = getMissingMiniKlineCodes(rows, miniKlineCache.value)
  if (!missing.length) return true

  const reqSeq = miniKlineSeq
  const controller = new AbortController()
  miniKlineAbort = controller
  miniKlineLoading.value = true

  try {
    const res = await getThemeMiniKlines(
      { codes: missing, days: 15 },
      { signal: controller.signal, silent: true },
    )
    if (!isPageActive || controller.signal.aborted || reqSeq !== miniKlineSeq) {
      return false
    }
    if (!res?.success || !res?.data) {
      throw new Error(res?.message || '日线读取失败')
    }
    miniKlineCache.value = mergeMiniKlineCache(
      miniKlineCache.value,
      missing,
      res.data.items || {},
      500,
    )
    return true
  } catch (err) {
    if (isRequestCanceled(err) || !isPageActive || reqSeq !== miniKlineSeq) {
      return false
    }
    miniKlineError.value = '日线读取失败'
    return false
  } finally {
    if (miniKlineAbort === controller) miniKlineAbort = null
    if (isPageActive && reqSeq === miniKlineSeq) {
      miniKlineLoading.value = false
    }
  }
}

async function loadThemeNews(boardCode, boardName = '', tradeDate = catalogMeta.value.tradeDate) {
  if (!isPageActive || !boardCode || typeof getThemeNews !== 'function') return false
  abortNewsRequest()
  const reqSeq = newsSeq
  const controller = new AbortController()
  newsAbort = controller
  newsLoading.value = true
  newsError.value = ''

  try {
    const res = await getThemeNews(
      {
        board_code: boardCode,
        ...(boardName ? { board_name: boardName } : {}),
        ...(tradeDate ? { trade_date: tradeDate } : {}),
        days: 14,
        limit: 20,
      },
      { signal: controller.signal, silent: true },
    )
    if (!isPageActive || controller.signal.aborted || reqSeq !== newsSeq || boardCode !== selectedBoardCode.value) {
      return false
    }
    if (!res?.success || !res?.data) {
      throw new Error(res?.message || '相关新闻获取失败')
    }
    themeNewsData.value = res.data
    newsError.value = ''
    return true
  } catch (err) {
    if (isRequestCanceled(err) || !isPageActive || reqSeq !== newsSeq) {
      return false
    }
    newsError.value = err?.response?.data?.detail || err?.message || '相关新闻读取失败，请稍后重试'
    return false
  } finally {
    if (newsAbort === controller) newsAbort = null
    if (isPageActive && reqSeq === newsSeq) {
      newsLoading.value = false
    }
  }
}

function openNewsDrawer() {
  newsDrawerOpen.value = true
  if (!themeNewsData.value && !newsLoading.value && selectedBoardCode.value) {
    void loadThemeNews(
      selectedBoardCode.value,
      overview.value?.sectorName || '',
      catalogMeta.value.tradeDate,
    )
  }
}

function reloadThemeNews() {
  if (!selectedBoardCode.value) return
  void loadThemeNews(
    selectedBoardCode.value,
    overview.value?.sectorName || '',
    catalogMeta.value.tradeDate,
  )
}

function measureIndustryFit() {
  if (industryChipsExpanded.value) return
  const strip = industryStripRef.value
  const measure = industryMeasureRef.value
  if (!strip || !measure || !industryChips.value.length) return
  const widths = Array.from(measure.children).map((el) =>
    Math.ceil(el.getBoundingClientRect?.().width || el.offsetWidth || 0),
  )
  if (!widths.some((w) => w > 0)) return
  const gap = 6
  const bar = strip.parentElement
  const toggleEl = bar?.querySelector?.('.tc-subgroup-toggle')
  const toggleWidth = toggleEl ? Math.ceil(toggleEl.getBoundingClientRect?.().width || toggleEl.offsetWidth || 72) + gap : 0
  const fullAvailable = Math.max(0, (strip.clientWidth || 0) + toggleWidth - 2)
  const totalNeeded = widths.reduce((sum, w) => sum + w, 0) + Math.max(0, widths.length - 1) * gap
  if (totalNeeded <= fullAvailable) {
    collapsedChipCount.value = widths.length
    return
  }
  const reserve = Math.max(toggleWidth, 78)
  collapsedChipCount.value = pickFittingChipCount(widths, Math.max(0, fullAvailable - reserve), gap)
}

function toggleIndustryExpand() {
  industryChipsExpanded.value = !industryChipsExpanded.value
  if (!industryChipsExpanded.value) {
    nextTick(measureIndustryFit)
  }
}

function handleOpenStock(stock) {
  const cleanCode = normalizeStockCode(stock?.stockCode)
  if (!cleanCode) return
  if (typeof openStockDiagnosis === 'function') {
    const contextList = filteredStocks.value.map((item) => ({
      code: item.stockCode,
      name: item.stockName,
    }))
    openStockDiagnosis(cleanCode, stock.stockName || '', contextList)
  }
}

async function handleToggleWatchlist(stock) {
  const cleanCode = normalizeStockCode(stock?.stockCode)
  if (!cleanCode) return
  try {
    const result = await watchlistStore.toggle(cleanCode, stock.stockName || '')
    if (result?.success) {
      ElMessage.success(result.inWatchlist ? `已加入自选：${stock.stockName || cleanCode}` : `已移出自选：${stock.stockName || cleanCode}`)
    } else {
      ElMessage.warning('自选状态更新失败，请稍后重试')
    }
  } catch {
    ElMessage.warning('自选状态更新失败，请稍后重试')
  }
}

async function handleManualRefresh() {
  if (refreshing.value) return
  refreshing.value = true
  abortMiniKlineRequest()
  miniKlineCache.value = new Map()
  try {
    await loadCatalog({ manual: true })
  } finally {
    if (isPageActive) refreshing.value = false
  }
}

async function handleAutoRefresh() {
  if (!isPageActive) return
  await loadCatalog({ silent: true, manual: false })
}

useAutoRefresh('ThemeConstituents', handleAutoRefresh, { intervalSeconds: 60 })

watch(stockQuery, () => {
  tablePage.value = 1
})

watch(
  [viewMode, () => pagedTable.value.rows],
  ([mode, rows]) => {
    if (!isPageActive || mode !== 'table' || !Array.isArray(rows) || !rows.length) {
      abortMiniKlineRequest()
      return
    }
    loadMiniKlinesForRows(rows)
  },
  { immediate: true },
)

watch(
  () => route.query.board,
  (nextBoard) => {
    if (!isPageActive || typeof nextBoard !== 'string' || !nextBoard.trim()) return
    const upper = nextBoard.trim().toUpperCase()
    if (upper !== selectedBoardCode.value && topics.value.some((t) => t.sectorCode === upper)) {
      selectedBoardCode.value = upper
      resetStockFilters()
      loadConstituents(upper, catalogMeta.value.tradeDate)
    }
  },
)

watch(
  [industryChips, () => industryChipsExpanded.value],
  () => {
    collapsedChipCount.value = industryChips.value.length
    nextTick(measureIndustryFit)
  },
  { immediate: true },
)

watch(
  () => industryStripRef.value,
  (el) => {
    if (industryResizeObserver) {
      industryResizeObserver.disconnect()
      industryResizeObserver = null
    }
    if (el && typeof ResizeObserver !== 'undefined') {
      industryResizeObserver = new ResizeObserver(() => {
        measureIndustryFit()
      })
      industryResizeObserver.observe(el.parentElement || el)
    }
    nextTick(measureIndustryFit)
  },
)

onMounted(() => {
  isPageActive = true
  watchlistStore.ensureLoaded()
  loadCatalog()
})

onActivated(() => {
  isPageActive = true
  watchlistStore.ensureLoaded()
  if (!topics.value.length && !catalogAbort) {
    loadCatalog()
  } else if (selectedBoardCode.value && !constituentsData.value && !constituentsAbort) {
    loadConstituents(selectedBoardCode.value, catalogMeta.value.tradeDate)
  } else if (viewMode.value === 'table' && pagedTable.value.rows.length) {
    loadMiniKlinesForRows(pagedTable.value.rows)
  }
  nextTick(measureIndustryFit)
})

onDeactivated(() => {
  isPageActive = false
  cancelAllPending()
})

onUnmounted(() => {
  isPageActive = false
  if (industryResizeObserver) {
    industryResizeObserver.disconnect()
    industryResizeObserver = null
  }
  cancelAllPending()
})
</script>

<style scoped lang="scss">
.tc-page {
  font-family: var(--font-family-sans);
  color: var(--dash-text-label);
  width: 100%;
  height: 100%;
  min-height: 0;
  box-sizing: border-box;
  padding: 8px 14px 10px;
  display: flex;
  flex-direction: column;
  font-size: 13px;
}

.tabular {
  font-variant-numeric: tabular-nums;
}

.rise {
  color: var(--color-rise) !important;
}

.fall {
  color: var(--color-fall) !important;
}

.neutral,
.sub {
  color: var(--dash-text-sub);
}

.tc-muted {
  color: var(--dash-text-code);
}

.tc-pill {
  font-size: 12px;
  padding: 3px 8px;
  border-radius: 4px;
  white-space: nowrap;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);

  &--warn {
    color: #d97706;
    border-color: rgba(217, 119, 6, 0.35);
    background: rgba(217, 119, 6, 0.1);
  }
}

.tc-btn {
  padding: 5px 11px;
  font-size: 12px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  color: var(--dash-text-label);
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 5px;

  &:hover {
    background: var(--dash-tab-hover);
  }

  &--outline {
    background: transparent;
    border-color: var(--dash-grid-border);
    color: var(--dash-text-label);
  }

  &--primary {
    color: var(--dash-link);
    background: var(--dash-tab-bg);
    border-color: var(--dash-grid-border-accent);
  }
}

.tc-btn-badge {
  font-size: 12px;
  padding: 0 5px;
  border-radius: 10px;
  background: var(--dash-tab-bg);
  color: var(--dash-link);
  border: 1px solid var(--dash-grid-border-accent);
}

.tc-workspace {
  flex: 1;
  width: 100%;
  min-height: 460px;
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}

.tc-panel {
  background: var(--dash-metric-bg);
  border: var(--dash-panel-border-width) solid var(--dash-panel-border-color);
  border-radius: 9px;
  box-shadow: var(--dash-panel-shadow);
  min-width: 0;
}

/* 左侧题材清单 */
.tc-catalog {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.tc-catalog-head {
  padding: 14px 12px 10px;
  border-bottom: 1px solid var(--dash-grid-border);
}

.tc-catalog-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;

  h2 {
    margin: 0;
    font-size: 15px;
    font-weight: 700;
    color: var(--dash-text-label);
  }

  span {
    font-size: 12px;
    color: var(--dash-text-sub);
  }
}

.tc-search {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  color: var(--dash-text-sub);

  &:focus-within {
    border-color: var(--dash-control-focus-border);
    box-shadow: var(--dash-control-focus-shadow);
  }

  input {
    border: 0;
    background: transparent;
    width: 100%;
    min-width: 0;
    height: 34px;
    font-size: 12px;
    color: var(--dash-text-label);
    outline: none;

    &::placeholder {
      color: var(--dash-text-code);
    }
  }
}

.tc-sort-row {
  display: flex;
  gap: 5px;
  margin-top: 10px;

  button {
    flex: 1;
    font-size: 12px;
    padding: 6px 0;
    border-radius: 5px;
    border: 1px solid var(--dash-grid-border);
    background: var(--dash-metric-bg);
    color: var(--dash-text-sub);
    cursor: pointer;
    white-space: nowrap;

    &:hover {
      background: var(--dash-tab-hover);
    }

    &.active {
      color: var(--dash-link);
      background: var(--dash-tab-bg);
      border-color: var(--dash-grid-border-accent);
      font-weight: 600;
    }
  }
}

.tc-catalog-note {
  display: flex;
  justify-content: space-between;
  color: var(--dash-text-sub);
  font-size: 12px;
  margin-top: 9px;

  i {
    font-style: normal;
  }

  .rise-dot {
    color: var(--color-rise);
  }

  .fall-dot {
    color: var(--color-fall);
  }
}

.tc-catalog-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 4px 8px 8px;
}

.tc-catalog-state {
  padding: 12px;
}

.tc-topic {
  display: block;
  width: 100%;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 6px;
  padding: 11px 10px 10px;
  background: transparent;
  margin-top: 3px;
  position: relative;
  cursor: pointer;
  transition: background 0.12s;

  &:hover {
    background: var(--dash-row-hover);
  }

  &.selected {
    background: var(--dash-tab-bg);
    border-color: var(--dash-grid-border-accent);

    &::before {
      content: '';
      width: 3px;
      background: var(--dash-link);
      border-radius: 3px;
      position: absolute;
      left: 0;
      top: 9px;
      bottom: 9px;
    }
  }
}

.tc-topic-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.tc-topic-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--dash-text-label);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tc-topic-pct {
  font-weight: 700;
  font-size: 14px;
  flex-shrink: 0;
}

.tc-topic-data {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 12px;
  margin-top: 7px;
  color: var(--dash-text-sub);
}

.tc-topic-ud {
  margin-left: auto;
}

.tc-breadth-line {
  display: flex;
  overflow: hidden;
  height: 5px;
  border-radius: 5px;
  background: var(--dash-grid-border);
  margin-top: 7px;
  gap: 2px;

  span {
    border-radius: 2px;
    min-width: 0;
    display: block;
  }

  &--lg {
    margin-top: 7px;
    height: 7px;
  }
}

.up-bar {
  background: var(--color-rise);
}

.down-bar {
  background: var(--color-fall);
}

.flat-bar {
  background: var(--dash-text-code);
  opacity: 0.45;
}

.tc-catalog-footer {
  border-top: 1px solid var(--dash-grid-border);
  padding: 9px 12px;
  font-size: 12px;
  color: var(--dash-text-sub);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.tc-warn-text {
  color: #d97706;
}

/* 右侧主区 */
.tc-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  gap: 12px;
}

.tc-summary {
  padding: 16px 18px;
  flex-shrink: 0;
}

.tc-summary-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.tc-topic-head {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
  min-width: 0;

  h2 {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--dash-text-label);
  }
}

.tc-overview-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  margin-left: auto;
}

.tc-code-tag {
  font-size: 12px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-code);
}

.tc-big-pct {
  font-size: 22px;
  font-weight: 700;
}

.tc-limit-tag {
  font-size: 12px;
  padding: 3px 7px;
  border-radius: 4px;
  color: var(--color-rise);
  background: rgba(225, 29, 72, 0.12);
}

.tc-brief-callout {
  margin-top: 10px;
  padding: 2px 0 2px 12px;
  border-left: 3px solid var(--dash-link);
}

.tc-brief-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--dash-text-label);
}

.tc-brief-meta {
  margin-top: 5px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.tc-alert {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border: 1px solid rgba(217, 119, 6, 0.35);
  background: rgba(217, 119, 6, 0.1);
  color: var(--dash-text-label);
}

.tc-summary-stats {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr 1fr 1.6fr;
  margin-top: 15px;
  border-top: 1px solid var(--dash-grid-border);
  padding-top: 13px;
}

.tc-metric {
  padding: 0 14px;
  border-right: 1px solid var(--dash-grid-border);
  min-width: 0;

  &:first-child {
    padding-left: 0;
  }

  &:last-child {
    border-right: 0;
    padding-right: 0;
  }
}

.tc-metric-label {
  margin: 0 0 6px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.tc-metric-value {
  font-size: 20px;
  font-weight: 700;
  line-height: 1.3;
  white-space: nowrap;

  small {
    font-size: 12px;
    font-weight: 400;
    color: var(--dash-text-sub);
    margin-left: 3px;
  }
}

.tc-breadth-metric {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

/* 下方内容区 */
.tc-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.tc-content-head {
  flex-shrink: 0;
  border-bottom: 1px solid var(--dash-grid-border);
}

.tc-tabs {
  display: flex;
  align-items: center;
  gap: 22px;
  border-bottom: 1px solid var(--dash-grid-border);
  padding: 0 16px;
}

.tc-tab {
  border: 0;
  background: transparent;
  padding: 12px 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-sub);
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;

  &:hover {
    color: var(--dash-text-label);
  }

  &--on {
    color: var(--dash-link);

    &::after {
      content: '';
      position: absolute;
      height: 2px;
      left: 0;
      right: 0;
      bottom: -1px;
      background: var(--dash-link);
      border-radius: 2px;
    }
  }
}

.tc-tabs-right {
  margin-left: auto;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.tc-toolbar {
  padding: 11px 16px 9px;
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.tc-toolbar-search {
  width: 280px;
  max-width: 100%;

  input {
    height: 32px;
  }
}

.tc-filters {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;

  button {
    padding: 6px 10px;
    font-size: 12px;
    border-radius: 5px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--dash-text-sub);
    cursor: pointer;

    &:hover {
      background: var(--dash-tab-hover);
    }

    &.active {
      color: var(--dash-link);
      background: var(--dash-tab-bg);
      border-color: var(--dash-grid-border-accent);
      font-weight: 600;
    }
  }
}

.tc-sort-select {
  margin-left: auto;
  font-family: var(--font-family-sans);
  font-size: 12px;
  padding: 6px 10px;
  border-radius: 5px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  color: var(--dash-text-label);
  outline: none;
  cursor: pointer;

  &:focus {
    border-color: var(--dash-control-focus-border);
  }
}

.tc-subgroup-bar {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 0 16px 11px;
  position: relative;

  button {
    border-radius: 4px;
    padding: 5px 9px;
    color: var(--dash-text-sub);
    background: var(--dash-box-bg);
    border: 1px solid transparent;
    font-size: 12px;
    white-space: nowrap;
    cursor: pointer;
    flex-shrink: 0;

    &:hover {
      background: var(--dash-tab-hover);
    }

    &.active {
      color: var(--dash-link);
      background: var(--dash-tab-bg);
      border-color: var(--dash-grid-border-accent);
      font-weight: 600;
    }
  }
}

.tc-subgroup-label {
  color: var(--dash-text-sub);
  font-size: 12px;
  white-space: nowrap;
  flex-shrink: 0;
  padding-top: 6px;
}

.tc-subgroup-all {
  flex-shrink: 0;
}

.tc-subgroup-measure {
  position: absolute;
  left: 0;
  top: 0;
  visibility: hidden;
  pointer-events: none;
  display: flex;
  gap: 6px;
  white-space: nowrap;
  height: 0;
  overflow: hidden;
}

.tc-subgroup-chips {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  overflow: hidden;

  &--expanded {
    flex-wrap: wrap;
    max-height: 114px;
    overflow-y: auto;
    padding-right: 4px;
  }
}

button.tc-subgroup-toggle {
  flex-shrink: 0;
  color: var(--dash-link);
  background: var(--dash-tab-bg);
  border-color: var(--dash-grid-border-accent);
  font-weight: 600;
}

.tc-resultbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 16px;
  background: var(--dash-box-bg);
  border-top: 1px solid var(--dash-grid-border);
  font-size: 12px;
  color: var(--dash-text-sub);
  gap: 8px;

  b {
    color: var(--dash-text-label);
  }
}

.tc-mini-btn {
  font-size: 12px;
  padding: 4px 8px;
  border-radius: 4px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  color: var(--dash-text-label);
  cursor: pointer;

  &:hover:not(:disabled) {
    background: var(--dash-tab-hover);
  }

  &:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
}

.tc-inline-retry {
  margin-left: 4px;
  padding: 2px 6px;
  font-size: 12px;
  border-radius: 4px;
  border: 1px solid var(--dash-grid-border-accent);
  background: var(--dash-tab-bg);
  color: var(--dash-link);
  cursor: pointer;
}

.tc-scroll-content {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 12px 16px 15px;

  &--table {
    padding: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
}

.tc-stage2-skeleton {
  padding: 8px 0;
}

/* 题材小表格 */
.tc-group {
  border: 1px solid var(--dash-grid-border);
  border-radius: 7px;
  margin-bottom: 11px;
  overflow: hidden;
  background: var(--dash-metric-bg);

  &.collapsed .tc-group-head {
    border-bottom: 0;
  }
}

.tc-group-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  background: var(--dash-box-bg);
  border-bottom: 1px solid var(--dash-grid-border);
  cursor: pointer;
  user-select: none;

  &:hover {
    background: var(--dash-tab-hover);
  }
}

.tc-group-name {
  display: flex;
  gap: 8px;
  align-items: center;
  font-weight: 650;
  font-size: 13px;
  color: var(--dash-text-label);
}

.tc-chevron {
  color: var(--dash-text-sub);
  font-size: 13px;
  width: 12px;
  text-align: center;
}

.tc-group-tag {
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-grid-border);
  font-size: 12px;
  font-weight: 500;
  color: var(--dash-text-sub);
}

.tc-group-meta {
  display: flex;
  gap: 13px;
  align-items: center;
  white-space: nowrap;
  font-size: 12px;
  color: var(--dash-text-sub);

  b {
    font-size: 13px;
  }
}

.tc-stocks-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  background: var(--dash-metric-bg);
}

.tc-stock-tile {
  border-right: 1px solid var(--dash-grid-border);
  border-bottom: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  min-width: 0;
  padding: 11px 10px 10px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-height: 76px;
  cursor: pointer;
  transition: background 0.12s;

  &.pos {
    background: linear-gradient(115deg, var(--dash-metric-bg) 48%, rgba(225, 29, 72, 0.08) 155%);
  }

  &.neg {
    background: linear-gradient(115deg, var(--dash-metric-bg) 48%, rgba(5, 150, 105, 0.08) 155%);
  }

  &:hover {
    background: var(--dash-row-hover);

    .tc-tile-star {
      opacity: 1;
    }
  }

  &:focus-visible {
    outline: 2px solid var(--dash-link);
    outline-offset: -2px;
  }
}

.tc-tile-top {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.tc-tile-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--dash-text-label);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tc-limit-tag--sm {
  font-size: 12px;
  padding: 1px 5px;
  flex-shrink: 0;
}

.tc-tile-pct {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.tc-tile-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  color: var(--dash-text-code);
  font-size: 12px;
}

.tc-tile-turn {
  color: var(--dash-text-sub);
}

.tc-tile-right {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.tc-tile-star {
  border: 0;
  background: transparent;
  padding: 0 2px;
  line-height: 1;
  font-size: 13px;
  color: var(--dash-text-code);
  opacity: 0.45;
  cursor: pointer;
  transition: opacity 0.12s, color 0.12s;

  &.fav {
    opacity: 1;
    color: #d97706;
  }

  &:hover {
    opacity: 1;
    color: #d97706;
  }
}

/* 成分股列表 */
.tc-table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.tc-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  min-width: 800px;

  thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--dash-table-sticky-bg);
    border-bottom: 1px solid var(--dash-table-border);
    padding: 10px 7px;
    text-align: right;
    color: var(--dash-text-sub);
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;

    &.sortable {
      cursor: pointer;
      user-select: none;

      &:hover {
        color: var(--dash-link);
      }
    }

    &.left {
      text-align: left;
    }

    &.rank {
      width: 42px;
    }
  }

  tbody td {
    padding: 9px 7px;
    text-align: right;
    border-bottom: 1px solid var(--dash-table-border);
    font-size: 12px;
    color: var(--dash-text-label);
    background: var(--dash-table-cell-bg);
    white-space: nowrap;

    &.left {
      text-align: left;
    }

    &.rank {
      color: var(--dash-text-sub);
      width: 42px;
    }
  }

  tbody tr.tc-table-row {
    cursor: pointer;
  }

  tbody tr:hover td {
    background: var(--dash-row-hover);
  }
}

.tc-star-btn {
  border: 0;
  background: transparent;
  color: var(--dash-text-code);
  font-size: 17px;
  line-height: 1;
  padding: 2px 6px;
  cursor: pointer;

  &.fav {
    color: #d97706;
  }

  &:hover {
    color: #d97706;
  }
}

.tc-stock-name {
  display: flex;
  align-items: center;
  gap: 5px;
  font-weight: 600;
  font-size: 13px;
  color: var(--dash-text-label);
}

.tc-stock-code {
  color: var(--dash-text-code);
  font-size: 12px;
  margin-top: 2px;
}

.tc-industry-pill {
  display: inline-block;
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
  padding: 3px 7px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  font-size: 12px;
  color: var(--dash-text-sub);
}

.tc-table-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 11px 16px;
  color: var(--dash-text-sub);
  font-size: 12px;
  gap: 8px;
  flex-wrap: wrap;
}

.tc-pages {
  display: flex;
  align-items: center;
  gap: 6px;
}

.tc-page-num {
  padding: 0 6px;
}

.tc-empty {
  padding: 48px 16px;
  text-align: center;
  color: var(--dash-text-sub);

  strong {
    display: block;
    color: var(--dash-text-label);
    font-size: 14px;
    margin-bottom: 6px;
  }

  p {
    margin: 0 0 12px;
    font-size: 12px;
  }

  &--compact {
    padding: 26px 12px;
  }
}

.tc-footer-note {
  padding: 8px 16px;
  border-top: 1px solid var(--dash-grid-border);
  font-size: 12px;
  color: var(--dash-text-sub);
  flex-shrink: 0;
}

/* 抽屉内容 */
.tc-drawer-body {
  font-family: var(--font-family-sans);
  color: var(--dash-text-label);
}

.tc-source-item {
  border: 1px solid var(--dash-grid-border);
  border-radius: 7px;
  padding: 12px;
  margin-bottom: 10px;
  background: var(--dash-box-bg);

  h3 {
    margin: 0 0 6px;
    font-size: 13px;
    color: var(--dash-text-label);
  }

  p {
    margin: 0;
    font-size: 12px;
    color: var(--dash-text-sub);
    line-height: 1.7;
  }
}

.tc-drawer-groups {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 360px;
  overflow-y: auto;
}

.tc-drawer-group-row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--dash-text-sub);
  padding-bottom: 4px;
  border-bottom: 1px dashed var(--dash-grid-divider);

  em {
    font-style: normal;
  }
}

.tc-drawer-leaders {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.tc-drawer-leader-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 7px 10px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-metric-bg);
  color: var(--dash-text-label);
  font-size: 12px;
  cursor: pointer;

  &:hover {
    background: var(--dash-row-hover);
    border-color: var(--dash-grid-border-accent);
  }
}

.tc-drawer-leader-name {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;

  small {
    color: var(--dash-text-code);
    font-size: 12px;
  }
}

.tc-news-tabs {
  display: flex;
  gap: 6px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.tc-news-tab {
  padding: 5px 10px;
  font-size: 12px;
  border-radius: 5px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  cursor: pointer;

  &:hover {
    background: var(--dash-tab-hover);
  }

  &.active {
    color: var(--dash-link);
    background: var(--dash-tab-bg);
    border-color: var(--dash-grid-border-accent);
    font-weight: 600;
  }
}

.tc-news-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tc-news-card {
  border: 1px solid var(--dash-grid-border);
  border-radius: 7px;
  padding: 11px 12px;
  background: var(--dash-box-bg);
}

.tc-news-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-sub);
  margin-bottom: 6px;
  flex-wrap: wrap;
}

.tc-news-match {
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 600;

  &.is-theme {
    color: var(--dash-link);
    background: var(--dash-tab-bg);
    border: 1px solid var(--dash-grid-border-accent);
  }

  &.is-constituent {
    color: var(--dash-text-sub);
    background: var(--dash-metric-bg);
    border: 1px solid var(--dash-grid-border);
  }
}

.tc-news-src {
  color: var(--dash-text-code);
}

.tc-news-time {
  margin-left: auto;
}

.tc-news-title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--dash-text-label);

  a {
    color: var(--dash-text-label);
    text-decoration: none;

    &:hover {
      color: var(--dash-link);
      text-decoration: underline;
    }
  }
}

.tc-news-summary {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--dash-text-sub);
}

@media (min-width: 1530px) {
  .tc-workspace {
    grid-template-columns: 310px minmax(0, 1fr);
  }

  .tc-stocks-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}

@media (max-width: 1160px) {
  .tc-workspace {
    grid-template-columns: 255px minmax(0, 1fr);
  }

  .tc-stocks-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .tc-metric {
    padding: 0 8px;
  }

  .tc-metric-value {
    font-size: 17px;
  }
}

@media (max-width: 830px) {
  .tc-page {
    height: auto;
  }

  .tc-workspace {
    flex: none;
    height: auto;
    min-height: 0;
    grid-template-columns: 1fr;
  }

  .tc-catalog {
    height: 300px;
  }

  .tc-catalog-list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    align-content: start;
  }

  .tc-summary-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  .tc-metric {
    border-right: 0;
    padding: 0;

    &:last-child {
      grid-column: 1 / -1;
    }
  }

  .tc-content {
    min-height: 450px;
  }

  .tc-scroll-content {
    max-height: 670px;
  }

  .tc-stocks-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .tc-tabs-right,
  .tc-group-count {
    display: none;
  }
}

@media (max-width: 480px) {
  .tc-stocks-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .tc-toolbar-search {
    width: 100%;
  }

  .tc-sort-select {
    margin-left: 0;
  }
}
</style>

<style lang="scss">
.tc-drawer {
  .el-drawer__header {
    margin-bottom: 0;
    padding: 14px 18px 12px;
    border-bottom: 1px solid var(--dash-grid-border);
    color: var(--dash-text-label);
  }

  .el-drawer__title {
    font-size: 15px;
    font-weight: 700;
    color: var(--dash-text-label);
  }

  .el-drawer__body {
    padding: 12px 18px 18px;
  }
}
</style>
