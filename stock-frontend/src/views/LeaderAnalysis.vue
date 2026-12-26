<template>
  <main ref="root" class="leader-page">
    <!-- 1. 顶部情绪指挥栏 -->
    <header class="la-top-bar">
      <div class="la-top-left">
        <div class="la-page-title">
          <span class="la-title-text">🏆 领涨股分析</span>
          <span v-if="snapshotBadge" :class="['la-badge', snapshotBadge.cls]">● {{ snapshotBadge.text }}</span>
        </div>

        <div v-if="overview?.metrics" class="la-sentiment-strip">
          <div class="la-sentiment-item">
            <span class="la-muted">📍 情绪节点：</span>
            <span :class="['la-badge', stageBadgeClass(overview.metrics.stage)]">
              {{ overview.metrics.stage || '观察中' }}
            </span>
          </div>
          <span class="la-divider"></span>
          <div class="la-sentiment-item">
            <span class="la-muted">涨停 / 跌停:</span>
            <strong class="la-mono">
              <span class="rise">{{ count(overview.metrics.limitUp) }}</span>
              <span class="la-muted"> / </span>
              <span class="fall">{{ count(overview.metrics.limitDown) }}</span>
            </strong>
          </div>
          <span class="la-divider"></span>
          <div class="la-sentiment-item">
            <span class="la-muted">涨跌停强度:</span>
            <strong class="la-mono rise">{{ fixed(overview.metrics.strength) }}</strong>
          </div>
          <span class="la-divider"></span>
          <div class="la-sentiment-item">
            <span class="la-muted">炸板率:</span>
            <strong class="la-mono">{{ pct(overview.metrics.brokenRate) }}</strong>
          </div>
          <span class="la-divider"></span>
          <div class="la-sentiment-item">
            <span class="la-muted">昨板均涨幅:</span>
            <strong :class="['la-mono', tone(overview.metrics.previousLimitAvg)]">
              {{ signedPct(overview.metrics.previousLimitAvg) }}
            </strong>
            <small v-if="overview.metrics.previousLimitTotal" class="la-muted">
              ({{ overview.metrics.previousLimitCovered }}/{{ overview.metrics.previousLimitTotal }})
            </small>
          </div>
        </div>
        <div v-else class="la-sentiment-strip la-muted">
          {{ overviewError || '所选交易日暂无情绪快照' }}
        </div>
      </div>

      <div class="la-top-right">
        <span class="la-muted la-date-label">📅 日期：</span>
        <el-select v-model="selectedDate" size="small" aria-label="交易日期" placeholder="最近交易日" class="la-date-select">
          <el-option label="最近交易日" value="" />
          <el-option v-for="day in dates" :key="day" :label="day" :value="day" />
        </el-select>
        <el-button size="small" type="primary" :loading="busy" @click="load()">
          🔄 刷新数据
        </el-button>
      </div>
    </header>

    <!-- 2. 中部：板块资金流与领涨趋势 -->
    <section class="la-card">
      <div class="la-section-header">
        <div class="la-controls-row">
          <strong class="la-section-title">📊 板块资金流与领涨趋势</strong>
          <div class="la-tab-group" role="tablist" aria-label="板块分类">
            <button
              v-for="item in categoryOptions"
              :key="item.value"
              type="button"
              :class="['la-tab-btn', { active: category === item.value }]"
              @click="category = item.value"
            >
              {{ item.label }}
            </button>
          </div>
          <div class="la-tab-group" role="tablist" aria-label="资金周期">
            <button
              v-for="item in periodOptions"
              :key="item.value"
              type="button"
              :class="['la-tab-btn', { active: period === item.value }]"
              @click="period = item.value"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <div class="la-controls-row">
          <div class="la-tab-group" role="tablist" aria-label="图表模式">
            <button
              type="button"
              :class="['la-tab-btn', { active: chartMode === 'flow' }]"
              @click="chartMode = 'flow'"
            >
              主力净流入柱状图
            </button>
            <button
              type="button"
              :class="['la-tab-btn', { active: chartMode === 'breadth' }]"
              @click="chartMode = 'breadth'"
            >
              板块涨跌家数趋势图
            </button>
          </div>

          <template v-if="chartMode === 'breadth'">
            <div class="la-tab-group" role="tablist" aria-label="趋势区间">
              <button
                v-for="item in windowOptions"
                :key="item.value"
                type="button"
                :class="['la-tab-btn', { active: windowSize === item.value }]"
                @click="windowSize = item.value"
              >
                {{ item.label }}
              </button>
            </div>
            <label class="la-check-label">
              <input v-model="showLabels" type="checkbox" />
              <span>显示标签</span>
            </label>
          </template>
        </div>
      </div>

      <!-- 图表区 -->
      <div class="la-chart-box">
        <div class="la-chart-meta">
          <span>
            <template v-if="chartMode === 'flow'">
              单位：亿元 ｜ 红色：主力净流入 ｜ 绿色：主力净流出 ｜ 点击柱条可联动下方梯队与个股
            </template>
            <template v-else>
              第1名领涨板块 vs 第2名领涨板块（上涨家数实线 / 下跌家数虚线）
              <template v-if="breadth"> · {{ breadth.basis }} · {{ breadth.coverage }}/{{ breadth.window }} 日有数据</template>
            </template>
          </span>
          <span class="la-muted">{{ boardStatus }}</span>
        </div>
        <div class="la-chart-wrap">
          <div ref="chartEl" class="la-chart" role="img" :aria-label="chartDescription"></div>
          <p v-if="!hasChartData" class="la-chart-empty" role="status">
            {{ chartMode === 'breadth' ? '所选分类暂无可用趋势记录' : '所选日期和周期暂无资金榜' }}
          </p>
        </div>
      </div>

      <!-- 明细表工具栏 -->
      <div class="la-table-toolbar">
        <div class="la-controls-row">
          <span class="la-sub-title">📋 板块资金流与领涨明细</span>
          <span v-if="activeBoardName" class="la-badge badge-accent">
            当前联动：{{ activeBoardName }}
            <button type="button" class="la-clear-x" aria-label="清除板块联动" @click="boardId = ''">✕</button>
          </span>
          <span v-if="sectors?.rows?.length && !sectors.fullFlow" class="la-muted">
            （当前历史快照仅含主力净额，五档拆解列显示 —）
          </span>
        </div>
        <div class="la-controls-row">
          <el-input
            v-model="boardSearch"
            size="small"
            clearable
            placeholder="🔍 搜索板块名称/领涨股..."
            aria-label="搜索板块"
            class="la-search-input"
          />
        </div>
      </div>

      <div class="la-table-wrap">
        <el-table
          :data="visibleBoards"
          :row-class-name="rowClass"
          :empty-text="boardError || '暂无板块排名'"
          max-height="440"
          border
          stripe
          size="small"
          @row-click="selectBoard"
          @sort-change="sortBoards"
        >
          <el-table-column type="index" :index="rowIndex" label="序号" width="56" align="center" fixed />
          <el-table-column prop="name" label="板块名称" min-width="156" fixed show-overflow-tooltip>
            <template #default="{ row }">
              <span class="la-board-name-cell">
                <strong>{{ row.name }}</strong>
                <span
                  v-if="prebuiltBoardIds.has(row.boardId)"
                  class="la-prebuilt-tag"
                  title="已预发布涨停梯队快照"
                >
                  梯队
                </span>
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="changePct" label="涨跌幅(%)" min-width="96" align="right" sortable="custom">
            <template #default="{ row }">
              <span :class="['la-mono', tone(row.changePct)]">{{ signedPct(row.changePct) }}</span>
            </template>
          </el-table-column>

          <el-table-column
            v-for="group in flowColumns"
            :key="group.net"
            :label="`${periodPrefix}${group.label}`"
            align="center"
          >
            <el-table-column :prop="group.net" label="净额" min-width="98" align="right" sortable="custom">
              <template #default="{ row }">
                <span :class="['la-mono', tone(row[group.net])]">{{ formatFlowAmount(row[group.net]) }}</span>
              </template>
            </el-table-column>
            <el-table-column :prop="group.ratio" label="净占比" min-width="84" align="right" sortable="custom">
              <template #default="{ row }">
                <span :class="['la-mono', tone(row[group.ratio])]">{{ pct(row[group.ratio]) }}</span>
              </template>
            </el-table-column>
          </el-table-column>

          <el-table-column prop="upCount" label="上涨家数" min-width="90" align="right" sortable="custom">
            <template #default="{ row }">
              <span class="la-mono rise">{{ count(row.upCount) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="downCount" label="下跌家数" min-width="90" align="right" sortable="custom">
            <template #default="{ row }">
              <span class="la-mono fall">{{ count(row.downCount) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="leaderName" label="领涨股票" min-width="106" show-overflow-tooltip>
            <template #default="{ row }">
              <button
                v-if="row.leaderCode && row.leaderName"
                type="button"
                class="la-link la-stock-link"
                @click.stop="openBoardTableStock(row.leaderCode, row.leaderName, 'leader')"
              >
                {{ row.leaderName }}
              </button>
              <span v-else class="la-stock-text">{{ row.leaderName || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="maxInflowName" label="主力净流入最大股" min-width="136" show-overflow-tooltip>
            <template #default="{ row }">
              <button
                v-if="row.maxInflowCode && row.maxInflowName"
                type="button"
                class="la-link la-stock-link"
                @click.stop="openBoardTableStock(row.maxInflowCode, row.maxInflowName, 'inflow')"
              >
                {{ row.maxInflowName }}
              </button>
              <span v-else class="la-stock-text">{{ row.maxInflowName || '—' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-pagination
        v-if="filteredBoards.length > pageSize"
        v-model:current-page="boardPage"
        small
        layout="prev, pager, next, total"
        :page-size="pageSize"
        :total="filteredBoards.length"
        class="la-pagination"
      />
    </section>

    <!-- 3. 下部：左右分栏（板块轮动梯队 + 核心个股多维数据表） -->
    <section class="la-split-grid">
      <!-- 左侧：板块轮动与涨停梯队 -->
      <div class="la-card">
        <div class="la-section-header la-compact-header">
          <strong class="la-section-title">🧱 板块轮动与涨停梯队（核心区）</strong>
          <span class="la-muted">点击板块卡片联动右侧核心个股</span>
        </div>

        <p v-if="!groups.length" class="la-empty-tip la-muted">
          {{ overviewError || '所选分类暂无已核验梯队' }}
        </p>

        <template v-else>
          <div class="la-hot-pills">
            <span class="la-pills-label">🔥 今日主流板块：</span>
            <button
              v-for="group in groups"
              :key="group.boardId"
              type="button"
              :class="['la-hot-pill', { active: group.boardId === boardId }]"
              @click="selectBoard(group)"
            >
              {{ group.name }}
              <template v-if="group.limitUpCount != null"> ({{ group.limitUpCount }}家涨停)</template>
            </button>
            <button v-if="boardId" type="button" class="la-reset-btn" @click="boardId = ''">
              显示全部
            </button>
          </div>

          <div class="la-echelon-list">
            <div v-if="boardId && !visibleGroups.length" class="la-echelon-fallback">
              <template v-if="stockLoading">
                <p class="la-muted">正在按需补全「{{ activeBoardName }}」梯队与个股样本...</p>
              </template>
              <template v-else>
                <div class="la-fallback-head">
                  <strong>{{ activeBoardHint?.name || activeBoardName }}</strong>
                  <span v-if="activeBoardHint?.changePct != null" :class="['la-mono', tone(activeBoardHint.changePct)]">
                    {{ signedPct(activeBoardHint.changePct) }}
                  </span>
                  <span class="la-badge badge-warn">{{ stockData?.source || '暂无梯队' }}</span>
                </div>
                <p class="la-muted">
                  {{ fallbackReasonText }}
                </p>
                <div v-if="activeBoardHint" class="la-fallback-meta">
                  <span v-if="activeBoardHint.upCount != null && activeBoardHint.downCount != null" class="la-mono">
                    <span class="rise">涨 {{ activeBoardHint.upCount }}</span>
                    <span class="la-muted"> / </span>
                    <span class="fall">跌 {{ activeBoardHint.downCount }}</span>
                  </span>
                  <span v-if="activeBoardHint.leaderName">
                    领涨股：
                    <button
                      v-if="activeBoardHint.leaderCode"
                      type="button"
                      class="la-link"
                      @click.stop="openBoardHintStock(activeBoardHint.leaderCode, activeBoardHint.leaderName)"
                    >
                      {{ activeBoardHint.leaderName }}
                    </button>
                    <strong v-else>{{ activeBoardHint.leaderName }}</strong>
                  </span>
                  <span v-if="activeBoardHint.maxInflowName">
                    主力净流入最大：
                    <button
                      v-if="activeBoardHint.maxInflowCode"
                      type="button"
                      class="la-link"
                      @click.stop="openBoardHintStock(activeBoardHint.maxInflowCode, activeBoardHint.maxInflowName)"
                    >
                      {{ activeBoardHint.maxInflowName }}
                    </button>
                    <strong v-else>{{ activeBoardHint.maxInflowName }}</strong>
                  </span>
                </div>
                <div>
                  <button type="button" class="la-reset-btn" @click="boardId = ''">
                    显示全部梯队
                  </button>
                </div>
              </template>
            </div>
            <article
              v-for="group in visibleGroups"
              :key="group.boardId"
              :class="['la-echelon-card', { active: group.boardId === boardId }]"
              @click="selectBoard(group)"
            >
              <div class="la-echelon-head">
                <div class="la-echelon-title">
                  <span>▶ 板块：{{ group.name }}</span>
                  <span v-if="group.changePct != null" :class="['la-mono', 'la-board-pct', tone(group.changePct)]">
                    {{ signedPct(group.changePct) }}
                  </span>
                </div>
                <div class="la-echelon-badges">
                  <span v-if="group.coverage === 'on_demand'" class="la-badge badge-accent">
                    按需补全
                  </span>
                  <span v-else-if="group.coverage === 'concept_sample'" class="la-badge badge-purple">
                    概念样本
                  </span>
                  <span v-if="group.limitUpCount != null" class="la-badge badge-rise">
                    涨停 {{ group.limitUpCount }} 家
                  </span>
                  <span :class="['la-badge', echelonStatusBadge(group).cls]">
                    {{ echelonStatusBadge(group).text }}
                  </span>
                </div>
              </div>

              <div class="la-echelon-rows">
                <!-- 板块广度与覆盖详情 -->
                <div v-if="group.upCount != null || group.coverage === 'members'" class="la-echelon-row">
                  <span class="la-echelon-label">[板块广度]：</span>
                  <span class="la-echelon-detail">
                    <template v-if="group.upCount != null && group.downCount != null">
                      <span class="rise">涨 {{ group.upCount }}</span>
                      <span class="la-muted"> / </span>
                      <span class="fall">跌 {{ group.downCount }}</span>
                    </template>
                    <template v-if="group.coverage === 'members' && group.memberCount">
                      <span v-if="group.upCount != null" class="la-muted"> · </span>
                      <span class="la-muted">有效成分 {{ group.quotedCount }}/{{ group.memberCount }}</span>
                    </template>
                  </span>
                </div>
                <!-- 1. 核心龙头 -->
                <div class="la-echelon-row">
                  <span class="la-echelon-label">[核心龙头]：</span>
                  <div v-if="extractEchelon(group).leader" class="la-echelon-stock">
                    <button
                      type="button"
                      class="la-link la-leader-link"
                      @click.stop="openStock(extractEchelon(group).leader)"
                    >
                      {{ extractEchelon(group).leader.name }}
                      <template v-if="extractEchelon(group).leaderSub">
                        ({{ extractEchelon(group).leaderSub }})
                      </template>
                    </button>
                    <span v-if="extractEchelon(group).leaderIcon">{{ extractEchelon(group).leaderIcon }}</span>
                  </div>
                  <span v-else class="la-muted">暂无明确连板龙头</span>
                </div>

                <!-- 2. 中军容量 -->
                <div class="la-echelon-row">
                  <span class="la-echelon-label">[中军容量]：</span>
                  <div v-if="extractEchelon(group).backbone" class="la-echelon-stock">
                    <button
                      type="button"
                      class="la-link la-backbone-link"
                      @click.stop="openStock(extractEchelon(group).backbone)"
                    >
                      {{ extractEchelon(group).backbone.name }}
                      <template v-if="extractEchelon(group).backboneSub">
                        ({{ extractEchelon(group).backboneSub }})
                      </template>
                    </button>
                    <span v-if="extractEchelon(group).backboneIcon">{{ extractEchelon(group).backboneIcon }}</span>
                  </div>
                  <span v-else class="la-muted">暂无明显中军</span>
                </div>

                <!-- 3. 跟风小弟 -->
                <div class="la-echelon-row">
                  <span class="la-echelon-label">[跟风小弟]：</span>
                  <div v-if="extractEchelon(group).followers.length" class="la-echelon-followers">
                    <template v-for="(f, idx) in extractEchelon(group).followers" :key="f.code"><span v-if="idx > 0" class="la-muted">、</span><button type="button" class="la-link la-follower-link" @click.stop="openStock(f)">{{ f.name }}</button></template><span v-if="extractEchelon(group).extraCount > 0" class="la-muted"> 等 {{ extractEchelon(group).extraCount }} 只</span>
                  </div>
                  <span v-else class="la-muted">暂无跟风样本</span>
                </div>

                <!-- 4. 昨日梯队反馈 -->
                <div class="la-echelon-row">
                  <span class="la-echelon-label">[昨日梯队反馈]：</span>
                  <span v-if="group.previousLimitCovered" :class="tone(group.previousLimitAvg)">
                    {{ signedPct(group.previousLimitAvg) }} ({{ feedbackDesc(group) }})
                  </span>
                  <span v-else class="la-muted">
                    {{ group.limitUpCount != null ? `今日板块涨停 ${group.limitUpCount} 家` : '暂无昨日涨停样本' }}
                  </span>
                </div>
              </div>
            </article>
          </div>
        </template>
      </div>

      <!-- 右侧：核心个股多维数据表 -->
      <div class="la-card">
        <div class="la-section-header la-compact-header">
          <div class="la-controls-row">
            <strong class="la-section-title">⚡ 核心个股多维数据表</strong>
            <span v-if="stockLoading" class="la-badge badge-accent">加载中...</span>
            <span v-if="stockData?.dataTradeDate" class="la-badge badge-accent">{{ stockData.dataTradeDate }}</span>
            <span v-if="stockSourceBadge" :class="['la-badge', stockSourceBadge.cls]">{{ stockSourceBadge.text }}</span>
          </div>
          <div class="la-controls-row">
            <div class="la-tab-group" role="tablist" aria-label="筛选个股地位">
              <button
                type="button"
                :class="['la-tab-btn', { active: role === '' }]"
                @click="role = ''"
              >
                全部
              </button>
              <button
                v-for="item in roles"
                :key="item"
                type="button"
                :class="['la-tab-btn', { active: role === item }]"
                @click="role = item"
              >
                {{ item }}
              </button>
            </div>
            <el-input
              v-model="stockSearch"
              size="small"
              clearable
              placeholder="🔍 输入代码/名称/题材..."
              aria-label="搜索个股"
              class="la-stock-search"
            />
          </div>
        </div>

        <div class="la-table-wrap">
          <el-table
            :data="visibleStocks"
            :empty-text="stockEmptyText"
            max-height="540"
            stripe
            size="small"
            @row-click="openStock"
          >
            <el-table-column prop="code" label="代码" width="80">
              <template #default="{ row }">
                <span class="la-mono la-muted">{{ row.code }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="名称" min-width="116">
              <template #default="{ row }">
                <div class="wb-stock-cell">
                  <button type="button" class="la-link" @click.stop="openStock(row, visibleStocks)">
                    {{ row.name || row.code }}
                  </button>
                  <button
                    type="button"
                    class="wb-star-inline"
                    :class="{ starred: watchlistStore.has(row.code) }"
                    :title="watchlistStore.has(row.code) ? '移出自选' : '加入自选'"
                    @click.stop="toggleStockWatchlist(row)"
                  >
                    {{ watchlistStore.has(row.code) ? '★' : '☆' }}
                  </button>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="board" label="所属板块" min-width="105" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="la-muted">{{ row.board || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="role" label="地位" width="76" align="center">
              <template #default="{ row }">
                <el-tooltip v-if="row.trend" :content="row.trend" placement="top">
                  <span :class="['la-badge', roleBadgeClass(row.role)]">{{ row.role || '—' }}</span>
                </el-tooltip>
                <span v-else :class="['la-badge', roleBadgeClass(row.role)]">{{ row.role || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="changePct" label="涨幅" min-width="84" align="right" sortable>
              <template #default="{ row }">
                <span :class="['la-mono', tone(row.changePct)]">{{ signedPct(row.changePct) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="turnoverRate" label="换手率" min-width="86" align="right" sortable>
              <template #default="{ row }">
                <span class="la-mono">{{ pct(row.turnoverRate) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="pct5" label="5日涨幅" min-width="88" align="right" sortable>
              <template #default="{ row }">
                <span :class="['la-mono', tone(row.pct5)]">{{ signedPct(row.pct5) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="pct10" label="10日涨幅" min-width="94" align="right" sortable>
              <template #default="{ row }">
                <span :class="['la-mono', tone(row.pct10)]">{{ signedPct(row.pct10) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="涨停逻辑 / 题材" min-width="170" show-overflow-tooltip>
              <template #default="{ row }">
                <span>{{ row.reason || (row.topic ? '所属题材 · ' + row.topic : '—') }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </section>
  </main>
</template>

<script setup>
import { computed, inject, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { readLeaderAnalysis } from '@/api/leaderAnalysis'
import { useWatchlistStore } from '@/stores/watchlist'

const category = ref('industry')
const period = ref('1')
const windowSize = ref('30')
const selectedDate = ref('')
const dates = ref([])
const boardId = ref('')
const boardSearch = ref('')
const stockSearch = ref('')
const role = ref('')
const boardPage = ref(1)
const sort = ref({ prop: 'mainNet', order: 'descending' })
const chartMode = ref('flow')
const showLabels = ref(true)
const overview = ref(null)
const sectors = ref(null)
const breadth = ref(null)
const stockData = ref(null)
const boardError = ref('')
const overviewError = ref('')
const stockError = ref('')
const stockLoading = ref(false)
const busy = ref(false)
const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()
const chartEl = ref(null)
const root = ref(null)
const pageSize = 25

const categoryOptions = [
  { value: 'industry', label: '行业资金流' },
  { value: 'concept', label: '概念资金流' },
  { value: 'region', label: '地域资金流' }
]
const periodOptions = [
  { value: '1', label: '今日排行' },
  { value: '5', label: '5日排行' },
  { value: '10', label: '10日排行' }
]
const windowOptions = [
  { value: '7', label: '近7天' },
  { value: '30', label: '近30天' },
  { value: '60', label: '近60天' }
]
const roles = ['龙头', '中军', '先锋', '跟风']
const flowColumns = [
  ['主力净流入', 'mainNet', 'mainRatio'],
  ['超大单净流入', 'superLargeNet', 'superLargeRatio'],
  ['大单净流入', 'largeNet', 'largeRatio'],
  ['中单净流入', 'mediumNet', 'mediumRatio'],
  ['小单净流入', 'smallNet', 'smallRatio']
].map(([label, net, ratio]) => ({ label, net, ratio }))

const periodPrefix = computed(() => (period.value === '1' ? '今日' : period.value === '5' ? '5日' : '10日'))

const fixed = value => (value == null ? '—' : Number(value).toFixed(2))
const pct = value => (value == null ? '—' : fixed(value) + '%')
const signedPct = value => {
  if (value == null) return '—'
  const n = Number(value)
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}
const count = value => (value == null ? '—' : value)
const formatFlowAmount = value => {
  if (value == null) return '—'
  const n = Number(value)
  if (Math.abs(n) < 1e8) {
    return `${(n / 1e4).toFixed(2)}万`
  }
  return `${(n / 1e8).toFixed(2)}亿`
}
const tone = value => (value > 0 ? 'rise' : value < 0 ? 'fall' : '')
const rowIndex = idx => (boardPage.value - 1) * pageSize + idx + 1
const rowClass = ({ row }) => (row.boardId === boardId.value ? 'selected-board' : '')

function stageBadgeClass(stage) {
  const s = String(stage || '')
  if (s.includes('回暖') || s.includes('主升') || s.includes('高潮') || s.includes('强势')) return 'badge-rise'
  if (s.includes('退潮') || s.includes('冰点') || s.includes('弱')) return 'badge-fall'
  return 'badge-warn'
}

function echelonStatusBadge(group) {
  const s = String(group.strength || '')
  const limitCnt = Number(group.limitUpCount || 0)
  if (s.includes('强') || s.includes('主升') || s.includes('加速')) {
    return { text: limitCnt >= 5 ? '主升加速' : '强势领涨', cls: 'badge-rise' }
  }
  if (s.includes('回落') || s.includes('分歧')) {
    return { text: '分歧发酵', cls: 'badge-warn' }
  }
  if (limitCnt >= 1 && limitCnt <= 4) {
    return { text: '低位试错', cls: 'badge-purple' }
  }
  return { text: s || '震荡轮动', cls: 'badge-accent' }
}

function extractEchelon(group) {
  const list = group.stocks || []
  const leader = list.find(s => s.role === '龙头') || list[0] || null
  const mid = list.find(s => s.role === '中军' && s.code !== leader?.code) || null
  const pioneer = list.find(s => s.role === '先锋' && s.code !== leader?.code) || null
  const backbone = mid || pioneer || null
  const usedCodes = new Set([leader?.code, backbone?.code].filter(Boolean))
  const followers = list.filter(s => !usedCodes.has(s.code)).slice(0, 3)
  const totalLimit = Number(group.limitUpCount || 0)
  const extraCount = totalLimit > followers.length + usedCodes.size ? totalLimit : 0

  let leaderSub = ''
  let leaderIcon = ''
  if (leader) {
    leaderSub = leader.label || (leader.changePct != null ? signedPct(leader.changePct) : '')
    leaderIcon = leader.label && !leader.label.includes('1板') && !leader.label.includes('首板') ? '🚀' : '⚡'
  }

  let backboneSub = ''
  let backboneIcon = ''
  if (backbone) {
    if (mid) {
      backboneSub = mid.trend || (mid.changePct != null ? `趋势 ${signedPct(mid.changePct)}` : '容量承接')
      backboneIcon = '📈'
    } else if (pioneer) {
      backboneSub = `先锋 · ${pioneer.label || (pioneer.changePct != null ? signedPct(pioneer.changePct) : '前排')}`
      backboneIcon = '⚡'
    }
  }

  return { leader, leaderSub, leaderIcon, backbone, backboneSub, backboneIcon, followers, extraCount }
}

function feedbackDesc(group) {
  const avg = Number(group.previousLimitAvg ?? 0)
  const repeat = Number(group.previousLimitRepeat ?? 0)
  if (avg >= 2.5 || repeat >= 2) return '持续性良好'
  if (avg >= 0) return '良性换手'
  return '分歧加大'
}

function roleBadgeClass(roleVal) {
  if (roleVal === '龙头') return 'badge-rise'
  if (roleVal === '中军') return 'badge-accent'
  if (roleVal === '先锋') return 'badge-warn'
  if (roleVal === '跟风') return 'badge-purple'
  return 'badge-accent'
}

const snapshotBadge = computed(() => {
  const data = sectors.value || overview.value
  if (!data?.dataTradeDate) return null
  if (data.status === 'stale') return { text: '最近有效快照', cls: 'badge-warn' }
  if (data.final) return { text: '收盘后归档', cls: 'badge-warn' }
  return { text: '盘中实时采样', cls: 'badge-accent' }
})

const filteredBoards = computed(() => {
  const query = boardSearch.value.trim().toLowerCase()
  const { prop, order } = sort.value
  const rows = (sectors.value?.rows || []).filter(row =>
    [row.name, row.leaderName, row.maxInflowName].some(value => value?.toLowerCase().includes(query))
  )
  return rows.sort((a, b) => {
    if (a[prop] == null) return b[prop] == null ? 0 : 1
    if (b[prop] == null) return -1
    return (order === 'ascending' ? 1 : -1) * (a[prop] - b[prop]) || a.boardId.localeCompare(b.boardId)
  })
})
const visibleBoards = computed(() => filteredBoards.value.slice((boardPage.value - 1) * pageSize, boardPage.value * pageSize))
const chartBars = computed(() => filteredBoards.value.filter(row => row.mainNet != null).slice(0, 12))
const groups = computed(() => (overview.value?.groups || []).filter(group => group.category === category.value))
const prebuiltBoardIds = computed(() => new Set(groups.value.map(group => group.boardId)))
const activeOnDemandGroup = computed(() => {
  if (!boardId.value) return null
  const g = stockData.value?.group
  return g && g.boardId === boardId.value ? g : null
})
const visibleGroups = computed(() => {
  if (!boardId.value) return groups.value
  const matched = groups.value.filter(group => group.boardId === boardId.value)
  if (matched.length) return matched
  return activeOnDemandGroup.value ? [activeOnDemandGroup.value] : []
})
const activeBoardHint = computed(() => {
  if (!boardId.value) return null
  if (stockData.value?.boardHint?.boardId === boardId.value) return stockData.value.boardHint
  const row = (sectors.value?.rows || []).find(r => r.boardId === boardId.value)
  if (!row) return null
  return {
    boardId: row.boardId,
    name: row.name,
    changePct: row.changePct,
    upCount: row.upCount,
    downCount: row.downCount,
    leaderName: row.leaderName,
    leaderCode: row.leaderCode,
    maxInflowName: row.maxInflowName,
    maxInflowCode: row.maxInflowCode
  }
})
const activeBoardName = computed(() => {
  if (!boardId.value) return ''
  const hit = (sectors.value?.rows || []).find(r => r.boardId === boardId.value)
    || groups.value.find(g => g.boardId === boardId.value)
    || activeOnDemandGroup.value
  return hit?.name || boardId.value
})
const stockSourceBadge = computed(() => {
  const src = stockData.value?.source
  if (!src || src === '已发布梯队' || src === '历史领涨样本') return null
  if (src === '概念领涨样本') return { text: src, cls: 'badge-purple' }
  if (src === '按需成分补全') return { text: src, cls: 'badge-accent' }
  return { text: src, cls: 'badge-warn' }
})
const fallbackReasonText = computed(() => {
  const src = stockData.value?.source
  if (src === '历史未归档') {
    return '该历史交易日未归档此板块梯队快照（不混用非当日实时行情），可参考下方板块领涨与资金流引用。'
  }
  if (src === '交易日校验未通过') {
    return '实时成分股行情与当前交易日未通过一致性校验，暂未展示以避免跨日混用。'
  }
  return '该板块不在预发布 Top15 梯队快照中，且当前暂无可用成分样本。'
})
const stockEmptyText = computed(() => {
  if (stockLoading.value) return '正在按需加载个股样本...'
  if (stockError.value) return stockError.value
  if (!boardId.value) return '暂无已发布个股样本'
  if (stockData.value?.source === '历史未归档') return '历史日期未归档该板块梯队，可参考左侧领涨股'
  return '该板块暂无已发布个股样本'
})
const visibleStocks = computed(() => {
  const query = stockSearch.value.trim().toLowerCase()
  return (stockData.value?.rows || []).filter(
    row => (!role.value || row.role === role.value)
      && [row.code, row.name, row.topic, row.board, row.reason].some(value => value?.toLowerCase().includes(query))
  )
})
const boardStatus = computed(() => {
  if (boardError.value) return boardError.value
  const data = sectors.value
  if (!data?.dataTradeDate) return '暂无快照'
  const label = data.status === 'stale' ? '最近有效快照' : data.final ? '收盘归档' : '采样快照'
  return [label, data.source, data.asOf?.slice(0, 19).replace('T', ' ') || data.dataTradeDate].filter(Boolean).join(' · ')
})
const hasChartData = computed(() => (chartMode.value === 'flow' ? chartBars.value.length > 0 : Number(breadth.value?.coverage) > 0))
const chartDescription = computed(() => (chartMode.value === 'flow' ? '板块主力净额柱状图，单位亿元' : '每日涨幅第一、第二名板块的涨跌家数'))

function sortBoards({ prop, order }) {
  sort.value = { prop: prop || 'mainNet', order: order || 'descending' }
}

function selectBoard(row) {
  boardId.value = boardId.value === row.boardId ? '' : row.boardId
}

function openStock(stock, contextList = visibleStocks.value) {
  if (!stock?.code) return
  openStockDiagnosis?.(stock.code, stock.name || '', contextList)
}

function openBoardHintStock(code, name) {
  if (!code) return
  openStockDiagnosis?.(code, name || '', [{ code, name: name || code }])
}

function openBoardTableStock(code, name, kind) {
  if (!code) return
  const codeKey = kind === 'inflow' ? 'maxInflowCode' : 'leaderCode'
  const nameKey = kind === 'inflow' ? 'maxInflowName' : 'leaderName'
  const seen = new Set()
  const contextList = []
  for (const row of visibleBoards.value) {
    const c = row[codeKey]
    if (!c || seen.has(c)) continue
    seen.add(c)
    contextList.push({ code: c, name: row[nameKey] || c })
  }
  openStockDiagnosis?.(code, name || '', contextList.length ? contextList : [{ code, name: name || code }])
}

async function toggleStockWatchlist(stock) {
  if (!stock?.code) return
  const res = await watchlistStore.toggle(stock.code, stock.name || '')
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}

let controller
let stockController
let timer
let chart
let resizeObserver
let themeObserver
let disposed = false
let isInactive = false
let windowBlurred = false
let pageHidden = false
let pollingActive = false
let failures = 0

function canPoll() {
  return !disposed && !isInactive && !document.hidden && !windowBlurred && !pageHidden
}

function cancelStockLoad() {
  const pending = stockController
  stockController = undefined
  pending?.abort()
  stockLoading.value = false
}

function cancelLoad() {
  clearTimeout(timer)
  timer = undefined
  const pending = controller
  controller = undefined
  pending?.abort()
  cancelStockLoad()
}

function syncPolling() {
  const active = canPoll()
  if (active === pollingActive) return
  pollingActive = active
  if (active) {
    load()
    return
  }
  cancelLoad()
  busy.value = false
}

async function loadStocksOnly() {
  if (!pollingActive || !canPoll()) return
  cancelStockLoad()
  const call = new AbortController()
  stockController = call
  stockLoading.value = true
  stockError.value = ''
  try {
    const data = await readLeaderAnalysis(
      'stocks',
      { trade_date: selectedDate.value || undefined, category: category.value, board_id: boardId.value || undefined },
      call.signal
    )
    if (stockController === call && canPoll()) {
      stockData.value = data
      stockError.value = ''
    }
  } catch (error) {
    if (stockController === call && canPoll()) {
      stockError.value = error.message
    }
  } finally {
    if (stockController === call) {
      stockController = undefined
      stockLoading.value = false
    }
  }
}

async function load() {
  if (!pollingActive || !canPoll()) return
  cancelLoad()
  const call = new AbortController()
  controller = call
  busy.value = true
  stockLoading.value = true
  const common = { trade_date: selectedDate.value || undefined }
  const reqBoardId = boardId.value
  const requests = [
    ['dates', {}, data => { dates.value = data.dates }],
    ['overview', common, data => { overview.value = data; overviewError.value = '' }, overviewError],
    ['sectors', { ...common, category: category.value, period: period.value },
      data => { sectors.value = data; boardError.value = '' }, boardError],
    ['stocks', { ...common, category: category.value, board_id: reqBoardId || undefined },
      data => {
        if (!stockController && boardId.value === reqBoardId) {
          stockData.value = data
          stockError.value = ''
        }
      }, stockError]
  ]
  if (chartMode.value === 'breadth') {
    requests.push(['breadth', { ...common, category: category.value, window: windowSize.value },
      data => { breadth.value = data }, boardError])
  }
  const results = await Promise.allSettled(requests.map(async ([path, params, assign, err]) => {
    try {
      const data = await readLeaderAnalysis(path, params, call.signal)
      if (controller === call && canPoll()) assign(data)
    } catch (error) {
      if (err && controller === call && canPoll()) err.value = error.message
      throw error
    }
  }))
  if (controller !== call) return
  controller = undefined
  busy.value = false
  if (!stockController) stockLoading.value = false
  if (!canPoll()) return
  failures = results.some(result => result.status === 'rejected') ? failures + 1 : 0
  if (!selectedDate.value) {
    timer = setTimeout(load, Math.min(180000, 35000 * 2 ** Math.min(failures, 3)))
  }
}

function renderChart() {
  if (!chart || !root.value) return
  const colors = getComputedStyle(root.value)
  const css = name => colors.getPropertyValue(name).trim()
  const text = css('--dash-text-sub') || css('--el-text-color-secondary')
  const grid = css('--dash-grid-border') || css('--el-border-color-lighter')
  const up = css('--el-color-danger') || '#f43f5e'
  const down = css('--el-color-success') || '#10b981'
  const accent = css('--el-color-primary') || '#38bdf8'
  const warn = css('--el-color-warning') || '#f59e0b'
  const tooltipBg = css('--dash-metric-bg') || css('--el-bg-color-overlay') || '#1e293b'
  const tooltipText = css('--dash-text-label') || css('--el-text-color-primary') || '#f1f5f9'
  const tooltipBorder = css('--dash-grid-border') || css('--el-border-color') || '#334155'
  const base = { textStyle: { color: text }, grid: { top: 44, bottom: 54, left: 60, right: 24 } }
  if (!hasChartData.value) {
    chart.clear()
    return
  }
  if (chartMode.value === 'flow') {
    chart.setOption({
      ...base,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'none' },
        renderMode: 'richText',
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        textStyle: { color: tooltipText, fontSize: 12 },
        valueFormatter: value => `${fixed(value)} 亿`
      },
      xAxis: {
        type: 'category',
        data: chartBars.value.map(row => row.name),
        axisLabel: { rotate: 20, color: text, fontSize: 12 }
      },
      yAxis: {
        type: 'value',
        name: '亿元',
        axisLabel: { color: text },
        splitLine: { show: false }
      },
      series: [{
        type: 'bar',
        barMaxWidth: 38,
        itemStyle: { borderRadius: [4, 4, 0, 0] },
        label: {
          show: true,
          position: 'top',
          fontSize: 12,
          color: text,
          formatter: p => Number(p.value).toFixed(2)
        },
        data: chartBars.value.map(row => ({
          value: row.mainNet / 1e8,
          boardId: row.boardId,
          itemStyle: {
            color: row.mainNet >= 0 ? up : down,
            borderRadius: row.mainNet >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4]
          }
        }))
      }]
    }, true)
    return
  }
  const days = breadth.value?.items || []
  const series = [0, 1].flatMap(index => ['upCount', 'downCount'].map(field => ({
    type: 'line',
    name: `第${index + 1}名${field === 'upCount' ? '上涨' : '下跌'}`,
    data: days.map(item => ({ value: item.leaders[index]?.[field] ?? null, board: item.leaders[index]?.name })),
    showSymbol: true,
    symbolSize: 6,
    label: { show: showLabels.value, fontSize: 12 },
    connectNulls: false,
    lineStyle: { width: field === 'upCount' ? 2.5 : 1.6, type: field === 'upCount' ? 'solid' : 'dashed' }
  })))
  chart.setOption({
    ...base,
    legend: { textStyle: { color: text }, top: 4 },
    color: [up, up, accent, warn],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'none' },
      renderMode: 'richText',
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: tooltipText, fontSize: 12 },
      formatter: points => [
        points[0]?.axisValue,
        ...points.filter(point => point.value != null).map(
          point => `${point.seriesName} · ${point.data.board || '—'} ${point.value} 家`
        )
      ].join('\n')
    },
    xAxis: { type: 'category', data: days.map(item => item.tradeDate), axisLabel: { color: text, fontSize: 12 } },
    yAxis: {
      type: 'value',
      name: '家',
      minInterval: 1,
      axisLabel: { color: text },
      splitLine: { show: false }
    },
    series
  }, true)
}

function handleWindowFocus(event) {
  // Some embedded browsers leave document.hidden false when the window loses focus.
  windowBlurred = event.type === 'blur'
  syncPolling()
}

function handlePageTransition(event) {
  pageHidden = event.type === 'pagehide'
  if (!pageHidden && document.hasFocus()) windowBlurred = false
  syncPolling()
}

watch([selectedDate, category], () => {
  overview.value = null
  sectors.value = null
  breadth.value = null
  stockData.value = null
  boardId.value = ''
}, { flush: 'sync' })
watch(period, () => { sectors.value = null })
watch(boardId, () => {
  if (!overview.value) return
  stockData.value = null
  stockError.value = ''
  loadStocksOnly()
})
watch([category, period, boardSearch, sort], () => { boardPage.value = 1 })
watch([selectedDate, category, period, windowSize, chartMode], () => load())
watch([chartBars, chartMode, breadth, showLabels], renderChart, { flush: 'post' })

onMounted(() => {
  chart = echarts.init(chartEl.value)
  chart.on('click', event => {
    if (chartMode.value === 'flow' && event.data?.boardId) selectBoard(event.data)
  })
  resizeObserver = new ResizeObserver(() => chart?.resize())
  resizeObserver.observe(chartEl.value)
  themeObserver = new MutationObserver(renderChart)
  themeObserver.observe(document.documentElement, { attributes: true })
  themeObserver.observe(document.body, { attributes: true })
  document.addEventListener('visibilitychange', syncPolling)
  window.addEventListener('blur', handleWindowFocus)
  window.addEventListener('focus', handleWindowFocus)
  window.addEventListener('pagehide', handlePageTransition)
  window.addEventListener('pageshow', handlePageTransition)
  syncPolling()
})

onActivated(() => {
  if (!isInactive) return
  isInactive = false
  syncPolling()
})

onDeactivated(() => {
  isInactive = true
  syncPolling()
})

onBeforeUnmount(() => {
  disposed = true
  syncPolling()
  resizeObserver?.disconnect()
  themeObserver?.disconnect()
  chart?.dispose()
  document.removeEventListener('visibilitychange', syncPolling)
  window.removeEventListener('blur', handleWindowFocus)
  window.removeEventListener('focus', handleWindowFocus)
  window.removeEventListener('pagehide', handlePageTransition)
  window.removeEventListener('pageshow', handlePageTransition)
})
</script>

<style scoped>
.leader-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 0 24px;
  box-sizing: border-box;
  color: var(--dash-text-label, var(--el-text-color-primary));
}

.la-card {
  min-width: 0;
  padding: 16px 18px;
  background: var(--dash-box-bg, var(--el-bg-color));
  border: 1px solid var(--dash-panel-border-color, var(--el-border-color));
  border-radius: 12px;
  box-shadow: var(--dash-panel-shadow, var(--el-box-shadow-light));
}

.la-mono {
  font-variant-numeric: tabular-nums;
  font-family: var(--font-family-sans);
}

.la-muted {
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  font-size: 12px;
}

.rise {
  color: var(--el-color-danger, #f43f5e);
  font-weight: 600;
}

.fall {
  color: var(--el-color-success, #10b981);
  font-weight: 600;
}

/* 徽章 */
.la-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}
.badge-rise {
  background: rgba(244, 63, 94, 0.14);
  color: var(--el-color-danger, #f43f5e);
  border: 1px solid rgba(244, 63, 94, 0.36);
}
.badge-fall {
  background: rgba(16, 185, 129, 0.14);
  color: var(--el-color-success, #10b981);
  border: 1px solid rgba(16, 185, 129, 0.36);
}
.badge-warn {
  background: rgba(245, 158, 11, 0.14);
  color: var(--el-color-warning, #f59e0b);
  border: 1px solid rgba(245, 158, 11, 0.35);
}
.badge-accent {
  background: rgba(56, 189, 248, 0.14);
  color: var(--el-color-primary, #38bdf8);
  border: 1px solid rgba(56, 189, 248, 0.38);
}
.badge-purple {
  background: rgba(167, 139, 250, 0.14);
  color: #a78bfa;
  border: 1px solid rgba(167, 139, 250, 0.36);
}

/* 1. 顶部情绪指挥栏 */
.la-top-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 18px;
  background: linear-gradient(135deg, var(--dash-box-bg, var(--el-bg-color)) 0%, var(--dash-metric-bg, var(--el-fill-color-light)) 100%);
  border: 1px solid var(--dash-grid-border-accent, var(--el-border-color));
  border-radius: 12px;
  box-shadow: var(--dash-panel-shadow, var(--el-box-shadow-light));
}

.la-top-left {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
}

.la-page-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.la-title-text {
  font-size: 18px;
  font-weight: 700;
}

.la-sentiment-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 6px 14px;
  border-radius: 10px;
  background: var(--dash-table-bg, var(--el-fill-color-blank));
  border: 1px solid var(--dash-grid-border, var(--el-border-color-lighter));
  font-size: 13px;
}

.la-sentiment-item {
  display: flex;
  align-items: center;
  gap: 5px;
}

.la-divider {
  width: 1px;
  height: 14px;
  background: var(--dash-grid-border, var(--el-border-color));
}

.la-top-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.la-date-select {
  width: 140px;
}

/* 2. 中部：分段式 Tab 与图表区 */
.la-section-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.la-compact-header {
  margin-bottom: 10px;
}

.la-section-title {
  font-size: 15px;
  font-weight: 700;
}

.la-sub-title {
  font-size: 13px;
  font-weight: 600;
}

.la-controls-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.la-tab-group {
  display: inline-flex;
  align-items: center;
  padding: 3px;
  border-radius: 9px;
  background: var(--dash-tab-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-grid-border, var(--el-border-color-lighter));
  gap: 3px;
}

.la-tab-btn {
  padding: 5px 12px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}

.la-tab-btn:hover {
  color: var(--dash-text-label, var(--el-text-color-primary));
  background: var(--dash-tab-hover, var(--el-fill-color));
}

.la-tab-btn.active {
  background: var(--el-color-primary);
  color: #ffffff;
  font-weight: 600;
}

.la-check-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  cursor: pointer;
}

.la-chart-box {
  padding: 12px 14px;
  margin-bottom: 14px;
  border-radius: 10px;
  background: var(--dash-table-bg, var(--el-fill-color-blank));
  border: 1px solid var(--dash-grid-border, var(--el-border-color-lighter));
}

.la-chart-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.la-chart-wrap {
  position: relative;
}

.la-chart {
  height: 270px;
  width: 100%;
}

.la-chart-empty {
  position: absolute;
  inset: 0;
  margin: 0;
  display: grid;
  place-items: center;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  font-size: 13px;
  pointer-events: none;
}

/* 明细表工具栏与表格 */
.la-table-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.la-clear-x {
  border: 0;
  background: transparent;
  color: inherit;
  cursor: pointer;
  margin-left: 2px;
  padding: 0 2px;
  font-weight: 700;
}

.la-search-input {
  width: 210px;
}

.la-stock-search {
  width: 190px;
}

.la-table-wrap {
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--dash-table-border, var(--el-border-color-lighter));
}

.la-stock-text {
  color: var(--dash-link, var(--el-color-primary));
  font-weight: 500;
}

.la-pagination {
  justify-content: flex-end;
  margin-top: 10px;
}

/* 3. 下部左右分栏 */
.la-split-grid {
  display: grid;
  grid-template-columns: minmax(380px, 0.95fr) minmax(520px, 1.35fr);
  gap: 16px;
  align-items: stretch;
}

@media (max-width: 1180px) {
  .la-split-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.la-empty-tip {
  padding: 20px 0;
  text-align: center;
}

.la-hot-pills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 12px;
  max-height: 76px;
  overflow-y: auto;
  padding-right: 4px;
}

.la-pills-label {
  font-size: 12px;
  font-weight: 600;
}

.la-hot-pill {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: var(--dash-table-bg, var(--el-fill-color-blank));
  border: 1px solid var(--dash-grid-border, var(--el-border-color));
  color: var(--dash-text-label, var(--el-text-color-primary));
  cursor: pointer;
  transition: all 0.15s;
}

.la-hot-pill:hover,
.la-hot-pill.active {
  background: rgba(244, 63, 94, 0.14);
  border-color: rgba(244, 63, 94, 0.42);
  color: var(--el-color-danger, #f43f5e);
}

.la-reset-btn {
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 12px;
  background: var(--dash-metric-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-grid-border, var(--el-border-color));
  color: var(--dash-text-label, var(--el-text-color-primary));
  cursor: pointer;
}

.la-echelon-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 468px;
  overflow-y: auto;
  padding-right: 6px;
}

.la-echelon-list::-webkit-scrollbar,
.la-hot-pills::-webkit-scrollbar {
  width: 5px;
}

.la-echelon-list::-webkit-scrollbar-thumb,
.la-hot-pills::-webkit-scrollbar-thumb {
  background: var(--dash-grid-border, rgba(148, 163, 184, 0.35));
  border-radius: 4px;
}

.la-echelon-card {
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--dash-metric-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  cursor: pointer;
  transition: all 0.15s;
}

.la-echelon-card:hover {
  border-color: var(--dash-grid-border-accent, var(--el-color-primary-light-5));
  background: var(--dash-box-hover, var(--el-fill-color));
}

.la-echelon-card.active {
  border-color: var(--el-color-primary);
  box-shadow: 0 0 0 1px var(--el-color-primary);
}

.la-echelon-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.la-echelon-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
}

.la-board-pct {
  font-size: 13px;
}

.la-echelon-badges {
  display: flex;
  align-items: center;
  gap: 6px;
}

.la-echelon-detail {
  font-size: 12px;
}

.la-echelon-rows {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
}

.la-echelon-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.la-echelon-label {
  min-width: 96px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  flex-shrink: 0;
}

.la-echelon-stock {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px;
}

.la-echelon-tag {
  font-size: 12px;
}

.la-link {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--dash-link, var(--el-color-primary));
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.la-link:hover {
  text-decoration: underline;
}

.la-stock-link {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
  text-align: left;
}

.la-leader-link {
  color: var(--el-color-danger, #f43f5e);
  font-weight: 700;
}

.la-backbone-link {
  color: var(--dash-text-label, var(--el-text-color-primary));
  font-weight: 700;
}

.la-follower-link {
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  font-weight: 400;
}

.la-echelon-followers {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px;
  line-height: 1.5;
}

:deep(.selected-board > td.el-table__cell) {
  background: var(--dash-box-hover, var(--el-fill-color)) !important;
}

:deep(.el-table__body tr) {
  cursor: pointer;
}

.la-board-name-cell {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.la-prebuilt-tag {
  flex-shrink: 0;
  padding: 0 5px;
  font-size: 12px;
  font-weight: 500;
  line-height: 16px;
  color: var(--el-color-primary, #38bdf8);
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.3);
  border-radius: 4px;
}

.la-echelon-fallback {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  background: var(--dash-metric-bg, var(--el-fill-color-light));
  border: 1px dashed var(--dash-grid-border-accent, var(--el-border-color));
  border-radius: 10px;
}

.la-fallback-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}

.la-fallback-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
</style>
