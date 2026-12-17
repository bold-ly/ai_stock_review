<template>
  <div class="nt-events-tab" v-loading="loading">
    <!-- 顶部筛选条 -->
    <div class="nt-subhead">
      <div>
        <h2>历史事件与 AI 复盘</h2>
        <div class="nt-subdesc">严格防未来函数回测，新增中位数收益与区间最大回撤</div>
      </div>

      <div class="nt-tools">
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
          :model-value="selectedEventType"
          size="small"
          style="width: 118px"
          @update:model-value="$emit('update:selectedEventType', $event)"
        >
          <el-option label="全部事件" value="全部" />
          <el-option label="市场信号" value="市场信号" />
          <el-option label="定期披露" value="定期披露" />
        </el-select>

        <el-button size="small" @click="$emit('reset-filters')">清除关联</el-button>
        <el-button size="small" type="primary" :loading="reviewLoading" @click="$emit('generate-review')">
          生成当前范围复盘
        </el-button>
      </div>
    </div>

    <template v-if="data">
      <!-- 1. 历史事件时间轴 + 事件市场表现 -->
      <div class="nt-grid-wide">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>历史事件时间轴</h3>
              <p class="nt-card-desc">官方定期披露与市场规则事件 · 点击切换</p>
            </div>
          </div>

          <div v-if="data.events.length" class="nt-timeline-list">
            <div
              v-for="ev in data.events"
              :key="ev.id"
              class="nt-tl-item"
              :class="{ active: data.selectedEvent?.id === ev.id }"
              @click="$emit('update:eventId', ev.id)"
            >
              <div>
                <span class="nt-link">{{ ev.title }}</span>
                <p>{{ ev.date }} · {{ ev.type }}</p>
              </div>
              <el-tag size="small" effect="plain">{{ ev.idx }}</el-tag>
            </div>
          </div>
          <el-empty v-else description="当前条件下无历史事件" :image-size="56" />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>事件市场表现</h3>
              <p class="nt-card-desc">
                {{ data.selectedEvent ? `${data.selectedEvent.title} · ${data.selectedEvent.date}` : '暂无选中事件' }}
              </p>
            </div>
            <el-button
              v-if="data.selectedEvent"
              size="small"
              @click="$emit('open-event', data.selectedEvent.id)"
            >
              展开事件与证据
            </el-button>
          </div>

          <template v-if="data.impact">
            <NtDualAxisChart
              :labels="data.impact.chartLabels"
              :series="[
                { name: data.impact.targetIdx, type: 'line', color: '#2563d9', values: data.impact.targetValues },
                { name: `基准 ${data.impact.benchmark}`, type: 'line', color: '#7c3aed', values: data.impact.benchmarkValues },
              ]"
              left-unit="%"
              :height="175"
            />
            <el-table :data="data.impact.windows" size="small" border style="margin-top: 10px">
              <el-table-column prop="window" label="窗口" width="68" />
              <el-table-column label="标的收益" align="right">
                <template #default="{ row }">
                  <span v-if="row.targetReturn == null" class="nt-muted">待观察</span>
                  <span v-else class="num" :class="row.targetReturn >= 0 ? 'rise' : 'fall'">
                    {{ signVal(row.targetReturn) }}%
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="基准收益" align="right">
                <template #default="{ row }">
                  <span v-if="row.benchmarkReturn == null" class="nt-muted">待观察</span>
                  <span v-else class="num" :class="row.benchmarkReturn >= 0 ? 'rise' : 'fall'">
                    {{ signVal(row.benchmarkReturn) }}%
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="超额收益" align="right">
                <template #default="{ row }">
                  <span v-if="row.excessReturn == null" class="nt-muted">待观察</span>
                  <span v-else class="num" :class="row.excessReturn >= 0 ? 'rise' : 'fall'">
                    {{ signVal(row.excessReturn) }}%
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="最大回撤" align="right">
                <template #default="{ row }">
                  <span v-if="row.maxDrawdown == null" class="nt-muted">待观察</span>
                  <span v-else class="num fall">{{ signVal(row.maxDrawdown) }}%</span>
                </template>
              </el-table-column>
            </el-table>
            <div class="nt-notice" style="margin-top: 8px">
              T 为事件对应交易日收盘；后续收益与最大回撤均相对于 T 日收盘计算。
            </div>
          </template>
          <el-empty v-else description="暂无事件表现数据" :image-size="56" />
        </section>
      </div>

      <!-- 2. 历史同类事件回测统计 -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>历史同类事件回测统计（含中位数与最大回撤）</h3>
            <p class="nt-card-desc">按同一跟踪指数和事件类型匹配；剔除极端值干扰</p>
          </div>
        </div>

        <template v-if="data.similar">
          <div class="nt-hint" style="margin-bottom: 8px">
            匹配历史记录 {{ data.similar.matchCount }} 条；仅使用研究时点前已完整发生的样本，杜绝未来函数。
          </div>

          <el-table :data="data.similar.stats" size="small" border>
            <el-table-column prop="window" label="窗口" width="60" />
            <el-table-column prop="samples" label="有效样本" width="72" align="right" />
            <el-table-column label="平均收益" align="right" min-width="78">
              <template #default="{ row }">
                <span class="num" :class="(row.avgReturn || 0) >= 0 ? 'rise' : 'fall'">
                  {{ row.avgReturn != null ? `${signVal(row.avgReturn)}%` : '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="中位数收益" align="right" min-width="84">
              <template #default="{ row }">
                <span class="num" :class="(row.medianReturn || 0) >= 0 ? 'rise' : 'fall'">
                  {{ row.medianReturn != null ? `${signVal(row.medianReturn)}%` : '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="正收益比例" align="right" min-width="84">
              <template #default="{ row }">
                <span class="num">{{ row.winRate != null ? `${row.winRate}%` : '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="平均超额" align="right" min-width="78">
              <template #default="{ row }">
                <span class="num" :class="(row.avgExcess || 0) >= 0 ? 'rise' : 'fall'">
                  {{ row.avgExcess != null ? `${signVal(row.avgExcess)}%` : '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="平均最大回撤" align="right" min-width="96">
              <template #default="{ row }">
                <span class="num fall">{{ row.avgMaxDd != null ? `${signVal(row.avgMaxDd)}%` : '—' }}</span>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="data.similar.pathSeries.length" style="margin-top: 12px">
            <NtDualAxisChart
              :labels="data.similar.pathLabels"
              :series="data.similar.pathSeries"
              left-unit="%"
              :height="185"
            />
          </div>
          <div v-else class="nt-notice" style="margin-top: 10px">暂无完整的 20 日历史路径。</div>
        </template>
        <el-empty v-else description="暂无匹配的历史同类统计" :image-size="52" />
      </section>

      <!-- 3. 证据化复盘报告 -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>证据化复盘报告</h3>
            <p class="nt-card-desc">
              {{
                fullReport
                  ? `${activeReview?.modelLabel || '智能复盘'} · 生成于 ${activeReview?.generatedAt || '—'}`
                  : '规则引擎随筛选与日期动态重算，点击生成按钮可调用大模型深度复盘'
              }}
            </p>
          </div>
          <div class="nt-head-actions">
            <el-button size="small" type="primary" :loading="reviewLoading" @click="$emit('generate-review')">
              生成 / 更新报告
            </el-button>
            <el-button size="small" @click="$emit('export-review')">导出报告</el-button>
          </div>
        </div>

        <div v-if="activeReview" class="nt-report">
          <div class="nt-rep-item">
            <h4>01　已确认的市场事实</h4>
            <p>{{ activeReview.facts }}</p>
          </div>
          <div class="nt-rep-item">
            <h4>02　关联与共振分析</h4>
            <p>
              {{ activeReview.analysis }}
              <el-button link type="primary" size="small" @click="$emit('go-tab', 'etf')">查看资金证据</el-button>
            </p>
          </div>
          <div class="nt-rep-item">
            <h4>03　披露与合规边界</h4>
            <p>{{ activeReview.disclosure }}</p>
          </div>

          <template v-if="fullReport">
            <div class="nt-rep-item">
              <h4>04　当日信号证据</h4>
              <div v-if="activeReview.signals?.length" class="nt-sig-ev-list">
                <div
                  v-for="s in activeReview.signals"
                  :key="s.id"
                  class="nt-sig-ev-row"
                  @click="$emit('open-signal', s.id)"
                >
                  <div>
                    <span class="nt-link">{{ s.title || `${s.idx || s.name || s.f?.name} · ${s.type}` }}</span>
                    <span class="nt-sig-val">{{ s.value }}</span>
                  </div>
                  <el-tag v-if="s.resonanceCount >= 2" size="small" type="danger">多重共振</el-tag>
                </div>
              </div>
              <el-empty v-else description="没有匹配信号" :image-size="42" />
            </div>

            <div class="nt-rep-item">
              <h4>05　后续核查建议</h4>
              <p>{{ activeReview.followUp }}</p>
            </div>
          </template>
        </div>

        <div class="nt-ai-disclaimer">
          注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import NtDualAxisChart from './NtDualAxisChart.vue'

const props = defineProps({
  data: { type: Object, default: null },
  reviewOverride: { type: Object, default: null },
  fullReport: { type: Boolean, default: false },
  indices: { type: Array, default: () => [] },
  selectedIdx: { type: String, default: '全部' },
  selectedEventType: { type: String, default: '全部' },
  loading: { type: Boolean, default: false },
  reviewLoading: { type: Boolean, default: false },
})

defineEmits([
  'update:selectedIdx',
  'update:selectedEventType',
  'update:eventId',
  'reset-filters',
  'generate-review',
  'export-review',
  'open-event',
  'open-signal',
  'go-tab',
])

const activeReview = computed(() => props.reviewOverride || props.data?.review || null)

const signVal = (n, d = 2) => {
  if (n == null || Number.isNaN(Number(n))) return '—'
  const num = Number(n)
  return `${num > 0 ? '+' : ''}${num.toFixed(d)}`
}
</script>

<style scoped>
.nt-events-tab {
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
.nt-tools,
.nt-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-grid-wide {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.55fr);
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
.nt-card-desc,
.nt-hint,
.nt-muted {
  margin: 0;
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-timeline-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  max-height: 410px;
  overflow-y: auto;
}
.nt-tl-item {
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
.nt-tl-item:hover,
.nt-tl-item.active {
  border-color: var(--dash-control-focus-border, #3b82f6);
  background: rgba(37, 99, 235, 0.08);
}
.nt-link {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-link, #2563eb);
}
.nt-tl-item p {
  margin: 2px 0 0;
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
.nt-report {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.nt-rep-item h4 {
  margin: 0 0 4px;
  font-size: 13px;
  font-weight: 700;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-rep-item p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--dash-text-sub, var(--el-text-color-regular));
}
.nt-sig-ev-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.nt-sig-ev-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 10px;
  border-radius: 7px;
  cursor: pointer;
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
}
.nt-sig-val {
  margin-left: 8px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-ai-disclaimer {
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.num { font-variant-numeric: tabular-nums; }
.rise { color: #ef4444 !important; }
.fall { color: #10b981 !important; }

@media (max-width: 1160px) {
  .nt-grid-wide { grid-template-columns: minmax(0, 1fr); }
}
</style>
