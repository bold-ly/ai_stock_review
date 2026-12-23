<template>
  <div
    class="wb-page"
    :class="{ 'is-tech': isTechTheme, 'is-focus': focusMode, 'is-resizing': isDraggingSplit }"
    ref="pageRef"
  >
    <!-- 顶栏：左=持仓 / 机会池 + 组合统计摘要，右=容量 / 专注模式 / 侧栏切换 / 指标 / 刷新 -->
    <div class="wb-top">
      <div class="pool-tabs" role="tablist">
        <button
          :class="{ on: activePool === 'hold' }"
          data-pool="hold"
          @click="switchPool('hold')"
        >
          持仓 <span class="tab-cnt">{{ counts.hold }}</span>
        </button>
        <button
          :class="{ on: activePool === 'chance' }"
          data-pool="chance"
          @click="switchPool('chance')"
        >
          机会池 <span class="tab-cnt">{{ counts.chance }}</span>
        </button>
      </div>

      <!-- 组合汇总事实条 -->
      <div class="summary-strip" v-if="rawItems.length">
        <span class="sum-pill">
          <b class="up">{{ poolSummary.up }}</b> 涨 ·
          <b class="flat">{{ poolSummary.flat }}</b> 平 ·
          <b class="down">{{ poolSummary.down }}</b> 跌
        </span>
        <span class="sum-pill" v-if="poolSummary.hasMainNet">
          主力合计
          <b :class="poolSummary.totalMainNet >= 0 ? 'up' : 'down'">
            {{ formatSignedMoney(poolSummary.totalMainNet) }}
          </b>
        </span>
        <button
          v-if="poolSummary.strong > 0"
          class="sum-pill sum-btn"
          :class="{ active: filterMode === 'strong' }"
          @click="toggleQuickFilter('strong')"
          title="点击筛选今日涨幅 >= 5% 或涨停标的"
        >
          强势 <b class="up">{{ poolSummary.strong }}</b>
        </button>
        <button
          v-if="poolSummary.anomaly > 0 || poolSummary.lhb > 0"
          class="sum-pill sum-btn"
          :class="{ active: filterMode === 'event' }"
          @click="toggleQuickFilter('event')"
          title="点击筛选近10日有异动或龙虎榜标的"
        >
          异动/榜 <b class="warn">{{ poolSummary.eventCount }}</b>
        </button>
      </div>

      <div class="bar-spacer" />
      <div class="wb-top-actions">
        <span class="mini-stat">
          持仓 {{ counts.hold }}/{{ counts.holdCap }} · 机会 {{ counts.chance }}/{{ counts.chanceCap }}
        </span>
        <el-button
          size="small"
          :type="focusMode ? 'primary' : 'default'"
          plain
          @click="toggleFocusMode"
          title="收起/展开下半区走势图与AI诊断，专注盯盘列表"
        >
          {{ focusMode ? '展开工作台' : '专注盯盘' }}
        </el-button>
        <el-button
          size="small"
          plain
          @click="toggleSideCollapsed"
          title="收起/展开右侧资料与AI诊断面板"
        >
          {{ sideCollapsed ? '显示侧栏' : '收起侧栏' }}
        </el-button>
        <el-button size="small" @click="colsVisible = true">指标设置</el-button>
        <el-button size="small" :loading="listLoading" @click="loadWatchlist">刷新</el-button>
      </div>
    </div>

    <!-- 子栏：左=视图胶囊 + 实战快捷筛选，右=搜索 + 添加自选 -->
    <div class="wb-bar">
      <div class="chips preset-chips" title="快捷切换指标视图">
        <button
          v-for="p in viewPresets"
          :key="p.key"
          :class="['chip', 'preset-chip', { on: activePreset === p.key }]"
          @click="applyViewPreset(p.key)"
        >
          {{ p.label }}
        </button>
      </div>
      <span class="bar-divider" />
      <div class="chips">
        <button
          v-for="f in filterPills"
          :key="f.key"
          :class="['chip', { on: filterMode === f.key }]"
          @click="filterMode = f.key"
        >
          {{ f.label }}
        </button>
      </div>
      <div class="bar-spacer" />
      <span class="kbd-tip" title="点击行联动底部图表与AI，↑/↓键切换，双击名称打开个股详情">↑↓ 切换</span>
      <el-input
        v-model="searchKw"
        class="wb-search-input"
        placeholder="搜索代码 / 名称 / 题材 / 备忘"
        clearable
        size="small"
        @keydown.esc="searchKw = ''"
      />
      <el-button type="primary" size="small" @click="openAddModal">+ 添加自选</el-button>
    </div>

    <!-- 批量操作浮条（勾选 >= 1 只时出现） -->
    <div v-if="checkedCodes.length" class="batch-bar">
      <span class="batch-info">已勾选 <b>{{ checkedCodes.length }}</b> 只标的</span>
      <el-button size="small" type="primary" plain :loading="batchBusy" @click="handleBatchMovePool">
        {{ activePool === 'hold' ? '批量转入机会池' : '批量转入持仓' }}
      </el-button>
      <el-button size="small" type="danger" plain :loading="batchBusy" @click="handleBatchRemove">
        批量移出
      </el-button>
      <el-button size="small" link @click="checkedCodes = []">取消全选</el-button>
    </div>

    <!-- 上半区：左=固定前两列行情表，右=资料四 Tab -->
    <div class="wb-upper" :style="upperPaneStyle">
      <div class="grid-pane" v-loading="listLoading">
        <div class="grid-scroll" ref="gridScrollRef">
          <table class="wb-table">
            <thead>
              <tr>
                <th class="sticky-col col-chk" @click.stop>
                  <input
                    type="checkbox"
                    class="row-chk"
                    :checked="isAllDisplayedChecked"
                    :indeterminate="isIndeterminateChecked"
                    @change="toggleSelectAll"
                    title="全选当前列表"
                  />
                </th>
                <th class="sticky-col col-pin" title="星标置顶（按账号持久化）">★</th>
                <th class="sticky-col col-code" @click="toggleSort('code')">
                  代码
                  <span v-if="sortKey === 'code'" class="sort-ar">{{ sortAsc ? '▲' : '▼' }}</span>
                </th>
                <th class="sticky-col col-name sticky-edge" @click="toggleSort('name')">
                  名称
                  <span v-if="sortKey === 'name'" class="sort-ar">{{ sortAsc ? '▲' : '▼' }}</span>
                </th>
                <th
                  v-for="col in scrollableColumns"
                  :key="col.key"
                  :class="{ num: col.num }"
                  @click="toggleSort(col.key)"
                >
                  {{ col.label }}
                  <span v-if="sortKey === col.key" class="sort-ar">{{ sortAsc ? '▲' : '▼' }}</span>
                </th>
                <th class="sticky-right col-ops">操作</th>
                <th class="add-col-th" @click="colsVisible = true" title="点击增删列表指标">+ 指标</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in displayedRows"
                :key="row.code"
                :data-code="row.code"
                :class="{ sel: row.code === selectedCode, pinned: isPinned(row.code) }"
                @click="selectRow(row.code)"
                @dblclick="openGlobalDiagnosis(row)"
              >
                <td class="sticky-col col-chk" @click.stop>
                  <input
                    type="checkbox"
                    class="row-chk"
                    :checked="checkedCodes.includes(row.code)"
                    @change="toggleCheckRow(row.code)"
                  />
                </td>
                <td class="sticky-col col-pin" @click.stop="togglePin(row.code)">
                  <button
                    class="pin-btn"
                    :class="{ on: isPinned(row.code) }"
                    :title="isPinned(row.code) ? '取消置顶' : '置顶该股票'"
                  >
                    {{ isPinned(row.code) ? '★' : '☆' }}
                  </button>
                </td>
                <td class="sticky-col col-code">
                  <span class="mono">{{ row.code }}</span>
                </td>
                <td class="sticky-col col-name sticky-edge">
                  <div class="name-cell">
                    <a
                      href="javascript:void(0)"
                      class="stock-link nm"
                      :title="`点击打开 ${row.name} 个股详情`"
                      @click.stop.prevent="openGlobalDiagnosis(row)"
                    >
                      {{ row.name }}
                    </a>
                    <span v-if="row.boardTag" class="board-mini">{{ row.boardTag }}</span>
                  </div>
                </td>

                <td v-for="col in scrollableColumns" :key="col.key" :class="{ num: col.num }">
                  <template v-if="col.key === 'sector'">
                    <button
                      type="button"
                      class="tag tag-btn"
                      :title="`点击查看「${row.sector}」题材联动`"
                      @click.stop="jumpToTheme(row.sector)"
                    >
                      {{ row.sector }}
                    </button>
                  </template>
                  <template v-else-if="col.key === 'concepts'">
                    <span class="concepts-txt">
                      <template v-if="(row.concepts || []).length">
                        <a
                          v-for="(cp, cIdx) in row.concepts"
                          :key="cp"
                          href="javascript:void(0)"
                          class="concept-link"
                          @click.stop.prevent="jumpToTheme(cp)"
                        >
                          {{ cp }}<span v-if="cIdx < row.concepts.length - 1"> / </span>
                        </a>
                      </template>
                      <template v-else>--</template>
                    </span>
                  </template>
                  <template v-else-if="col.key === 'note'">
                    <div class="note-cell" @click.stop="openNoteEditor(row)">
                      <span
                        v-if="getStockNote(row.code)"
                        class="note-text"
                        :title="getStockNote(row.code)"
                      >
                        {{ getStockNote(row.code) }}
                      </span>
                      <span v-else class="note-placeholder">+ 添加备忘</span>
                    </div>
                  </template>
                  <template v-else-if="col.key === 'price'">
                    <b>{{ row.price ? row.price.toFixed(2) : '--' }}</b>
                  </template>
                  <template v-else-if="col.key === 'bid1' || col.key === 'ask1' || col.key === 'openPrice' || col.key === 'preClose' || col.key === 'highPrice' || col.key === 'lowPrice'">
                    <span :class="priceToneClass(row[col.key], row.preClose)">
                      {{ row[col.key] ? row[col.key].toFixed(2) : '--' }}
                    </span>
                  </template>
                  <template v-else-if="col.key === 'limitUpPrice'">
                    <span class="up">{{ row.limitUpPrice ? row.limitUpPrice.toFixed(2) : '--' }}</span>
                  </template>
                  <template v-else-if="col.key === 'limitDownPrice'">
                    <span class="down">{{ row.limitDownPrice ? row.limitDownPrice.toFixed(2) : '--' }}</span>
                  </template>
                  <template v-else-if="col.key === 'chgAmt'">
                    <span :class="row.chgAmt >= 0 ? 'up' : 'down'">
                      {{ row.chgAmt >= 0 ? '+' : '' }}{{ row.chgAmt.toFixed(2) }}
                    </span>
                  </template>
                  <template v-else-if="col.key === 'changePct'">
                    <span :class="row.changePct >= 0 ? 'up' : 'down'">
                      {{ row.changePct >= 0 ? '+' : '' }}{{ row.changePct.toFixed(2) }}%
                    </span>
                  </template>
                  <template v-else-if="col.key === 'volume'">
                    {{ formatHand(row.volume) }}
                  </template>
                  <template v-else-if="col.key === 'nowVolume'">
                    <span v-if="row.nowVolume" :class="row.nowVolume > 0 ? 'up' : 'down'">
                      {{ formatHand(Math.abs(row.nowVolume)) }}
                    </span>
                    <template v-else>--</template>
                  </template>
                  <template v-else-if="col.key === 'amountWan'">
                    {{ formatAmountWan(row.amountWan) }}
                  </template>
                  <template v-else-if="col.key === 'turnoverRate' || col.key === 'amplitude'">
                    {{ row[col.key] ? `${row[col.key].toFixed(2)}%` : '--' }}
                  </template>
                  <template v-else-if="col.key === 'volumeRatio' || col.key === 'pb'">
                    {{ row[col.key] ? row[col.key].toFixed(2) : '--' }}
                  </template>
                  <template v-else-if="col.key === 'totalMvYi' || col.key === 'floatMvYi'">
                    {{ row[col.key] ? `${row[col.key].toFixed(1)}亿` : '--' }}
                  </template>
                  <template v-else-if="col.key === 'pe'">
                    {{ row.pe ? row.pe.toFixed(1) : '--' }}
                  </template>
                  <template v-else-if="col.key === 'mainNetInflow' || col.key === 'superNet' || col.key === 'bigNet' || col.key === 'midNet' || col.key === 'smallNet'">
                    <span v-if="row[col.key] !== null && row[col.key] !== undefined && row[col.key] !== 0" :class="row[col.key] > 0 ? 'up' : 'down'">
                      {{ formatSignedMoney(row[col.key]) }}
                    </span>
                    <template v-else-if="row[col.key] === 0">0</template>
                    <template v-else>--</template>
                  </template>
                  <template v-else-if="col.key === 'superInflow' || col.key === 'bigInflow' || col.key === 'midInflow' || col.key === 'smallInflow'">
                    <span v-if="row[col.key]" class="up">{{ formatUnsignedMoney(row[col.key]) }}</span>
                    <template v-else>--</template>
                  </template>
                  <template v-else-if="col.key === 'superOutflow' || col.key === 'bigOutflow' || col.key === 'midOutflow' || col.key === 'smallOutflow'">
                    <span v-if="row[col.key]" class="down">{{ formatUnsignedMoney(row[col.key]) }}</span>
                    <template v-else>--</template>
                  </template>
                  <template v-else-if="col.key === 'mainNetRatio' || col.key === 'superRatio' || col.key === 'bigRatio' || col.key === 'midRatio' || col.key === 'smallRatio'">
                    <span v-if="row[col.key] !== null && row[col.key] !== undefined" :class="row[col.key] > 0 ? 'up' : (row[col.key] < 0 ? 'down' : '')">
                      {{ row[col.key].toFixed(2) }}%
                    </span>
                    <template v-else>--</template>
                  </template>
                  <template v-else-if="col.key === 'eventText'">
                    <span :class="['evt', row.eventLevel]">{{ row.eventText }}</span>
                  </template>
                </td>

                <td class="sticky-right col-ops" @click.stop>
                  <el-button link type="primary" size="small" @click="openGlobalDiagnosis(row)">
                    详情
                  </el-button>
                  <el-button link type="primary" size="small" @click="movePool(row)">
                    {{ activePool === 'hold' ? '转机会' : '转持仓' }}
                  </el-button>
                  <el-button link type="danger" size="small" @click="removeRow(row)">移出</el-button>
                </td>
                <td class="add-col-td" @click.stop="colsVisible = true" title="增加指标">···</td>
              </tr>
              <tr v-if="!displayedRows.length">
                <td :colspan="scrollableColumns.length + 6" class="empty-td">
                  暂无匹配标的 · 可调整筛选条件或点击「+ 添加自选」导入代码
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 资料四 Tab（可折叠侧栏） -->
      <div v-if="!sideCollapsed" class="news-pane">
        <div class="side-tabs">
          <button
            v-for="t in materialTabs"
            :key="t.key"
            :class="{ on: activeMaterialTab === t.key }"
            @click="switchMaterialTab(t.key)"
          >
            {{ t.label }}
          </button>
        </div>
        <div class="side-news" v-loading="materialsLoading">
          <div v-if="materialsError" class="fals-block">
            {{ materialsError }}
          </div>
          <template v-else>
            <div v-for="(it, idx) in materialItems" :key="idx" class="news-item">
              <div class="t">
                <span :class="['pill', it.sentiment || 'neu']">
                  {{ it.sentiment === 'pos' ? '正面' : it.sentiment === 'neg' ? '负面' : '中性' }}
                </span>
                <a v-if="it.url" :href="it.url" target="_blank" rel="noopener noreferrer" class="news-link">
                  {{ it.title }}
                </a>
                <span v-else>{{ it.title }}</span>
              </div>
              <div class="m">{{ it.meta }}</div>
            </div>
            <div v-if="!materialsLoading && !materialItems.length" class="empty-hint">
              当前标的暂无此类公开资料
            </div>
          </template>
        </div>
      </div>
    </div>

    <!-- 可拖拽纵向分栏手柄 -->
    <div
      v-if="!focusMode"
      class="wb-resizer"
      @mousedown.prevent="startDragSplit"
      title="上下拖拽调节列表与工作台高度比例"
    >
      <span class="resizer-grip" />
    </div>

    <!-- 下半区：左=走势事实图（含分时），右=八维AI诊断 -->
    <div v-if="!focusMode" class="wb-lower">
      <div class="chart-pane">
        <div class="ch-head">
          <span class="ch-title">
            走势事实 · {{ selectedRow ? `${selectedRow.name} ${selectedRow.code}` : '请选择标的' }}
          </span>
          <div class="period-grp">
            <button
              v-for="p in periodOptions"
              :key="p.k"
              :class="{ on: chartPeriod === p.k }"
              @click="switchPeriod(p.k)"
            >
              {{ p.l }}
            </button>
          </div>
          <div v-if="chartPeriod !== 'intraday'" class="inds">
            <el-tooltip
              v-for="opt in indicatorOptions"
              :key="opt.key"
              :content="opt.desc"
              placement="top"
              :show-after="200"
            >
              <label>
                <input type="checkbox" v-model="inds[opt.key]" @change="renderFactChart" />
                <span>{{ opt.label }}</span>
              </label>
            </el-tooltip>
          </div>
          <div v-else class="intraday-meta">
            <span v-if="factData?.tradeDate">{{ factData.tradeDate }}</span>
            <span v-if="factData?.preClose">昨收 {{ Number(factData.preClose).toFixed(2) }}</span>
            <span v-if="factData?.source">{{ factData.source }}</span>
          </div>

          <button
            v-if="selectedRow"
            type="button"
            class="memo-head-btn"
            @click="openNoteEditor(selectedRow)"
            :title="getStockNote(selectedRow.code) || '为当前标的记录研究备忘'"
          >
            {{ getStockNote(selectedRow.code) ? `备忘：${getStockNote(selectedRow.code)}` : '+ 研究备忘' }}
          </button>

          <div class="sp" />
          <el-button
            v-if="selectedRow"
            link
            type="primary"
            size="small"
            @click="openGlobalDiagnosis(selectedRow)"
          >
            打开个股详情 →
          </el-button>
        </div>

        <div class="fact-notice">
          仅展示价格、均线、量能与筹码等客观事实；不做买卖点标注、不给技术指标结论、不出操作建议。
        </div>

        <div class="chart-body" v-loading="chartLoading">
          <div ref="chartRef" class="echarts-box" />
          <div v-if="!chartLoading && !factData?.bars?.length" class="chart-empty-hint">
            {{ selectedCode ? '当前周期暂无走势数据' : '请在上方自选列表选择标的' }}
          </div>
          <div v-if="chartPeriod !== 'intraday' && inds.chip && factData?.chips?.bins?.length" class="chip-overlay">
            <div class="chip-title">筹码分布（{{ factData.chips.source }}）</div>
            <div class="chip-bars">
              <div
                v-for="(b, idx) in [...factData.chips.bins].reverse()"
                :key="idx"
                class="chip-row"
                :title="`价位 ${b.price} · 占比 ${b.ratio}%`"
              >
                <span class="chip-p">{{ b.price }}</span>
                <div class="chip-track">
                  <div
                    class="chip-fill"
                    :class="b.isProfit ? 'profit' : 'trap'"
                    :style="{ width: `${Math.min(100, b.ratio * 4)}%` }"
                  />
                </div>
              </div>
            </div>
            <div class="chip-foot">
              获利盘 {{ factData.chips.profitRatio ?? '--' }}% · 蓝=套牢 / 红=获利
            </div>
          </div>
        </div>
      </div>

      <!-- 轻量化 AI 核心看点与风险提示（随右侧栏可收起） -->
      <div v-if="!sideCollapsed" class="ai-pane">
        <div class="ai-head">
          <b>AI 速读</b>
          <span class="src">核心看点与风险</span>
          <div class="sp" />
          <button
            type="button"
            class="auto-ai-pill"
            :class="{ on: autoAiRead }"
            @click="toggleAutoAiRead"
            title="开启后切换标的停留 1 秒自动生成速读（命中当日缓存不扣配额）"
          >
            {{ autoAiRead ? '自动 ✓' : '手动' }}
          </button>
          <el-button
            size="small"
            type="primary"
            plain
            :loading="aiLoading"
            :disabled="!selectedCode"
            @click="handleGenerateAI({ auto: false })"
          >
            {{ aiReport ? '重新速读' : '立即速读' }}
          </el-button>
        </div>

        <div class="ai-body">
          <!-- ① 即时客观体征（0延迟 · 0配额） -->
          <div v-if="selectedRow" class="vital-card">
            <div class="vital-head">
              <span class="vital-title">即时客观体征</span>
              <span class="vital-sub">{{ selectedRow.name }} · {{ activePool === 'hold' ? '持仓视角' : '机会池视角' }}</span>
            </div>
            <div class="vital-grid">
              <div class="vital-item">
                <span class="vk">主力资金</span>
                <span
                  class="vv"
                  :class="selectedRow.mainNetInflow > 0 ? 'up' : (selectedRow.mainNetInflow < 0 ? 'down' : '')"
                >
                  {{ formatSignedMoney(selectedRow.mainNetInflow) }}
                  <template v-if="selectedRow.mainNetRatio !== null && selectedRow.mainNetRatio !== undefined">
                    ({{ selectedRow.mainNetRatio > 0 ? '+' : '' }}{{ Number(selectedRow.mainNetRatio).toFixed(2) }}%)
                  </template>
                </span>
              </div>
              <div class="vital-item">
                <span class="vk">{{ instantFacts.tierLabel }}</span>
                <span class="vv">{{ instantFacts.tierValue }}</span>
              </div>
              <div class="vital-item">
                <span class="vk">{{ instantFacts.posLabel }}</span>
                <span class="vv">{{ instantFacts.posValue }}</span>
              </div>
              <div class="vital-item">
                <span class="vk">风控事件</span>
                <span class="vv" :class="['evt', selectedRow.eventLevel]">{{ selectedRow.eventText }}</span>
              </div>
            </div>
          </div>

          <!-- ②~④ AI 核心看点与风险提示 -->
          <div v-if="aiLoading" class="ai-stream-box">
            <div class="ai-stream-stage">{{ aiProgress.stage }}</div>
            <el-progress :percentage="aiProgress.percent" :stroke-width="6" />
            <div class="ai-stream-hint">正在结合 5 档资金、近期公告、研报与技术位置提炼要点…</div>
          </div>

          <template v-else-if="aiDegradedMsg">
            <div class="fals-block">
              {{ aiDegradedMsg }}
              <span v-if="quotaExhaustedToday">（上方客观体征仍保持实时更新）</span>
            </div>
          </template>

          <template v-else-if="aiReport">
            <div class="brief-headline">
              <div class="brief-head-meta">
                <span class="logic-badge">{{ aiReport.logic_status || '综合定位' }}</span>
                <span class="conf-txt" v-if="aiMeta.generatedAt">
                  {{ aiMeta.generatedAt }}{{ aiMeta.fromCache ? ' · 缓存' : '' }}
                </span>
              </div>
              <div class="one-line">{{ aiReport.one_line_summary }}</div>
            </div>

            <div class="brief-block">
              <div class="brief-block-title">今日动因与资金真相</div>
              <div class="brief-row"><b>主线热度：</b>{{ aiReport.theme_fit || '—' }}</div>
              <div class="brief-row"><b>位置筹码：</b>{{ aiReport.position_chips || '—' }}</div>
              <div v-if="aiReport.flow_summary" class="brief-row">
                <b>资金解构：</b>{{ aiReport.flow_summary }}
              </div>
            </div>

            <div v-if="(aiReport.catalysts || []).length" class="brief-block brief-catalyst">
              <div class="brief-block-title">核心看点（客观依据）</div>
              <ul class="brief-list">
                <li v-for="(cat, cIdx) in aiReport.catalysts" :key="cIdx">{{ cat }}</li>
              </ul>
            </div>

            <div class="brief-block brief-risk">
              <div class="brief-block-title">风险提示与证伪盯盘线</div>
              <div v-if="aiReport.capital_risk" class="brief-row">
                <b>风险扫描：</b>{{ aiReport.capital_risk }}
              </div>
              <ul v-if="(aiReport.watch_points || []).length" class="brief-list">
                <li v-for="(wp, wIdx) in aiReport.watch_points" :key="wIdx">{{ wp }}</li>
              </ul>
            </div>

            <div class="compliance-foot">
              AI 生成 · 事实/推断严格分离 · 不构成买卖建议与目标价预测
            </div>
          </template>

          <div v-else class="empty-hint" style="padding: 14px 0; text-align: center">
            {{
              !selectedCode
                ? '请在上方选择自选标的'
                : (autoAiRead ? '停留 1 秒后将自动生成今日 AI 速读（也可点击右上角立即速读）' : '已切换为手动模式，点击右上角「立即速读」生成核心看点与风险提示')
            }}
          </div>
        </div>
      </div>
    </div>

    <!-- 批量添加自选弹窗 -->
    <el-dialog v-model="addVisible" title="添加自选" width="430px" destroy-on-close>
      <div class="dlg-fld">
        <label>加入分组</label>
        <div class="seg2">
          <button :class="{ on: addForm.pool === 'hold' }" @click="addForm.pool = 'hold'">持仓</button>
          <button :class="{ on: addForm.pool === 'chance' }" @click="addForm.pool = 'chance'">机会池</button>
        </div>
      </div>
      <div class="dlg-fld">
        <label>快速搜索（按股票名称或代码模糊匹配填入）</label>
        <el-select
          v-model="pickedSearchCode"
          filterable
          remote
          clearable
          reserve-keyword
          placeholder="输入股票名称、简拼或代码，如：茅台 / gzmt / SH600519"
          :remote-method="handleStockSearch"
          :loading="searchLoading"
          style="width: 100%"
          @change="handlePickSearchStock"
        >
          <el-option
            v-for="item in searchOptions"
            :key="item.code"
            :label="`${item.name}（${item.code}）`"
            :value="item.code"
          >
            <div class="search-opt">
              <span><b>{{ item.name }}</b> <span class="mono">{{ item.code }}</span></span>
              <span :class="item.changePct >= 0 ? 'up' : 'down'">
                {{ item.price ? item.price.toFixed(2) : '--' }}
                ({{ item.changePct >= 0 ? '+' : '' }}{{ Number(item.changePct || 0).toFixed(2) }}%)
              </span>
            </div>
          </el-option>
        </el-select>
      </div>
      <div class="dlg-fld">
        <label>股票代码（可输入多个，用空格 / 换行 / 逗号分隔）</label>
        <el-input
          v-model="addForm.codesText"
          type="textarea"
          :rows="5"
          placeholder="示例：&#10;300001&#10;600001&#10;002003"
        />
        <div class="dlg-hint">
          支持 6 位 A 股代码；自动去重、校验格式与分组上限（持仓 20 / 机会池 10）。仅导入代码，不导入成本价与买卖点。
        </div>
        <div v-if="addErrMsg" class="dlg-err">{{ addErrMsg }}</div>
      </div>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="addLoading" @click="submitBatchAdd">确认添加</el-button>
      </template>
    </el-dialog>

    <!-- 列设置 / 增加指标弹窗 -->
    <el-dialog v-model="colsVisible" title="指标设置（自定义显示列）" width="540px">
      <div v-for="grp in columnGroups" :key="grp.key" class="col-group">
        <div class="col-group-title">{{ grp.label }}</div>
        <div class="col-checks">
          <el-checkbox
            v-for="col in grp.cols"
            :key="col.key"
            v-model="col.on"
            :disabled="col.locked"
            @change="activePreset = 'custom'"
          >
            {{ col.label }}{{ col.locked ? '（固定）' : '' }}
          </el-checkbox>
        </div>
      </div>
      <div class="dlg-hint">列设置与工作台布局会自动同步至您的账号与本地缓存，仅控制「看什么」，不改变诊断结论。</div>
      <template #footer>
        <el-button @click="applyViewPreset('default')">恢复默认</el-button>
        <el-button @click="applyViewPreset('all')">全选</el-button>
        <el-button type="primary" @click="colsVisible = false">完成</el-button>
      </template>
    </el-dialog>

    <!-- 研究备忘编辑弹窗 -->
    <el-dialog
      v-model="noteDialogVisible"
      :title="`研究备忘 · ${noteEditingRow ? `${noteEditingRow.name}（${noteEditingRow.code}）` : ''}`"
      width="440px"
      destroy-on-close
    >
      <div class="dlg-fld">
        <label>快捷研究标签（客观特征）</label>
        <div class="note-tags-wrap">
          <button
            v-for="tag in PRESET_NOTE_TAGS"
            :key="tag"
            type="button"
            class="note-tag-chip"
            @click="appendPresetNoteTag(tag)"
          >
            + {{ tag }}
          </button>
        </div>
      </div>
      <div class="dlg-fld">
        <label>观察备注（最多 100 字 · 按账号持久化保存）</label>
        <el-input
          v-model="noteDraft"
          type="textarea"
          :rows="3"
          maxlength="100"
          show-word-limit
          placeholder="记录主线逻辑、催化剂、量价观察维度等（不记录成本价与买卖指令）"
        />
      </div>
      <template #footer>
        <el-button v-if="noteDraft.trim()" @click="clearStockNote">清空备忘</el-button>
        <el-button @click="noteDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveStockNote">保存备忘</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, reactive, watch, nextTick, onMounted, onBeforeUnmount, inject } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import { useRefreshStore } from '@/stores/refresh'
