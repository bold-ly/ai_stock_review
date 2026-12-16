<template>
  <div class="nt-etf-tab" v-loading="loading">
    <!-- 顶部筛选控制条 -->
    <div class="nt-subhead">
      <div>
        <h2>ETF 资金分析</h2>
        <div class="nt-subdesc">结合份额估算、20 日量比与折溢价，识别主动扫货型护盘</div>
      </div>
      <div class="nt-tools">
        <div class="nt-range-group">
          <button
            v-for="r in [5, 20, 60, 120]"
            :key="r"
            type="button"
            class="nt-range-btn"
            :class="{ active: rangeDays === r }"
            @click="$emit('update:rangeDays', r)"
          >
            {{ r }}日
          </button>
        </div>

        <el-select
          :model-value="selectedIdx"
          size="small"
          style="width: 112px"
          @update:model-value="$emit('update:selectedIdx', $event)"
        >
          <el-option label="全部指数" value="全部" />
          <el-option v-for="idx in indices" :key="idx" :label="idx" :value="idx" />
        </el-select>

        <el-select
          :model-value="selectedStyle"
          size="small"
          style="width: 120px"
          @update:model-value="$emit('update:selectedStyle', $event)"
        >
          <el-option label="全部风格" value="全部" />
          <el-option label="权重护盘" value="权重护盘" />
          <el-option label="流动性托底" value="流动性托底" />
        </el-select>

        <el-select
          :model-value="selectedDir"
          size="small"
          style="width: 102px"
          @update:model-value="$emit('update:selectedDir', $event)"
        >
          <el-option label="全部方向" value="全部" />
          <el-option label="增加" value="增加" />
          <el-option label="减少" value="减少" />
        </el-select>

        <el-input
          :model-value="query"
          size="small"
          clearable
          placeholder="代码 / 名称"
          style="width: 136px"
          @update:model-value="$emit('update:query', $event)"
        />

        <el-button size="small" @click="$emit('reset-filters')">重置筛选</el-button>
      </div>
    </div>

    <template v-if="data">
      <!-- 1. 4 张 KPI 卡片 -->
      <div class="nt-grid-4">
        <button type="button" class="nt-card nt-kpi" @click="$emit('open-method')">
          <span class="nt-kpi-lbl">筛选样本</span>
          <div class="nt-kpi-val num">{{ data.kpis.sampleCount }} 只</div>
          <div class="nt-kpi-foot">支持风格与方向联动 ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('open-method')">
          <span class="nt-kpi-lbl">当日规模估算</span>
          <div v-if="data.kpis.flowCoverage" class="nt-kpi-foot">已核验 {{ data.kpis.flowCoverage.verified }}/{{ data.kpis.flowCoverage.total }} 只</div>
          <div class="nt-kpi-val num" :class="(data.kpis.todayFlow || 0) >= 0 ? 'rise' : 'fall'">
            {{ data.kpis.todayFlow == null ? '—' : signVal(data.kpis.todayFlow) + ' 亿' }}
          </div>
          <div class="nt-kpi-foot">份额变化 × 当日单位净值 ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('open-method')">
          <span class="nt-kpi-lbl">区间累计</span>
          <div v-if="data.kpis.rangeFlowCoverage" class="nt-kpi-foot">已核验 {{ data.kpis.rangeFlowCoverage.verified }}/{{ data.kpis.rangeFlowCoverage.total }} 只次</div>
          <div class="nt-kpi-val num" :class="(data.kpis.rangeCum || 0) >= 0 ? 'rise' : 'fall'">
            {{ data.kpis.rangeCum == null ? '—' : signVal(data.kpis.rangeCum) + ' 亿' }}
          </div>
          <div class="nt-kpi-foot">逐日逐只估算后相加 ›</div>
        </button>

        <button
          type="button"
          class="nt-card nt-kpi"
          @click="$emit('go-tab', 'signals', { signal: '放量溢价异动', signalScope: '当日' })"
        >
          <span class="nt-kpi-lbl">放量溢价标的</span>
          <div class="nt-kpi-val num">{{ data.kpis.volPremiumCount }} 只</div>
          <div class="nt-kpi-foot">量比≥2x 且 溢价>0.15% ›</div>
        </button>
      </div>

      <!-- 2. 资金规模双 Y 轴趋势 + 跟踪指数与资金背离 -->
      <div class="nt-grid-wide">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>资金规模趋势（双 Y 轴）</h3>
              <p class="nt-card-desc">当前筛选样本 · 左轴日度柱状 / 右轴累计折线</p>
            </div>
          </div>
          <NtDualAxisChart
            :labels="data.trendChart.dates"
            :series="[
              { name: '每日估算', type: 'bar', axis: 'left', values: data.trendChart.dailyFlows },
              { name: '区间累计', type: 'line', axis: 'right', color: '#2563eb', values: data.trendChart.cumFlows },
            ]"
            :dual-axis="true"
            left-unit="亿"
            right-unit="亿"
            :height="240"
          />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>跟踪指数与资金背离</h3>
              <p class="nt-card-desc">{{ data.indexChart.targetIdx }} · 基期为区间首日收盘</p>
            </div>
          </div>
          <NtDualAxisChart
            :labels="data.indexChart.dates"
            :series="[{ name: `${data.indexChart.targetIdx} 区间收益`, type: 'line', color: '#7c3aed', values: data.indexChart.returns }]"
            left-unit="%"
            :height="185"
          />
          <div class="nt-notice" style="margin-top: 8px">
            指数下跌伴随份额大增与正溢价，通常代表较强的逆市承接力。
          </div>
        </section>
      </div>

      <!-- 3. 指数资金分布 + 5级连续色阶热力图 -->
      <div class="nt-grid-2">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>指数资金分布</h3>
              <p class="nt-card-desc">区间累计估算 · 点击指数切换筛选</p>
            </div>
          </div>
          <div v-if="data.indexDistribution.length" class="nt-rank">
            <div v-for="item in data.indexDistribution" :key="item.name" class="nt-rank-row">
              <button type="button" class="nt-rank-name" @click="$emit('update:selectedIdx', item.name)">
                {{ item.name }}
              </button>
              <div class="nt-rank-track">
                <div class="nt-rank-zero" />
                <div
                  class="nt-rank-fill"
                  :style="{
                    left: item.value < 0 ? `${50 - (Math.abs(item.value) / maxRankAbs) * 48}%` : '50%',
                    width: `${(Math.abs(item.value) / maxRankAbs) * 48}%`,
                    background: item.value >= 0 ? '#ef4444' : '#10b981',
                  }"
                />
              </div>
              <span class="nt-rank-val num" :class="item.value >= 0 ? 'rise' : 'fall'">
                {{ signVal(item.value) }}
              </span>
            </div>
          </div>
          <el-empty v-else description="当前筛选下无指数分布数据" :image-size="56" />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>资金持续性热力图（5 级色阶）</h3>
              <p class="nt-card-desc">最近最多20个交易日 · 颜色深浅代表资金强度</p>
            </div>
          </div>

          <template v-if="data.heatmap.rows.length">
            <div class="nt-heat-legend">
              <span>大幅流出</span>
              <i v-for="c in [...GREEN_SCALE].reverse()" :key="c" class="nt-swatch" :style="{ background: c }" />
              <i class="nt-swatch neutral" />
              <i v-for="c in RED_SCALE" :key="c" class="nt-swatch" :style="{ background: c }" />
              <span>大幅流入</span>
            </div>

            <div class="nt-heat-scroll">
              <div
                class="nt-heat-grid"
                :style="{ gridTemplateColumns: `74px repeat(${data.heatmap.days.length}, minmax(20px, 1fr))` }"
              >
                <span class="nt-heat-corner">跟踪指数</span>
                <span v-for="d in data.heatmap.days" :key="d.t" class="nt-heat-day" :title="d.date">
                  {{ d.short }}
                </span>

                <template v-for="row in data.heatmap.rows" :key="row.idx">
                  <span class="nt-heat-idx">{{ row.idx }}</span>
                  <el-tooltip
                    v-for="cell in row.cells"
                    :key="`${row.idx}-${cell.t}`"
                    :content="`${cell.date} · ${row.idx}：${signVal(cell.value)} 亿元`"
                    placement="top"
                    :show-after="80"
                  >
                    <button
                      type="button"
                      class="nt-heat-cell"
                      :style="{ background: heatColor(cell.value, data.heatmap.maxAbs) }"
                      :aria-label="`${cell.date} ${row.idx} ${signVal(cell.value)}亿元`"
                      @click="$emit('heat-click', row.idx, cell.t)"
                    />
                  </el-tooltip>
                </template>
              </div>
            </div>

            <div class="nt-notice" style="margin-top: 8px">
              5级连续色阶按区间最大绝对流入/流出归一化映射，点击任意色块可切换至对应复盘日与指数。
            </div>
          </template>
          <el-empty v-else description="当前筛选下无热力矩阵数据" :image-size="56" />
        </section>
      </div>

      <!-- 4. ETF 横向比较（最多4只归一化） -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>ETF 横向比较</h3>
            <p class="nt-card-desc">勾选下表最多4只；以区间首日份额归一为100</p>
          </div>
          <el-button size="small" :disabled="!compareCodes.length" @click="$emit('clear-compare')">清空对比</el-button>
        </div>
        <NtDualAxisChart
          v-if="data.compareChart.series.length"
          :labels="data.compareChart.dates"
          :series="data.compareChart.series"
          left-unit=""
          :height="195"
        />
        <el-empty v-else description="请在下表勾选最多 4 只 ETF 进行对比" :image-size="52" />
      </section>

      <!-- 5. ETF 综合排名（首列冻结 + 全列排序 + 导出 CSV） -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>ETF 综合排名（首列冻结）</h3>
            <p class="nt-card-desc">点击表头排序；勾选对比；点击行打开深度详情抽屉</p>
          </div>
          <el-button size="small" type="primary" plain @click="$emit('export-csv')">导出当前筛选 CSV</el-button>
        </div>

        <el-table
          :data="data.rows"
          size="small"
          border
          class="nt-sticky-table"
          row-class-name="nt-click-row"
          @row-click="(row) => $emit('open-etf', row.code)"
        >
          <el-table-column fixed="left" min-width="205">
            <template #header>
              <button type="button" class="nt-sort-hdr" @click="$emit('sort-change', 'name')">
                对比 / ETF {{ sortArrow('name') }}
              </button>
            </template>
            <template #default="{ row }">
              <div class="nt-etf-cell">
                <el-checkbox
                  :model-value="compareCodes.includes(row.code)"
                  :disabled="compareCodes.length >= 4 && !compareCodes.includes(row.code)"
                  @click.stop
                  @change="(checked) => $emit('toggle-compare', row.code, checked)"
                />
                <div class="nt-etf-meta">
                  <span class="nt-etf-name">{{ row.name }}</span>
                  <span class="nt-etf-code">{{ row.code }}</span>
                </div>
              </div>
            </template>
          </el-table-column>

          <el-table-column min-width="112">
            <template #header>
              <button type="button" class="nt-sort-hdr" @click="$emit('sort-change', 'idx')">
                指数 / 风格 {{ sortArrow('idx') }}
              </button>
            </template>
            <template #default="{ row }">
              <div>{{ row.idx }}</div>
              <div class="nt-etf-code">{{ row.style }}</div>
            </template>
          </el-table-column>

          <el-table-column align="right" width="108">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'flow')">
                估算规模(亿) {{ sortArrow('flow') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num" :class="row.flow >= 0 ? 'rise' : 'fall'">{{ signVal(row.flow) }}</span>
              <div v-if="row.flowStatus === 'needs_review'" class="nt-muted">待核验</div>
            </template>
          </el-table-column>

          <el-table-column align="right" width="112">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'delta')">
                当日变化(亿份) {{ sortArrow('delta') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num" :class="row.delta >= 0 ? 'rise' : 'fall'">{{ signVal(row.delta) }}</span>
            </template>
          </el-table-column>

          <el-table-column align="right" width="90">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'rate')">
                变化率 {{ sortArrow('rate') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num" :class="row.rate >= 0 ? 'rise' : 'fall'">{{ row.rate == null ? '—' : signVal(row.rate) + '%' }}</span>
            </template>
          </el-table-column>

          <el-table-column align="right" width="98">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'turnover')">
                成交额(亿) {{ sortArrow('turnover') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num">{{ row.turnover != null ? Number(row.turnover).toFixed(1) : '—' }}</span>
            </template>
          </el-table-column>

          <el-table-column align="right" width="98">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'volRatio')">
                量比(20日) {{ sortArrow('volRatio') }}
              </button>
            </template>
            <template #default="{ row }">
              <el-tag v-if="row.volRatio != null && row.volRatio >= 2.0" size="small" type="danger">
                {{ Number(row.volRatio).toFixed(2) }}x
              </el-tag>
              <span v-else-if="row.volRatio != null" class="num">{{ Number(row.volRatio).toFixed(2) }}x</span>
              <span v-else class="num">—</span>
            </template>
          </el-table-column>

          <el-table-column align="right" width="102">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'premium')">
                折溢价 {{ sortArrow('premium') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num" :class="row.premium >= 0 ? 'rise' : 'fall'">{{ row.premium == null ? '—' : signVal(row.premium) + '%' }}</span>
                <div v-if="row.premiumSource" class="nt-muted">{{ row.premiumSource === 'nav' ? '收盘价 / NAV' : 'IOPV' }}</div>
            </template>
          </el-table-column>

          <el-table-column align="right" width="108">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'cumulative')">
                区间累计(亿) {{ sortArrow('cumulative') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num" :class="row.cumulative >= 0 ? 'rise' : 'fall'">{{ signVal(row.cumulative) }}</span>
            </template>
          </el-table-column>

          <el-table-column align="right" width="88">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'streak')">
                连续增加 {{ sortArrow('streak') }}
              </button>
            </template>
            <template #default="{ row }">{{ row.streak }} 日</template>
          </el-table-column>

          <el-table-column align="right" width="76">
            <template #header>
              <button type="button" class="nt-sort-hdr right" @click="$emit('sort-change', 'pct')">
                分位 {{ sortArrow('pct') }}
              </button>
            </template>
            <template #default="{ row }">
              <span class="num">{{ row.pct == null ? '—' : `${row.pct}%` }}</span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import NtDualAxisChart from './NtDualAxisChart.vue'

const RED_SCALE = ['#fee2e2', '#fca5a5', '#f87171', '#e11d48', '#9f1239']
const GREEN_SCALE = ['#dcfce7', '#86efac', '#4ade80', '#16a34a', '#166534']

const props = defineProps({
  data: { type: Object, default: null },
  indices: { type: Array, default: () => [] },
  rangeDays: { type: Number, default: 20 },
  selectedIdx: { type: String, default: '全部' },
  selectedStyle: { type: String, default: '全部' },
  selectedDir: { type: String, default: '全部' },
  query: { type: String, default: '' },
  sortKey: { type: String, default: 'flow' },
  sortAsc: { type: Boolean, default: false },
  compareCodes: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})

defineEmits([
  'update:rangeDays',
  'update:selectedIdx',
  'update:selectedStyle',
  'update:selectedDir',
  'update:query',
  'reset-filters',
  'sort-change',
  'toggle-compare',
  'clear-compare',
  'heat-click',
  'open-etf',
  'open-method',
  'go-tab',
  'export-csv',
])

const signVal = (n, d = 2) => {
  if (n == null || Number.isNaN(Number(n))) return '—'
  const num = Number(n)
  return `${num > 0 ? '+' : ''}${num.toFixed(d)}`
}

const maxRankAbs = computed(() => {
  const list = props.data?.indexDistribution || []
  return Math.max(1, ...list.map((i) => Math.abs(Number(i.value) || 0)))
})

const heatColor = (v, maxAbs) => {
  if (v == null) return "repeating-linear-gradient(135deg, transparent 0 3px, var(--dash-border, #9ca3af) 3px 4px)"
  if (Math.abs(v) < 0.05 || maxAbs === 0) return 'var(--dash-box-bg, #eef2f7)'
  const ratio = Math.min(1, Math.abs(v) / maxAbs)
  const idx = Math.min(4, Math.floor(ratio * 5))
  return v > 0 ? RED_SCALE[idx] : GREEN_SCALE[idx]
}

const sortArrow = (key) => {
  if (props.sortKey !== key) return '↕'
  return props.sortAsc ? '↑' : '↓'
}
</script>

<style scoped>
.nt-etf-tab {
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
.nt-range-group {
  display: flex;
  gap: 6px;
}
.nt-range-btn {
  border: 1px solid var(--dash-grid-border, var(--el-border-color));
  background: var(--dash-metric-bg, var(--el-bg-color));
  color: var(--dash-text-sub, var(--el-text-color-regular));
  border-radius: 7px;
  padding: 5px 10px;
  font-size: 12px;
  cursor: pointer;
}
.nt-range-btn.active {
  background: rgba(37, 99, 235, 0.14);
  color: var(--dash-link, #2563eb);
  border-color: var(--dash-control-focus-border, #3b82f6);
  font-weight: 600;
}

.nt-grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.nt-grid-wide {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr);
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
  flex-wrap: wrap;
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
.nt-notice {
  background: var(--dash-ai-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-regular));
}

.nt-rank {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.nt-rank-row {
  display: grid;
  grid-template-columns: 78px minmax(0, 1fr) 72px;
  align-items: center;
  gap: 10px;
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
.nt-rank-track {
  position: relative;
  height: 10px;
  border-radius: 5px;
  background: var(--dash-box-bg, var(--el-fill-color-light));
}
.nt-rank-zero {
  position: absolute;
  left: 50%;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--dash-grid-border, #cbd5e1);
}
.nt-rank-fill {
  position: absolute;
  top: 1px;
  bottom: 1px;
  border-radius: 4px;
}
.nt-rank-val {
  text-align: right;
  font-size: 12.5px;
  font-weight: 600;
}

.nt-heat-legend {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  font-size: 11px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  margin-bottom: 8px;
}
.nt-swatch {
  display: inline-block;
  width: 13px;
  height: 10px;
  border-radius: 2px;
}
.nt-swatch.neutral {
  background: var(--dash-box-bg, #eef2f7);
  border: 1px solid var(--dash-metric-border, #cbd5e1);
}
.nt-heat-scroll {
  overflow-x: auto;
}
.nt-heat-grid {
  display: grid;
  gap: 3px;
  align-items: center;
  min-width: 440px;
}
.nt-heat-corner,
.nt-heat-idx {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
  white-space: nowrap;
}
.nt-heat-day {
  text-align: center;
  font-size: 10.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-heat-cell {
  height: 22px;
  border: 0;
  border-radius: 4px;
  cursor: pointer;
  transition: transform 0.1s;
}
.nt-heat-cell:hover {
  transform: scale(1.08);
  outline: 1.5px solid var(--dash-link, #2563eb);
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
.nt-sort-hdr {
  border: 0;
  background: transparent;
  padding: 0;
  font: inherit;
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
  cursor: pointer;
  white-space: nowrap;
}
.nt-sort-hdr:hover {
  color: var(--dash-link, #2563eb);
}
.nt-etf-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}
.nt-etf-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.nt-etf-name {
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.nt-etf-code {
  font-size: 11px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
:deep(.nt-click-row) {
  cursor: pointer;
}
.num { font-variant-numeric: tabular-nums; }
.rise { color: #ef4444 !important; }
.fall { color: #10b981 !important; }

@media (max-width: 1280px) {
  .nt-grid-wide { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 960px) {
  .nt-grid-4, .nt-grid-2 { grid-template-columns: minmax(0, 1fr); }
}
</style>
