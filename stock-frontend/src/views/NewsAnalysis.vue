<template>
  <div class="news-analysis-page">
    <!-- 顶部工具头 + 3 栏紧凑新闻定调条 -->
    <section class="page-header na-top-card">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">AI 新闻分析</h1>
          <span class="na-pill num" v-if="displayDate">
            数据日 {{ displayDate }}
          </span>
          <span class="na-pill num" v-if="aiData?.updateTime">
            研报更新 {{ String(aiData.updateTime).slice(5, 16) }}
          </span>
          <el-tag
            v-if="aiData?.isFallback"
            type="warning"
            effect="light"
            size="small"
            class="fallback-badge"
          >
            回退最近研报（{{ aiData.fallbackDate || String(aiData.updateTime || '').slice(0, 10) }}）
          </el-tag>
          <span class="compliance-pill">
            客观资讯对照 · 不做股票推荐与投资建议
          </span>
        </div>

        <div v-if="!isPreview" class="header-right">
          <div class="search-bar-inline">
            <input
              v-model="globalSearchQuery"
              type="text"
              class="na-input"
              placeholder="全量新闻检索（如 算力 / 机器人）"
              @keyup.enter="openGlobalSearchDrawer"
            />
            <button type="button" class="na-btn" @click="openGlobalSearchDrawer">
              检索原文
            </button>
          </div>

          <el-button-group class="date-shortcuts">
            <el-button
              size="small"
              :type="dateShortcut === 'today' ? 'primary' : 'default'"
              @click="selectShortcut('today')"
            >
              今日
            </el-button>
            <el-button
              size="small"
              :type="dateShortcut === 'yesterday' ? 'primary' : 'default'"
              @click="selectShortcut('yesterday')"
            >
              昨日
            </el-button>
          </el-button-group>

          <el-date-picker
            v-model="selectedDate"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            size="small"
            :clearable="false"
            :disabled-date="disableFutureDate"
            :prefix-icon="Calendar"
            class="analysis-date-picker"
            @change="handleDateChange"
          />

          <span
            class="auto-update-pill"
            title="交易日盘中（09:30~11:30、13:00~15:00）每30分钟及 20:00 后台自动更新 AI 新闻综述"
          >
            <span class="auto-dot" /> 盘中每30分钟自动更新
          </span>

          <button
            type="button"
            class="header-refresh"
            :class="{ loading }"
            :disabled="loading"
            aria-label="刷新数据"
            @click="refreshAll"
          >
            <el-icon><Refresh /></el-icon>
          </button>
        </div>

        <div v-else class="header-right">
          <el-tag type="info" effect="plain" size="small">
            示例研报预览 · 客观资讯梳理与盘面数据对照
          </el-tag>
        </div>
      </div>

      <!-- 首屏 AI 深度解析主区（左：舆论温度与样本口径 · 右：流式 AI 综述与宏观/中观/微观三层传导） -->
      <div v-if="aiData && !pageError" class="ai-hero-layout">
        <div class="hero-left-col">
          <div class="strip-head">
            <span class="strip-title">当日新闻舆论温度</span>
            <span class="na-badge neutral num">
              趋势：{{ aiData?.sentimentIndex?.trend || '持平' }}
            </span>
          </div>
          <div class="sent-row">
            <span class="sent-score num">{{ aiData?.sentimentIndex?.score ?? '--' }}</span>
            <span class="na-badge accent">{{ aiData?.sentimentIndex?.level || '--' }}</span>
            <span class="strip-foot num">
              当日累积 {{ animatedNewsCount }} 篇
            </span>
          </div>
          <div class="sent-bar">
            <div class="sent-seg-pos" :style="{ width: `${posPct}%` }" />
            <div class="sent-seg-neu" :style="{ width: `${neuPct}%` }" />
            <div class="sent-seg-neg" :style="{ width: `${negPct}%` }" />
          </div>
          <div class="sent-legend num">
            <span>偏积极 {{ posPct.toFixed(1) }}%</span>
            <span>中性 {{ neuPct.toFixed(1) }}%</span>
            <span>偏消极 {{ negPct.toFixed(1) }}%</span>
          </div>

          <div class="provenance-box">
            <div class="prov-title">大模型研读样本口径</div>
            <div class="prov-text num">
              {{
                aiSampleMeta
                  ? `从 ${aiSampleMeta.newsTotal ?? totalNewsCount} 篇筛选高情感分 Top ${aiSampleMeta.selectedCount ?? 100} 篇研读`
                  : `基于当日 ${totalNewsCount} 篇公开财经资讯提炼`
              }}
            </div>
            <div v-if="aiSampleMeta?.sampleTimeEnd" class="prov-sub num">
              样本时段至 {{ String(aiSampleMeta.sampleTimeEnd).slice(5, 16) }}
            </div>
          </div>
        </div>

        <div class="ai-stream-col">
          <div class="ai-stream-bar">
            <div class="ai-bar-left">
              <span class="ai-spark-badge">AI 深度分析</span>
              <span v-if="aiData?.cycleSentiment?.cyclePhase" class="na-badge accent">
                周期：{{ aiData.cycleSentiment.cyclePhase }}
              </span>
              <span v-if="cycleFeatureText" class="cycle-sense-text">
                {{ cycleFeatureText }}
              </span>
            </div>
            <div class="ai-bar-right">
              <span v-if="isStreaming" class="stream-status-pill active">
                <span class="pulse-dot" /> 正在流式推理...
              </span>
              <span v-else class="stream-status-pill">✓ 解析完成</span>
              <button
                v-if="isStreaming"
                type="button"
                class="na-btn small"
                @click="finishStreamImmediately"
              >
                跳过动画
              </button>
              <button
                v-else-if="aiData?.marketProfile?.conclusion"
                type="button"
                class="na-btn small"
                @click="replayAiStream"
              >
                ↻ 重播流式输出
              </button>
            </div>
          </div>

          <!-- 流式 1：AI 核心事实综述 -->
          <div class="ai-conclusion-box">
            <div class="ai-sub-label">AI 核心事实综述</div>
            <p class="ai-conclusion-text">
              {{ streamText.conclusion || '当前日期暂无 AI 新闻综述' }}<span v-if="streamStage === 'conclusion'" class="cursor-blink">|</span>
            </p>
          </div>

          <!-- 流式 2：宏观 / 中观 / 微观三层逻辑传导（首屏直接可见，逐层流式生成） -->
          <div v-if="deductionLayers.length" class="stream-deduction-grid">
            <div
              v-for="layer in deductionLayers"
              :key="layer.key"
              class="stream-deduct-card"
              :class="{ active: streamStage === layer.key }"
            >
              <div class="deduct-head">{{ layer.title }}</div>
              <p class="deduct-text">
                {{ streamText[layer.key] }}<span v-if="streamStage === layer.key" class="cursor-blink">|</span>
              </p>
            </div>
          </div>

          <!-- 流式 3：市场风格标签 + 资讯负面与分歧摘要 + 合规声明 -->
          <div class="ai-risk-bar">
            <template v-if="styleTagChips.length">
              <span class="style-strip-label">市场风格：</span>
              <button
                v-for="st in styleTagChips"
                :key="st.name"
                type="button"
                class="style-chip-btn"
                :title="`点击检索「${st.name}」相关公开新闻（${st.hits.length} 篇）`"
                @click="openNewsDrawerForTerms(`风格检索：${st.name}`, st.searchTerms)"
              >
                {{ st.name }}
                <span class="num">{{ st.hits.length }}</span>
              </button>
            </template>
            <span class="na-badge warn">分歧与风险提示</span>
            <span class="risk-inline-text">
              {{ streamText.riskNote || (isStreaming ? '' : '暂无明确分歧与负面警示摘要') }}<span v-if="streamStage === 'riskNote'" class="cursor-blink">|</span>
            </span>
            <span class="compliance-foot">（仅供参考，不做股票推荐与买卖建议）</span>
          </div>
        </div>
      </div>
    </section>

    <div v-if="pageError" class="content-panel empty-wrap">
      <EmptyState type="no-data" message="暂无 AI 新闻分析数据，请点击刷新重试" />
    </div>

    <template v-else>
      <!-- 首屏核心工作区：左「新闻提及主线 × 当日盘面资金对照」 + 右「个人自选与关键词新闻检索」 -->
      <div class="main-workbench-grid">
        <section class="content-panel">
          <div class="panel-header na-panel-header">
            <div class="panel-heading">
              <h2 class="na-panel-title">新闻提及主线 × 当日盘面资金对照</h2>
              <span class="panel-hint">
                客观对照资讯高频主题与板块实时涨跌、净流及涨停家数（非推荐信号）
              </span>
            </div>
            <div class="seg-group" role="tablist" aria-label="主线状态筛选">
              <button
                type="button"
                class="seg-btn"
                :class="{ active: resFilter === 'all' }"
                @click="resFilter = 'all'"
              >
                全部主线
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: resFilter === 'resonant' }"
                @click="resFilter = 'resonant'"
              >
                同向偏强
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: resFilter === 'weak' }"
                @click="resFilter = 'weak'"
              >
                消息多/盘面偏弱
              </button>
            </div>
          </div>

          <div class="table-scroll">
            <table v-if="filteredResonanceRows.length" class="res-table">
              <colgroup>
                <col class="res-theme-col" />
                <col class="res-news-col" />
                <col class="res-sector-col" />
                <col class="res-flow-col" />
                <col class="res-limit-col" />
                <col class="res-status-col" />
                <col class="res-leader-col" />
              </colgroup>
              <thead>
                <tr>
                  <th>新闻主题 / 周期</th>
                  <th class="num-col">新闻</th>
                  <th>匹配板块 & 涨跌</th>
                  <th class="num-col">板块净流</th>
                  <th class="num-col">涨停</th>
                  <th>对照状态</th>
                  <th>领涨代表(客观)</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in filteredResonanceRows" :key="row.name">
                  <td>
                    <div class="theme-cell-top">
                      <span class="theme-title">{{ row.name }}</span>
                      <span
                        class="na-badge"
                        :class="
                          row.lifecycle === 'growth'
                            ? 'accent'
                            : row.lifecycle === 'sentiment'
                              ? 'rise'
                              : 'neutral'
                        "
                      >
                        {{ row.lifecycleLabel || row.category }}
                      </span>
                    </div>
                    <div v-if="row.tags.length" class="theme-tags">
                      <span v-for="tag in row.tags" :key="tag" class="mini-tag">{{ tag }}</span>
                    </div>
                    <div
                      v-if="row.phaseFeature || row.insight"
                      class="theme-ai-insight"
                      :title="row.insight || row.phaseFeature"
                    >
                      <span class="ai-tag-mini">AI洞察</span>
                      {{ row.phaseFeature ? `${row.phaseFeature}：` : '' }}{{ row.insight }}
                    </div>
                  </td>

                  <td class="num-col">
                    <button
                      type="button"
                      class="news-count-btn num"
                      :title="`查看包含 ${row.name} 的今日原文`"
                      @click="openNewsDrawerForTerms(row.name, row.searchTerms)"
                    >
                      {{ row.newsHits.length }} 篇
                    </button>
                  </td>

                  <td>
                    <template v-if="row.matchedSector">
                      <span class="sector-name">{{ row.matchedSector.sectorName }}</span>
                      <span
                        v-if="row.matchedSector.sectorType === 'industry'"
                        class="match-via-tag"
                        title="匹配自同花顺一级行业实时行情"
                      >
                        行业
                      </span>
                      <span
                        v-else-if="row.matchedVia === 'alias'"
                        class="match-via-tag"
                        title="按近义产业概念关联匹配"
                      >
                        近义
                      </span>
                      <span
                        v-if="row.matchedSector.avgChange !== null"
                        class="num sector-chg"
                        :class="row.matchedSector.avgChange >= 0 ? 'rise' : 'fall'"
                      >
                        {{ row.matchedSector.avgChange >= 0 ? '+' : '' }}{{ row.matchedSector.avgChange.toFixed(2) }}%
                      </span>
                      <span v-else class="muted-text">--</span>
                    </template>
                    <span v-else class="muted-text">--</span>
                  </td>

                  <td
                    class="num-col num"
                    :class="
                      row.matchedSector?.netMoneyFlow != null
                        ? (row.matchedSector.netMoneyFlow >= 0 ? 'rise' : 'fall')
                        : 'muted-text'
                    "
                    style="font-weight: 600;"
                  >
                    {{ row.matchedSector ? formatNewsMoneyYuan(row.matchedSector.netMoneyFlow, true) : '--' }}
                  </td>

                  <td class="num-col num" style="font-weight: 600;">
                    {{ row.matchedSector && row.limitCount !== null ? `${row.limitCount} 家` : '--' }}
                  </td>

                  <td>
                    <span class="na-badge" :class="row.status.cls">{{ row.status.label }}</span>
                  </td>

                  <td>
                    <template v-if="row.matchedSector?.leaderStock">
                      <a
                        href="javascript:void(0)"
                        class="stock-link"
                        @click.prevent.stop="
                          openStockDetail(
                            row.matchedSector.leaderCode,
                            row.matchedSector.leaderStock,
                            resonanceLeaderContext
                          )
                        "
                      >
                        {{ row.matchedSector.leaderStock }}
                      </a>
                      <span
                        v-if="row.matchedSector.leaderChange != null"
                        class="num leader-chg"
                        :class="Number(row.matchedSector.leaderChange) >= 0 ? 'rise' : 'fall'"
                      >
                        {{ Number(row.matchedSector.leaderChange) >= 0 ? '+' : '' }}{{ Number(row.matchedSector.leaderChange).toFixed(2) }}%
                      </span>
                    </template>
                    <span v-else class="muted-text">--</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-else class="empty-inline">
              {{ aiData ? '当前筛选条件下暂无主线记录' : '暂无主线对照数据' }}
            </div>
          </div>
        </section>

        <!-- 右侧：个人自选与关键词新闻检索 -->
        <section class="content-panel radar-panel">
          <div class="panel-header na-panel-header">
            <div class="panel-heading">
              <h2 class="na-panel-title">个人自选与关键词新闻检索</h2>
              <span class="panel-hint num">
                关注 {{ watchMatches.length }} 项 · 今日命中 {{ totalWatchHits }} 篇公开资讯
              </span>
            </div>
          </div>

          <div class="radar-toolbar">
            <div class="add-watch-row">
              <input
                v-model="customKeywordInput"
                type="text"
                class="na-input"
                style="flex: 1;"
                placeholder="输入关注词或标的（如 算力 / 半导体 / 宁德时代）"
                @keyup.enter="addCustomKeyword"
              />
              <button type="button" class="na-btn primary" @click="addCustomKeyword">
                + 添加检索词
              </button>
            </div>

            <div v-if="watchMatches.length" class="watch-chips">
              <span
                v-for="w in watchMatches"
                :key="w.name"
                class="watch-chip"
                :class="{
                  'has-hit': w.hits.length > 0,
                  active: activeWatchFilter === w.name,
                }"
                :title="w.code ? '点击过滤今日快讯并加载该股近期公告与个股资讯' : '点击过滤包含该词的今日新闻'"
                @click="toggleWatchChip(w)"
              >
                <span>{{ w.name }}</span>
                <span class="cnt num">{{ w.hits.length }}</span>
                <button
                  v-if="w.isCustom"
                  type="button"
                  class="del-x"
                  aria-label="移除检索词"
                  @click.stop="removeCustomKeyword(w.name)"
                >
                  ✕
                </button>
              </span>
            </div>
          </div>

          <div class="radar-feed">
            <template v-if="activeWatchStock">
              <div class="radar-subhead">
                <span>今日全市场快讯命中（{{ visibleWatchFeed.length }}）</span>
                <a
                  href="javascript:void(0)"
                  class="stock-link"
                  @click.prevent.stop="openStockDetail(activeWatchStock.code, activeWatchStock.name, watchStockContext)"
                >
                  打开个股详情 ↗
                </a>
              </div>
              <template v-if="visibleWatchFeed.length">
                <article
                  v-for="(item, idx) in visibleWatchFeed"
                  :key="`${idx}-${item.watchName}-${item.title}`"
                  class="news-card"
                >
                  <div class="news-card-meta">
                    <div class="meta-badges">
                      <span class="na-badge accent">{{ item.watchName }}</span>
                      <span class="na-badge" :class="getSentimentTagMeta(item.sentiment).cls">
                        {{ getSentimentTagMeta(item.sentiment).label }}
                      </span>
                      <span>{{ item.source || '财经资讯' }}</span>
                    </div>
                    <span class="num">{{ String(item.publishTime || '').slice(11, 16) || '--' }}</span>
                  </div>
                  <div class="news-card-title">{{ item.title }}</div>
                  <p v-if="item.content" class="news-card-snippet">{{ item.content }}</p>
                </article>
              </template>
              <div v-else class="radar-slim-note">
                今日全市场快讯流暂未提及「{{ activeWatchStock.name }}」，以下为其近期个股公告与资讯：
              </div>

              <div class="radar-subhead" style="margin-top: 4px;">
                <span>近期个股公告与资讯（{{ activeWatchStock.name }}）</span>
                <div class="mini-filter-tabs">
                  <button
                    type="button"
                    class="mini-filter-btn"
                    :class="{ active: stockMaterialFilter === 'all' }"
                    @click="stockMaterialFilter = 'all'"
                  >
                    全部
                  </button>
                  <button
                    type="button"
                    class="mini-filter-btn"
                    :class="{ active: stockMaterialFilter === 'notice' }"
                    @click="stockMaterialFilter = 'notice'"
                  >
                    公告
                  </button>
                  <button
                    type="button"
                    class="mini-filter-btn"
                    :class="{ active: stockMaterialFilter === 'news' }"
                    @click="stockMaterialFilter = 'news'"
                  >
                    个股资讯
                  </button>
                </div>
              </div>

              <div v-if="stockMaterialsLoading" class="radar-slim-note">
                正在按需拉取 {{ activeWatchStock.name }} 近期个股公告与资讯...
              </div>
              <div v-if="!stockMaterialsLoading && stockMaterialsError" class="radar-slim-note" role="status">
                {{ stockMaterialsError }}
                <button type="button" class="na-btn" @click="loadSelectedStockMaterials(activeWatchStock.code)">重试</button>
              </div>
              <template v-if="activeStockMaterials.length">
                <article
                  v-for="(mat, idx) in activeStockMaterials"
                  :key="`${idx}-${mat.kind}-${mat.title}`"
                  class="news-card"
                >
                  <div class="news-card-meta">
                    <div class="meta-badges">
                      <span class="na-badge" :class="mat.kind === '公告' ? 'accent' : 'neutral'">
                        {{ mat.kind }}
                      </span>
                      <span class="na-badge" :class="getSentimentTagMeta(mat.sentiment).cls">
                        {{ getSentimentTagMeta(mat.sentiment).label }}
                      </span>
                      <span>{{ mat.meta || '--' }}</span>
                    </div>
                  </div>
                  <a
                    v-if="mat.url"
                    :href="mat.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="news-card-title mat-link-title"
                  >
                    {{ mat.title }} ↗
                  </a>
                  <div v-else class="news-card-title">{{ mat.title }}</div>
                </article>
              </template>
              <div v-else-if="!stockMaterialsLoading && !stockMaterialsError" class="radar-slim-note">
                暂未获取到「{{ activeWatchStock.name }}」的近期个股公告与资讯
              </div>
            </template>

            <template v-else>
              <template v-if="visibleWatchFeed.length">
                <article
                  v-for="(item, idx) in visibleWatchFeed"
                  :key="`${idx}-${item.watchName}-${item.title}`"
                  class="news-card"
                >
                  <div class="news-card-meta">
                    <div class="meta-badges">
                      <a
                        v-if="item.watchCode"
                        href="javascript:void(0)"
                        class="na-badge accent stock-link"
                        @click.prevent.stop="openStockDetail(item.watchCode, item.watchName, watchStockContext)"
                      >
                        {{ item.watchName }}
                      </a>
                      <span v-else class="na-badge accent">{{ item.watchName }}</span>
                      <span class="na-badge" :class="getSentimentTagMeta(item.sentiment).cls">
                        {{ getSentimentTagMeta(item.sentiment).label }}
                      </span>
                      <span>{{ item.source || '财经资讯' }}</span>
                    </div>
                    <span class="num">{{ String(item.publishTime || '').slice(11, 16) || '--' }}</span>
                  </div>
                  <div class="news-card-title">{{ item.title }}</div>
                  <p v-if="item.content" class="news-card-snippet">{{ item.content }}</p>
                </article>
              </template>
              <div v-else class="empty-inline">
                {{
                  watchMatches.length
                    ? '今日全市场快讯暂未提及当前所选关注标的；点击上方自选股名称可懒加载该股近期公告与个股资讯。'
                    : '您暂未添加自选股，可在「自选」添加持仓或在上方输入任意关键词检索今日新闻。'
                }}
              </div>
            </template>
          </div>
        </section>
      </div>

      <!-- 下部工作区：左「核心新闻事件 × 文中提及标的/主题」 + 右「未来预期催化日历 / AI 三层传导」 -->
      <div class="bottom-grid">
        <section class="content-panel">
          <div class="panel-header na-panel-header">
            <div class="panel-heading">
              <h2 class="na-panel-title">核心新闻事件 × 文中提及标的/主题</h2>
              <span class="panel-hint">绑定原始新闻出处与文中提及标的，点击可查看行情或关联资讯</span>
            </div>
            <div class="seg-group">
              <button
                type="button"
                class="seg-btn"
                :class="{ active: evFilter === 'all' }"
                @click="evFilter = 'all'"
              >
                全部
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: evFilter === 'positive' }"
                @click="evFilter = 'positive'"
              >
                偏积极
              </button>
            </div>
          </div>

          <div class="event-list">
            <template v-if="filteredEvents.length">
              <article v-for="(ev, idx) in filteredEvents" :key="`${idx}-${ev.title}`" class="event-item">
                <div class="event-top">
                  <div class="event-title-row">
                    <span class="na-badge accent">{{ ev.level || '资讯事件' }}</span>
                    <span v-if="ev.impact" class="na-badge" :class="getSentimentTagMeta(ev.impact).cls">
                      {{ getSentimentTagMeta(ev.impact).label }}
                    </span>
                    <strong class="event-title">{{ ev.title }}</strong>
                  </div>
                  <span class="event-time num">
                    {{ ev.time || '--' }} · {{ ev.source || '未匹配原文源' }}
                  </span>
                </div>
                <p v-if="ev.description" class="event-desc">{{ ev.description }}</p>
                <div class="event-assets">
                  <button
                    v-for="asset in ev.relatedAssets || []"
                    :key="asset"
                    type="button"
                    class="asset-chip"
                    @click="handleAssetClick(asset)"
                  >
                    {{ formatAssetChip(asset) }}
                  </button>
                  <button
                    type="button"
                    class="na-btn small"
                    @click="
                      openNewsDrawerForTerms(
                        ev.title,
                        [ev.title.slice(0, 6), ...(ev.relatedAssets || [])]
                      )
                    "
                  >
                    检索关联新闻
                  </button>
                  <a
                    v-if="ev.url"
                    :href="ev.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="stock-link"
                    style="font-size: 11.5px;"
                  >
                    查看原文 ↗
                  </a>
                </div>
              </article>
            </template>
            <div v-else class="empty-inline">暂无匹配的核心新闻事件</div>
          </div>
        </section>

        <section class="content-panel">
          <div class="panel-header na-panel-header">
            <div class="seg-group">
              <button
                type="button"
                class="seg-btn"
                :class="{ active: rightTab === 'calendar' }"
                @click="rightTab = 'calendar'"
              >
                未来预期催化日历
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: rightTab === 'ai_deep' }"
                @click="rightTab = 'ai_deep'"
              >
                AI 产业周期全览
              </button>
            </div>
            <span class="panel-hint num">
              {{
                rightTab === 'calendar'
                  ? `提取 ${expectedHotspots.length} 条含时间节点资讯`
                  : `共 ${(aiData?.industryTrends || []).length} 条大模型产业周期解读`
              }}
            </span>
          </div>

          <div v-if="rightTab === 'calendar'" class="tab-body">
            <template v-if="expectedHotspots.length">
              <div
                v-for="(item, idx) in expectedHotspots.slice(0, 30)"
                :key="`${idx}-${item.summary}`"
                class="cal-item clickable"
                role="button"
                tabindex="0"
                @click="openCalendarDetail(item)"
                @keyup.enter="openCalendarDetail(item)"
              >
                <div class="cal-top">
                  <div class="cal-badges">
                    <span class="na-badge accent num">{{ item.eventDate }}</span>
                    <span class="na-badge neutral">{{ item.relatedTheme }}</span>
                  </div>
                  <span class="cal-more-link">查看详情 →</span>
                </div>
                <div class="cal-title">{{ item.summary }}</div>
                <p v-if="item.fullContent" class="cal-snippet">{{ item.fullContent }}</p>
              </div>
            </template>
            <div v-else class="empty-inline">暂无含未来明确日期的资讯事件</div>
          </div>

          <div v-else class="tab-body">
            <div v-if="(aiData?.industryTrends || []).length" class="trend-mini-grid">
              <div v-for="tr in aiData.industryTrends" :key="tr.name" class="deduct-card">
                <div class="cal-top" style="margin-bottom: 4px;">
                  <strong style="font-size: 12.5px;">{{ tr.name }}</strong>
                  <span
                    class="na-badge"
                    :class="tr.lifecycle === 'growth' ? 'accent' : tr.lifecycle === 'sentiment' ? 'rise' : 'neutral'"
                  >
                    {{ tr.lifecycleLabel || tr.lifecycle }}
                  </span>
                </div>
                <div v-if="tr.phaseFeature" class="phase-note">{{ tr.phaseFeature }}</div>
                <p>{{ tr.insight || tr.reason || '--' }}</p>
              </div>
            </div>
            <div v-else class="empty-inline">
              暂无产业周期背景数据
            </div>
          </div>
        </section>
      </div>
    </template>

    <!-- 右侧全量新闻原文检索抽屉 -->
    <NewsAnalysisDrawer
      v-model:visible="drawerVisible"
      :title="drawerTitle"
      :subtitle="drawerSubtitle"
      :articles="drawerArticles"
    />

    <!-- 未来预期催化日历事件详情弹窗（仅展示当前事件正文与关联题材） -->
    <el-dialog
      v-model="calDialogVisible"
      :title="activeCalItem?.summary || '催化事件详情'"
      width="640px"
      append-to-body
      destroy-on-close
    >
      <div v-if="activeCalItem" class="cal-detail-wrap">
        <div class="cal-detail-meta">
          <span class="cal-detail-pill accent num">预期节点：{{ activeCalItem.eventDate || '--' }}</span>
          <span class="cal-detail-pill">关联题材：{{ activeCalItem.relatedTheme || '--' }}</span>
        </div>
        <div class="cal-detail-body">
          {{ activeCalItem.fullContent || activeCalItem.summary || '暂无详细正文' }}
        </div>
        <div class="cal-detail-foot">
          客观资讯原文提取 · 仅供参考，不做股票推荐与投资建议
        </div>
      </div>
      <template #footer>
        <el-button @click="calDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, inject, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Calendar, Refresh } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { getAiOverview, getNewsList } from '@/api/news'