import { usePreferencesStore } from '@/stores/preferences'
import { useWatchlistStore } from '@/stores/watchlist'
import { buildIntradayChartOption } from '@/utils/intradayChartOption'
import { hasChartContainerSize, observeChartContainer } from '@/utils/chartTheme'
import {
  getWatchlist,
  searchWatchlistStocks,
  batchAddWatchlist,
  batchRemoveWatchlist,
  batchUpdateWatchlistGroup,
  removeWatchlist,
  updateWatchlistGroup,
  getStockKlineFacts,
  getStockMaterials,
  streamStockAiBrief,
} from '@/api/watchlist'

const router = useRouter()
const openStockDiagnosis = inject('openStockDiagnosis', null)

const { currentTheme } = useTheme()
const isTechTheme = computed(() => currentTheme.value === 'tech')
const refreshStore = useRefreshStore()
const preferencesStore = usePreferencesStore()
const watchlistStore = useWatchlistStore()

const pageRef = ref(null)
const gridScrollRef = ref(null)

const activePool = ref('hold')
const poolStates = reactive({
  hold: { q: '', filter: 'all', sortKey: '', sortAsc: false, sel: '' },
  chance: { q: '', filter: 'all', sortKey: '', sortAsc: false, sel: '' },
})

const searchKw = ref('')
const filterMode = ref('all')
const sortKey = ref('')
const sortAsc = ref(false)
const selectedCode = ref('')
const checkedCodes = ref([])
const batchBusy = ref(false)

