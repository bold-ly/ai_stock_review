<template>
  <div class="nt-overview" v-loading="loading">
    <!-- 模块标题 & 工具条 -->
    <div class="nt-subhead">
      <div>
        <h2>每日研究概览</h2>
        <div class="nt-subdesc">先看护盘共振强度与风格剪刀差，再下钻单只 ETF 证据链</div>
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
          style="width: 130px"
          @update:model-value="$emit('update:selectedIdx', $event)"
        >
          <el-option label="全部指数" value="全部" />
          <el-option v-for="idx in indices" :key="idx" :label="idx" :value="idx" />
        </el-select>
      </div>
    </div>

    <template v-if="data">
      <!-- 0. T 日盘中实时观测带（仅当存在更新盘中行情且当日份额尚未盘后清算时展示） -->
      <section v-if="intradayObs" class="nt-card nt-intraday-strip">
        <div class="nt-intraday-head">
          <div class="nt-intraday-title">
            <el-tag size="small" type="warning" effect="dark">
              盘中实时观测 · {{ intradayObs.tradeDate }}
            </el-tag>
            <span v-if="intradayObs.quoteTime" class="nt-intraday-time">
              行情截至 {{ intradayObs.quoteTime }}
            </span>
            <span class="nt-hint">
              份额结算截至 {{ intradayObs.settledDate }}（今日份额预计盘后 18:30 / 20:30 披露，暂不计入下方已核验统计）
            </span>
          </div>
          <div class="nt-intraday-summary num">
            <span>样本成交额 <b>{{ intradayObs.totalTurnover == null ? '—' : `${intradayObs.totalTurnover.toFixed(2)} 亿` }}</b></span>
            <span>放量 ≥2.0x <b :class="{ rise: intradayObs.volSpikeCount > 0 }">{{ intradayObs.volSpikeCount }} 只</b></span>
            <span>IOPV 溢价 >+0.15% <b :class="{ rise: intradayObs.premiumSpikeCount > 0 }">{{ intradayObs.premiumSpikeCount }} 只</b></span>
            <el-button size="small" type="primary" plain @click="$emit('open-intraday')">
              查看全部 {{ intradayObs.sampleCount }} 只明细 ›
            </el-button>
          </div>
        </div>

        <div class="nt-intraday-grid">
          <div
            v-for="row in intradayObs.rows"
            :key="row.code"
            class="nt-intraday-item"
            @click="$emit('open-etf', row.code)"
          >
            <div class="nt-intraday-row-top">
              <div class="nt-intraday-left">
                <button type="button" class="nt-link nt-intraday-btn" @click.stop="$emit('open-etf', row.code)">
                  {{ row.name }}
                </button>
                <span class="nt-etf-code">{{ row.code }} · {{ row.idx }}</span>
              </div>
              <div class="nt-intraday-badges">
                <el-tag v-if="row.isVolSpike" size="small" type="danger" effect="plain">放量</el-tag>
                <el-tag
                  v-if="row.isPremiumAnomaly"
                  size="small"
                  :type="(row.premium || 0) > 0 ? 'warning' : 'success'"
                  effect="plain"
                >
                  {{ (row.premium || 0) > 0 ? '溢价' : '折价' }}
                </el-tag>
              </div>
            </div>

            <div class="nt-intraday-metrics num">
              <div>
                <span class="lbl">现价</span>
                <b :class="(row.changePct || 0) >= 0 ? 'rise' : 'fall'">
                  {{ row.price == null ? '—' : row.price.toFixed(3) }}
                  <small v-if="row.changePct != null">({{ signVal(row.changePct) }}%)</small>
                </b>
              </div>
              <div>
                <span class="lbl">成交额</span>
                <b>{{ row.turnover == null ? '—' : `${row.turnover.toFixed(2)} 亿` }}</b>
              </div>
              <div>
                <span class="lbl">20日量比</span>
                <b :class="{ rise: row.isVolSpike }">
                  {{ row.volRatio == null ? '—' : `${row.volRatio.toFixed(2)}x` }}
                </b>
              </div>
              <div>
                <span class="lbl">IOPV折溢价</span>
                <b :class="row.premium == null ? '' : (row.premium >= 0 ? 'rise' : 'fall')">
                  {{ row.premium == null ? '—' : `${signVal(row.premium)}%` }}
                </b>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 1. 护盘共振评级横幅 (L1 / L2 / L3) -->
      <div class="nt-resonance" :class="data.resonance.level.toLowerCase()">
        <div class="nt-resonance-main">
          <div class="nt-resonance-head">
            <el-tag size="small" :type="data.resonance.tagType" effect="dark">
              {{ data.resonance.label }}
            </el-tag>
            <strong>护盘强度评估 · {{ data.asOfDate }}</strong>
            <span class="nt-hint">样本估算 {{ signVal(data.resonance.sampleFlow) }} 亿元</span>
          </div>
          <p class="nt-resonance-desc">{{ data.resonance.desc }}</p>
        </div>
        <el-button type="primary" size="small" @click="$emit('go-tab', 'signals', { signalScope: '当日' })">
          查看证据链
        </el-button>
      </div>

      <!-- 2. 4 张带 Sparkline 迷你曲线的 KPI 卡 -->
      <div class="nt-grid-4">
        <button type="button" class="nt-card nt-kpi" @click="$emit('go-tab', 'etf')">
          <div class="nt-kpi-top">
            <span class="nt-kpi-lbl">当日规模估算</span>
          <div v-if="data.kpis.flowCoverage" class="nt-kpi-foot">已核验 {{ data.kpis.flowCoverage.verified }}/{{ data.kpis.flowCoverage.total }} 只</div>
            <svg v-if="sparkPoints(data.kpis.sparkDaily)" class="nt-spark" viewBox="0 0 74 28">
              <polyline
                fill="none"
                :stroke="(data.kpis.todayFlow || 0) >= 0 ? '#ef4444' : '#10b981'"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                :points="sparkPoints(data.kpis.sparkDaily)"
              />
            </svg>
          </div>
          <div class="nt-kpi-val num" :class="(data.kpis.todayFlow || 0) >= 0 ? 'rise' : 'fall'">
            {{ data.kpis.todayFlow == null ? '—' : signVal(data.kpis.todayFlow) + ' 亿' }}
          </div>
          <div class="nt-kpi-foot">
            较上一日 {{ data.kpis.todayDeltaPrior == null ? '—' : `${signVal(data.kpis.todayDeltaPrior)} 亿` }} ›
          </div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('go-tab', 'etf')">
          <div class="nt-kpi-top">
            <span class="nt-kpi-lbl">近{{ data.kpis.rangeDays }}日累计</span>
            <svg v-if="sparkPoints(data.kpis.sparkCum)" class="nt-spark" viewBox="0 0 74 28">
              <polyline
                fill="none"
                stroke="#2563eb"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                :points="sparkPoints(data.kpis.sparkCum)"
              />
            </svg>
          </div>
          <div class="nt-kpi-val num" :class="(data.kpis.rangeCum || 0) >= 0 ? 'rise' : 'fall'">
            {{ data.kpis.rangeCum == null ? '—' : signVal(data.kpis.rangeCum) + ' 亿' }}
          </div>
          <div class="nt-kpi-foot">已核验 {{ data.kpis.rangeFlowCoverage?.verified ?? 0 }}/{{ data.kpis.rangeFlowCoverage?.total ?? 0 }} 只次 ›</div>
        </button>

        <button
          type="button"
          class="nt-card nt-kpi"
          @click="$emit('go-tab', 'etf', { sort: 'volRatio', asc: false })"
        >
          <div class="nt-kpi-top">
            <span class="nt-kpi-lbl">当日放量异动 ETF</span>
            <svg v-if="sparkPoints(data.kpis.sparkVol)" class="nt-spark" viewBox="0 0 74 28">
              <polyline
                fill="none"
                stroke="#d97706"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                :points="sparkPoints(data.kpis.sparkVol)"
              />
            </svg>
          </div>
          <div class="nt-kpi-val num">{{ data.kpis.volSpikeCount }} 只</div>
          <div class="nt-kpi-foot">成交额 ≥ 20日均额 2.0x ›</div>
        </button>

        <button type="button" class="nt-card nt-kpi" @click="$emit('go-tab', 'signals', { signalScope: '当日' })">
          <div class="nt-kpi-top">
            <span class="nt-kpi-lbl">当日市场信号</span>
            <svg v-if="sparkPoints(data.kpis.sparkSig)" class="nt-spark" viewBox="0 0 74 28">
              <polyline
                fill="none"
                stroke="#7c3aed"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                :points="sparkPoints(data.kpis.sparkSig)"
              />
            </svg>
          </div>
          <div class="nt-kpi-val num">{{ data.kpis.signalCount }} 条</div>
          <div class="nt-kpi-foot">{{ data.kpis.resonanceEtfCount }} 只触发多重共振 ›</div>
        </button>
      </div>

      <!-- 3. 双轴规模趋势 + 重点核查信号 -->
      <div class="nt-grid-wide">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>份额变化对应规模趋势（双 Y 轴）</h3>
              <p class="nt-card-desc">左轴：每日估算（红增绿减）；右轴：区间累计（蓝线）</p>
            </div>
            <el-button size="small" @click="$emit('go-tab', 'etf')">深入分析</el-button>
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
            :height="245"
          />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>重点核查（多重共振优先）</h3>
              <p class="nt-card-desc">优先展示同日触发多项规则的宽基标的</p>
            </div>
          </div>
          <div v-if="data.prioritySignals.length" class="nt-sig-list">
            <div
              v-for="s in data.prioritySignals"
              :key="s.id"
              class="nt-sig-row"
              @click="$emit('open-signal', s.id)"
            >
              <div class="nt-sig-body">
                <span class="nt-link">{{ s.title }}</span>
                <p>{{ s.desc }}</p>
              </div>
              <el-tag size="small" :type="s.resonanceCount >= 2 ? 'danger' : 'warning'">
                {{ s.resonanceCount >= 2 ? '多重共振' : '市场信号' }}
              </el-tag>
            </div>
          </div>
          <el-empty v-else description="今日无符合规则的信号" :image-size="60" />
        </section>
      </div>

      <!-- 4. 风格剪刀差 + 指数资金分布 -->
      <div class="nt-grid-2">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>风格剪刀差：权重护盘 vs 流动性托底</h3>
              <p class="nt-card-desc">近{{ data.kpis.rangeDays }}日累计估算对比 · 识别资金在“护指数”还是“救流动性”</p>
            </div>
            <div class="nt-head-actions">
              <el-button size="small" @click="$emit('go-tab', 'etf', { style: '权重护盘' })">按权重筛选</el-button>
              <el-button size="small" @click="$emit('go-tab', 'etf', { style: '流动性托底' })">按流动性筛选</el-button>
            </div>
          </div>

          <div class="nt-scissors">
            <div class="nt-scissors-metrics">
              <div class="nt-s-stat">
                <div class="lbl">权重护盘组 (300/50/A500等)</div>
                <div class="val num" :class="data.styleScissors.weightFlow >= 0 ? 'rise' : 'fall'">
                  {{ data.styleScissors.weightFlow == null ? '—' : signVal(data.styleScissors.weightFlow) + ' 亿' }}
                </div>
              </div>
              <div class="nt-s-stat">
                <div class="lbl">流动性托底组 (500/1000/2000/双创)</div>
                <div class="val num" :class="data.styleScissors.liquidityFlow >= 0 ? 'rise' : 'fall'">
                  {{ data.styleScissors.liquidityFlow == null ? '—' : signVal(data.styleScissors.liquidityFlow) + ' 亿' }}
                </div>
              </div>
              <div class="nt-s-stat">
                <div class="lbl">剪刀差 (权重 − 流动性)</div>
                <div class="val num" :class="data.styleScissors.diff >= 0 ? 'rise' : 'fall'">
                  {{ data.styleScissors.diff == null ? '—' : signVal(data.styleScissors.diff) + ' 亿' }}
                </div>
              </div>
            </div>

            <div v-if="data.styleScissors.weightPct != null" class="nt-scissors-bar-wrap">
              <span class="w-lbl">权重 {{ data.styleScissors.weightPct }}%</span>
              <div class="nt-scissors-bar">
                <div class="seg-w" :style="{ width: `${data.styleScissors.weightPct}%` }" />
                <div class="seg-l" :style="{ width: `${data.styleScissors.liquidityPct}%` }" />
              </div>
              <span class="l-lbl">流动性 {{ data.styleScissors.liquidityPct }}%</span>
            </div>

            <div class="nt-notice"><strong>当前风格判断：</strong>{{ data.styleScissors.note }}</div>
          </div>
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>指数资金分布</h3>
              <p class="nt-card-desc">近{{ data.kpis.rangeDays }}日累计估算 · 亿元（点击指数下钻）</p>
            </div>
          </div>
          <div v-if="data.indexDistribution.length" class="nt-rank">
            <div v-for="item in data.indexDistribution" :key="item.name" class="nt-rank-row">
              <button type="button" class="nt-rank-name" @click="$emit('go-tab', 'etf', { idx: item.name, code: '' })">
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
          <el-empty v-else description="暂无分布数据" :image-size="56" />
        </section>
      </div>

      <!-- 5. 重点 ETF 明细 + 复盘摘要 -->
      <div class="nt-grid-wide">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>重点 ETF 明细</h3>
              <p class="nt-card-desc">按当日变化规模绝对值排序 · 含放量倍数与 IOPV 折溢价（点击行看详情）</p>
            </div>
          </div>
          <el-table
            :data="data.topEtfs"
            size="small"
            row-class-name="nt-click-row"
            @row-click="(row) => $emit('open-etf', row.code)"
          >
            <el-table-column label="ETF" min-width="155">
              <template #default="{ row }">
                <div class="nt-etf-name">{{ row.name }}</div>
                <div class="nt-etf-code">{{ row.code }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="idx" label="指数" width="90" />
            <el-table-column label="估算规模" align="right" width="100">
              <template #default="{ row }">
                <span class="num" :class="row.flow >= 0 ? 'rise' : 'fall'">{{ row.flow == null ? '—' : signVal(row.flow) + ' 亿' }}</span>
                <div v-if="row.flowStatus === 'needs_review'" class="nt-muted">待核验</div>
              </template>
            </el-table-column>
            <el-table-column label="量比(20日)" align="right" width="95">
              <template #default="{ row }">
                <el-tag v-if="row.volRatio != null && row.volRatio >= 2" size="small" type="danger">
                  {{ Number(row.volRatio).toFixed(2) }}x
                </el-tag>
                <span v-else-if="row.volRatio != null" class="num">{{ Number(row.volRatio).toFixed(2) }}x</span>
                <span v-else class="num">—</span>
              </template>
            </el-table-column>
            <el-table-column label="折溢价" align="right" width="95">
              <template #default="{ row }">
                <span class="num" :class="row.premium >= 0 ? 'rise' : 'fall'">{{ row.premium == null ? '—' : signVal(row.premium) + '%' }}</span>
                <div v-if="row.premiumSource" class="nt-muted">{{ row.premiumSource === 'nav' ? '收盘价 / NAV' : 'IOPV' }}</div>
              </template>
            </el-table-column>
            <el-table-column label="指数涨跌" align="right" width="90">
              <template #default="{ row }">
                <span class="num" :class="row.ret >= 0 ? 'rise' : 'fall'">{{ signVal(row.ret) }}%</span>
              </template>
            </el-table-column>
          </el-table>
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>复盘摘要</h3>
              <p class="nt-card-desc">根据当前范围动态生成事实、风格与不确定性</p>
            </div>
            <el-button type="primary" size="small" @click="$emit('start-review')">生成完整报告</el-button>
          </div>

          <div class="nt-report">
            <div class="nt-rep-item">
              <h4>01　已确认的市场事实</h4>
              <p>{{ data.reviewSummary.facts }}</p>
            </div>
            <div class="nt-rep-item">
              <h4>02　关联与共振分析</h4>
              <p>
                {{ data.reviewSummary.analysis }}
                <el-button link type="primary" size="small" @click="$emit('go-tab', 'etf')">查看资金证据</el-button>
              </p>
            </div>
            <div class="nt-rep-item">
              <h4>03　披露与合规边界</h4>
              <p>{{ data.reviewSummary.disclosure }}</p>
            </div>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import NtDualAxisChart from './NtDualAxisChart.vue'

const props = defineProps({
  data: { type: Object, default: null },
  indices: { type: Array, default: () => [] },
  rangeDays: { type: Number, default: 20 },
  selectedIdx: { type: String, default: '全部' },
  loading: { type: Boolean, default: false },
})

defineEmits(['update:rangeDays', 'update:selectedIdx', 'go-tab', 'open-signal', 'open-etf', 'open-intraday', 'start-review'])

const signVal = (n, d = 2) => {
  if (n == null || Number.isNaN(Number(n))) return '—'
  const num = Number(n)
  return `${num > 0 ? '+' : ''}${num.toFixed(d)}`
}

const sparkPoints = (arr) => {
  const valid = (arr || []).filter((v) => v != null)
  if (valid.length < 2) return ''
  const min = Math.min(...valid)
  const max = Math.max(...valid)
  const span = max - min || 1
  return valid
    .map((v, i) => `${((i / (valid.length - 1)) * 70 + 2).toFixed(1)},${(26 - ((v - min) / span) * 22).toFixed(1)}`)
    .join(' ')
}

const maxRankAbs = computed(() => {
  const list = props.data?.indexDistribution || []
  return Math.max(1, ...list.map((i) => Math.abs(Number(i.value) || 0)))
})

const intradayObs = computed(() => props.data?.intradayObservation || null)
</script>

<style scoped>
.nt-overview {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.nt-intraday-strip {
  border-left: 4px solid #f59e0b;
}
.nt-intraday-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.nt-intraday-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-intraday-time {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-intraday-summary {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-intraday-summary b {
  color: var(--dash-text-label, var(--el-text-color-primary));
  margin-left: 3px;
}
.nt-intraday-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.nt-intraday-item {
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  cursor: pointer;
  transition: border-color 0.15s ease;
}
.nt-intraday-item:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
}
.nt-intraday-row-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}
.nt-intraday-left {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}
.nt-intraday-btn {
  border: 0;
  background: transparent;
  padding: 0;
  cursor: pointer;
  white-space: nowrap;
}
.nt-intraday-btn:hover {
  text-decoration: underline;
}
.nt-intraday-badges {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}
.nt-intraday-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
  font-size: 11.5px;
}
.nt-intraday-metrics .lbl {
  display: block;
  font-size: 10.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-intraday-metrics b {
  font-size: 12px;
  font-weight: 700;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-intraday-metrics small {
  font-weight: 600;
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

.nt-resonance {
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-light));
  border-left: 4px solid #2563eb;
  border-radius: 10px;
  padding: 12px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}
.nt-resonance.l3 {
  border-left-color: #ef4444;
}
.nt-resonance.l2 {
  border-left-color: #d97706;
}
.nt-resonance-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 4px;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-hint {
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-resonance-desc {
  margin: 0;
  font-size: 12.5px;
  color: var(--dash-text-sub, var(--el-text-color-regular));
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
  min-height: 104px;
  transition: border-color 0.15s, transform 0.15s;
}
.nt-kpi:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
  transform: translateY(-1px);
}
.nt-kpi-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.nt-kpi-lbl {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-spark {
  width: 74px;
  height: 28px;
  flex-shrink: 0;
}
.nt-kpi-val {
  font-size: 22px;
  font-weight: 800;
  line-height: 1.25;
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
.nt-head-actions {
  display: flex;
  gap: 6px;
}

.nt-sig-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.nt-sig-row {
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
.nt-sig-row:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
}
.nt-link {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-link, #2563eb);
}
.nt-sig-body p {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-scissors {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.nt-scissors-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.nt-s-stat {
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 8px 10px;
}
.nt-s-stat .lbl {
  font-size: 11px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-s-stat .val {
  font-size: 16px;
  font-weight: 700;
  margin-top: 3px;
}
.nt-scissors-bar-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
}
.w-lbl { color: #2563eb; font-weight: 600; white-space: nowrap; }
.l-lbl { color: #d97706; font-weight: 600; white-space: nowrap; }
.nt-scissors-bar {
  flex: 1;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  display: flex;
  background: var(--dash-box-bg, #e2e8f0);
}
.seg-w { background: #2563eb; height: 100%; }
.seg-l { background: #f59e0b; height: 100%; }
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

.nt-etf-name {
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-etf-code {
  font-size: 11px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
:deep(.nt-click-row) {
  cursor: pointer;
}

.nt-report {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.nt-rep-item h4 {
  margin: 0 0 3px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-rep-item p {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--dash-text-sub, var(--el-text-color-regular));
}

.num { font-variant-numeric: tabular-nums; }
.rise { color: #ef4444 !important; }
.fall { color: #10b981 !important; }

@media (max-width: 1280px) {
  .nt-grid-wide { grid-template-columns: minmax(0, 1fr); }
  .nt-intraday-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 960px) {
  .nt-grid-4, .nt-grid-2 { grid-template-columns: minmax(0, 1fr); }
  .nt-intraday-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
