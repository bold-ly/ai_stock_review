<template>
  <div class="nt-holdings-tab" v-loading="loading">
    <!-- 顶部标题 & 筛选控制 -->
    <div class="nt-subhead">
      <div>
        <h2>{{ isETF ? '机构公开持仓（ETF）' : '个股公开持仓' }}</h2>
        <div class="nt-subdesc">
          {{ isETF ? '观察已披露 ETF 配置与定价权占比，严格按可见报告期过滤' : '关注报告期变化、流通股占比与共同持有' }}
        </div>
      </div>

      <div class="nt-tools">
        <el-select
          :model-value="data?.period?.id || selectedPeriod"
          size="small"
          style="width: 122px"
          @update:model-value="$emit('update:period', $event)"
        >
          <el-option
            v-for="p in data?.visiblePeriods || []"
            :key="p.id"
            :label="p.label"
            :value="p.id"
          />
        </el-select>

        <el-select
          :model-value="selectedInst"
          size="small"
          style="width: 126px"
          @update:model-value="$emit('update:inst', $event)"
        >
          <el-option label="全部机构" value="全部" />
          <el-option v-for="i in (data?.insts?.length ? data.insts : insts)" :key="i" :label="i" :value="i" />
        </el-select>

        <el-select
          :model-value="selectedChange"
          size="small"
          style="width: 118px"
          @update:model-value="$emit('update:change', $event)"
        >
          <el-option v-for="c in CHANGE_TYPES" :key="c" :label="c === '全部' ? '全部变化' : c" :value="c" />
        </el-select>

        <el-select
          v-if="isETF"
          :model-value="selectedIdx"
          size="small"
          style="width: 112px"
          @update:model-value="$emit('update:idx', $event)"
        >
          <el-option label="全部指数" value="全部" />
          <el-option v-for="idx in indices" :key="idx" :label="idx" :value="idx" />
        </el-select>

        <el-select
          v-else
          :model-value="selectedIndustry"
          size="small"
          style="width: 112px"
          @update:model-value="$emit('update:industry', $event)"
        >
          <el-option label="全部行业" value="全部" />
          <el-option v-for="ind in data?.industries || []" :key="ind" :label="ind" :value="ind" />
        </el-select>

        <el-input
          :model-value="query"
          size="small"
          clearable
          placeholder="代码 / 名称"
          style="width: 132px"
          @update:model-value="$emit('update:query', $event)"
        />

        <el-button size="small" @click="$emit('reset-filters')">重置筛选</el-button>
      </div>
    </div>

    <template v-if="data">
      <!-- 报告期 & 防未来函数披露声明条 -->
      <div v-if="data.period" class="nt-period-bar">
        <div>
          <strong>报告期 {{ data.period.end }} · 已记录公告截至 {{ data.period.pub }}</strong>
          <p>仅统计真实公告披露日不晚于复盘日的具名持仓；退出名单不等于清仓。占比 = 披露数量 / 总份额或流通股本。</p>
        </div>
        <el-button size="small" @click="$emit('open-holding-method')">披露口径</el-button>
      </div>

      <!-- 1. 4 张 KPI 指标卡 -->
      <div class="nt-grid-4">
        <button type="button" class="nt-card nt-kpi" @click="$emit('open-holding-method')">
          <span class="nt-kpi-lbl">已披露估值</span>
          <div class="nt-kpi-val num">{{ data.kpis.totalValue == null ? '—' : fmtVal(data.kpis.totalValue, 1) + ' 亿' }}</div>
          <div class="nt-kpi-foot">已核验 {{ data.kpis.valuationCoverage?.verified ?? 0 }}/{{ data.kpis.valuationCoverage?.total ?? 0 }} 条 ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('update:change', '增持')">
          <span class="nt-kpi-lbl">增持记录</span>
          <div class="nt-kpi-val num rise">{{ data.kpis.incCount }} 条</div>
          <div class="nt-kpi-foot">点击筛选增持明细 ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('update:change', '减持')">
          <span class="nt-kpi-lbl">减持记录</span>
          <div class="nt-kpi-val num fall">{{ data.kpis.decCount }} 条</div>
          <div class="nt-kpi-foot">点击筛选减持明细 ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('open-common', kind)">
          <span class="nt-kpi-lbl">共同披露对象</span>
          <div class="nt-kpi-val num">{{ data.kpis.commonCount }} 只</div>
          <div class="nt-kpi-foot">至少两家机构共同持有 ›</div>
        </button>
      </div>

      <!-- 2. 估值结构 + 机构横向对比 -->
      <div class="nt-grid-2">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>{{ isETF ? '按跟踪指数的披露估值结构' : '行业披露估值结构' }}</h3>
              <p class="nt-card-desc">按报告期末披露持仓市值/净值统计（点击筛选）</p>
            </div>
          </div>
          <div v-if="data.structureDistribution.length" class="nt-rank">
            <div v-for="item in data.structureDistribution" :key="item.name" class="nt-rank-row">
              <button
                type="button"
                class="nt-rank-name"
                @click="isETF ? $emit('update:idx', item.name) : $emit('update:industry', item.name)"
              >
                {{ item.name }}
              </button>
              <div class="nt-bar-track">
                <div class="nt-bar-fill" :style="{ width: `${item.pct || 0}%` }" />
              </div>
              <span class="nt-rank-val num">{{ item.pct != null ? `${item.pct.toFixed(1)}%` : '—' }}</span>
            </div>
          </div>
          <el-empty v-else description="当前筛选下无估值结构数据" :image-size="52" />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>机构横向对比</h3>
              <p class="nt-card-desc">同一报告期已披露估值 · 亿元（点击筛选机构）</p>
            </div>
          </div>
          <div v-if="data.instDistribution.length" class="nt-rank">
            <div v-for="item in data.instDistribution" :key="item.name" class="nt-rank-row inst">
              <button type="button" class="nt-rank-name" @click="$emit('update:inst', item.name)">
                {{ item.name }}
              </button>
              <div class="nt-bar-track">
                <div
                  class="nt-bar-fill red"
                  :style="{ width: `${(Math.abs(item.value) / maxInstAbs) * 100}%` }"
                />
              </div>
              <span class="nt-rank-val num rise">+{{ fmtVal(item.value, 1) }}</span>
            </div>
          </div>
          <el-empty v-else description="暂无机构对比数据" :image-size="52" />
        </section>
      </div>

      <!-- 3. 可比持仓跨期变化 + 共同持有对象 -->
      <div class="nt-grid-2">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>可比持仓跨期变化</h3>
              <p class="nt-card-desc">两期均披露标的，以本期价格折算剔除价格波动</p>
            </div>
          </div>
          <NtDualAxisChart
            v-if="data.crossPeriodChart.series.length"
            :labels="data.crossPeriodChart.labels"
            :series="data.crossPeriodChart.series"
            left-unit="亿"
            :height="190"
          />
          <el-empty v-else description="当前报告期缺少可比上期" :image-size="52" />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>共同持有对象</h3>
              <p class="nt-card-desc">多家机构交叉持仓清单（点击打开快照抽屉）</p>
            </div>
          </div>
          <div v-if="data.commonHoldings.length" class="nt-common-list">
            <div
              v-for="item in data.commonHoldings"
              :key="item.code"
              class="nt-common-row"
              @click="$emit('open-holding', `${kind}:${item.code}:${item.firstInst}`)"
            >
              <div>
                <span class="nt-link">{{ item.name }}</span>
                <p>{{ item.instsText }}</p>
              </div>
              <el-tag size="small" type="primary" effect="plain">共同披露</el-tag>
            </div>
          </div>
          <el-empty v-else description="当前筛选无共同披露对象" :image-size="52" />
        </section>
      </div>

      <!-- 4. 公开持仓明细表（首列冻结） -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>公开持仓明细（首列冻结）</h3>
            <p class="nt-card-desc">含“占总份额/流通比”定价权维度 · 点击行打开快照抽屉</p>
          </div>
        </div>

        <el-table
          :data="data.rows"
          size="small"
          border
          class="nt-sticky-table"
          row-class-name="nt-click-row"
          @row-click="(row) => $emit('open-holding', `${kind}:${row.code}:${row.inst}`)"
        >
          <el-table-column fixed="left" :label="isETF ? 'ETF' : '股票'" min-width="175">
            <template #default="{ row }">
              <div class="nt-name-cell">
                <div class="nt-name-meta">
                  <span class="nt-main-name">{{ row.name }}</span>
                  <span class="nt-sub-code">{{ row.code }}</span>
                </div>
                <el-button
                  v-if="!isETF"
                  link
                  type="primary"
                  size="small"
                  @click.stop="triggerDiagnosis(row)"
                >
                  诊断
                </el-button>
              </div>
            </template>
          </el-table-column>

          <el-table-column prop="inst" label="机构" width="120" />
          <el-table-column prop="industry" :label="isETF ? '跟踪指数' : '行业'" width="102" />

          <el-table-column :label="isETF ? '占总份额比' : '占流通股比'" width="142">
            <template #default="{ row }">
              <div v-if="row.ratio != null" class="nt-ratio-wrap">
                <span class="num nt-ratio-txt">{{ row.ratio.toFixed(1) }}%</span>
                <div class="nt-ratio-bar">
                  <div
                    class="nt-ratio-fill"
                    :style="{ width: `${Math.min(100, row.ratio * (isETF ? 1.5 : 8))}%` }"
                  />
                </div>
              </div>
              <span v-else class="nt-sub-code">—</span>
            </template>
          </el-table-column>

          <el-table-column :label="isETF ? '本期数量(亿份)' : '本期数量(亿股)'" align="right" width="120">
            <template #default="{ row }">
              <span class="num">{{ row.shares != null ? fmtVal(row.shares, 2) : '—' }}</span>
              <div v-if="!isETF && (row.sharesA != null || row.sharesH != null)" class="nt-sub-code">
                A {{ fmtVal(row.sharesA, 4) }} / H {{ fmtVal(row.sharesH, 4) }}
              </div>
            </template>
          </el-table-column>

          <el-table-column label="数量变化" align="right" width="102">
            <template #default="{ row }">
              <span class="num" :class="row.delta > 0 ? 'rise' : row.delta < 0 ? 'fall' : ''">
                {{ row.delta != null ? `${row.delta > 0 ? '+' : ''}${fmtVal(row.delta, 2)}` : '—' }}
              </span>
            </template>
          </el-table-column>

          <el-table-column label="变化类型" width="106">
            <template #default="{ row }">
              <el-tag
                size="small"
                :type="changeTagType(row.change)"
                effect="plain"
              >
                {{ row.change }}
              </el-tag>
            </template>
          </el-table-column>

          <el-table-column label="估值(亿元)" align="right" width="105">
            <template #default="{ row }">
              <span class="num">{{ row.value != null ? fmtVal(row.value, 1) : '—' }}</span>
            </template>
          </el-table-column>

          <el-table-column label="报告期 / 披露日" min-width="126">
            <template #default="{ row }">
              <div>{{ row.periodEnd }}</div>
              <div class="nt-sub-code">{{ row.periodPub || '—' }}</div>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import NtDualAxisChart from './NtDualAxisChart.vue'