const filterPills = [
  { key: 'all', label: '全部' },
  { key: 'same', label: '同板块' },
  { key: 'inflow', label: '主力流入' },
  { key: 'strong', label: '强势 ≥5%' },
  { key: 'event', label: '异动/榜' },
]

const listLoading = ref(false)
const rawItems = ref([])
const counts = ref({ hold: 0, holdCap: 20, chance: 0, chanceCap: 10 })

// ── 工作台布局状态（高度比例、专注盯盘、侧栏折叠） ──
const LAYOUT_STORAGE_KEY = 'watchlist_layout_v1'
const upperRatioPct = ref(38)
const focusMode = ref(false)
const sideCollapsed = ref(false)
const isDraggingSplit = ref(false)

function loadLocalLayout() {
  try {
    const raw = preferencesStore.extra?.watchlist_layout || JSON.parse(localStorage.getItem(LAYOUT_STORAGE_KEY) || 'null')
    if (raw && typeof raw === 'object') {
      if (typeof raw.upperRatioPct === 'number' && raw.upperRatioPct >= 24 && raw.upperRatioPct <= 68) {
        upperRatioPct.value = raw.upperRatioPct
      }
      if (typeof raw.focusMode === 'boolean') focusMode.value = raw.focusMode
      if (typeof raw.sideCollapsed === 'boolean') sideCollapsed.value = raw.sideCollapsed
    }
  } catch (_) {}
}
loadLocalLayout()

function persistLayout() {
  const payload = {
    upperRatioPct: Math.round(upperRatioPct.value),
    focusMode: focusMode.value,
    sideCollapsed: sideCollapsed.value,
  }
  try {
    localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(payload))
  } catch (_) {}
  preferencesStore.updateExtra({ watchlist_layout: payload })
}

watch(
  () => preferencesStore.extra?.watchlist_layout,
  (remote) => {
    if (!remote || typeof remote !== 'object') return
    if (typeof remote.upperRatioPct === 'number' && remote.upperRatioPct >= 24 && remote.upperRatioPct <= 68) {
      upperRatioPct.value = remote.upperRatioPct
    }
    if (typeof remote.focusMode === 'boolean') focusMode.value = remote.focusMode
    if (typeof remote.sideCollapsed === 'boolean') sideCollapsed.value = remote.sideCollapsed
    nextTick(handleResize)
  },
  { deep: true }
)

const upperPaneStyle = computed(() => {
  if (focusMode.value) return { flex: '1 1 auto', height: 'auto', minHeight: '260px', maxHeight: 'none' }
  return { height: `${upperRatioPct.value}vh`, minHeight: '220px', maxHeight: '68vh' }
})

function toggleFocusMode() {
  focusMode.value = !focusMode.value
  persistLayout()
  nextTick(() => {
    if (!focusMode.value) {
      renderFactChart()
      scheduleAutoAiBrief()
    } else {
      clearAutoAiTimer()
      abortAiStreamV2()
    }
    handleResize()
  })
}

function toggleSideCollapsed() {
  sideCollapsed.value = !sideCollapsed.value
  persistLayout()
  nextTick(() => {
    if (!sideCollapsed.value) {
      scheduleAutoAiBrief()
    } else {
      clearAutoAiTimer()
      abortAiStreamV2()
    }
    handleResize()
  })
}

function startDragSplit(e) {
  if (!pageRef.value || focusMode.value) return
  isDraggingSplit.value = true
  const startY = e.clientY
  const startRatio = upperRatioPct.value
  const vh = Math.max(window.innerHeight, 600)

  const onMove = (ev) => {
    const deltaPct = ((ev.clientY - startY) / vh) * 100
    upperRatioPct.value = Math.min(68, Math.max(24, startRatio + deltaPct))
    handleResize()
  }
  const onUp = () => {
    isDraggingSplit.value = false
    window.removeEventListener('mousemove', onMove)
    window.removeEventListener('mouseup', onUp)
    persistLayout()
    nextTick(handleResize)
  }
  window.addEventListener('mousemove', onMove)
  window.addEventListener('mouseup', onUp)
}

// ── 星标置顶 & 研究备忘（与用户账号绑定持久化） ──
const PINNED_STORAGE_KEY = 'watchlist_pinned_codes_v1'
const NOTES_STORAGE_KEY = 'watchlist_stock_notes_v1'
const pinnedCodes = ref([])
const stockNotes = ref({})

function loadLocalPersonalData() {
  try {
    const remotePins = preferencesStore.extra?.watchlist_pinned
    const localPins = JSON.parse(localStorage.getItem(PINNED_STORAGE_KEY) || '[]')
    pinnedCodes.value = Array.isArray(remotePins) ? remotePins : (Array.isArray(localPins) ? localPins : [])
  } catch {
    pinnedCodes.value = []
  }
  try {
    const remoteNotes = preferencesStore.extra?.watchlist_notes
    const localNotes = JSON.parse(localStorage.getItem(NOTES_STORAGE_KEY) || '{}')
    stockNotes.value = (remoteNotes && typeof remoteNotes === 'object')
      ? { ...remoteNotes }
      : (localNotes && typeof localNotes === 'object' ? { ...localNotes } : {})
  } catch {
    stockNotes.value = {}
  }
}
loadLocalPersonalData()

watch(() => preferencesStore.extra?.watchlist_pinned, (val) => {
  if (Array.isArray(val)) pinnedCodes.value = [...val]
}, { deep: true })

watch(() => preferencesStore.extra?.watchlist_notes, (val) => {
  if (val && typeof val === 'object') stockNotes.value = { ...val }
}, { deep: true })

const pinnedSet = computed(() => new Set(pinnedCodes.value))
const isPinned = (code) => pinnedSet.value.has(code)
const getStockNote = (code) => String(stockNotes.value[code] || '').trim()

function togglePin(code) {
  const next = isPinned(code)
    ? pinnedCodes.value.filter(c => c !== code)
    : [code, ...pinnedCodes.value.filter(c => c !== code)]
  pinnedCodes.value = next
  try { localStorage.setItem(PINNED_STORAGE_KEY, JSON.stringify(next)) } catch (_) {}
  preferencesStore.updateExtra({ watchlist_pinned: next })
}

const PRESET_NOTE_TAGS = ['核心主线', '量价异动', '业绩催化', '高辨识度', '机构关注', '趋势跟踪']
const noteDialogVisible = ref(false)
const noteEditingRow = ref(null)
const noteDraft = ref('')

function openNoteEditor(row) {
  if (!row) return
  noteEditingRow.value = row
  noteDraft.value = getStockNote(row.code)
  noteDialogVisible.value = true
}

function appendPresetNoteTag(tag) {
  const cur = noteDraft.value.trim()
  if (!cur) {
    noteDraft.value = tag
    return
  }
  if (cur.includes(tag)) return
  const next = `${cur} · ${tag}`
  if (next.length <= 100) noteDraft.value = next
}

function persistNotesMap(nextMap) {
  stockNotes.value = nextMap
  try { localStorage.setItem(NOTES_STORAGE_KEY, JSON.stringify(nextMap)) } catch (_) {}
  preferencesStore.updateExtra({ watchlist_notes: nextMap })
}

function saveStockNote() {
  if (!noteEditingRow.value) return
  const code = noteEditingRow.value.code
  const cleaned = noteDraft.value.trim().slice(0, 100)
  const next = { ...stockNotes.value }
  if (cleaned) next[code] = cleaned
  else delete next[code]
  persistNotesMap(next)
  noteDialogVisible.value = false
  ElMessage.success(cleaned ? '研究备忘已保存' : '已清空研究备忘')
}

function clearStockNote() {
  noteDraft.value = ''
  saveStockNote()
}

// ── 列表指标列配置与视图预设 ──
const COLS_STORAGE_KEY = 'watchlist_visible_columns_v1'
const DEFAULT_COL_KEYS = [
  'code', 'name', 'sector', 'note', 'price', 'chgAmt', 'changePct',
  'volume', 'nowVolume', 'mainNetInflow', 'pe', 'eventText'
]
const viewPresets = [
  { key: 'default', label: '默认行情', keys: DEFAULT_COL_KEYS },
  {
    key: 'fundFlow',
    label: '资金流向',
    keys: ['code', 'name', 'price', 'changePct', 'mainNetInflow', 'mainNetRatio', 'superNet', 'superRatio', 'bigNet', 'bigRatio', 'midNet', 'midRatio', 'smallNet', 'smallRatio']
  },
  {
    key: 'trading',
    label: '盘口交易',
    keys: ['code', 'name', 'price', 'changePct', 'bid1', 'ask1', 'highPrice', 'lowPrice', 'limitUpPrice', 'limitDownPrice', 'volume', 'amountWan', 'mainNetInflow', 'volumeRatio', 'turnoverRate']
  },
  {
    key: 'valuation',
    label: '估值概念',
    keys: ['code', 'name', 'sector', 'concepts', 'note', 'price', 'changePct', 'mainNetInflow', 'pe', 'pb', 'totalMvYi', 'floatMvYi', 'turnoverRate', 'amplitude']
  },
  { key: 'all', label: '全量指标', keys: null },
]
const activePreset = ref('default')

