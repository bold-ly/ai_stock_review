<template>
  <div class="wb-page" :class="{ 'is-tech': isTechTheme }">
    <!-- 顶栏：左=持仓 / 机会池，右=容量统计 / 指标设置 / 刷新 -->
    <div class="wb-top">
      <div class="pool-tabs" role="tablist">
        <button
          :class="{ on: activePool === 'hold' }"
          data-pool="hold"
          @click="switchPool('hold')"
        >
          持仓
        </button>
        <button
          :class="{ on: activePool === 'chance' }"
          data-pool="chance"
          @click="switchPool('chance')"
        >
          机会池
        </button>
      </div>
      <div class="bar-spacer" />
      <div class="wb-top-actions">
        <span class="mini-stat">
          持仓 {{ counts.hold }} / {{ counts.holdCap }} · 机会池 {{ counts.chance }} / {{ counts.chanceCap }}
        </span>
        <el-button size="small" @click="colsVisible = true">指标设置</el-button>
        <el-button size="small" :loading="listLoading" @click="loadWatchlist">刷新</el-button>
      </div>
    </div>

    <!-- 子栏：左=视图胶囊 + 筛选，右=搜索 + 添加自选 -->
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
        <button :class="['chip', { on: filterMode === 'all' }]" @click="filterMode = 'all'">
          全部
        </button>
        <button :class="['chip', { on: filterMode === 'same' }]" @click="filterMode = 'same'">
          同板块
        </button>
      </div>
      <div class="bar-spacer" />
      <el-input
        v-model="searchKw"
        placeholder="搜索代码 / 名称 / 题材"
        clearable
        size="small"
        style="width: 220px"
        @keydown.esc="searchKw = ''"
      />
      <el-button type="primary" size="small" @click="openAddModal">+ 添加自选</el-button>
    </div>

    <!-- 上半区：左=10列行情表，右=资料四Tab -->
    <div class="wb-upper">
      <div class="grid-pane" v-loading="listLoading">
        <div class="grid-scroll">
          <table class="wb-table">
            <thead>
              <tr>
                <th
                  v-for="col in visibleColumns"
                  :key="col.key"
                  :class="{ num: col.num }"
                  @click="toggleSort(col.key)"
                >
                  {{ col.label }}
                  <span v-if="sortKey === col.key" class="sort-ar">{{ sortAsc ? '▲' : '▼' }}</span>
                </th>
                <th style="width: 110px">操作</th>
                <th class="add-col-th" @click="colsVisible = true" title="点击增删列表指标">+ 增加指标</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in displayedRows"
                :key="row.code"
                :class="{ sel: row.code === selectedCode }"
                @click="selectRow(row.code)"
              >
                <td v-for="col in visibleColumns" :key="col.key" :class="{ num: col.num }">
                  <template v-if="col.key === 'code'">
                    <span class="mono">{{ row.code }}</span>
                  </template>
                  <template v-else-if="col.key === 'name'">
                    <span class="nm">{{ row.name }}</span>
                  </template>
                  <template v-else-if="col.key === 'sector'">
                    <span class="tag">{{ row.sector }}</span>
                  </template>
                  <template v-else-if="col.key === 'concepts'">
                    <span class="concepts-txt">{{ (row.concepts || []).join(' / ') || '--' }}</span>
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
                <td @click.stop>
                  <el-button link type="primary" size="small" @click="movePool(row)">
                    {{ activePool === 'hold' ? '转机会' : '转持仓' }}
                  </el-button>
                  <el-button link type="danger" size="small" @click="removeRow(row)">移出</el-button>
                </td>
                <td class="add-col-td" @click.stop="colsVisible = true" title="增加指标">···</td>
              </tr>
              <tr v-if="!displayedRows.length">
                <td :colspan="visibleColumns.length + 2" class="empty-td">
                  暂无匹配标的 · 可调整筛选或点击「+ 添加自选」导入代码
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 资料四 Tab -->
      <div class="news-pane">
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

    <!-- 下半区：左=走势事实图，右=八维AI诊断 -->
    <div class="wb-lower">
      <div class="chart-pane">
        <div class="ch-head">
          <span class="ch-title">
            走势事实 · {{ selectedRow ? `${selectedRow.name} ${selectedRow.code}` : '请选择标的' }}
          </span>
          <div class="period-grp">
            <button
              v-for="p in [{ k: 'day', l: '日' }, { k: 'week', l: '周' }, { k: 'month', l: '月' }]"
              :key="p.k"
              :class="{ on: chartPeriod === p.k }"
              @click="switchPeriod(p.k)"
            >
              {{ p.l }}
            </button>
          </div>
          <div class="inds">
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
          <div class="sp" />
          <span class="mini-note">联动仅展示事实，不含买卖点</span>
        </div>
        <div class="fact-notice">
          仅展示价格、均线、量能与筹码等事实；不做买卖点标注、不给技术指标结论、不出操作建议。指标开关只控制“看什么”，不改变任何结论。
        </div>
        <div class="chart-body" v-loading="chartLoading">
          <div ref="chartRef" class="echarts-box" />
          <div v-if="inds.chip && factData?.chips?.bins?.length" class="chip-overlay">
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

      <!-- 八维 AI 分析 -->
      <div class="ai-pane">
        <div class="ai-head">
          <b>AI 分析</b>
          <span class="src">KB-AI-Diagnosis v1.0</span>
          <div class="sp" />
          <el-button
            size="small"
            type="primary"
            plain
            :loading="aiLoading"
            :disabled="!selectedCode"
            @click="handleGenerateAI"
          >
            {{ aiReport ? '重新诊断' : '生成诊断' }}
          </el-button>
        </div>
        <div class="ai-body">
          <div class="ai-disc">
            AI 生成 · 研究辅助 · 不构成投资建议
            <span v-if="aiMeta.generatedAt"> · {{ aiMeta.generatedAt }}{{ aiMeta.fromCache ? '（缓存）' : '' }}</span>
          </div>

          <div v-if="aiLoading" class="ai-stream-box">
            <div class="ai-stream-stage">{{ aiProgress.stage }}</div>
            <el-progress :percentage="aiProgress.percent" :stroke-width="6" status="success" />
            <div class="ai-stream-dims">
              <span
                v-for="d in ['D1','D2','D3','D4','D5','D6','D7','D8']"
                :key="d"
                :class="['dim-chip', { done: aiProgress.dims.includes(d) }]"
              >
                {{ d }}
              </span>
            </div>
          </div>

          <template v-else-if="aiDegradedMsg">
            <div class="fals-block">{{ aiDegradedMsg }}</div>
          </template>

          <template v-else-if="aiReport">
            <div class="score-row">
              <div class="score-circle" :style="{ borderColor: scoreColor(aiReport.overall?.weighted_score) }">
                <b>{{ aiReport.overall?.weighted_score ?? '—' }}</b>
                <span>综合评分</span>
              </div>
              <div class="score-txt">
                <span class="logic-badge">{{ aiReport.overall?.logic_status || '综合定位' }}</span>
                <span class="conf-txt">
                  置信度 {{ aiReport.overall?.confidence === 'high' ? '高' : aiReport.overall?.confidence === 'low' ? '低' : '中' }}
                </span>
                <div class="one-line">{{ aiReport.overall?.one_line_summary }}</div>
              </div>
            </div>

            <div class="radar-box">
              <div ref="radarRef" class="radar-echarts" />
              <div class="radar-legend">
                <b style="color: #7048c4">八维诊断</b><br />
                事实 / 推断严格分离<br />
                每条推断附可证伪条件<br />
                数据不足不评分（显示 —）<br />
                不给买卖指令与目标价
              </div>
            </div>

            <div
              v-for="(dim, idx) in aiReport.dimensions || []"
              :key="dim.id || idx"
              class="dim-card"
            >
              <div class="dim-h" @click="toggleDim(dim.id || idx)">
                <span class="dim-id">{{ dim.id }}</span>
                <span class="dim-nm">{{ dim.name }}</span>
                <div class="dim-bar">
                  <i :style="{ width: `${dim.score ?? 0}%` }" />
                </div>
                <span class="dim-sc" :style="{ color: scoreColor(dim.score) }">
                  {{ dim.score === null || dim.score === undefined ? '—' : dim.score }}
                </span>
                <span class="dim-arw">{{ openDims[dim.id || idx] ? '▴' : '▾' }}</span>
              </div>
              <div v-if="openDims[dim.id || idx]" class="dim-b">
                <div v-if="dim.score === null || dim.score === undefined" class="na-txt">
                  {{ dim.note || '数据不足，本维度不评分' }}
                </div>
                <template v-else>
                  <div v-for="(ev, eIdx) in dim.evidence || []" :key="eIdx" class="ev-row">
                    <span class="fact-tag">事实</span>
                    <span>{{ ev.fact }} <i class="ev-meta">· {{ ev.as_of }} · {{ ev.source }}</i></span>
                  </div>
                  <div v-if="dim.inference" class="inf-block">{{ dim.inference }}</div>
                  <div v-if="dim.falsifier" class="fals-block">可证伪：{{ dim.falsifier }}</div>
                </template>
              </div>
            </div>

            <div v-if="aiReport.decision_mapping" class="map-box">
              <h4>综合定位与观察要点（{{ activePool === 'hold' ? '持仓视角' : '机会池视角' }}）</h4>
              <div class="map-row"><b>主线与热度：</b>{{ aiReport.decision_mapping.theme_fit || aiReport.decision_mapping.thesis_check || '—' }}</div>
              <div class="map-row"><b>位置与筹码：</b>{{ aiReport.decision_mapping.position_chips || '—' }}</div>
              <div class="map-row"><b>资金与风险：</b>{{ aiReport.decision_mapping.capital_risk || aiReport.decision_mapping.position_facts || '—' }}</div>
              <template v-if="(aiReport.decision_mapping.watch_points || aiReport.decision_mapping.monitor_points || []).length">
                <div class="map-row"><b>后续观察要点：</b></div>
                <ul class="watch-list">
                  <li v-for="(wp, wIdx) in (aiReport.decision_mapping.watch_points || aiReport.decision_mapping.monitor_points)" :key="wIdx">
                    {{ wp }}
                  </li>
                </ul>
              </template>
            </div>

            <div class="compliance-foot">
              输出契约：no_trade_instruction=true · no_price_target=true · fact_inference_separated=true<br />
              该报告只提高认知，不改变「今日不必操作」的默认结论。
            </div>
          </template>

          <div v-else class="empty-hint" style="padding: 24px 0; text-align: center">
            点击右上角「生成诊断」，基于客观数据快照输出八维结构化分析。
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
          <el-checkbox v-for="col in grp.cols" :key="col.key" v-model="col.on" @change="activePreset = 'custom'">
            {{ col.label }}
          </el-checkbox>
        </div>
      </div>
      <div class="dlg-hint">列设置会自动保存至本地浏览器，仅控制「看什么」，不改变诊断结论。</div>
      <template #footer>
        <el-button @click="applyViewPreset('default')">恢复默认</el-button>
        <el-button @click="applyViewPreset('all')">全选</el-button>
        <el-button type="primary" @click="colsVisible = false">完成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, reactive, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import { useRefreshStore } from '@/stores/refresh'