const CHANGE_TYPES = ['全部', '增持', '减持', '持平', '新进披露', '退出名单', '无可比上期', '待披露', '未披露明细', '待核验']

const props = defineProps({
  kind: { type: String, default: 'etf' },
  data: { type: Object, default: null },
  indices: { type: Array, default: () => [] },
  insts: { type: Array, default: () => [] },
  selectedPeriod: { type: String, default: '2026H1' },
  selectedInst: { type: String, default: '全部' },
  selectedChange: { type: String, default: '全部' },
  selectedIdx: { type: String, default: '全部' },
  selectedIndustry: { type: String, default: '全部' },
  query: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})

defineEmits([
  'update:period',
  'update:inst',
  'update:change',
  'update:idx',
  'update:industry',
  'update:query',
  'reset-filters',
  'open-holding',
  'open-common',
  'open-holding-method',
])

const openStockDiagnosis = inject('openStockDiagnosis', null)
const isETF = computed(() => props.kind === 'etf')

const triggerDiagnosis = (row) => {
  if (typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(row.code, row.name)
  }
}

const fmtVal = (n, d = 2) => {
  if (n == null || Number.isNaN(Number(n))) return '—'
  return Number(n).toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d })
}

const maxInstAbs = computed(() => {
  const list = props.data?.instDistribution || []
  return Math.max(1, ...list.map((i) => Math.abs(Number(i.value) || 0)))
})