const allColumns = reactive([
  { key: 'code', label: '代码', on: true, num: false, group: 'base', locked: true },
  { key: 'name', label: '名称', on: true, num: false, group: 'base', locked: true },
  { key: 'sector', label: '所属行业', on: true, num: false, group: 'base' },
  { key: 'concepts', label: '所属概念', on: false, num: false, group: 'base' },
  { key: 'note', label: '研究备忘', on: true, num: false, group: 'base' },
  { key: 'price', label: '最新', on: true, num: true, group: 'quote' },
  { key: 'chgAmt', label: '涨跌', on: true, num: true, group: 'quote' },
  { key: 'changePct', label: '涨幅', on: true, num: true, group: 'quote' },
  { key: 'bid1', label: '买入价', on: false, num: true, group: 'quote' },
  { key: 'ask1', label: '卖出价', on: false, num: true, group: 'quote' },
  { key: 'openPrice', label: '今开', on: false, num: true, group: 'quote' },
  { key: 'preClose', label: '昨收', on: false, num: true, group: 'quote' },
  { key: 'highPrice', label: '最高价', on: false, num: true, group: 'quote' },
  { key: 'lowPrice', label: '最低价', on: false, num: true, group: 'quote' },
  { key: 'limitUpPrice', label: '涨停价', on: false, num: true, group: 'quote' },
  { key: 'limitDownPrice', label: '跌停价', on: false, num: true, group: 'quote' },
  { key: 'volume', label: '总量(手)', on: true, num: true, group: 'valuation' },
  { key: 'nowVolume', label: '现量(手)', on: true, num: true, group: 'valuation' },
  { key: 'amountWan', label: '成交额', on: false, num: true, group: 'valuation' },
  { key: 'turnoverRate', label: '换手率', on: false, num: true, group: 'valuation' },
  { key: 'amplitude', label: '振幅', on: false, num: true, group: 'valuation' },
  { key: 'volumeRatio', label: '量比', on: false, num: true, group: 'valuation' },
  { key: 'mainNetInflow', label: '主力净流入', on: true, num: true, group: 'fund' },
  { key: 'mainNetRatio', label: '主力净占比', on: false, num: true, group: 'fund' },
  { key: 'superInflow', label: '超大单流入', on: false, num: true, group: 'fund' },
  { key: 'superOutflow', label: '超大单流出', on: false, num: true, group: 'fund' },
  { key: 'superNet', label: '超大单净额', on: false, num: true, group: 'fund' },
  { key: 'superRatio', label: '超大单净占比', on: false, num: true, group: 'fund' },
  { key: 'bigInflow', label: '大单流入', on: false, num: true, group: 'fund' },
  { key: 'bigOutflow', label: '大单流出', on: false, num: true, group: 'fund' },
  { key: 'bigNet', label: '大单净额', on: false, num: true, group: 'fund' },
  { key: 'bigRatio', label: '大单净占比', on: false, num: true, group: 'fund' },
  { key: 'midInflow', label: '中单流入', on: false, num: true, group: 'fund' },
  { key: 'midOutflow', label: '中单流出', on: false, num: true, group: 'fund' },
  { key: 'midNet', label: '中单净额', on: false, num: true, group: 'fund' },
  { key: 'midRatio', label: '中单净占比', on: false, num: true, group: 'fund' },
  { key: 'smallInflow', label: '小单流入', on: false, num: true, group: 'fund' },
  { key: 'smallOutflow', label: '小单流出', on: false, num: true, group: 'fund' },
  { key: 'smallNet', label: '小单净额', on: false, num: true, group: 'fund' },
  { key: 'smallRatio', label: '小单净占比', on: false, num: true, group: 'fund' },
  { key: 'pe', label: '市盈率', on: true, num: true, group: 'valuation' },
  { key: 'pb', label: '市净率', on: false, num: true, group: 'valuation' },
  { key: 'totalMvYi', label: '总市值', on: false, num: true, group: 'valuation' },
  { key: 'floatMvYi', label: '流通市值', on: false, num: true, group: 'valuation' },
  { key: 'eventText', label: '状态与事件', on: true, num: false, group: 'base' },
])

let isApplyingRemoteCols = false
let colSyncTimer = null

const applyColumnKeys = (savedKeys, presetName = 'custom') => {
  if (presetName && presetName !== 'custom') {
    const preset = viewPresets.find(p => p.key === presetName)
    if (preset) {
      isApplyingRemoteCols = true
      if (!preset.keys) {
        allColumns.forEach(c => { c.on = true })
      } else {
        const set = new Set(preset.keys)
        allColumns.forEach(c => { c.on = c.locked || set.has(c.key) })
      }
      activePreset.value = preset.key
      nextTick(() => { isApplyingRemoteCols = false })
      return
    }
  }
  if (!Array.isArray(savedKeys) || savedKeys.length === 0) return
  isApplyingRemoteCols = true
  const set = new Set(savedKeys)
  allColumns.forEach(c => { c.on = c.locked || set.has(c.key) })
  activePreset.value = presetName || 'custom'
  nextTick(() => {
    isApplyingRemoteCols = false
  })
}

try {
  const remoteCols = preferencesStore.extra?.watchlist_columns
  if (remoteCols?.keys?.length || remoteCols?.preset) {
    applyColumnKeys(remoteCols.keys, remoteCols.preset || 'custom')
  } else {
    const saved = localStorage.getItem(COLS_STORAGE_KEY)
    if (saved) {
      const savedKeys = JSON.parse(saved)
      applyColumnKeys(savedKeys, 'custom')
    }
  }
} catch (_) {}

watch(
  () => preferencesStore.extra?.watchlist_columns,
  (remoteCols) => {
    if (remoteCols?.keys?.length || remoteCols?.preset) {
      applyColumnKeys(remoteCols.keys, remoteCols.preset || 'custom')
    }
  },
  { deep: true }
)

watch(
  () => allColumns.map(c => (c.on ? c.key : '')).filter(Boolean),
  (keys) => {
    try {
      localStorage.setItem(COLS_STORAGE_KEY, JSON.stringify(keys))
    } catch (_) {}
    if (isApplyingRemoteCols) return
    if (colSyncTimer) clearTimeout(colSyncTimer)
    colSyncTimer = setTimeout(() => {
      colSyncTimer = null
      preferencesStore.updateExtra({
        watchlist_columns: { preset: activePreset.value, keys },
      })
    }, 350)
  }
)

const applyViewPreset = (presetKey) => {
  const preset = viewPresets.find(p => p.key === presetKey)
  if (!preset) return
  activePreset.value = preset.key
  if (!preset.keys) {
    allColumns.forEach(c => { c.on = true })
    return
  }
  const set = new Set(preset.keys)
  allColumns.forEach(c => { c.on = c.locked || set.has(c.key) })
}

const columnGroups = computed(() => [
  { key: 'base', label: '基础、备忘与板块', cols: allColumns.filter(c => c.group === 'base') },
  { key: 'quote', label: '行情与盘口报价', cols: allColumns.filter(c => c.group === 'quote') },
  { key: 'fund', label: '资金流向（主力/分档）', cols: allColumns.filter(c => c.group === 'fund') },
  { key: 'valuation', label: '量价与估值指标', cols: allColumns.filter(c => c.group === 'valuation') },
])

const formatAmountWan = (wan) => {
  const v = Number(wan) || 0
  if (!v) return '--'
  if (v >= 10000) return `${(v / 10000).toFixed(2)}亿`
  return `${v.toFixed(1)}万`
}

const formatSignedMoney = (yuan) => {
  const v = Number(yuan)
  if (!Number.isFinite(v) || v === 0) return '--'
  const sign = v > 0 ? '+' : '-'
  const abs = Math.abs(v)
  if (abs >= 1e8) return `${sign}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${sign}${(abs / 1e4).toFixed(1)}万`
  return `${sign}${abs.toFixed(0)}`
}

const formatUnsignedMoney = (yuan) => {
  const v = Number(yuan)
  if (!Number.isFinite(v) || v <= 0) return '--'
  if (v >= 1e8) return `${(v / 1e8).toFixed(2)}亿`
  if (v >= 1e4) return `${(v / 1e4).toFixed(1)}万`
  return `${v.toFixed(0)}`
}

const priceToneClass = (val, preClose) => {
  const v = Number(val) || 0
  const pc = Number(preClose) || 0
  if (!v || !pc) return ''
  if (v > pc) return 'up'
  if (v < pc) return 'down'
  return ''
}

const visibleColumns = computed(() => allColumns.filter(c => c.on))
const scrollableColumns = computed(() => visibleColumns.value.filter(c => c.key !== 'code' && c.key !== 'name'))
const colsVisible = ref(false)

const selectedRow = computed(() => rawItems.value.find(r => r.code === selectedCode.value) || null)

const poolSummary = computed(() => {
  let up = 0
  let flat = 0
  let down = 0
  let strong = 0
  let anomaly = 0
  let lhb = 0
  let eventCount = 0
  let totalMainNet = 0
  let hasMainNet = false
  for (const r of rawItems.value) {
    const chg = Number(r.changePct || 0)
    if (chg > 0) up += 1
    else if (chg < 0) down += 1
    else flat += 1

    if (chg >= 5 || r.boardTag) strong += 1
    if (r.anomalyLevel && r.anomalyLevel !== 'safe') anomaly += 1
    if (r.hasLhb) lhb += 1
    if ((r.anomalyLevel && r.anomalyLevel !== 'safe') || r.hasLhb || r.boardTag) eventCount += 1

    if (r.mainNetInflow !== null && r.mainNetInflow !== undefined && Number.isFinite(Number(r.mainNetInflow))) {
      totalMainNet += Number(r.mainNetInflow)
      hasMainNet = true
    }
  }
  return { up, flat, down, strong, anomaly, lhb, eventCount, totalMainNet, hasMainNet }
})

function toggleQuickFilter(key) {
  filterMode.value = filterMode.value === key ? 'all' : key
}