import { getHotSectors } from '@/api/hotSectors'
import { getIndustryPanoramaOverview } from '@/api/industryPanorama'
import { getNewsLimitStocks } from '@/api/newsIntel'
import { getExpectedHotSpots } from '@/api/hotDayExpectation'
import { getStockMaterials, getWatchlist } from '@/api/watchlist'
import { getLatestDate } from '@/utils/dateDefaults'
import EmptyState from '@/components/EmptyState.vue'
import NewsAnalysisDrawer from '@/components/news/NewsAnalysisDrawer.vue'
import {
  buildResonanceRows,
  buildStyleTagChips,
  countNewsMentions,
  createLatestNewsRequest,
  filterResonanceRows,
  formatNewsMoneyYuan,
  getSentimentTagMeta,
  getStreamSourceTexts,
  loadMissingStockMaterials,
  matchWatchlistNews,
  resolveAssetQuote,
} from '@/utils/newsAnalysisUtils'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const openStockDiagnosis = inject('openStockDiagnosis', null)

const CUSTOM_KEYWORDS_STORAGE_KEY = 'ai_stock_news_custom_keywords_v1'

const loading = ref(false)
const analysisRequest = createLatestNewsRequest()
let streamRunId = 0
let streamTimer = null
let lastStreamSignature = ''
let resumeAnalysis = false
let resumeMaterials = false

