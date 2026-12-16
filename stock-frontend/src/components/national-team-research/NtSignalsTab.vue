<template>
  <div class="nt-signals-tab" v-loading="loading">
    <!-- 顶部筛选条 -->
    <div class="nt-subhead">
      <div>
        <h2>异常信号研究</h2>
        <div class="nt-subdesc">5 大量化规则实时监测，自动标注同日多重共振标的</div>
      </div>

      <div class="nt-tools">
        <el-select
          :model-value="signalScope"
          size="small"
          style="width: 96px"
          @update:model-value="$emit('update:signalScope', $event)"
        >
          <el-option label="当日" value="当日" />
          <el-option label="区间" value="区间" />
        </el-select>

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
          :model-value="selectedSignal"
          size="small"
          style="width: 132px"
          @update:model-value="$emit('update:selectedSignal', $event)"
        >
          <el-option label="全部规则" value="全部" />
          <el-option v-for="t in SIGNAL_TYPES" :key="t" :label="t" :value="t" />
        </el-select>

        <el-button size="small" @click="$emit('open-rules')">规则说明</el-button>
        <el-button size="small" @click="$emit('reset-filters')">重置筛选</el-button>
      </div>
    </div>

    <template v-if="data">
      <!-- 1. 4 张规则触发数量 KPI -->
      <div class="nt-grid-4">
        <button
          v-for="k in data.kpis"
          :key="k.type"
          type="button"
          class="nt-card nt-kpi"
          @click="$emit('update:selectedSignal', k.type)"
        >
          <span class="nt-kpi-lbl">{{ k.type }}</span>
          <div class="nt-kpi-val num">{{ k.count }} 条</div>
          <div class="nt-kpi-foot">{{ k.scopeLabel }} ›</div>
        </button>
      </div>

      <!-- 2. 信号出现频率 + V4.0 五大规则边界 -->
      <div class="nt-grid-wide">
        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>信号出现频率</h3>
              <p class="nt-card-desc">按当前范围与筛选对象统计触发次数</p>
            </div>
          </div>
          <NtDualAxisChart
            :labels="data.freqChart.dates"
            :series="[{ name: '触发次数', type: 'bar', values: data.freqChart.counts }]"
            left-unit="条"
            :height="220"
          />
        </section>

        <section class="nt-card">
          <div class="nt-card-head">
            <div>
              <h3>V4.0 五大规则边界</h3>
              <p class="nt-card-desc">新增“放量溢价异动”识别盘中主动扫货</p>
            </div>
          </div>
          <div class="nt-rule-list">
            <div v-for="r in data.ruleDefs" :key="r.type" class="nt-rule-item">
              <strong>{{ r.type }}</strong>
              <p>{{ r.desc }}</p>
            </div>
          </div>
        </section>
      </div>

      <!-- 3. 信号明细表 -->
      <section class="nt-card">
        <div class="nt-card-head">
          <div>
            <h3>信号明细</h3>
            <p class="nt-card-desc">同日触发 ≥2 项规则自动标注“多重共振” · 点击行打开详情抽屉</p>
          </div>
        </div>

        <el-table
          :data="data.rows"
          size="small"
          border
          row-class-name="nt-click-row"
          @row-click="(row) => $emit('open-signal', row.id)"
        >
          <el-table-column prop="date" label="日期" width="110" />
          <el-table-column label="对象" min-width="155">
            <template #default="{ row }">
              <span class="nt-main-name">{{ row.targetName }}</span>
            </template>
          </el-table-column>
          <el-table-column label="规则" width="125">
            <template #default="{ row }">
              <el-tag size="small" :type="row.type === '放量溢价异动' ? 'danger' : 'warning'" effect="plain">
                {{ row.type }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="共振状态" width="128">
            <template #default="{ row }">
              <el-tag v-if="row.resonanceCount >= 2" size="small" type="danger">
                多重共振 ({{ row.resonanceCount }})
              </el-tag>
              <el-tag v-else size="small" type="info" effect="plain">单一信号</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="value" label="实际触发值" align="right" width="135" />
          <el-table-column label="历史分位" align="right" width="96">
            <template #default="{ row }">
              <span class="num">{{ row.percentile == null ? '—' : `${row.percentile}%` }}</span>
            </template>
          </el-table-column>
          <el-table-column label="关注" width="96" align="center">
            <template #default="{ row }">
              <el-tag v-if="watchedSet.has(row.id)" size="small" type="primary">已关注</el-tag>
              <span v-else class="nt-muted">未关注</span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </template>
  </div>
</template>

<script setup>
import NtDualAxisChart from './NtDualAxisChart.vue'

const SIGNAL_TYPES = ['份额突变', '放量溢价异动', '逆市申购', '持续申购', '同指数同步']

defineProps({
  data: { type: Object, default: null },
  indices: { type: Array, default: () => [] },
  rangeDays: { type: Number, default: 20 },
  signalScope: { type: String, default: '当日' },
  selectedIdx: { type: String, default: '全部' },
  selectedSignal: { type: String, default: '全部' },
  watchedSet: { type: Object, default: () => new Set() },
  loading: { type: Boolean, default: false },
})

defineEmits([
  'update:rangeDays',
  'update:signalScope',
  'update:selectedIdx',
  'update:selectedSignal',
  'open-rules',
  'reset-filters',
  'open-signal',
])
</script>

<style scoped>
.nt-signals-tab {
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

.nt-rule-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.nt-rule-item {
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
}
.nt-rule-item strong {
  font-size: 12.5px;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-rule-item p {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-main-name {
  font-weight: 600;
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-muted {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
:deep(.nt-click-row) {
  cursor: pointer;
}
.num { font-variant-numeric: tabular-nums; }

@media (max-width: 1280px) {
  .nt-grid-wide { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 960px) {
  .nt-grid-4 { grid-template-columns: minmax(0, 1fr); }
}
</style>