const displayedRows = computed(() => {
  const kw = searchKw.value.trim().toLowerCase()
  const base = rawItems.value
  const targetSector = selectedRow.value?.sector || base[0]?.sector || ''
  const filtered = base.filter((r) => {
    if (filterMode.value === 'same' && targetSector && r.sector !== targetSector) return false
    if (filterMode.value === 'inflow' && !(Number(r.mainNetInflow) > 0)) return false
    if (filterMode.value === 'strong' && !(Number(r.changePct) >= 5 || Boolean(r.boardTag))) return false
    if (filterMode.value === 'event' && !((r.anomalyLevel && r.anomalyLevel !== 'safe') || r.hasLhb || r.boardTag)) return false
    if (kw) {
      const hay = [r.code, r.name, r.sector, getStockNote(r.code), ...(r.concepts || [])].join(' ').toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })

  const compareRows = (a, b) => {
    if (sortKey.value === 'note') {
      return getStockNote(a.code).localeCompare(getStockNote(b.code), 'zh') * (sortAsc.value ? 1 : -1)
    }
    const rawA = a[sortKey.value]
    const rawB = b[sortKey.value]
    const va = sortKey.value === 'nowVolume' && typeof rawA === 'number' ? Math.abs(rawA) : rawA
    const vb = sortKey.value === 'nowVolume' && typeof rawB === 'number' ? Math.abs(rawB) : rawB
    if (typeof va === 'number' && typeof vb === 'number') {
      return (va - vb) * (sortAsc.value ? 1 : -1)
    }
    if (va === null || va === undefined) return 1
    if (vb === null || vb === undefined) return -1
    return String(va || '').localeCompare(String(vb || ''), 'zh') * (sortAsc.value ? 1 : -1)
  }

  return [...filtered].sort((a, b) => {
    const pinA = isPinned(a.code) ? 0 : 1
    const pinB = isPinned(b.code) ? 0 : 1
    if (pinA !== pinB) return pinA - pinB
    if (pinA === 0 && !sortKey.value) {
      return pinnedCodes.value.indexOf(a.code) - pinnedCodes.value.indexOf(b.code)
    }
    if (!sortKey.value) return 0
    return compareRows(a, b)
  })
})

const isAllDisplayedChecked = computed(() => {
  if (!displayedRows.value.length) return false
  return displayedRows.value.every(r => checkedCodes.value.includes(r.code))
})
const isIndeterminateChecked = computed(() => {
  if (!checkedCodes.value.length) return false
  return !isAllDisplayedChecked.value && displayedRows.value.some(r => checkedCodes.value.includes(r.code))
})

function toggleCheckRow(code) {
  if (checkedCodes.value.includes(code)) {
    checkedCodes.value = checkedCodes.value.filter(c => c !== code)
  } else {
    checkedCodes.value = [...checkedCodes.value, code]
  }
}

function toggleSelectAll() {
  if (isAllDisplayedChecked.value) {
    const visibleSet = new Set(displayedRows.value.map(r => r.code))
    checkedCodes.value = checkedCodes.value.filter(c => !visibleSet.has(c))
  } else {
    const merged = new Set(checkedCodes.value)
    displayedRows.value.forEach(r => merged.add(r.code))
    checkedCodes.value = Array.from(merged)
  }
}

async function handleBatchMovePool() {
  if (!checkedCodes.value.length) return
  const targetPool = activePool.value === 'hold' ? 'chance' : 'hold'
  batchBusy.value = true
  try {
    const res = await batchUpdateWatchlistGroup(checkedCodes.value, targetPool)
    if (res && res.success) {
      ElMessage.success(res.message || `已转入${targetPool === 'hold' ? '持仓' : '机会池'}`)
      checkedCodes.value = []
      await loadWatchlist()
    }
  } catch (e) {
    ElMessage.warning(e?.response?.data?.message || e?.response?.data?.detail || '批量转池失败')
  } finally {
    batchBusy.value = false
  }
}

async function handleBatchRemove() {
  if (!checkedCodes.value.length) return
  try {
    await ElMessageBox.confirm(
      `确认将选中的 ${checkedCodes.value.length} 只标的移出自选？`,
      '批量移出确认',
      { type: 'warning', confirmButtonText: '确认移出', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  batchBusy.value = true
  try {
    const removedSet = new Set(checkedCodes.value)
    const res = await batchRemoveWatchlist(checkedCodes.value)
    if (res && res.success) {
      removedSet.forEach(c => watchlistStore.mark(c, false))
      checkedCodes.value = []
      ElMessage.success(res.message || '批量移出成功')
      await loadWatchlist()
    }
  } catch (e) {
    ElMessage.warning(e?.response?.data?.message || e?.response?.data?.detail || '批量移出失败')
  } finally {
    batchBusy.value = false
  }
}

function formatHand(v) {
  const n = Number(v || 0)
  if (!n) return '--'
  return n >= 10000 ? `${(n / 10000).toFixed(1)}万` : String(Math.round(n))
}

function toggleSort(key) {
  if (sortKey.value === key) {
    if (sortAsc.value) {
      sortKey.value = ''
      sortAsc.value = false
    } else {
      sortAsc.value = true
    }
  } else {
    sortKey.value = key
    sortAsc.value = false
  }
}

function savePoolState(pool) {
  poolStates[pool] = {
    q: searchKw.value,
    filter: filterMode.value,
    sortKey: sortKey.value,
    sortAsc: sortAsc.value,
    sel: selectedCode.value,
  }
}

function restorePoolState(pool) {
  const st = poolStates[pool]
  searchKw.value = st.q
  filterMode.value = st.filter
  sortKey.value = st.sortKey
  sortAsc.value = st.sortAsc
  selectedCode.value = st.sel
}

async function switchPool(nextPool) {
  if (nextPool === activePool.value) return
  savePoolState(activePool.value)
  checkedCodes.value = []
  activePool.value = nextPool
  restorePoolState(nextPool)
  await loadWatchlist()
}

async function loadWatchlist(options = {}) {
  const silent = Boolean(options && options.silent)
  if (!silent) listLoading.value = true
  try {
    const res = await getWatchlist({ pool: activePool.value })
    if (res && res.success) {
      rawItems.value = res.data?.items || []
      counts.value = res.data?.counts || counts.value
      const codeSet = new Set(rawItems.value.map(r => r.code))
      checkedCodes.value = checkedCodes.value.filter(c => codeSet.has(c))
      rawItems.value.forEach(r => { if (r?.code) watchlistStore.mark(r.code, true) })
      const stillValid = rawItems.value.some(r => r.code === selectedCode.value)
      if (!stillValid) {
        selectedCode.value = displayedRows.value[0]?.code || rawItems.value[0]?.code || ''
      }
      if (silent && chartPeriod.value === 'intraday' && selectedCode.value) {
        loadChartFacts({ silent: true })
      }
    }
  } catch (err) {
    if (
      !silent &&
      err?.code !== 'ERR_CANCELED' &&
      !err?.isAuthCanceled &&
      localStorage.getItem('auth_token')
    ) {
      ElMessage.warning('加载自选列表失败')
    }
  } finally {
    if (!silent) listLoading.value = false
  }
}

function selectRow(code) {
  if (selectedCode.value === code) return
  selectedCode.value = code
}

function openGlobalDiagnosis(row) {
  if (!row?.code) return
  if (typeof openStockDiagnosis === 'function') {
    const contextList = displayedRows.value.map((item) => ({
      code: item.code,
      name: item.name,
    }))
    openStockDiagnosis(row.code, row.name, contextList)
  }
}

function jumpToTheme(keyword) {
  const kw = String(keyword || '').trim()
  if (!kw || kw === '未分类') return
  router.push({ path: '/theme-search', query: { keyword: kw } })
}

// ── 键盘 ↑ / ↓ 切换当前行并自动滚动居中 ──
function handleGlobalKeydown(e) {
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
  const tag = (document.activeElement?.tagName || '').toUpperCase()
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || addVisible.value || colsVisible.value || noteDialogVisible.value) {
    return
  }
  const rows = displayedRows.value
  if (!rows.length) return
  e.preventDefault()
  const idx = rows.findIndex(r => r.code === selectedCode.value)
  const nextIdx = e.key === 'ArrowDown'
    ? (idx < 0 ? 0 : Math.min(rows.length - 1, idx + 1))
    : (idx < 0 ? 0 : Math.max(0, idx - 1))
  const nextCode = rows[nextIdx]?.code
  if (nextCode && nextCode !== selectedCode.value) {
    selectedCode.value = nextCode
    nextTick(() => {
      const tr = gridScrollRef.value?.querySelector(`tr[data-code="${nextCode}"]`)
      if (tr) tr.scrollIntoView({ block: 'nearest' })
    })
  }
}

// ── 批量添加 / 移出 / 转池 ────────────────────────────────
const addVisible = ref(false)
const addLoading = ref(false)
const addErrMsg = ref('')
const addForm = reactive({ pool: 'hold', codesText: '' })
const pickedSearchCode = ref('')
const searchLoading = ref(false)
const searchOptions = ref([])

async function handleStockSearch(query) {
  const q = String(query || '').trim()
  if (!q) {
    searchOptions.value = []
    return
  }
  searchLoading.value = true
  try {
    const res = await searchWatchlistStocks(q)
    searchOptions.value = res?.data || []
  } catch {
    searchOptions.value = []
  } finally {
    searchLoading.value = false
  }
}

function handlePickSearchStock(code) {
  if (!code) return
  const existing = addForm.codesText
    .split(/[\s,，;；]+/)
    .map(s => s.trim())
    .filter(Boolean)
  if (!existing.includes(code)) {
    existing.push(code)
    addForm.codesText = existing.join('\n')
  }
  pickedSearchCode.value = ''
}

function openAddModal() {
  addForm.pool = activePool.value
  addForm.codesText = ''
  addErrMsg.value = ''
  pickedSearchCode.value = ''
  searchOptions.value = []
  addVisible.value = true
}

async function submitBatchAdd() {
  addErrMsg.value = ''
  addLoading.value = true
  try {
    const res = await batchAddWatchlist({ pool: addForm.pool, codes_text: addForm.codesText })
    if (res && res.success) {
      ElMessage.success(res.message || '添加成功')
      addVisible.value = false
      if (addForm.pool !== activePool.value) {
        await switchPool(addForm.pool)
      } else {
        await loadWatchlist()
      }
    }
  } catch (e) {
    addErrMsg.value = e?.response?.data?.message || e?.response?.data?.detail || e?.message || '添加失败'
  } finally {
    addLoading.value = false
  }
}

async function movePool(row) {
  const targetPool = activePool.value === 'hold' ? 'chance' : 'hold'
  try {
    const res = await updateWatchlistGroup(row.code, targetPool)
    if (res && res.success) {
      ElMessage.success(`已移至${targetPool === 'hold' ? '持仓' : '机会池'}`)
      await loadWatchlist()
    }
  } catch {
    // request.js 已提示
  }
}

async function removeRow(row) {
  const res = await removeWatchlist(row.code)
  if (res && res.success) {
    watchlistStore.mark(row.code, false)
    ElMessage.success(`已移出 ${row.name}`)
    await loadWatchlist()
  }
}

// ── 资料四 Tab ────────────────────────────────────────────
const materialTabs = [
  { key: 'events', label: '大事' },
  { key: 'news', label: '资讯' },
  { key: 'notice', label: '公告' },
  { key: 'report', label: '研究报告' },
]
const activeMaterialTab = ref('events')
const materialsLoading = ref(false)
const materialsError = ref('')
const materialItems = ref([])
let materialsSeq = 0
let materialsAbortCtrl = null

async function loadMaterials() {
  if (materialsAbortCtrl) {
    materialsAbortCtrl.abort()
    materialsAbortCtrl = null
  }
  const reqSeq = ++materialsSeq
  const targetCode = selectedCode.value
  const targetTab = activeMaterialTab.value

  if (!targetCode) {
    materialItems.value = []
    materialsError.value = ''
    materialsLoading.value = false
    return
  }

  const controller = new AbortController()
  materialsAbortCtrl = controller
  materialsLoading.value = true
  materialsError.value = ''

  try {
    const res = await getStockMaterials(targetCode, targetTab, controller.signal)
    if (reqSeq !== materialsSeq || selectedCode.value !== targetCode || activeMaterialTab.value !== targetTab) {
      return
    }
    if (res && res.success) {
      materialItems.value = res.data?.items || []
    } else {
      materialItems.value = []
      materialsError.value = res?.message || '获取资料失败，请稍后重试'
    }
  } catch (e) {
    if (e?.name === 'CanceledError' || e?.code === 'ERR_CANCELED') {
      return
    }
    if (reqSeq !== materialsSeq || selectedCode.value !== targetCode || activeMaterialTab.value !== targetTab) {
      return
    }
    materialItems.value = []
    materialsError.value = e?.response?.data?.message || e?.message || '获取资料失败（接口异常）'
  } finally {
    if (materialsAbortCtrl === controller) {
      materialsAbortCtrl = null
    }
    if (reqSeq === materialsSeq) {
      materialsLoading.value = false
    }
  }
}

function switchMaterialTab(key) {
  activeMaterialTab.value = key
  loadMaterials()
}

// ── 走势事实图表（分时 / 日 / 周 / 月） ────────────────────────────────
const periodOptions = [
  { k: 'intraday', l: '分时' },
  { k: 'day', l: '日' },
  { k: 'week', l: '周' },
  { k: 'month', l: '月' },
]
const chartPeriod = ref('day')
const inds = reactive({ ma: true, chip: true, kdj: false, macd: true, vol: true })
const indicatorOptions = [
  { key: 'ma', label: '均线', desc: '展示 5/10/20 周期收盘平均价（MA5/MA10/MA20），反映近期平均持仓成本与价格位置事实，不构成买卖信号。' },
  { key: 'chip', label: '筹码', desc: '基于近 60 日量价分布估算各价位持仓筹码（红=当前价下方获利盘，蓝=上方套牢盘），仅反映历史成交堆积事实。' },
  { key: 'kdj', label: 'KDJ', desc: '随机指标（9,3,3），由 K、D、J 三条数值线组成，客观反映当前收盘价在近期高低区间中的相对位置。' },
  { key: 'macd', label: 'MACD', desc: '指数平滑异同移动平均线（12,26,9），包含 DIF、DEA 与柱状差值，展示不同周期均线差值的客观变化。' },
  { key: 'vol', label: '量能', desc: '展示各周期成交量柱状图（红柱=收盘高于开盘，绿柱=收盘低于开盘），客观反映市场实际成交活跃度。' },
]
const chartLoading = ref(false)
const factData = ref(null)
const chartRef = ref(null)
let chartInstance = null
let chartAbortCtrl = null
let chartSeq = 0

async function loadChartFacts(options = {}) {
  const silent = Boolean(options && options.silent)
  if (chartAbortCtrl) {
    chartAbortCtrl.abort()
    chartAbortCtrl = null
  }
  const reqSeq = ++chartSeq
  const targetCode = selectedCode.value
  const targetPeriod = chartPeriod.value

  if (!targetCode) {
    factData.value = null
    if (chartInstance) chartInstance.clear()
    if (!silent) chartLoading.value = false
    return
  }
  const controller = new AbortController()
  chartAbortCtrl = controller
  if (!silent) chartLoading.value = true
  try {
    const res = await getStockKlineFacts(targetCode, targetPeriod, controller.signal)
    if (reqSeq !== chartSeq || selectedCode.value !== targetCode || chartPeriod.value !== targetPeriod) {
      return
    }
    factData.value = res?.data || null
    await nextTick()
    if (reqSeq !== chartSeq || selectedCode.value !== targetCode || chartPeriod.value !== targetPeriod) {
      return
    }
    renderFactChart()
  } catch (e) {
    if (e?.name === 'CanceledError' || e?.code === 'ERR_CANCELED') {
      return
    }
    if (reqSeq !== chartSeq || selectedCode.value !== targetCode || chartPeriod.value !== targetPeriod) {
      return
    }
    factData.value = null
    if (chartInstance) chartInstance.clear()
  } finally {
    if (chartAbortCtrl === controller) {
      chartAbortCtrl = null
    }
    if (!silent && reqSeq === chartSeq) {
      chartLoading.value = false
    }
  }
}

function switchPeriod(p) {
  chartPeriod.value = p
  loadChartFacts()
}

function renderIntradayChart() {
  const bars = factData.value?.bars || []
  if (!hasChartContainerSize(chartRef.value) || !bars.length) return
  if (chartInstance && chartInstance.getDom() !== chartRef.value) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (!chartInstance) chartInstance = echarts.init(chartRef.value)

  const option = buildIntradayChartOption(factData.value, { tech: isTechTheme.value })
  if (option) chartInstance.setOption(option, true)
}

function renderFactChart() {
  if (!hasChartContainerSize(chartRef.value) || !factData.value?.bars?.length) {
    if (chartInstance) chartInstance.clear()
    return
  }
  if (chartPeriod.value === 'intraday' || factData.value.period === 'intraday') {
    renderIntradayChart()
    return
  }
  if (chartInstance && chartInstance.getDom() !== chartRef.value) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  const bars = factData.value.bars
  const ind = factData.value.indicators || {}
  const dates = bars.map(b => b.date)
  const kData = bars.map(b => [b.open, b.close, b.low, b.high])
  const volData = bars.map((b) => ({
    value: b.volume,
    itemStyle: { color: b.close >= b.open ? 'rgba(217,48,37,0.55)' : 'rgba(15,153,96,0.55)' },
  }))

  const activeSubs = ['macd', 'kdj', 'vol'].filter(k => inds[k])
  const subCount = activeSubs.length
  const rightPad = inds.chip ? 155 : 24
  const mainPct = subCount === 0 ? 76 : Math.max(32, 60 - subCount * 10)
  const subTopStart = mainPct + 11
  const subEachPct = subCount > 0 ? Math.floor((82 - subTopStart) / subCount) - 2 : 0

  const grids = [{ left: 54, right: rightPad, top: '4%', height: `${mainPct}%` }]
  activeSubs.forEach((_, idx) => {
    grids.push({
      left: 54,
      right: rightPad,
      top: `${subTopStart + idx * (subEachPct + 3)}%`,
      height: `${Math.max(8, subEachPct)}%`,
    })
  })

  const tech = isTechTheme.value
  const axisLineColor = tech ? 'rgba(148, 163, 184, 0.14)' : '#e2e8f0'
  const splitLineColor = tech ? 'rgba(148, 163, 184, 0.06)' : '#edf2f7'
  const labelColor = tech ? '#94a3b8' : '#64748b'

  const xAxes = grids.map((_, idx) => ({
    type: 'category',
    gridIndex: idx,
    data: dates,
    axisLine: { lineStyle: { color: axisLineColor } },
    axisTick: { show: idx === grids.length - 1 },
    axisLabel: { show: idx === grids.length - 1, fontSize: 10, color: labelColor },
  }))
  const yAxes = grids.map((_, idx) => ({
    scale: true,
    gridIndex: idx,
    splitNumber: idx === 0 ? 4 : 2,
    splitLine: idx === 0
      ? { show: true, lineStyle: { type: 'dashed', color: splitLineColor } }
      : { show: false },
    axisLabel: {
      fontSize: 10,
      color: labelColor,
      formatter: (v) => {
        if (Math.abs(v) >= 1e8) return `${(v / 1e8).toFixed(1)}亿`
        if (Math.abs(v) >= 1e4) return `${(v / 1e4).toFixed(0)}万`
        return v
      },
    },
  }))

  const series = [
    {
      name: 'K线',
      type: 'candlestick',
      xAxisIndex: 0,
      yAxisIndex: 0,
      data: kData,
      itemStyle: {
        color: '#D93025',
        color0: '#0F9960',
        borderColor: '#D93025',
        borderColor0: '#0F9960',
      },
      markPoint: {
        symbol: 'rect',
        symbolSize: 8,
        data: (factData.value.eventMarkers || []).map(m => ({
          name: m.label,
          coord: [m.index, m.price],
          value: '',
          itemStyle: { color: m.sentiment === 'pos' ? '#0F9960' : '#D93025' },
        })),
      },
    },
  ]

  if (inds.ma) {
    series.push(
      { name: 'MA5', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma5 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#2563eb' } },
      { name: 'MA10', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma10 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#e08a1e' } },
      { name: 'MA20', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma20 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#7048c4' } },
    )
  }

  activeSubs.forEach((subKey, idx) => {
    const gIdx = idx + 1
    if (subKey === 'macd') {
      series.push(
        { name: 'MACD', type: 'bar', xAxisIndex: gIdx, yAxisIndex: gIdx, data: (ind.macd?.hist || []).map(v => ({ value: v, itemStyle: { color: v >= 0 ? '#D93025' : '#0F9960' } })) },
        { name: 'DIF', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.macd?.dif || [], showSymbol: false, lineStyle: { width: 1, color: '#2563eb' } },
        { name: 'DEA', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.macd?.dea || [], showSymbol: false, lineStyle: { width: 1, color: '#e08a1e' } },
      )
    } else if (subKey === 'kdj') {
      series.push(
        { name: 'K', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.k || [], showSymbol: false, lineStyle: { width: 1, color: '#e08a1e' } },
        { name: 'D', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.d || [], showSymbol: false, lineStyle: { width: 1, color: '#7048c4' } },
        { name: 'J', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.j || [], showSymbol: false, lineStyle: { width: 1, color: '#2563eb' } },
      )
    } else if (subKey === 'vol') {
      series.push({ name: '成交量', type: 'bar', xAxisIndex: gIdx, yAxisIndex: gIdx, data: volData })
    }
  })

  const xAxisIndices = grids.map((_, i) => i)
  const defaultStart = dates.length > 90 ? Math.round((1 - 90 / dates.length) * 100) : 0

  chartInstance.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: tech ? 'rgba(13, 19, 36, 0.94)' : '#fff',
      borderColor: tech ? 'rgba(56, 189, 248, 0.25)' : '#e2e8f0',
      textStyle: { color: tech ? '#f1f5f9' : '#0f172a', fontSize: 12 },
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return ''
        const lines = [`<div style="font-weight:600;margin-bottom:4px">${params[0].axisValue}</div>`]
        for (const p of params) {
          if (p.seriesType === 'candlestick' && Array.isArray(p.data)) {
            const [, open, close, low, high] = p.data
            lines.push(
              `<div>${p.marker} <b>${p.seriesName}</b></div>` +
              `<div style="padding-left:14px">开盘：${open}　收盘：${close}</div>` +
              `<div style="padding-left:14px">最低：${low}　最高：${high}</div>`,
            )
          } else if (p.value !== null && p.value !== undefined) {
            const val = typeof p.value === 'object' ? p.value.value : p.value
            if (val !== null && val !== undefined) {
              lines.push(`<div>${p.marker} ${p.seriesName}：${val}</div>`)
            }
          }
        }
        return lines.join('')
      },
    },
    dataZoom: [
      { type: 'inside', xAxisIndex: xAxisIndices, start: defaultStart, end: 100 },
      {
        type: 'slider',
        xAxisIndex: xAxisIndices,
        start: defaultStart,
        end: 100,
        bottom: 4,
        left: 54,
        right: rightPad,
        height: 18,
        borderColor: tech ? 'rgba(56, 189, 248, 0.2)' : '#e2e8f0',
        backgroundColor: tech ? 'rgba(13, 19, 36, 0.7)' : 'rgba(247, 249, 252, 0.8)',
        fillerColor: tech ? 'rgba(0, 240, 255, 0.16)' : 'rgba(37, 99, 235, 0.14)',
        textStyle: { color: labelColor },
      },
    ],
    grid: grids,
    xAxis: xAxes,
    yAxis: yAxes,
    series,
  }, true)
}

// ── 轻量化 AI 核心看点与风险提示（1秒防抖自动速读 + 客观体征卡） ────────
const AUTO_AI_STORAGE_KEY = 'watchlist_auto_ai_v1'
const autoAiRead = ref(true)
const quotaExhaustedToday = ref(false)
const aiLoading = ref(false)
const aiReport = ref(null)
const aiMeta = ref({ generatedAt: '', fromCache: false })
const aiDegradedMsg = ref('')
const aiProgress = reactive({ stage: '正在准备数据快照...', percent: 8 })
const aiBriefCache = new Map()
let aiAbortController = null
let autoAiTimer = null
let aiReqSeq = 0

try {
  const remoteAuto = preferencesStore.extra?.watchlist_auto_ai
  if (typeof remoteAuto === 'boolean') {
    autoAiRead.value = remoteAuto
  } else {
    const localAuto = localStorage.getItem(AUTO_AI_STORAGE_KEY)
    if (localAuto !== null) autoAiRead.value = localAuto !== 'false'
  }
} catch (_) {}

watch(() => preferencesStore.extra?.watchlist_auto_ai, (val) => {
  if (typeof val === 'boolean') autoAiRead.value = val
})

function toggleAutoAiRead() {
  autoAiRead.value = !autoAiRead.value
  try { localStorage.setItem(AUTO_AI_STORAGE_KEY, autoAiRead.value ? 'true' : 'false') } catch (_) {}
  preferencesStore.updateExtra({ watchlist_auto_ai: autoAiRead.value })
  if (autoAiRead.value && selectedCode.value && !aiReport.value && !aiLoading.value) {
    scheduleAutoAiBrief()
  } else if (!autoAiRead.value) {
    clearAutoAiTimer()
  }
}

function clearAutoAiTimer() {
  if (autoAiTimer) {
    clearTimeout(autoAiTimer)
    autoAiTimer = null
  }
}

function abortAiStreamV2() {
  if (aiAbortController) {
    aiAbortController.abort()
    aiAbortController = null
  }
  aiLoading.value = false
}

function getTodayDateKey() {
  const d = new Date()
  const pad = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function briefCacheKey(code) {
  return `${code}:${activePool.value}:${getTodayDateKey()}`
}

const instantFacts = computed(() => {
  const r = selectedRow.value
  if (!r) {
    return { tierLabel: '大单动向', tierValue: '--', posLabel: '价格位置', posValue: '--' }
  }
  let tierLabel = '大单动向'
  let tierValue = '分档待加载'
  if (r.superNet !== null && r.superNet !== undefined) {
    tierLabel = '超大 / 大单'
    tierValue = `${formatSignedMoney(r.superNet)} / ${formatSignedMoney(r.bigNet)}`
  } else if (r.turnoverRate) {
    tierLabel = '换手率'
    tierValue = `${Number(r.turnoverRate).toFixed(2)}%`
  }

  let posLabel = '价格位置'
  let posValue = `涨幅 ${r.changePct >= 0 ? '+' : ''}${Number(r.changePct || 0).toFixed(2)}%`
  const bars = factData.value?.bars || []
  const ma20Arr = factData.value?.indicators?.ma20 || []
  const profitRatio = factData.value?.chips?.profitRatio
  if (factData.value?.period !== 'intraday' && bars.length && ma20Arr.length) {
    const lastMa20 = Number(ma20Arr[ma20Arr.length - 1] || 0)
    const lastPrice = Number(r.price || bars[bars.length - 1]?.close || 0)
    if (lastMa20 > 0 && lastPrice > 0) {
      const diffPct = ((lastPrice - lastMa20) / lastMa20) * 100
      posLabel = 'MA20 / 获利盘'
      const maTxt = `${diffPct >= 0 ? '+' : ''}${diffPct.toFixed(1)}%`
      const chipTxt = profitRatio !== null && profitRatio !== undefined ? ` · 获利${Number(profitRatio).toFixed(0)}%` : ''
      posValue = `偏离 ${maTxt}${chipTxt}`
    }
  } else if (r.volumeRatio) {
    posLabel = '量比 / 振幅'
    posValue = `量比 ${Number(r.volumeRatio).toFixed(2)} · 振幅 ${Number(r.amplitude || 0).toFixed(1)}%`
  }

  return { tierLabel, tierValue, posLabel, posValue }
})

function scheduleAutoAiBrief() {
  clearAutoAiTimer()
  const code = selectedCode.value
  if (!code || focusMode.value || sideCollapsed.value || !autoAiRead.value) return
  const key = briefCacheKey(code)
  const cached = aiBriefCache.get(key)
  if (cached) {
    aiReport.value = cached.brief
    aiMeta.value = { ...cached.meta, fromCache: true }
    aiDegradedMsg.value = ''
    return
  }
  if (quotaExhaustedToday.value) return
  autoAiTimer = setTimeout(() => {
    autoAiTimer = null
    if (selectedCode.value === code && autoAiRead.value && !focusMode.value && !sideCollapsed.value) {
      handleGenerateAI({ auto: true })
    }
  }, 1000)
}

async function handleGenerateAI({ auto = false } = {}) {
  const code = selectedCode.value
  const pool = activePool.value
  if (!code) return
  clearAutoAiTimer()
  abortAiStreamV2()
  const reqSeq = ++aiReqSeq
  aiLoading.value = true
  aiDegradedMsg.value = ''
  aiReport.value = null
  aiProgress.stage = auto ? '正在自动发起 AI 速读…' : '正在采集行情、5 档资金与公告快照…'
  aiProgress.percent = 12

  const controller = new AbortController()
  aiAbortController = controller
  let streamErr = ''

  try {
    await streamStockAiBrief(code, pool, {
      signal: controller.signal,
      onProgress: (evt) => {
        if (reqSeq !== aiReqSeq) return
        if (evt.stage) aiProgress.stage = evt.stage
        if (typeof evt.percent === 'number') aiProgress.percent = evt.percent
      },
      onDone: (evt) => {
        const brief = evt.brief || evt.report
        if (brief && reqSeq === aiReqSeq && selectedCode.value === code && activePool.value === pool) {
          const meta = { generatedAt: evt.generatedAt || '', fromCache: !!evt.fromCache }
          aiReport.value = brief
          aiMeta.value = meta
          aiBriefCache.set(briefCacheKey(code), { brief, meta })
          aiLoading.value = false
        }
      },
      onError: (msg) => {
        if (reqSeq === aiReqSeq) streamErr = msg
      },
    })
    if (streamErr && reqSeq === aiReqSeq && selectedCode.value === code && activePool.value === pool) {
      if (/配额|上限|次数/.test(streamErr)) quotaExhaustedToday.value = true
      aiReport.value = null
      aiDegradedMsg.value = streamErr
    }
  } catch (e) {
    if (e?.name !== 'AbortError' && reqSeq === aiReqSeq && selectedCode.value === code && activePool.value === pool) {
      const msg = e?.message || 'AI 速读暂不可用'
      if (e?.status === 429 && /配额|上限|次数/.test(msg)) {
        quotaExhaustedToday.value = true
      }
      aiReport.value = null
      aiDegradedMsg.value = msg
    }
  } finally {
    if (aiAbortController === controller) {
      aiAbortController = null
    }
    if (reqSeq === aiReqSeq) {
      aiLoading.value = false
    }
  }
}

watch(currentTheme, () => {
  nextTick(() => {
    renderFactChart()
  })
})

watch(selectedCode, (code) => {
  clearAutoAiTimer()
  abortAiStreamV2()
  aiReport.value = null
  aiDegradedMsg.value = ''
  aiMeta.value = { generatedAt: '', fromCache: false }
  if (code) {
    loadMaterials()
    loadChartFacts()
    scheduleAutoAiBrief()
  } else {
    materialItems.value = []
    factData.value = null
    if (chartInstance) chartInstance.clear()
  }
})

watch(activePool, () => {
  clearAutoAiTimer()
  abortAiStreamV2()
  aiReport.value = null
  aiDegradedMsg.value = ''
  if (selectedCode.value) scheduleAutoAiBrief()
})

function handleResize() {
  if (chartInstance && hasChartContainerSize(chartRef.value)) {
    chartInstance.resize()
  }
}

watch(
  chartRef,
  (el, _, onCleanup) => {
    if (!el) {
      if (chartInstance) {
        chartInstance.dispose()
        chartInstance = null
      }
      return
    }
    const stopObserver = observeChartContainer(chartRef, {
      onEnsure: () => {
        if (!factData.value?.bars?.length) return false
        const hadInstance = Boolean(chartInstance)
        renderFactChart()
        return !hadInstance && Boolean(chartInstance)
      },
      onResize: handleResize,
    })
    onCleanup(stopObserver)
  },
  { flush: 'post' },
)

onMounted(() => {
  loadWatchlist()
  refreshStore.registerPage('Watchlist', (silent) => loadWatchlist({ silent: !!silent }))
  window.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  if (colSyncTimer) clearTimeout(colSyncTimer)
  clearAutoAiTimer()
  if (materialsAbortCtrl) materialsAbortCtrl.abort()
  if (chartAbortCtrl) chartAbortCtrl.abort()
  refreshStore.unregisterPage('Watchlist')
  abortAiStreamV2()
  window.removeEventListener('keydown', handleGlobalKeydown)
  if (chartInstance) chartInstance.dispose()
})
</script>

<style scoped>
.wb-page {
  height: calc(100vh - 90px);
  display: flex;
  flex-direction: column;
  background: var(--page-bg-color, #f4f6fa);
  color: var(--dash-text-label, var(--text-color-primary, #0f172a));
  font-family: 'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif;
  overflow: hidden;
}
.wb-page.is-resizing {
  user-select: none;
  cursor: ns-resize;
}

.wb-top {
  min-height: 46px;
  height: auto;
  background: var(--dash-metric-bg, var(--el-bg-color, #fff));
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  row-gap: 6px;
  padding: 5px 16px;
  gap: 10px 12px;
  flex: none;
}
.pool-tabs {
  display: flex;
  align-items: stretch;
  height: 36px;
  gap: 4px;
  flex-shrink: 0;
}
.pool-tabs button {
  position: relative;
  border: 0;
  background: transparent;
  padding: 0 14px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--dash-text-sub, #64748b);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}
.pool-tabs button:after {
  content: '';
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 0;
  height: 2px;
  background: transparent;
}
.pool-tabs button.on[data-pool='hold'] { color: var(--dash-link, #2563eb); }
.pool-tabs button.on[data-pool='hold']:after { background: var(--dash-link, #2563eb); }
.pool-tabs button.on[data-pool='chance'] { color: var(--color-rise, #D93025); }
.pool-tabs button.on[data-pool='chance']:after { background: var(--color-rise, #D93025); }
.tab-cnt {
  font-size: 11px;
  padding: 0 6px;
  border-radius: 10px;
  background: var(--dash-tab-bg, #f7f9fc);
  color: var(--dash-text-sub, #64748b);
  font-variant-numeric: tabular-nums;
}

.summary-strip {
  display: flex;
  align-items: center;
  gap: 6px 8px;
  flex-wrap: wrap;
  max-width: 100%;
}
.sum-pill {
  font-size: 11.5px;
  padding: 3px 9px;
  border-radius: 12px;
  background: var(--dash-box-bg, #f7f9fc);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  color: var(--dash-text-sub, #475569);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.sum-btn {
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.sum-btn:hover { background: var(--dash-box-hover, #eef3fa); }
.sum-btn.active {
  border-color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9, #eff6ff);
}
.flat { color: var(--dash-text-sub, #64748b); }
.warn { color: #e08a1e; }

.wb-bar {
  min-height: 42px;
  height: auto;
  background: var(--dash-metric-bg, var(--el-bg-color, #fff));
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  row-gap: 6px;
  gap: 8px;
  padding: 6px 16px;
  flex: none;
}
.chips { display: flex; gap: 5px; flex-wrap: wrap; }
.wb-search-input { width: 220px; max-width: 100%; }
.chip {
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-tab-bg, #f7f9fc);
  border-radius: 14px;
  padding: 3px 11px;
  font-size: 12px;
  color: var(--dash-text-sub, #475569);
  cursor: pointer;
  white-space: nowrap;
}
.chip:hover { background: var(--dash-tab-hover, #eef3fa); }
.chip.on {
  background: var(--el-color-primary-light-9, #eff6ff);
  border-color: var(--dash-link, #2563eb);
  color: var(--dash-link, #2563eb);
  font-weight: 600;
}
.bar-spacer { flex: 1; }
.mini-stat {
  font-size: 11.5px;
  color: var(--dash-text-sub, #64748b);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.kbd-tip {
  font-size: 11px;
  color: var(--dash-text-sub, #64748b);
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px dashed var(--dash-grid-border, #e2e8f0);
  white-space: nowrap;
}
.wb-top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; flex-shrink: 0; }
.bar-divider {
  width: 1px;
  height: 15px;
  background: var(--dash-grid-divider, #e2e8f0);
  margin: 0 2px;
}

.batch-bar {
  height: 36px;
  padding: 0 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--dash-box-bg, #f7f9fc);
  border-bottom: 1px solid var(--dash-grid-border-accent, #cbd5e1);
  flex: none;
  font-size: 12px;
}
.batch-info { color: var(--dash-text-label, #0f172a); }

.wb-upper {
  display: flex;
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  background: var(--dash-metric-bg, #fff);
  flex: none;
  min-height: 0;
}
.grid-pane { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.grid-scroll { flex: 1; overflow: auto; }
.wb-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 12.5px; }
.wb-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--dash-table-bg, #f7f9fc);
  color: var(--dash-text-sub, #475569);
  font-weight: 600;
  text-align: left;
  padding: 7px 10px;
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  white-space: nowrap;
  cursor: pointer;
}
.wb-table th.num, .wb-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
.wb-table tbody td {
  padding: 6px 10px;
  border-bottom: 1px solid var(--dash-table-border, #edf2f7);
  white-space: nowrap;
  color: var(--dash-text-label, #0f172a);
  background: var(--dash-table-cell-bg, #fff);
}
.wb-table tbody tr { cursor: pointer; }
.wb-table tbody tr:hover td { background: var(--dash-row-hover, #eef3fa); }
.wb-table tbody tr.sel td { background: var(--dash-table-sticky-selected-bg, #dbeafe); }

/* 左侧与右侧冻结列 */
.sticky-col {
  position: sticky;
  z-index: 3;
}
.wb-table thead th.sticky-col {
  z-index: 5;
  background: var(--dash-table-sticky-bg, #f7f9fc);
}
.wb-table tbody td.sticky-col {
  background: var(--dash-table-sticky-cell-bg, #fff);
}
.wb-table tbody tr:hover td.sticky-col {
  background: var(--dash-table-sticky-hover-bg, #eef3fa);
}
.wb-table tbody tr.sel td.sticky-col {
  background: var(--dash-table-sticky-selected-bg, #dbeafe);
}
.col-chk { left: 0; width: 32px; min-width: 32px; max-width: 32px; text-align: center !important; padding: 6px 4px !important; }
.col-pin { left: 32px; width: 28px; min-width: 28px; max-width: 28px; text-align: center !important; padding: 6px 2px !important; }
.col-code { left: 60px; width: 72px; min-width: 72px; max-width: 72px; }
.col-name { left: 132px; min-width: 102px; }
.sticky-edge {
  box-shadow: 3px 0 6px -3px rgba(15, 23, 42, 0.14);
}
.wb-page.is-tech .sticky-edge {
  box-shadow: 3px 0 8px -2px rgba(0, 0, 0, 0.45);
}

.sticky-right {
  position: sticky;
  right: 0;
  z-index: 3;
  box-shadow: -3px 0 6px -3px rgba(15, 23, 42, 0.1);
}
.wb-table thead th.sticky-right {
  z-index: 5;
  background: var(--dash-table-sticky-bg, #f7f9fc);
}
.wb-table tbody td.sticky-right {
  background: var(--dash-table-sticky-cell-bg, #fff);
}
.wb-table tbody tr:hover td.sticky-right {
  background: var(--dash-table-sticky-hover-bg, #eef3fa);
}
.wb-table tbody tr.sel td.sticky-right {
  background: var(--dash-table-sticky-selected-bg, #dbeafe);
}
.col-ops { min-width: 132px; }

.row-chk { cursor: pointer; accent-color: var(--dash-link, #2563eb); }
.pin-btn {
  border: 0;
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  color: var(--dash-text-sub, #94a3b8);
  padding: 0 2px;
  line-height: 1;
}
.pin-btn.on { color: #f59e0b; }

.name-cell { display: inline-flex; align-items: center; gap: 5px; }
.stock-link {
  color: var(--dash-text-label, #0f172a);
  text-decoration: none;
  font-weight: 600;
}
.stock-link:hover {
  color: var(--dash-link, #2563eb);
  text-decoration: underline;
}
.board-mini {
  font-size: 10px;
  padding: 0 4px;
  border-radius: 3px;
  background: rgba(217, 48, 37, 0.12);
  color: var(--color-rise, #D93025);
  font-weight: 600;
}

.mono { font-variant-numeric: tabular-nums; color: var(--dash-text-code, #64748b); }
.tag-btn {
  display: inline-block;
  border: 1px solid var(--dash-grid-border-accent, #cbd5e1);
  background: var(--dash-box-bg, #f7f9fc);
  color: var(--dash-link, #2563eb);
  border-radius: 4px;
  padding: 1px 6px;
  font-size: 11px;
  cursor: pointer;
}
.tag-btn:hover { background: var(--dash-box-hover, #eef3fa); }
.concept-link {
  color: var(--dash-text-sub, #64748b);
  text-decoration: none;
}
.concept-link:hover { color: var(--dash-link, #2563eb); text-decoration: underline; }

.note-cell {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
}
.note-text {
  font-size: 11.5px;
  color: var(--dash-text-label, #0f172a);
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--dash-box-bg, #f7f9fc);
  border: 1px dashed var(--dash-grid-border, #e2e8f0);
}
.note-placeholder {
  font-size: 11px;
  color: var(--dash-text-sub, #94a3b8);
  opacity: 0.7;
}
.note-cell:hover .note-placeholder { opacity: 1; color: var(--dash-link, #2563eb); }

.up { color: var(--color-rise, #D93025); font-weight: 600; }
.down { color: var(--color-fall, #0F9960); font-weight: 600; }
.evt { font-size: 11.5px; }
.evt.r { color: var(--color-rise, #D93025); }
.evt.w { color: #E08A1E; }
.evt.g { color: var(--dash-text-sub, #64748b); }
.empty-td { text-align: center; padding: 28px !important; color: var(--dash-text-sub, #64748b); }

/* 资料四 Tab */
.news-pane {
  width: 376px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--dash-grid-divider, #edf2f7);
  background: var(--dash-metric-bg, #fff);
}
.side-tabs {
  height: 36px;
  display: flex;
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  background: var(--dash-tab-bg, #f7f9fc);
  flex: none;
}
.side-tabs button {
  flex: 1;
  border: 0;
  background: transparent;
  font-size: 12px;
  color: var(--dash-text-sub, #475569);
  border-bottom: 2px solid transparent;
  cursor: pointer;
}
.side-tabs button.on {
  color: var(--dash-link, #2563eb);
  border-bottom-color: var(--dash-link, #2563eb);
  background: var(--dash-metric-bg, #fff);
  font-weight: 600;
}
.side-news { flex: 1; overflow: auto; padding: 8px 12px; }
.news-item { border-bottom: 1px dashed var(--dash-grid-divider, #edf2f7); padding: 6px 0; }
.news-item:last-child { border: 0; }
.news-item .t { font-size: 12px; font-weight: 600; line-height: 1.45; color: var(--dash-text-label, inherit); }
.news-item .m { font-size: 11px; color: var(--dash-text-sub, #64748b); margin-top: 2px; }
.news-link { color: inherit; text-decoration: none; }
.news-link:hover { color: var(--dash-link, #2563eb); text-decoration: underline; }
.pill { display: inline-block; font-size: 10px; border-radius: 3px; padding: 0 5px; margin-right: 5px; }
.pill.pos { background: #eaf7f0; color: #0b7a4b; }
.pill.neg { background: #fff0ee; color: #b42318; }
.pill.neu { background: var(--dash-tab-bg, #eef1f6); color: var(--dash-text-sub, #5a6678); }

/* 纵向可拖拽分隔条 */
.wb-resizer {
  height: 7px;
  flex: none;
  background: var(--page-bg-color, #f4f6fa);
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: ns-resize;
}
.wb-resizer:hover .resizer-grip { background: var(--dash-link, #2563eb); }
.resizer-grip {
  width: 44px;
  height: 3px;
  border-radius: 2px;
  background: var(--dash-grid-border-accent, #cbd5e1);
}

/* 下半区 */
.wb-lower { flex: 1; display: flex; min-height: 0; }
.chart-pane {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--dash-metric-bg, #fff);
  border-right: 1px solid var(--dash-grid-divider, #edf2f7);
}
.ch-head {
  min-height: 40px;
  height: auto;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  row-gap: 6px;
  gap: 8px 9px;
  padding: 5px 14px;
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
  flex: none;
}
.ch-title { font-size: 12.5px; font-weight: 600; color: var(--dash-text-label, inherit); white-space: nowrap; }
.period-grp {
  display: flex;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  border-radius: 6px;
  overflow: hidden;
  flex: none;
}
.period-grp button {
  border: 0;
  background: var(--dash-metric-bg, #fff);
  padding: 3px 10px;
  font-size: 11.5px;
  color: var(--dash-text-sub, #475569);
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
}
.period-grp button.on { background: var(--dash-link, #2563eb); color: #fff; font-weight: 600; }
.inds { display: flex; gap: 8px 10px; font-size: 11.5px; color: var(--dash-text-sub, #475569); flex: none; flex-wrap: wrap; }
.inds label { display: inline-flex; align-items: center; gap: 3px; cursor: pointer; white-space: nowrap; }
.intraday-meta {
  display: inline-flex;
  gap: 8px;
  font-size: 11px;
  color: var(--dash-text-sub, #64748b);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.memo-head-btn {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border: 1px dashed var(--dash-grid-border-accent, #cbd5e1);
  background: var(--dash-box-bg, #f7f9fc);
  color: var(--dash-text-sub, #475569);
  border-radius: 12px;
  padding: 2px 9px;
  font-size: 11px;
  cursor: pointer;
}
.memo-head-btn:hover { color: var(--dash-link, #2563eb); border-color: var(--dash-link, #2563eb); }

.sp { flex: 1; }
.fact-notice {
  margin: 6px 14px 0;
  background: #fff7e8;
  border: 1px solid #f6dfb0;
  color: #8a5a11;
  border-radius: 5px;
  padding: 3px 10px;
  font-size: 11px;
  flex: none;
}
.chart-body { flex: 1; min-height: 0; position: relative; padding: 6px 10px; }
.echarts-box { width: 100%; height: 100%; }
.chart-empty-hint {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--dash-text-sub, #64748b);
  pointer-events: none;
}
.chip-overlay {
  position: absolute;
  right: 14px;
  top: 14px;
  bottom: 30px;
  width: 136px;
  background: var(--dash-box-bg, #fafbfd);
  border: 1px solid var(--dash-grid-border, #eef1f6);
  border-radius: 6px;
  padding: 6px;
  display: flex;
  flex-direction: column;
  pointer-events: none;
}
.chip-title { font-size: 10px; color: var(--dash-text-sub, #5a6678); text-align: center; margin-bottom: 4px; font-weight: 600; }
.chip-bars { flex: 1; display: flex; flex-direction: column; justify-content: space-between; overflow: hidden; }
.chip-row { display: flex; align-items: center; gap: 4px; font-size: 9px; }
.chip-p { width: 36px; text-align: right; color: var(--dash-text-sub, #93a0b4); font-variant-numeric: tabular-nums; }
.chip-track { flex: 1; height: 5px; background: var(--dash-grid-divider, #eef1f6); border-radius: 2px; overflow: hidden; }
.chip-fill { height: 100%; }
.chip-fill.profit { background: #e89a95; }
.chip-fill.trap { background: #7aa7e0; }
.chip-foot { font-size: 9px; color: var(--dash-text-sub, #93a0b4); text-align: center; margin-top: 4px; }

.ai-pane {
  width: 376px;
  flex: none;
  background: var(--dash-metric-bg, #fff);
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.ai-head {
  height: 38px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 14px;
  border-bottom: 1px solid var(--dash-grid-divider, #eef1f6);
  background: #f4f0fd;
  flex: none;
}
.ai-head b { font-size: 13px; color: #7048c4; }
.ai-head .src { font-size: 10px; color: var(--dash-text-sub, #93a0b4); }
.auto-ai-pill {
  border: 1px solid var(--dash-grid-border-accent, #cbd5e1);
  background: var(--dash-metric-bg, #fff);
  color: var(--dash-text-sub, #64748b);
  border-radius: 10px;
  padding: 2px 8px;
  font-size: 11px;
  cursor: pointer;
}
.auto-ai-pill.on {
  border-color: #7048c4;
  color: #7048c4;
  font-weight: 600;
}
.ai-body { flex: 1; overflow: auto; padding: 10px 14px 18px; color: var(--dash-text-sub, inherit); display: flex; flex-direction: column; gap: 9px; }
.vital-card {
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-box-bg, #f7f9fc);
  border-radius: 8px;
  padding: 8px 10px;
}
.vital-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}
.vital-title { font-size: 11.5px; font-weight: 700; color: var(--dash-text-label, #0f172a); }
.vital-sub { font-size: 10.5px; color: var(--dash-text-sub, #64748b); }
.vital-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 10px;
}
.vital-item { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.vk { font-size: 10px; color: var(--dash-text-sub, #64748b); }
.vv {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--dash-text-label, #0f172a);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}
.brief-headline {
  border: 1px solid #e7def8;
  background: #f7f4fd;
  border-radius: 8px;
  padding: 8px 10px;
}
.brief-head-meta { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
.logic-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  border-radius: 4px;
  padding: 2px 8px;
  background: rgba(112, 72, 196, 0.14);
  color: #7048c4;
}
.conf-txt { font-size: 10.5px; color: var(--dash-text-sub, #93a0b4); }
.one-line { font-size: 12px; color: var(--dash-text-label, #0f172a); line-height: 1.55; font-weight: 500; }
.brief-block {
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-metric-bg, #fff);
  border-radius: 8px;
  padding: 8px 10px;
}
.brief-block-title { font-size: 11.5px; font-weight: 700; color: var(--dash-text-label, #0f172a); margin-bottom: 5px; }
.brief-row { font-size: 11.5px; line-height: 1.55; color: var(--dash-text-sub, #475569); margin: 2px 0; }
.brief-catalyst { border-left: 3px solid var(--dash-link, #2563eb); }
.brief-risk { border-left: 3px solid #E08A1E; background: #fffbf5; }
.brief-list { margin: 2px 0 0 15px; padding: 0; font-size: 11.5px; line-height: 1.55; color: var(--dash-text-sub, #475569); }
.brief-list li { margin-bottom: 3px; }
.fals-block { padding: 7px 9px; background: #fff8f1; border-left: 2px solid #E08A1E; line-height: 1.55; color: #8a5a11; font-size: 11px; border-radius: 4px; }
.ai-stream-box {
  background: #faf7ff;
  border: 1px solid #e7def8;
  border-radius: 8px;
  padding: 12px;
}
.ai-stream-stage { font-size: 12px; color: #7048c4; font-weight: 600; margin-bottom: 8px; }
.ai-stream-hint { font-size: 11px; color: var(--dash-text-sub, #64748b); margin-top: 8px; }
.compliance-foot { font-size: 10px; color: var(--dash-text-sub, #93a0b4); border-top: 1px dashed var(--dash-grid-divider, #e2e8f0); padding-top: 6px; }
.empty-hint { font-size: 11.5px; color: var(--dash-text-sub, #64748b); }

.dlg-fld { margin-bottom: 14px; }
.dlg-fld > label { display: block; font-size: 12px; font-weight: 600; margin-bottom: 7px; }
.seg2 { display: flex; gap: 10px; }
.seg2 button {
  flex: 1;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-metric-bg, #fff);
  color: var(--dash-text-label, inherit);
  border-radius: 8px;
  padding: 9px;
  font-size: 13px;
  cursor: pointer;
}
.seg2 button.on {
  border-color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9, #e8f1fc);
  color: var(--dash-link, #2563eb);
  font-weight: 700;
}
.dlg-hint { font-size: 11px; color: var(--dash-text-sub, #64748b); margin-top: 6px; line-height: 1.5; }
.dlg-err { font-size: 11.5px; color: var(--color-rise, #D93025); margin-top: 6px; }
.search-opt { display: flex; justify-content: space-between; align-items: center; gap: 12px; font-size: 12.5px; }
.col-group { margin-bottom: 14px; }
.col-group-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--dash-text-sub, #475569);
  margin-bottom: 8px;
  padding-bottom: 4px;
  border-bottom: 1px dashed var(--dash-grid-divider, #e2e8f0);
}
.col-checks { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px 14px; }
.add-col-th {
  color: var(--dash-link, #2563eb) !important;
  cursor: pointer;
  font-weight: 700 !important;
  text-align: center !important;
  min-width: 72px;
}
.add-col-th:hover { opacity: 0.85; }
.add-col-td {
  text-align: center;
  color: var(--dash-text-sub, #94a3b8);
  cursor: pointer;
  letter-spacing: 2px;
}
.add-col-td:hover { color: var(--dash-link, #2563eb); }
.concepts-txt { font-size: 11.5px; color: var(--dash-text-sub, #64748b); }
.note-tags-wrap { display: flex; flex-wrap: wrap; gap: 7px; }
.note-tag-chip {
  border: 1px solid var(--dash-grid-border-accent, #cbd5e1);
  background: var(--dash-box-bg, #f7f9fc);
  color: var(--dash-text-label, #0f172a);
  border-radius: 12px;
  padding: 3px 10px;
  font-size: 11.5px;
  cursor: pointer;
}
.note-tag-chip:hover {
  border-color: var(--dash-link, #2563eb);
  color: var(--dash-link, #2563eb);
}

/* 科技风（暗色主题）局部微调 */
.wb-page.is-tech .chip.on {
  background: rgba(34, 211, 238, 0.14);
  border-color: rgba(34, 211, 238, 0.45);
  color: #22d3ee;
}
.wb-page.is-tech .period-grp button.on {
  background: rgba(34, 211, 238, 0.22);
  color: #22d3ee;
}
.wb-page.is-tech .pill.pos {
  background: rgba(0, 230, 118, 0.14);
  color: #00e676;
}
.wb-page.is-tech .pill.neg {
  background: rgba(255, 51, 88, 0.14);
  color: #ff6b81;
}
.wb-page.is-tech .fact-notice {
  background: rgba(224, 138, 30, 0.12);
  border-color: rgba(224, 138, 30, 0.32);
  color: #fbbf24;
}
.wb-page.is-tech .ai-head {
  background: linear-gradient(90deg, rgba(112, 72, 196, 0.25), rgba(34, 211, 238, 0.1));
}
.wb-page.is-tech .ai-head b {
  color: #c4b5fd;
}
.wb-page.is-tech .auto-ai-pill.on {
  border-color: #a78bfa;
  color: #c4b5fd;
}
.wb-page.is-tech .brief-headline,
.wb-page.is-tech .ai-stream-box {
  background: rgba(139, 92, 246, 0.1);
  border-color: rgba(139, 92, 246, 0.3);
}
.wb-page.is-tech .logic-badge {
  background: rgba(167, 139, 250, 0.18);
  color: #c4b5fd;
}
.wb-page.is-tech .brief-risk,
.wb-page.is-tech .fals-block {
  background: rgba(224, 138, 30, 0.12);
  color: #fbbf24;
}
.wb-page.is-tech .ai-stream-stage {
  color: #c4b5fd;
}

@media (max-width: 1180px) {
  .wb-page {
    height: auto;
    min-height: calc(100vh - 90px);
    overflow: visible;
  }
  .wb-top,
  .wb-bar {
    padding: 6px 12px;
  }
  .kbd-tip {
    display: none;
  }
  .wb-search-input {
    flex: 1 1 180px;
    width: auto;
    max-width: 240px;
  }
  .wb-upper {
    flex-direction: column;
    height: auto !important;
  }
  .grid-scroll {
    max-height: 380px;
    overflow: auto;
  }
  .news-pane {
    width: 100%;
    border-left: 0;
    border-top: 1px solid var(--dash-grid-divider, #edf2f7);
    max-height: 280px;
  }
  .wb-resizer {
    display: none;
  }
  .wb-lower {
    flex-direction: column;
    flex: none;
  }
  .chart-pane {
    border-right: 0;
    border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
    min-height: 380px;
  }
  .chart-body {
    min-height: 320px;
  }
  .ai-pane {
    width: 100%;
    min-height: 260px;
  }
}

@media (max-width: 960px) {
  .col-name {
    min-width: 96px;
  }
  .wb-table thead th.sticky-right,
  .wb-table tbody td.sticky-right {
    position: static;
    box-shadow: none;
  }
}
</style>