const animatedNewsCount = ref(0)
const streamStage = ref('done')
const streamText = reactive({
  conclusion: '',
  macro: '',
  meso: '',
  micro: '',
  riskNote: '',
})
const isStreaming = computed(() => streamStage.value !== 'done' && streamStage.value !== 'idle')

const selectedDate = ref(getLatestDate())
const aiData = ref(null)
const hotSectors = ref([])
const industrySectors = ref([])
const limitGroups = ref([])
const newsList = ref([])
const expectedHotspots = ref([])
const watchlistItems = ref([])
const pageError = ref(false)
const updateTime = ref('')

// 交互状态
const resFilter = ref('all')
const evFilter = ref('all')
const rightTab = ref('calendar')
const globalSearchQuery = ref('')
const customKeywordInput = ref('')
const customKeywords = ref(loadSavedKeywords())
const activeWatchFilter = ref('')

// 按需懒加载单只自选股的近期公告与个股资讯
const stockMaterialsCache = reactive({})
const stockMaterialsLoading = ref(false)
const stockMaterialsError = ref('')
const stockMaterialFilter = ref('all')
const materialsRequest = createLatestNewsRequest()

// 原文抽屉
const drawerVisible = ref(false)
const drawerTitle = ref('')
const drawerSubtitle = ref('')
const drawerArticles = ref([])