const changeTagType = (c) => {
  if (c === '增持' || c === '新进披露') return 'danger'
  if (c === '减持' || c === '退出名单') return 'warning'
  return 'info'
}
</script>

<style scoped>
.nt-holdings-tab {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.nt-subhead {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.nt-subhead h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-subdesc {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.nt-period-bar {
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-light));
  border-left: 4px solid #2563eb;
  border-radius: 9px;
  padding: 10px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.nt-period-bar strong {
  font-size: 13.5px;
}
.nt-period-bar p {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.nt-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.nt-card {
  min-width: 0;
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 10px;
  padding: 14px 16px;
  box-shadow: var(--dash-panel-shadow, none);
}
.nt-kpi {
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 98px;
  transition: border-color 0.15s, transform 0.15s;
}
.nt-kpi:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
  transform: translateY(-1px);
}
.nt-kpi-lbl {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-kpi-val {
  font-size: 22px;
  font-weight: 800;
  margin: 4px 0;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-kpi-foot {
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 10px;
}
.nt-card-head h3 {
  margin: 0 0 3px;
  font-size: 14px;
  font-weight: 700;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-card-desc {
  margin: 0;
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-rank {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.nt-rank-row {
  display: grid;
  grid-template-columns: 78px minmax(0, 1fr) 68px;
  align-items: center;
  gap: 10px;
}
.nt-rank-row.inst {
  grid-template-columns: 98px minmax(0, 1fr) 74px;
}
.nt-rank-name {
  border: 0;
  padding: 0;
  background: transparent;
  text-align: left;
  color: var(--dash-link, #2563eb);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}
.nt-rank-name:hover {
  text-decoration: underline;
}
.nt-bar-track {
  height: 10px;
  border-radius: 5px;
  background: var(--dash-box-bg, var(--el-fill-color-light));
  overflow: hidden;
}
.nt-bar-fill {
  height: 100%;
  border-radius: 5px;
  background: #3b82f6;
}
.nt-bar-fill.red {
  background: #ef4444;
}
.nt-rank-val {
  text-align: right;
  font-size: 12.5px;
  font-weight: 600;
}

.nt-common-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 210px;
  overflow-y: auto;
}
.nt-common-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 8px;
  cursor: pointer;
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
}
.nt-common-row:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
}
.nt-link {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-link, #2563eb);
}
.nt-common-row p {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-sticky-table :deep(th.el-table__cell.is-fixed-left),
.nt-sticky-table :deep(.el-table-fixed-column--left.is-leaf) {
  background-color: var(--dash-table-sticky-bg, var(--el-bg-color)) !important;
}
.nt-sticky-table :deep(td.el-table__cell.el-table-fixed-column--left) {
  background-color: var(--dash-table-sticky-cell-bg, var(--el-bg-color)) !important;
}
.nt-sticky-table :deep(tr:hover > td.el-table__cell.el-table-fixed-column--left) {
  background-color: var(--dash-table-sticky-hover-bg, var(--el-fill-color-light)) !important;
}
.nt-name-cell {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}
.nt-name-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.nt-main-name {
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-sub-code {
  font-size: 11px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-ratio-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}
.nt-ratio-txt {
  width: 42px;
  font-size: 12px;
}
.nt-ratio-bar {
  flex: 1;
  height: 7px;
  border-radius: 999px;
  background: var(--dash-box-bg, var(--el-fill-color-light));
  overflow: hidden;
}
.nt-ratio-fill {
  height: 100%;
  background: #2563eb;
  border-radius: 999px;
}
:deep(.nt-click-row) {
  cursor: pointer;
}
.num { font-variant-numeric: tabular-nums; }
.rise { color: #ef4444 !important; }
.fall { color: #10b981 !important; }

@media (max-width: 960px) {
  .nt-grid-4, .nt-grid-2 { grid-template-columns: minmax(0, 1fr); }
}
</style>