import {
  getWatchlist,
  searchWatchlistStocks,
  batchAddWatchlist,
  removeWatchlist,
  updateWatchlistGroup,
  getStockKlineFacts,
  getStockMaterials,
  streamStockAiDiagnosisV2,
} from '@/api/watchlist'

const { currentTheme } = useTheme()
const isTechTheme = computed(() => currentTheme.value === 'tech')
const refreshStore = useRefreshStore()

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

const listLoading = ref(false)
const rawItems = ref([])
const counts = ref({ hold: 0, holdCap: 20, chance: 0, chanceCap: 10 })

const COLS_STORAGE_KEY = 'watchlist_visible_columns_v1'
const DEFAULT_COL_KEYS = [
  'code', 'name', 'sector', 'price', 'chgAmt', 'changePct',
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
    keys: ['code', 'name', 'sector', 'concepts', 'price', 'changePct', 'mainNetInflow', 'pe', 'pb', 'totalMvYi', 'floatMvYi', 'turnoverRate', 'amplitude']
  },
  { key: 'all', label: '全量指标', keys: null },
]
const activePreset = ref('default')

const allColumns = reactive([
  { key: 'code', label: '代码', on: true, num: false, group: 'base' },
  { key: 'name', label: '名称', on: true, num: false, group: 'base' },
  { key: 'sector', label: '所属行业', on: true, num: false, group: 'base' },
  { key: 'concepts', label: '所属概念', on: false, num: false, group: 'base' },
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

// 从 localStorage 恢复列配置
try {
  const saved = localStorage.getItem(COLS_STORAGE_KEY)
  if (saved) {
    const savedKeys = JSON.parse(saved)
    if (Array.isArray(savedKeys) && savedKeys.length > 0) {
      const set = new Set(savedKeys)
      allColumns.forEach(c => { c.on = set.has(c.key) })
      activePreset.value = 'custom'
    }
  }
} catch (_) {}

watch(
  () => allColumns.map(c => (c.on ? c.key : '')).filter(Boolean),
  (keys) => {
    try {
      localStorage.setItem(COLS_STORAGE_KEY, JSON.stringify(keys))
    } catch (_) {}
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
  allColumns.forEach(c => { c.on = set.has(c.key) })
}

const columnGroups = computed(() => [
  { key: 'base', label: '基础与板块', cols: allColumns.filter(c => c.group === 'base') },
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
const colsVisible = ref(false)

const selectedRow = computed(() => rawItems.value.find(r => r.code === selectedCode.value) || null)

const displayedRows = computed(() => {
  const kw = searchKw.value.trim().toLowerCase()
  const base = rawItems.value
  const targetSector = selectedRow.value?.sector || base[0]?.sector || ''
  const filtered = base.filter((r) => {
    if (filterMode.value === 'same' && targetSector && r.sector !== targetSector) return false
    if (kw) {
      const hay = [r.code, r.name, r.sector, ...(r.concepts || [])].join(' ').toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })
  if (!sortKey.value) return filtered
  return [...filtered].sort((a, b) => {
    const rawA = a[sortKey.value]
    const rawB = b[sortKey.value]
    const va = sortKey.value === 'nowVolume' && typeof rawA === 'number' ? Math.abs(rawA) : rawA
    const vb = sortKey.value === 'nowVolume' && typeof rawB === 'number' ? Math.abs(rawB) : rawB
    if (typeof va === 'number' && typeof vb === 'number') {
      return (va - vb) * (sortAsc.value ? 1 : -1)
    }
    return String(va || '').localeCompare(String(vb || ''), 'zh') * (sortAsc.value ? 1 : -1)
  })
})

function formatHand(v) {
  const n = Number(v || 0)
  if (!n) return '--'
  return n >= 10000 ? `${(n / 10000).toFixed(1)}万` : String(Math.round(n))
}

function toggleSort(key) {
  if (sortKey.value === key) {
    sortAsc.value = !sortAsc.value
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
      const stillValid = rawItems.value.some(r => r.code === selectedCode.value)
      if (!stillValid) {
        selectedCode.value = rawItems.value[0]?.code || ''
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

async function loadMaterials() {
  if (!selectedCode.value) {
    materialItems.value = []
    materialsError.value = ''
    return
  }
  materialsLoading.value = true
  materialsError.value = ''
  try {
    const res = await getStockMaterials(selectedCode.value, activeMaterialTab.value)
    if (res && res.success) {
      materialItems.value = res.data?.items || []
    } else {
      materialItems.value = []
      materialsError.value = res?.message || '获取资料失败，请稍后重试'
    }
  } catch (e) {
    materialItems.value = []
    materialsError.value = e?.response?.data?.message || e?.message || '获取资料失败（接口异常）'
  } finally {
    materialsLoading.value = false
  }
}

function switchMaterialTab(key) {
  activeMaterialTab.value = key
  loadMaterials()
}

// ── 走势事实图表（ECharts）────────────────────────────────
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

async function loadChartFacts() {
  if (!selectedCode.value) {
    factData.value = null
    if (chartInstance) chartInstance.clear()
    return
  }
  chartLoading.value = true
  try {
    const res = await getStockKlineFacts(selectedCode.value, chartPeriod.value)
    factData.value = res?.data || null
    await nextTick()
    renderFactChart()
  } catch {
    factData.value = null
  } finally {
    chartLoading.value = false
  }
}

function switchPeriod(p) {
  chartPeriod.value = p
  loadChartFacts()
}

function renderFactChart() {
  if (!chartRef.value || !factData.value?.bars?.length) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  const bars = factData.value.bars
  const ind = factData.value.indicators || {}
  const dates = bars.map(b => b.date)
  const kData = bars.map(b => [b.open, b.close, b.low, b.high])
  const volData = bars.map((b, idx) => ({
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
  const axisLineColor = tech ? 'rgba(148, 163, 184, 0.14)' : '#e3e8f0'
  const splitLineColor = tech ? 'rgba(148, 163, 184, 0.06)' : '#eef1f6'
  const labelColor = tech ? '#94a3b8' : '#93a0b4'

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
      { name: 'MA5', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma5 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#1f6fd0' } },
      { name: 'MA10', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma10 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#e08a1e' } },
      { name: 'MA20', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: ind.ma20 || [], smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#7048c4' } },
    )
  }

  activeSubs.forEach((subKey, idx) => {
    const gIdx = idx + 1
    if (subKey === 'macd') {
      series.push(
        { name: 'MACD', type: 'bar', xAxisIndex: gIdx, yAxisIndex: gIdx, data: (ind.macd?.hist || []).map(v => ({ value: v, itemStyle: { color: v >= 0 ? '#D93025' : '#0F9960' } })) },
        { name: 'DIF', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.macd?.dif || [], showSymbol: false, lineStyle: { width: 1, color: '#1f6fd0' } },
        { name: 'DEA', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.macd?.dea || [], showSymbol: false, lineStyle: { width: 1, color: '#e08a1e' } },
      )
    } else if (subKey === 'kdj') {
      series.push(
        { name: 'K', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.k || [], showSymbol: false, lineStyle: { width: 1, color: '#e08a1e' } },
        { name: 'D', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.d || [], showSymbol: false, lineStyle: { width: 1, color: '#7048c4' } },
        { name: 'J', type: 'line', xAxisIndex: gIdx, yAxisIndex: gIdx, data: ind.kdj?.j || [], showSymbol: false, lineStyle: { width: 1, color: '#1f6fd0' } },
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
      borderColor: tech ? 'rgba(56, 189, 248, 0.25)' : '#e3e8f0',
      textStyle: { color: tech ? '#f1f5f9' : '#303133', fontSize: 12 },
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
        borderColor: tech ? 'rgba(56, 189, 248, 0.2)' : '#e3e8f0',
        backgroundColor: tech ? 'rgba(13, 19, 36, 0.7)' : 'rgba(247, 249, 252, 0.8)',
        fillerColor: tech ? 'rgba(0, 240, 255, 0.16)' : 'rgba(31, 111, 208, 0.14)',
        textStyle: { color: labelColor },
      },
    ],
    grid: grids,
    xAxis: xAxes,
    yAxis: yAxes,
    series,
  }, true)
}

// ── 八维 AI 诊断 ──────────────────────────────────────────
const aiLoading = ref(false)
const aiReport = ref(null)
const aiMeta = ref({ generatedAt: '', fromCache: false })
const aiDegradedMsg = ref('')
const aiProgress = reactive({ stage: '准备连接诊断引擎...', percent: 5, dims: [] })
const openDims = reactive({})
const radarRef = ref(null)
let radarInstance = null
let aiAbortController = null

function abortAiStreamV2() {
  if (aiAbortController) {
    aiAbortController.abort()
    aiAbortController = null
  }
  aiLoading.value = false
}

function scoreColor(sc) {
  if (sc === null || sc === undefined) return '#93a0b4'
  if (sc >= 70) return '#0F9960'
  if (sc >= 50) return '#E08A1E'
  return '#D93025'
}

function toggleDim(id) {
  openDims[id] = !openDims[id]
}

async function handleGenerateAI() {
  if (!selectedCode.value) return
  abortAiStreamV2()
  aiLoading.value = true
  aiDegradedMsg.value = ''
  aiReport.value = null
  aiProgress.stage = '正在连接八维诊断引擎...'
  aiProgress.percent = 8
  aiProgress.dims = []

  const controller = new AbortController()
  aiAbortController = controller
  let streamErr = ''

  try {
    await streamStockAiDiagnosisV2(selectedCode.value, activePool.value, {
      signal: controller.signal,
      onProgress: (evt) => {
        if (evt.stage) aiProgress.stage = evt.stage
        if (typeof evt.percent === 'number') aiProgress.percent = evt.percent
        if (evt.dim && !aiProgress.dims.includes(evt.dim)) {
          aiProgress.dims.push(evt.dim)
        }
      },
      onDone: async (evt) => {
        if (evt.report) {
          aiReport.value = evt.report
          aiMeta.value = { generatedAt: evt.generatedAt || '', fromCache: !!evt.fromCache }
          aiLoading.value = false
          await nextTick()
          renderRadarChart()
        }
      },
      onError: (msg) => {
        streamErr = msg
      },
    })
    if (streamErr) {
      aiReport.value = null
      aiDegradedMsg.value = streamErr
    }
  } catch (e) {
    if (e?.name !== 'AbortError') {
      aiReport.value = null
      aiDegradedMsg.value = e?.message || '诊断暂不可用'
    }
  } finally {
    if (aiAbortController === controller) {
      aiAbortController = null
    }
    aiLoading.value = false
  }
}

function renderRadarChart() {
  if (!radarRef.value || !aiReport.value?.dimensions?.length) return
  if (!radarInstance) {
    radarInstance = echarts.init(radarRef.value)
  }
  const tech = isTechTheme.value
  const dims = aiReport.value.dimensions
  radarInstance.setOption({
    radar: {
      indicator: dims.map(d => ({ name: d.id, max: 100 })),
      radius: '64%',
      axisName: { fontSize: 10, color: tech ? '#cbd5e1' : '#5a6678' },
      splitLine: { lineStyle: { color: tech ? 'rgba(56, 189, 248, 0.18)' : '#e3e8f0' } },
      axisLine: { lineStyle: { color: tech ? 'rgba(56, 189, 248, 0.18)' : '#e3e8f0' } },
      splitArea: { areaStyle: { color: tech ? ['rgba(13, 19, 36, 0.35)', 'rgba(22, 32, 58, 0.35)'] : ['#fff', '#fafbfd'] } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: dims.map(d => (d.score === null || d.score === undefined ? 0 : d.score)),
        areaStyle: { color: tech ? 'rgba(0, 240, 255, 0.18)' : 'rgba(112,72,196,0.22)' },
        lineStyle: { color: tech ? '#00f0ff' : '#7048c4', width: 1.5 },
        itemStyle: { color: tech ? '#00f0ff' : '#7048c4' },
      }],
    }],
  }, true)
}

watch(currentTheme, () => {
  nextTick(() => {
    renderFactChart()
    renderRadarChart()
  })
})

watch(selectedCode, (code) => {
  abortAiStreamV2()
  aiReport.value = null
  aiDegradedMsg.value = ''
  aiMeta.value = { generatedAt: '', fromCache: false }
  if (code) {
    loadMaterials()
    loadChartFacts()
  } else {
    materialItems.value = []
    factData.value = null
  }
})

function handleResize() {
  if (chartInstance) chartInstance.resize()
  if (radarInstance) radarInstance.resize()
}

onMounted(() => {
  loadWatchlist()
  refreshStore.registerPage('Watchlist', (silent) => loadWatchlist({ silent: !!silent }))
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  refreshStore.unregisterPage('Watchlist')
  abortAiStreamV2()
  window.removeEventListener('resize', handleResize)
  if (chartInstance) chartInstance.dispose()
  if (radarInstance) radarInstance.dispose()
})
</script>

<style scoped>
.wb-page {
  height: calc(100vh - 94px);
  display: flex;
  flex-direction: column;
  background: var(--page-bg-color, var(--el-bg-color-page, #f4f6fa));
  color: var(--text-color-primary, #1f2937);
  overflow: hidden;
}
.wb-top {
  height: 46px;
  background: var(--surface-bg-color, var(--el-bg-color, #fff));
  border-bottom: 1px solid var(--border-color-base, var(--el-border-color-light, #e3e8f0));
  display: flex;
  align-items: stretch;
  padding: 0 18px;
  flex: none;
}
.pool-tabs {
  display: flex;
  gap: 4px;
}
.pool-tabs button {
  position: relative;
  border: 0;
  background: transparent;
  padding: 0 22px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-color-secondary, #93a0b4);
  cursor: pointer;
}
.pool-tabs button:after {
  content: '';
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 0;
  height: 2px;
  background: transparent;
}
.pool-tabs button.on[data-pool='hold'] { color: var(--el-color-primary, #2f9fe0); }
.pool-tabs button.on[data-pool='hold']:after { background: var(--el-color-primary, #2f9fe0); }
.pool-tabs button.on[data-pool='chance'] { color: var(--color-rise, #e03131); }
.pool-tabs button.on[data-pool='chance']:after { background: var(--color-rise, #e03131); }

.wb-bar {
  height: 44px;
  background: var(--surface-bg-color, var(--el-bg-color, #fff));
  border-bottom: 1px solid var(--border-color-base, var(--el-border-color-light, #e3e8f0));
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  flex: none;
}
.chips { display: flex; gap: 6px; }
.chip {
  border: 1px solid var(--border-color-base, #e3e8f0);
  background: var(--surface-bg-color, #fff);
  border-radius: 14px;
  padding: 4px 12px;
  font-size: 12px;
  color: var(--text-color-regular, #5a6678);
  cursor: pointer;
}
.chip.on { background: #e8f1fc; border-color: #b8d4f4; color: #1f6fd0; font-weight: 600; }
.bar-spacer { flex: 1; }
.mini-stat { font-size: 12px; color: var(--text-color-secondary, #93a0b4); }

.wb-upper {
  height: 31vh;
  min-height: 210px;
  max-height: 300px;
  display: flex;
  border-bottom: 1px solid var(--border-color-base, var(--el-border-color-light, #e3e8f0));
  background: var(--surface-bg-color, var(--el-bg-color, #fff));
  flex: none;
}
.grid-pane { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.grid-scroll { flex: 1; overflow: auto; }
.wb-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 12.5px; }
.wb-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--surface-muted-bg, #f3f6fa);
  color: var(--text-color-regular, #5a6678);
  font-weight: 600;
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-color-base, #e3e8f0);
  white-space: nowrap;
  cursor: pointer;
}
.wb-table th.num, .wb-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
.wb-table tbody td {
  padding: 7px 10px;
  border-bottom: 1px solid var(--border-color-lighter, #eef1f6);
  white-space: nowrap;
  color: var(--text-color-primary, inherit);
}
.wb-table tbody tr { cursor: pointer; background: transparent; }
.wb-table tbody tr:hover { background: var(--el-fill-color-light, #f7faff); }
.wb-table tbody tr.sel { background: #eef4fd; }
.mono { font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; color: var(--text-color-regular, #5a6678); }
.nm { font-weight: 600; color: var(--text-color-primary, inherit); }
.tag { display: inline-block; border: 1px solid #cddcf2; background: #f0f6ff; color: #2b68b8; border-radius: 4px; padding: 1px 6px; font-size: 11px; }
.up { color: var(--color-rise, #D93025); font-weight: 600; }
.down { color: var(--color-fall, #0F9960); font-weight: 600; }
.evt { font-size: 11.5px; }
.evt.r { color: var(--color-rise, #D93025); }
.evt.w { color: #E08A1E; }
.evt.g { color: var(--text-color-secondary, #93a0b4); }
.empty-td { text-align: center; padding: 28px !important; color: var(--text-color-secondary, #93a0b4); }

.news-pane {
  width: 390px;
  flex: none;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--border-color-base, #e3e8f0);
  background: var(--surface-bg-color, #fff);
}
.side-tabs {
  height: 36px;
  display: flex;
  border-bottom: 1px solid var(--border-color-base, #e3e8f0);
  background: var(--surface-muted-bg, #fafbfd);
  flex: none;
}
.side-tabs button {
  flex: 1;
  border: 0;
  background: transparent;
  font-size: 12px;
  color: var(--text-color-regular, #5a6678);
  border-bottom: 2px solid transparent;
  cursor: pointer;
}
.side-tabs button.on {
  color: var(--el-color-primary, #1f6fd0);
  border-bottom-color: var(--el-color-primary, #1f6fd0);
  background: var(--surface-bg-color, #fff);
  font-weight: 600;
}
.side-news { flex: 1; overflow: auto; padding: 8px 12px; }
.news-item { border-bottom: 1px dashed var(--border-color-light, #e3e8f0); padding: 6px 0; }
.news-item:last-child { border: 0; }
.news-item .t { font-size: 12px; font-weight: 600; line-height: 1.45; color: var(--text-color-primary, inherit); }
.news-item .m { font-size: 11px; color: var(--text-color-secondary, #93a0b4); margin-top: 2px; }
.news-link { color: inherit; text-decoration: none; }
.news-link:hover { color: var(--el-color-primary, #1f6fd0); text-decoration: underline; }
.pill { display: inline-block; font-size: 10px; border-radius: 3px; padding: 0 5px; margin-right: 5px; }
.pill.pos { background: #eaf7f0; color: #0b7a4b; }
.pill.neg { background: #fff0ee; color: #b42318; }
.pill.neu { background: #eef1f6; color: #5a6678; }

.wb-lower { flex: 1; display: flex; min-height: 0; }
.chart-pane {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--surface-bg-color, #fff);
  border-right: 1px solid var(--border-color-base, #e3e8f0);
}
.ch-head {
  height: 40px;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0 14px;
  border-bottom: 1px solid var(--border-color-light, #eef1f6);
  flex: none;
}
.ch-title { font-size: 12.5px; font-weight: 600; color: var(--text-color-primary, inherit); }
.period-grp { display: flex; border: 1px solid var(--border-color-base, #e3e8f0); border-radius: 6px; overflow: hidden; }
.period-grp button {
  border: 0;
  background: var(--surface-bg-color, #fff);
  padding: 3px 10px;
  font-size: 11.5px;
  color: var(--text-color-regular, #5a6678);
  cursor: pointer;
}
.period-grp button.on { background: var(--el-color-primary, #1f6fd0); color: #fff; font-weight: 600; }
.inds { display: flex; gap: 10px; font-size: 11.5px; color: var(--text-color-regular, #5a6678); }
.inds label { display: inline-flex; align-items: center; gap: 3px; cursor: pointer; }
.sp { flex: 1; }
.mini-note { font-size: 11px; color: var(--text-color-secondary, #93a0b4); }
.fact-notice {
  margin: 6px 14px 0;
  background: #fff7e8;
  border: 1px solid #f6dfb0;
  color: #8a5a11;
  border-radius: 5px;
  padding: 4px 10px;
  font-size: 11px;
  flex: none;
}
.chart-body { flex: 1; min-height: 0; position: relative; padding: 6px 10px; }
.echarts-box { width: 100%; height: 100%; }
.chip-overlay {
  position: absolute;
  right: 14px;
  top: 14px;
  bottom: 30px;
  width: 136px;
  background: var(--surface-muted-bg, #fafbfd);
  border: 1px solid var(--border-color-light, #eef1f6);
  border-radius: 6px;
  padding: 6px;
  display: flex;
  flex-direction: column;
  pointer-events: none;
}
.chip-title { font-size: 10px; color: var(--text-color-regular, #5a6678); text-align: center; margin-bottom: 4px; font-weight: 600; }
.chip-bars { flex: 1; display: flex; flex-direction: column; justify-content: space-between; overflow: hidden; }
.chip-row { display: flex; align-items: center; gap: 4px; font-size: 9px; }
.chip-p { width: 36px; text-align: right; color: var(--text-color-secondary, #93a0b4); }
.chip-track { flex: 1; height: 5px; background: var(--border-color-lighter, #eef1f6); border-radius: 2px; overflow: hidden; }
.chip-fill { height: 100%; }
.chip-fill.profit { background: #e89a95; }
.chip-fill.trap { background: #7aa7e0; }
.chip-foot { font-size: 9px; color: var(--text-color-secondary, #93a0b4); text-align: center; margin-top: 4px; }

.ai-pane {
  width: 390px;
  flex: none;
  background: var(--surface-bg-color, #fff);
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
  border-bottom: 1px solid var(--border-color-light, #eef1f6);
  background: #f4f0fd;
  flex: none;
}
.ai-head b { font-size: 13px; color: #7048c4; }
.ai-head .src { font-size: 10px; color: var(--text-color-secondary, #93a0b4); }
.ai-body { flex: 1; overflow: auto; padding: 10px 14px 20px; color: var(--text-color-regular, inherit); }
.ai-disc {
  font-size: 10px;
  color: #8a72b8;
  background: #f7f4fd;
  border: 1px solid #e7def8;
  border-radius: 5px;
  padding: 4px 8px;
  margin-bottom: 10px;
}
.score-row { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.score-circle {
  width: 68px;
  height: 68px;
  border-radius: 50%;
  border: 6px solid #7048c4;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: none;
}
.score-circle b { font-size: 18px; line-height: 1; color: var(--text-color-primary, inherit); }
.score-circle span { font-size: 9px; color: var(--text-color-secondary, #93a0b4); margin-top: 2px; }
.score-txt { flex: 1; min-width: 0; }
.logic-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  border-radius: 4px;
  padding: 2px 8px;
  background: var(--surface-muted-bg, #eef1f6);
  color: var(--text-color-regular, #5a6678);
}
.conf-txt { font-size: 10.5px; color: var(--text-color-secondary, #93a0b4); margin-left: 6px; }
.one-line { font-size: 11.5px; color: var(--text-color-regular, #5a6678); line-height: 1.55; margin-top: 5px; }
.radar-box {
  display: flex;
  gap: 8px;
  align-items: center;
  background: var(--surface-muted-bg, #fafbfd);
  border: 1px solid var(--border-color-light, #eef1f6);
  border-radius: 8px;
  padding: 6px 8px;
  margin-bottom: 10px;
}
.radar-echarts { width: 155px; height: 132px; flex: none; }
.radar-legend { font-size: 10.5px; color: var(--text-color-regular, #5a6678); line-height: 1.65; }
.dim-card { border: 1px solid var(--border-color-light, #eef1f6); border-radius: 8px; margin-bottom: 6px; overflow: hidden; }
.dim-h { display: flex; align-items: center; gap: 7px; padding: 6px 9px; cursor: pointer; }
.dim-h:hover { background: var(--surface-muted-bg, #fafbfd); }
.dim-id { font-size: 10px; font-weight: 700; color: #fff; background: #7048c4; border-radius: 4px; padding: 1px 5px; }
.dim-nm { font-size: 11.5px; font-weight: 600; flex: 1; color: var(--text-color-primary, inherit); }
.dim-bar { width: 52px; height: 5px; background: var(--border-color-lighter, #eceff4); border-radius: 4px; overflow: hidden; }
.dim-bar i { display: block; height: 100%; background: #7048c4; }
.dim-sc { font-size: 12px; font-weight: 700; min-width: 22px; text-align: right; color: var(--text-color-primary, inherit); }
.dim-arw { font-size: 10px; color: var(--text-color-secondary, #93a0b4); }
.dim-b { padding: 4px 10px 9px; font-size: 11px; color: var(--text-color-regular, #5a6678); }
.ev-row { display: flex; gap: 6px; margin: 4px 0; line-height: 1.45; }
.fact-tag { color: #0b6fb8; background: #eaf3fd; border-radius: 3px; padding: 0 4px; font-size: 10px; flex: none; }
.ev-meta { color: var(--text-color-secondary, #93a0b4); font-style: normal; }
.inf-block { margin: 6px 0; padding: 6px 8px; background: #fbf9ff; border-left: 2px solid #c9b3f0; line-height: 1.55; }
.fals-block { margin: 5px 0; padding: 6px 8px; background: #fff8f1; border-left: 2px solid #E08A1E; line-height: 1.55; color: #8a5a11; font-size: 11px; }
.na-txt { color: var(--text-color-secondary, #93a0b4); font-style: italic; }
.map-box { border: 1px solid #d9cbf4; background: #faf7ff; border-radius: 8px; padding: 9px; margin-top: 10px; }
.map-box h4 { margin: 0 0 6px; font-size: 11.5px; color: #7048c4; }
.map-row { font-size: 11px; line-height: 1.6; color: var(--text-color-regular, #5a6678); margin: 2px 0; }
.watch-list { margin: 4px 0 0 16px; padding: 0; font-size: 11px; line-height: 1.65; color: var(--text-color-regular, #5a6678); }
.ai-stream-box {
  background: #faf7ff;
  border: 1px solid #e7def8;
  border-radius: 8px;
  padding: 14px 12px;
  margin-bottom: 10px;
}
.ai-stream-stage { font-size: 12px; color: #7048c4; font-weight: 600; margin-bottom: 8px; }
.ai-stream-dims { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.dim-chip {
  font-size: 10.5px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--surface-muted-bg, #eef1f6);
  color: var(--text-color-secondary, #93a0b4);
}
.dim-chip.done { background: #7048c4; color: #fff; font-weight: 600; }
.compliance-foot { font-size: 10px; color: var(--text-color-secondary, #93a0b4); margin-top: 10px; border-top: 1px dashed var(--border-color-base, #e3e8f0); padding-top: 6px; }
.empty-hint { font-size: 12px; color: var(--text-color-secondary, #93a0b4); }

.dlg-fld { margin-bottom: 14px; }
.dlg-fld > label { display: block; font-size: 12px; font-weight: 600; margin-bottom: 7px; }
.seg2 { display: flex; gap: 10px; }
.seg2 button {
  flex: 1;
  border: 1px solid var(--border-color-base, #e3e8f0);
  background: var(--surface-bg-color, #fff);
  color: var(--text-color-primary, inherit);
  border-radius: 8px;
  padding: 9px;
  font-size: 13px;
  cursor: pointer;
}
.seg2 button.on { border-color: var(--el-color-primary, #1f6fd0); background: #e8f1fc; color: #1f6fd0; font-weight: 700; }
.dlg-hint { font-size: 11px; color: var(--text-color-secondary, #93a0b4); margin-top: 6px; line-height: 1.5; }
.dlg-err { font-size: 11.5px; color: var(--color-rise, #D93025); margin-top: 6px; }
.search-opt { display: flex; justify-content: space-between; align-items: center; gap: 12px; font-size: 12.5px; }
.col-group { margin-bottom: 14px; }
.col-group-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-color-regular, #5a6678);
  margin-bottom: 8px;
  padding-bottom: 4px;
  border-bottom: 1px dashed var(--border-color-base, #e3e8f0);
}
.col-checks { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px 14px; }
.add-col-th {
  color: var(--el-color-primary, #1f6fd0) !important;
  cursor: pointer;
  font-weight: 700 !important;
  text-align: center !important;
  min-width: 92px;
}
.add-col-th:hover { opacity: 0.85; }
.add-col-td {
  text-align: center;
  color: var(--text-color-secondary, #93a0b4);
  cursor: pointer;
  letter-spacing: 2px;
}
.add-col-td:hover { color: var(--el-color-primary, #1f6fd0); }
.concepts-txt { font-size: 11.5px; color: var(--text-color-secondary, #64748b); }
.preset-chips { margin-left: 0; }
.wb-top-actions { display: flex; align-items: center; gap: 10px; }
.bar-divider {
  width: 1px;
  height: 16px;
  background: var(--border-color-base, #e3e8f0);
  margin: 0 2px;
}

/* 科技风（暗色主题）专属适配 */
.wb-page.is-tech .wb-table thead th {
  background: #0d1426;
  color: #94a3b8;
  border-bottom-color: rgba(56, 189, 248, 0.22);
}
.wb-page.is-tech .wb-table tbody td {
  border-bottom-color: rgba(56, 189, 248, 0.08);
}
.wb-page.is-tech .wb-table tbody tr {
  background: transparent;
}
.wb-page.is-tech .wb-table tbody tr:hover {
  background: rgba(56, 189, 248, 0.08);
}
.wb-page.is-tech .wb-table tbody tr.sel {
  background: rgba(0, 240, 255, 0.12);
}
.wb-page.is-tech .chip.on {
  background: rgba(0, 240, 255, 0.14);
  border-color: rgba(0, 240, 255, 0.45);
  color: #00f0ff;
}
.wb-page.is-tech .tag {
  background: rgba(56, 189, 248, 0.12);
  border-color: rgba(56, 189, 248, 0.3);
  color: #38bdf8;
}
.wb-page.is-tech .period-grp button.on {
  background: rgba(0, 240, 255, 0.2);
  color: #00f0ff;
}
.wb-page.is-tech .pill.pos {
  background: rgba(0, 230, 118, 0.14);
  color: #00e676;
}
.wb-page.is-tech .pill.neg {
  background: rgba(255, 51, 88, 0.14);
  color: #ff6b81;
}
.wb-page.is-tech .pill.neu {
  background: rgba(148, 163, 184, 0.14);
  color: #cbd5e1;
}
.wb-page.is-tech .fact-notice {
  background: rgba(224, 138, 30, 0.12);
  border-color: rgba(224, 138, 30, 0.32);
  color: #fbbf24;
}
.wb-page.is-tech .ai-head {
  background: linear-gradient(90deg, rgba(112, 72, 196, 0.25), rgba(0, 240, 255, 0.1));
}
.wb-page.is-tech .ai-head b {
  color: #c4b5fd;
}
.wb-page.is-tech .ai-disc {
  background: rgba(139, 92, 246, 0.1);
  border-color: rgba(139, 92, 246, 0.25);
  color: #c4b5fd;
}
.wb-page.is-tech .fact-tag {
  background: rgba(0, 240, 255, 0.14);
  color: #38bdf8;
}
.wb-page.is-tech .inf-block {
  background: rgba(139, 92, 246, 0.1);
  border-left-color: #a78bfa;
}
.wb-page.is-tech .fals-block {
  background: rgba(224, 138, 30, 0.12);
  color: #fbbf24;
}
.wb-page.is-tech .map-box,
.wb-page.is-tech .ai-stream-box {
  background: rgba(139, 92, 246, 0.1);
  border-color: rgba(139, 92, 246, 0.3);
}
.wb-page.is-tech .map-box h4,
.wb-page.is-tech .ai-stream-stage {
  color: #c4b5fd;
}
.wb-page.is-tech .seg2 button.on {
  background: rgba(0, 240, 255, 0.14);
  border-color: rgba(0, 240, 255, 0.45);
  color: #00f0ff;
}
</style>