// 未来预期催化日历详情弹窗
const calDialogVisible = ref(false)
const activeCalItem = ref(null)

function openCalendarDetail(item) {
  if (!item) return
  activeCalItem.value = item
  calDialogVisible.value = true
}

function loadSavedKeywords() {
  try {
    const raw = localStorage.getItem(CUSTOM_KEYWORDS_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter(Boolean).slice(0, 12) : []
  } catch {
    return []
  }
}

function saveKeywords(list) {
  try {
    localStorage.setItem(CUSTOM_KEYWORDS_STORAGE_KEY, JSON.stringify(list))
  } catch {
    // ignore storage quota errors
  }
}

function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function getRelativeDate(offset) {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return formatDate(d)
}

function disableFutureDate(date) {
  const today = new Date()
  today.setHours(23, 59, 59, 999)
  return date.getTime() > today.getTime()
}

const dateShortcut = computed(() => {
  if (selectedDate.value === getLatestDate()) return 'today'
  if (selectedDate.value === getRelativeDate(-1)) return 'yesterday'
  return 'custom'
})

const displayDate = computed(() => aiData.value?.dataDate || selectedDate.value || '')

const totalNewsCount = computed(() => {
  return aiData.value?.marketProfile?.newsCount ?? newsList.value.length ?? 0
})

const aiSampleMeta = computed(() => aiData.value?.dataProvenance?.inputMeta || null)

const posPct = computed(() => Number(aiData.value?.sentimentIndex?.positivePct || 0))
const neuPct = computed(() => Number(aiData.value?.sentimentIndex?.neutralPct || 0))
const negPct = computed(() => Number(aiData.value?.sentimentIndex?.negativePct || 0))

const cycleFeatureText = computed(() => {
  const feats = aiData.value?.cycleSentiment?.behaviorFeatures || []
  return feats.map(f => `${f.label}：${f.value}`).join(' · ')
})

const resonanceRows = computed(() =>
  buildResonanceRows(
    aiData.value,
    hotSectors.value,
    limitGroups.value,
    newsList.value,
    industrySectors.value
  )
)

const styleTagChips = computed(() => buildStyleTagChips(aiData.value, newsList.value))

const filteredResonanceRows = computed(() => filterResonanceRows(resonanceRows.value, resFilter.value))

const resonanceLeaderContext = computed(() =>
  filteredResonanceRows.value
    .map(r => r.matchedSector)
    .filter(s => s?.leaderCode && s?.leaderStock)
    .map(s => ({ code: s.leaderCode, name: s.leaderStock }))
)

const combinedWatchPool = computed(() => {
  const seen = new Set()
  const out = []
  for (const w of watchlistItems.value) {
    const name = String(w?.name || '').trim()
    if (!name || seen.has(name)) continue
    seen.add(name)
    out.push({ code: w.code || '', name, isCustom: false })
  }
  for (const kw of customKeywords.value) {
    const name = String(kw || '').trim()
    if (!name || seen.has(name)) continue
    seen.add(name)
    out.push({ code: '', name, isCustom: true })
  }
  return out
})

const watchMatches = computed(() => matchWatchlistNews(combinedWatchPool.value, newsList.value))

const totalWatchHits = computed(() =>
  watchMatches.value.reduce((sum, item) => sum + item.hits.length, 0)
)

const watchStockContext = computed(() =>
  watchMatches.value
    .filter(w => w.code && w.name)
    .map(w => ({ code: w.code, name: w.name }))
)

const activeWatchStock = computed(() => {
  if (!activeWatchFilter.value) return null
  return watchMatches.value.find(w => w.name === activeWatchFilter.value && w.code) || null
})

const activeStockMaterials = computed(() => {
  const code = activeWatchStock.value?.code
  if (!code) return []
  const cached = stockMaterialsCache[code]
  if (!cached) return []
  const list = []
  if (stockMaterialFilter.value === 'all' || stockMaterialFilter.value === 'notice') {
    for (const n of cached.notice || []) {
      list.push({ ...n, kind: '公告' })
    }
  }
  if (stockMaterialFilter.value === 'all' || stockMaterialFilter.value === 'news') {
    for (const n of cached.news || []) {
      list.push({ ...n, kind: '个股资讯' })
    }
  }
  return list.sort((a, b) => String(b.meta || '').localeCompare(String(a.meta || '')))
})

async function loadSelectedStockMaterials(code) {
  if (!code || props.isPreview) return
  const cached = stockMaterialsCache[code]
  if (Array.isArray(cached?.notice) && Array.isArray(cached?.news)) {
    materialsRequest.cancel()
    stockMaterialsLoading.value = false
    stockMaterialsError.value = ''
    return
  }

  const signal = materialsRequest.begin()
  stockMaterialsLoading.value = true
  stockMaterialsError.value = ''

  try {
    const { materials, failedTabs } = await loadMissingStockMaterials(cached, tab =>
      getStockMaterials(code, tab, signal)
    )
    if (!materialsRequest.isCurrent(signal) || activeWatchStock.value?.code !== code) return
    if (Object.keys(materials).length) stockMaterialsCache[code] = materials
    if (failedTabs.length) {
      const labels = failedTabs.map(tab => tab === 'notice' ? '公告' : '个股资讯')
      stockMaterialsError.value = `${labels.join('、')}加载失败`
    }
  } catch {
    if (materialsRequest.isCurrent(signal)) {
      stockMaterialsError.value = '加载个股近期公告与资讯失败，请稍后重试'
    }
  } finally {
    if (materialsRequest.finish(signal)) stockMaterialsLoading.value = false
  }
}

function toggleWatchChip(item) {
  if (!item) return
  const next = activeWatchFilter.value === item.name ? '' : item.name
  activeWatchFilter.value = next
  stockMaterialFilter.value = 'all'
  stockMaterialsError.value = ''
  if (!next || !item.code) {
    materialsRequest.cancel()
    stockMaterialsLoading.value = false
    return
  }
  loadSelectedStockMaterials(item.code)
}

const visibleWatchFeed = computed(() => {
  const active = activeWatchFilter.value
    ? watchMatches.value.filter(w => w.name === activeWatchFilter.value)
    : watchMatches.value
  const feed = []
  const seen = new Set()
  for (const w of active) {
    for (const n of w.hits) {
      const key = `${w.name}|${n.title}`
      if (seen.has(key)) continue
      seen.add(key)
      feed.push({ watchName: w.name, watchCode: w.code, ...n })
    }
  }
  return feed
    .sort((a, b) => String(b.publishTime || '').localeCompare(String(a.publishTime || '')))
    .slice(0, 40)
})

const filteredEvents = computed(() => {
  const events = aiData.value?.eventChain?.events || []
  if (evFilter.value === 'positive') {
    return events.filter(ev => ev.impact === 'positive')
  }
  return events
})

const deductionLayers = computed(() => {
  const ded = aiData.value?.eventChain?.deduction || {}
  return ['macro', 'meso', 'micro']
    .map(key => {
      const item = ded[key]
      if (!item?.content) return null
      return { key, title: item.title || key, content: item.content }
    })
    .filter(Boolean)
})

function addCustomKeyword() {
  const val = customKeywordInput.value.trim()
  if (!val) return
  if (!customKeywords.value.includes(val)) {
    customKeywords.value = [val, ...customKeywords.value].slice(0, 12)
    saveKeywords(customKeywords.value)
  }
  activeWatchFilter.value = val
  customKeywordInput.value = ''
}

function removeCustomKeyword(name) {
  customKeywords.value = customKeywords.value.filter(k => k !== name)
  saveKeywords(customKeywords.value)
  if (activeWatchFilter.value === name) activeWatchFilter.value = ''
}

function openStockDetail(code, name, contextList = []) {
  if (!code) {
    openNewsDrawerForTerms(name || '个股新闻', [name])
    return
  }
  openStockDiagnosis?.(code, name || '', contextList)
}

function formatAssetChip(assetName) {
  const q = resolveAssetQuote(assetName, hotSectors.value, limitGroups.value)
  if (q && q.changePct != null) {
    const chg = Number(q.changePct)
    return `${assetName} ${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%`
  }
  return assetName
}

function handleAssetClick(assetName) {
  const q = resolveAssetQuote(assetName, hotSectors.value, limitGroups.value)
  if (q?.code) {
    openStockDetail(q.code, q.name, [{ code: q.code, name: q.name }])
  } else {
    openNewsDrawerForTerms(`关联提及：${assetName}`, [assetName])
  }
}

function openNewsDrawerForTerms(label, terms = []) {
  const hits = countNewsMentions(newsList.value, terms)
  drawerTitle.value = `相关全量新闻：${label}`
  drawerSubtitle.value = `检索词 [${terms.filter(Boolean).join(' / ')}] · 命中 ${hits.length} 篇`
  drawerArticles.value = hits
  drawerVisible.value = true
}

function openGlobalSearchDrawer() {
  const q = globalSearchQuery.value.trim()
  if (!q) {
    ElMessage.info('请输入检索关键词')
    return
  }
  openNewsDrawerForTerms(`全文检索：${q}`, q.split(/\s+/))
}

function buildQueryParams() {
  const params = { retry_count: 3 }
  if (selectedDate.value && selectedDate.value !== formatDate(new Date())) {
    params.trade_date = selectedDate.value
  }
  return params
}

let countRafId = null

function clearStreamTimers() {
  if (streamTimer !== null) {
    clearTimeout(streamTimer)
    streamTimer = null
  }
  if (countRafId !== null) {
    cancelAnimationFrame(countRafId)
    countRafId = null
  }
}

function animateCountUp(target) {
  const num = Math.max(0, Number(target) || 0)
  if (countRafId !== null) {
    cancelAnimationFrame(countRafId)
    countRafId = null
  }
  if (num <= 0) {
    animatedNewsCount.value = 0
    return
  }
  const duration = 620
  const start = performance.now()
  const step = (now) => {
    const progress = Math.min((now - start) / duration, 1)
    const eased = 1 - Math.pow(1 - progress, 3)
    animatedNewsCount.value = Math.round(num * eased)
    if (progress < 1) {
      countRafId = requestAnimationFrame(step)
    } else {
      animatedNewsCount.value = num
      countRafId = null
    }
  }
  countRafId = requestAnimationFrame(step)
}

function applyFullStreamTexts(data) {
  const full = getStreamSourceTexts(data)
  streamText.conclusion = full.conclusion
  streamText.macro = full.macro
  streamText.meso = full.meso
  streamText.micro = full.micro
  streamText.riskNote = full.riskNote
  animatedNewsCount.value = Number(data?.marketProfile?.newsCount ?? newsList.value.length ?? 0)
}

function finishStreamImmediately() {
  streamRunId++
  clearStreamTimers()
  if (aiData.value) {
    applyFullStreamTexts(aiData.value)
  }
  streamStage.value = 'done'
}

function startAiStream(data, { force = false } = {}) {
  if (!data) return
  const source = getStreamSourceTexts(data)
  const sig = `${data?.dataDate || ''}|${data?.updateTime || ''}|${source.conclusion}`

  if (!force && sig === lastStreamSignature && streamStage.value === 'done') {
    applyFullStreamTexts(data)
    return
  }

  lastStreamSignature = sig
  const runId = ++streamRunId
  clearStreamTimers()
  animateCountUp(data?.marketProfile?.newsCount ?? newsList.value.length ?? 0)

  streamText.conclusion = ''
  streamText.macro = ''
  streamText.meso = ''
  streamText.micro = ''
  streamText.riskNote = ''

  const stages = [
    { key: 'conclusion', full: source.conclusion, interval: 15 },
    { key: 'macro', full: source.macro, interval: 12 },
    { key: 'meso', full: source.meso, interval: 12 },
    { key: 'micro', full: source.micro, interval: 12 },
    { key: 'riskNote', full: source.riskNote, interval: 12 },
  ].filter(s => s.full.length > 0)

  if (!stages.length) {
    streamStage.value = 'done'
    return
  }

  const runStage = (stageIndex) => {
    if (runId !== streamRunId) return
    if (stageIndex >= stages.length) {
      streamStage.value = 'done'
      return
    }
    const { key, full, interval } = stages[stageIndex]
    streamStage.value = key
    const stepChars = full.length > 90 ? 3 : full.length > 40 ? 2 : 1
    let pos = 0

    const tick = () => {
      streamTimer = null
      if (runId !== streamRunId) return
      pos = Math.min(full.length, pos + stepChars)
      streamText[key] = full.slice(0, pos)
      if (pos < full.length) {
        streamTimer = setTimeout(tick, interval)
      } else {
        streamTimer = setTimeout(() => {
          streamTimer = null
          runStage(stageIndex + 1)
        }, 70)
      }
    }
    tick()
  }

  runStage(0)
}

function replayAiStream() {
  if (!aiData.value) return
  startAiStream(aiData.value, { force: true })
}

async function loadAiData({ silent = false } = {}) {
  if (silent && loading.value) return
  const signal = analysisRequest.begin()
  if (!silent) loading.value = true
  const queryDate = selectedDate.value

  try {
    const aiRes = await getAiOverview(buildQueryParams(), signal)
    if (!analysisRequest.isCurrent(signal)) return

    if (!aiRes?.success || !aiRes?.data) {
      if (!silent || !aiData.value) pageError.value = true
      return
    }

    pageError.value = false
    const newTime = aiRes.data.updateTime || ''
    if (silent && updateTime.value && newTime && newTime !== updateTime.value) {
      ElMessage.success(`发现最新的 AI 新闻综述（${String(newTime).slice(5, 16)}），已为您自动更新`)
    }
    const targetDate = aiRes.data.dataDate || queryDate
    if (targetDate !== (aiData.value?.dataDate || queryDate)) clearDatedNews()
    aiData.value = aiRes.data
    updateTime.value = newTime
    startAiStream(aiRes.data, { force: !silent && !lastStreamSignature })

    const shouldFetchIndustry = !props.isPreview && targetDate === getLatestDate()
    const [secRes, indRes, limitRes, expRes, newsRes, watchRes] = await Promise.allSettled([
      getHotSectors({ trade_date: targetDate, limit: 600 }, signal),
      shouldFetchIndustry ? getIndustryPanoramaOverview({}, signal) : null,
      getNewsLimitStocks({ trade_date: targetDate, group_limit: 500, stock_limit: 100 }, signal),
      getExpectedHotSpots({ date: targetDate }, signal),
      getNewsList({ trade_date: targetDate }, signal),
      props.isPreview ? null : getWatchlist(undefined, signal),
    ])

    if (!analysisRequest.isCurrent(signal)) return

    if (secRes.status === 'fulfilled' && Array.isArray(secRes.value?.data)) {
      hotSectors.value = secRes.value.data
    } else if (secRes.status === 'fulfilled' && Array.isArray(secRes.value)) {
      hotSectors.value = secRes.value
    }

    if (shouldFetchIndustry && indRes.status === 'fulfilled' && Array.isArray(indRes.value?.data?.aSectors)) {
      industrySectors.value = indRes.value.data.aSectors
    } else {
      industrySectors.value = []
    }

    if (limitRes.status === 'fulfilled' && Array.isArray(limitRes.value?.groups)) {
      limitGroups.value = limitRes.value.groups
    } else {
      limitGroups.value = []
    }

    if (expRes.status === 'fulfilled' && Array.isArray(expRes.value?.data)) {
      expectedHotspots.value = expRes.value.data
    } else if (expRes.status === 'fulfilled' && Array.isArray(expRes.value)) {
      expectedHotspots.value = expRes.value
    } else {
      expectedHotspots.value = []
    }

    if (newsRes.status === 'fulfilled' && Array.isArray(newsRes.value?.data)) {
      const seen = new Set()
      newsList.value = newsRes.value.data.filter(item => {
        const t = String(item?.title || '').trim()
        if (!t || seen.has(t)) return false
        seen.add(t)
        return true
      })
    } else {
      newsList.value = []
    }

    if (!isStreaming.value && !aiData.value?.marketProfile?.newsCount) {
      animatedNewsCount.value = totalNewsCount.value
    }

    if (watchRes.status === 'fulfilled') {
      const wData = watchRes.value?.data
      if (Array.isArray(wData?.items)) {
        watchlistItems.value = wData.items
      } else if (Array.isArray(wData)) {
        watchlistItems.value = wData
      }
    }
  } catch (err) {
    if (!analysisRequest.isCurrent(signal) || err?.code === 'ERR_CANCELED' || err?.isAuthCanceled) return
    console.error('获取AI新闻分析数据失败:', err)
    if (!silent || !aiData.value) pageError.value = true
  } finally {
    if (analysisRequest.finish(signal)) loading.value = false
  }
}

async function refreshAll() {
  await loadAiData({ silent: false })
}

function clearDatedNews() {
  hotSectors.value = []
  industrySectors.value = []
  limitGroups.value = []
  newsList.value = []
  expectedHotspots.value = []
  drawerVisible.value = false
  calDialogVisible.value = false
}

function selectShortcut(type) {
  handleDateChange(type === 'yesterday' ? getRelativeDate(-1) : formatDate(new Date()))
}

function handleDateChange(value) {
  selectedDate.value = value || formatDate(new Date())
  clearDatedNews()
  aiData.value = null
  updateTime.value = ''
  animatedNewsCount.value = 0
  finishStreamImmediately()
  return refreshAll()
}

useAutoRefresh('NewsAnalysis', (silent = true) => loadAiData({ silent }))

const onNewsRefresh = async (e) => {
  await refreshAll()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
  refreshAll()
  window.addEventListener('news-refresh', onNewsRefresh)
})

function pausePageWork() {
  resumeAnalysis = analysisRequest.cancel()
  resumeMaterials = materialsRequest.cancel()
  loading.value = false
  stockMaterialsLoading.value = false
  finishStreamImmediately()
  window.removeEventListener('news-refresh', onNewsRefresh)
}

onActivated(() => {
  window.addEventListener('news-refresh', onNewsRefresh)
  if (resumeAnalysis) refreshAll()
  if (resumeMaterials && activeWatchStock.value) loadSelectedStockMaterials(activeWatchStock.value.code)
  resumeAnalysis = false
  resumeMaterials = false
})

onDeactivated(pausePageWork)
onUnmounted(pausePageWork)
</script>

<style scoped lang="scss">
.news-analysis-page {
  --na-rise: #dc2626;
  --na-rise-bg: rgba(220, 38, 38, 0.09);
  --na-rise-border: rgba(220, 38, 38, 0.24);
  --na-fall: #059669;
  --na-fall-bg: rgba(5, 150, 105, 0.09);
  --na-fall-border: rgba(5, 150, 105, 0.24);
  --na-warn: #d97706;
  --na-warn-bg: rgba(217, 119, 6, 0.1);
  --na-warn-border: rgba(217, 119, 6, 0.28);
  --na-accent: #2563eb;
  --na-accent-bg: rgba(37, 99, 235, 0.1);
  --na-accent-border: rgba(37, 99, 235, 0.28);
  --na-muted-bg: #f1f5f9;

  min-height: 100%;
  height: auto;
  padding: 12px 16px 28px;
  background: var(--page-bg-color);
  color: var(--dash-text-label);
  font-family: var(--font-family-sans);
  display: block;

  > * + * {
    margin-top: 12px;
  }
}

:global(html[data-theme='tech'] .news-analysis-page) {
  --na-rise: #f87171;
  --na-rise-bg: rgba(248, 113, 113, 0.14);
  --na-rise-border: rgba(248, 113, 113, 0.28);
  --na-fall: #34d399;
  --na-fall-bg: rgba(52, 211, 153, 0.14);
  --na-fall-border: rgba(52, 211, 153, 0.28);
  --na-warn: #fbbf24;
  --na-warn-bg: rgba(251, 191, 36, 0.14);
  --na-warn-border: rgba(251, 191, 36, 0.3);
  --na-accent: #22d3ee;
  --na-accent-bg: rgba(34, 211, 238, 0.14);
  --na-accent-border: rgba(34, 211, 238, 0.3);
  --na-muted-bg: #162038;
}

.num {
  font-variant-numeric: tabular-nums;
}

.rise {
  color: var(--na-rise);
}

.fall {
  color: var(--na-fall);
}

.muted-text {
  color: var(--dash-text-code);
}

.page-header,
.content-panel {
  border-radius: 8px;
  background: var(--card-bg-color);
  border: var(--dash-panel-border-width, 1px) solid var(--dash-panel-border-color, var(--dash-grid-border));
  box-shadow: var(--dash-panel-shadow);
  overflow: hidden;
  flex-shrink: 0;
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 16px;
  flex-wrap: wrap;
}

.header-left,
.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.na-pill {
  font-size: 11.5px;
  padding: 2px 9px;
  border-radius: 999px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
}

.compliance-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--na-warn-bg);
  color: var(--na-warn);
  border: 1px solid var(--na-warn-border);
}

.search-bar-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.na-input {
  height: 28px;
  padding: 0 10px;
  width: 210px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 12px;
  outline: none;

  &:focus {
    border-color: var(--dash-control-focus-border);
    box-shadow: var(--dash-control-focus-shadow);
  }
}

.na-btn {
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;

  &:hover {
    border-color: var(--dash-grid-border-accent);
    background: var(--dash-tab-hover);
  }

  &.primary {
    border-color: var(--na-accent-border);
    background: var(--na-accent-bg);
    color: var(--na-accent);
    font-weight: 600;
  }

  &.small {
    padding: 2px 8px;
    font-size: 11px;
  }
}

.analysis-date-picker {
  width: 132px;
}

.auto-update-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid var(--na-accent-border);
  background: var(--na-accent-bg);
  color: var(--na-update-text);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: help;
}

.auto-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--na-update-text);
}

.header-refresh {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;

  &:hover:not(:disabled) {
    border-color: var(--dash-grid-border-accent);
    color: var(--dash-link);
    background: var(--dash-tab-hover);
  }

  &.loading svg {
    animation: na-spin 0.9s linear infinite;
  }
}

@keyframes na-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ====== 首屏 AI 深度解析与流式布局 ====== */
.ai-hero-layout {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  border-top: 1px solid var(--dash-grid-divider);
}

.hero-left-col {
  padding: 12px 16px;
  border-right: 1px solid var(--dash-grid-divider);
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.provenance-box {
  margin-top: auto;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.prov-title {
  font-size: 11px;
  font-weight: 700;
  color: var(--na-accent);
}

.prov-text {
  font-size: 11.5px;
  color: var(--dash-text-label);
  line-height: 1.45;
}

.prov-sub {
  font-size: 11px;
  color: var(--dash-text-code);
}

.ai-stream-col {
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.ai-stream-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ai-bar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.ai-bar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.ai-spark-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--na-accent);
  background: var(--na-accent-bg);
  border: 1px solid var(--na-accent-border);
  white-space: nowrap;
}

.cycle-sense-text {
  font-size: 11.5px;
  color: var(--dash-text-sub);
}

.stream-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--dash-text-sub);
  white-space: nowrap;

  &.active {
    color: var(--na-accent);
    font-weight: 600;
  }
}

.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--na-accent);
  animation: na-pulse 1.2s ease-in-out infinite;
}

@keyframes na-pulse {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.4;
    transform: scale(0.8);
  }
}

.ai-conclusion-box {
  padding: 9px 12px;
  border-radius: 6px;
  border: 1px solid var(--na-accent-border);
  background: var(--na-accent-bg);
}

.ai-sub-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--na-accent);
  margin-bottom: 4px;
}

.ai-conclusion-text {
  margin: 0;
  font-size: 13px;
  color: var(--dash-text-label);
  line-height: 1.55;
}

.stream-deduction-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.stream-deduct-card {
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-table-cell-bg);
  transition: border-color 0.2s ease;

  &.active {
    border-color: var(--na-accent-border);
  }
}

.deduct-head {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--dash-text-label);
  margin-bottom: 4px;
}

.deduct-text {
  margin: 0;
  font-size: 12px;
  color: var(--dash-text-sub);
  line-height: 1.5;
}

.ai-risk-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-top: 2px;
}

.style-strip-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--dash-text-sub);
}

.style-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;

  &:hover {
    border-color: var(--na-accent-border);
    color: var(--na-accent);
    background: var(--na-accent-bg);
  }

  .num {
    color: var(--na-accent);
    font-weight: 700;
  }
}

.risk-inline-text {
  font-size: 12px;
  color: var(--dash-text-label);
  line-height: 1.45;
}

.compliance-foot {
  font-size: 11px;
  color: var(--dash-text-code);
  margin-left: auto;
}

.cursor-blink {
  display: inline-block;
  margin-left: 2px;
  font-weight: 700;
  color: var(--na-accent);
  animation: na-blink 0.9s steps(1) infinite;
}

@keyframes na-blink {
  0%,
  50% {
    opacity: 1;
  }
  51%,
  100% {
    opacity: 0;
  }
}

.strip-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.strip-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-sub);
}

.na-badge {
  display: inline-flex;
  align-items: center;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid transparent;
  white-space: nowrap;

  &.rise {
    color: var(--na-rise);
    background: var(--na-rise-bg);
    border-color: var(--na-rise-border);
  }

  &.fall {
    color: var(--na-fall);
    background: var(--na-fall-bg);
    border-color: var(--na-fall-border);
  }

  &.warn {
    color: var(--na-warn);
    background: var(--na-warn-bg);
    border-color: var(--na-warn-border);
  }

  &.accent {
    color: var(--na-accent);
    background: var(--na-accent-bg);
    border-color: var(--na-accent-border);
  }

  &.neutral {
    color: var(--dash-text-sub);
    background: var(--na-muted-bg);
    border-color: var(--dash-grid-border);
  }
}

.sent-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.sent-score {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--dash-number);
}

.sent-bar {
  height: 6px;
  border-radius: 3px;
  overflow: hidden;
  display: flex;
  background: var(--na-muted-bg);
}

.sent-seg-pos {
  background: var(--na-rise);
}

.sent-seg-neu {
  background: var(--dash-grid-border-accent);
}

.sent-seg-neg {
  background: var(--na-fall);
}

.sent-legend {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--dash-text-code);
}

.strip-text {
  margin: 0;
  font-size: 12.5px;
  color: var(--dash-text-label);
  line-height: 1.5;
}

.strip-foot {
  font-size: 11px;
  color: var(--dash-text-code);
}

/* ====== 核心两栏工作区 ====== */
.main-workbench-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.85fr) minmax(340px, 1fr);
  gap: 12px;
  align-items: stretch;
}

.na-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 16px;
  flex-wrap: wrap;
}

.panel-heading {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.na-panel-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.panel-hint {
  font-size: 11.5px;
  color: var(--dash-text-sub);
}

.seg-group {
  display: inline-flex;
  padding: 2px;
  border-radius: 6px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  gap: 2px;
}

.seg-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-sub);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 4px;
  cursor: pointer;
  white-space: nowrap;

  &:hover {
    background: var(--dash-tab-hover);
    color: var(--dash-text-label);
  }

  &.active {
    background: var(--card-bg-color);
    color: var(--na-accent);
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
  }
}

.table-scroll {
  width: 100%;
  overflow-x: auto;
  max-height: 440px;
  overflow-y: auto;
}

.res-table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 12px;

  .res-theme-col { width: 24%; }
  .res-news-col { width: 9%; }
  .res-sector-col { width: 21%; }
  .res-flow-col { width: 12%; }
  .res-limit-col { width: 8%; }
  .res-status-col { width: 11%; }
  .res-leader-col { width: 15%; }

  th,
  td {
    overflow-wrap: anywhere;
  }

  th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--dash-table-bg);
    color: var(--dash-text-sub);
    font-size: 11.5px;
    font-weight: 600;
    text-align: left;
    padding: 7px 7px;
    border-bottom: 1px solid var(--dash-grid-divider);
  }

  td {
    padding: 7px 7px;
    border-bottom: 1px solid var(--dash-table-border);
    background: var(--dash-table-cell-bg);
    vertical-align: middle;
  }

  th.num-col,
  td.num-col {
    text-align: right;
  }

  tbody tr:hover td {
    background: var(--dash-row-hover);
  }
}

.theme-cell-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.theme-title {
  font-weight: 700;
  color: var(--dash-text-label);
}

.theme-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.theme-ai-insight {
  margin-top: 4px;
  max-width: 280px;
  white-space: normal;
  font-size: 11px;
  color: var(--dash-text-sub);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.ai-tag-mini {
  display: inline-block;
  margin-right: 4px;
  padding: 0 5px;
  border-radius: 3px;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--na-accent);
  background: var(--na-accent-bg);
  border: 1px solid var(--na-accent-border);
}

.mini-tag {
  font-size: 10.5px;
  padding: 0 5px;
  border-radius: 3px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
}

.news-count-btn {
  border: 1px solid var(--na-accent-border);
  background: var(--na-accent-bg);
  color: var(--na-accent);
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  cursor: pointer;

  &:hover {
    filter: brightness(0.95);
  }
}

.sector-name {
  font-weight: 600;
}

.match-via-tag {
  display: inline-block;
  margin-left: 4px;
  padding: 0 4px;
  border-radius: 3px;
  font-size: 10px;
  font-weight: 600;
  color: var(--dash-text-sub);
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  vertical-align: middle;
}

.sector-chg {
  font-weight: 700;
  margin-left: 5px;
}

.stock-link {
  color: var(--dash-link);
  font-weight: 600;
  text-decoration: none;

  &:hover {
    text-decoration: underline;
  }
}

.leader-chg {
  font-size: 11.5px;
  margin-left: 4px;
}

/* ====== 自选新闻检索 ====== */
.radar-toolbar {
  padding: 9px 14px;
  background: var(--dash-tab-bg);
  border-bottom: 1px solid var(--dash-grid-divider);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.add-watch-row {
  display: flex;
  gap: 6px;
}

.watch-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.watch-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  cursor: pointer;

  &.active {
    border-color: var(--na-accent);
    background: var(--na-accent-bg);
    color: var(--na-accent);
    font-weight: 600;
  }

  .cnt {
    font-size: 10.5px;
    padding: 0 5px;
    border-radius: 999px;
    background: var(--na-muted-bg);
    color: var(--dash-text-sub);
  }

  &.has-hit .cnt {
    background: var(--na-rise-bg);
    color: var(--na-rise);
    font-weight: 700;
  }

  .del-x {
    border: none;
    background: transparent;
    color: var(--dash-text-code);
    cursor: pointer;
    padding: 0 1px;
    font-size: 11px;
  }
}

.radar-feed {
  max-height: 356px;
  overflow-y: auto;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.radar-subhead {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--dash-text-sub);
  padding: 2px 0;
}

.mini-filter-tabs {
  display: inline-flex;
  gap: 4px;
}

.mini-filter-btn {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
  font-family: inherit;
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 4px;
  cursor: pointer;

  &.active {
    border-color: var(--na-accent-border);
    background: var(--na-accent-bg);
    color: var(--na-accent);
    font-weight: 600;
  }
}

.radar-slim-note {
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px dashed var(--dash-grid-border);
  background: var(--dash-tab-bg);
  font-size: 11.5px;
  color: var(--dash-text-sub);
}

.mat-link-title {
  color: var(--dash-text-label);
  text-decoration: none;

  &:hover {
    color: var(--dash-link);
    text-decoration: underline;
  }
}

.news-card {
  padding: 9px 11px;
  border: 1px solid var(--dash-grid-divider);
  border-radius: 6px;
  background: var(--dash-tab-bg);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.news-card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 11px;
  color: var(--dash-text-code);
}

.meta-badges {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.news-card-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--dash-text-label);
}

.news-card-snippet {
  margin: 0;
  font-size: 11.5px;
  color: var(--dash-text-sub);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* ====== 下部两栏 ====== */
.bottom-grid {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 12px;
}

.event-list,
.tab-body {
  padding: 12px 16px;
  max-height: 440px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.event-item,
.cal-item,
.deduct-card {
  border: 1px solid var(--dash-grid-divider);
  border-radius: 6px;
  padding: 10px 12px;
  background: var(--dash-tab-bg);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.cal-item.clickable {
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;

  &:hover,
  &:focus-visible {
    border-color: var(--na-accent-border);
    background: var(--dash-tab-hover);
    outline: none;
  }
}

.cal-badges {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.cal-more-link {
  font-size: 11px;
  font-weight: 600;
  color: var(--na-accent);
  white-space: nowrap;
}

.event-top,
.cal-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.event-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.event-title,
.cal-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-label);
}

.event-time {
  font-size: 11px;
  color: var(--dash-text-code);
}

.event-desc,
.cal-snippet {
  margin: 0;
  font-size: 12px;
  color: var(--dash-text-sub);
  line-height: 1.5;
}

.cal-snippet {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.event-assets {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.asset-chip {
  font-family: inherit;
  font-size: 11px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-link);
  cursor: pointer;

  &:hover {
    border-color: var(--na-accent);
    background: var(--na-accent-bg);
  }
}

.deduct-card {
  h4 {
    margin: 0;
    font-size: 12.5px;
    color: var(--na-accent);
  }

  p {
    margin: 0;
    font-size: 12px;
    color: var(--dash-text-sub);
    line-height: 1.5;
  }
}

.phase-note {
  font-size: 11.5px;
  color: var(--dash-text-code);
}

.trend-mini-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.empty-inline {
  padding: 28px 16px;
  text-align: center;
  font-size: 12.5px;
  color: var(--dash-text-sub);
}

.empty-wrap {
  padding: 36px 16px;
}

@media (max-width: 1180px) {
  .ai-hero-layout {
    grid-template-columns: 1fr;
  }

  .hero-left-col {
    border-right: none;
    border-bottom: 1px solid var(--dash-grid-divider);
  }

  .stream-deduction-grid {
    grid-template-columns: 1fr;
  }

  .main-workbench-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .news-analysis-page {
    padding: 10px 10px 24px;
  }

  .na-input {
    width: 170px;
  }

  .res-table th,
  .res-table td {
    padding-inline: 4px;
  }

  .trend-mini-grid {
    grid-template-columns: 1fr;
  }
}
</style>

<style lang="scss">
.cal-detail-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cal-detail-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.cal-detail-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-sub);
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);

  &.accent {
    color: var(--dash-link);
    border-color: var(--dash-grid-border-accent);
  }
}

.cal-detail-body {
  padding: 12px 14px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-divider);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);
  font-size: 13.5px;
  line-height: 1.75;
  white-space: pre-wrap;
  max-height: 55vh;
  overflow-y: auto;
}

.cal-detail-foot {
  font-size: 11.5px;
  color: var(--dash-text-code);
}
</style>
