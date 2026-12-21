<template>
  <div class="stock-scroll">
    <div v-if="items.length === 0 && !loading" class="empty-hint">
      <el-empty :description="emptyMsg" :image-size="60" />
      <p class="empty-tip">请点击右上角刷新按钮获取实时数据</p>
    </div>
    <TransitionGroup name="stock-list" tag="div" class="stock-list">
      <div
        class="stock-row"
        v-for="item in items"
        :key="`${prefix}-${item.code}`"
        :class="{
          'row-selected': selectedCode === item.code,
          'row-up': item.changePct > 0,
          'row-down': item.changePct < 0,
        }"
        @click="$emit('select', selectedCode === item.code ? '' : item.code)"
      >
        <div class="col-rank">
          <span class="rank-badge" :class="rankColorClass(item.rank)">
            {{ item.rank }}
          </span>
        </div>
        <div class="col-info">
          <div class="stock-name">
            {{ item.name }}
            <span v-if="item.status" class="board-tag" :class="boardTagClass(item.status)">
              {{ item.status }}
            </span>
          </div>
          <div class="stock-code">{{ item.code }}</div>
        </div>
        <div class="col-concepts">
          <span
            v-for="tag in splitTags(item.concept).slice(0, 3)"
            :key="tag"
            class="concept-tag"
          >{{ tag }}</span>
        </div>
        <div class="col-price">
          <span class="price-val">{{ fmtPrice(item.price) }}</span>
        </div>
        <div class="col-change">
          <div class="change-row" :class="item.changePct >= 0 ? 'rise' : 'fall'">
            <span class="change-arrow">{{ item.changePct >= 0 ? '▲' : '▼' }}</span>
            <span class="change-val">{{ fmtChange(item.changePct) }}</span>
          </div>
          <div class="mini-bar-bg">
            <div
              class="mini-bar-fill"
              :class="item.changePct >= 0 ? 'bar-up' : 'bar-down'"
              :style="{ width: barWidth(item.changePct) }"
            ></div>
          </div>
        </div>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup>
defineProps({
  items: { type: Array, default: () => [] },
  selectedCode: { type: String, default: '' },
  emptyMsg: { type: String, default: '暂无数据' },
  loading: { type: Boolean, default: false },
  prefix: { type: String, default: 'item' },
})

defineEmits(['select'])

function fmtPrice(val) {
  if (val == null) return '--'
  return parseFloat(val).toFixed(2)
}

function fmtChange(val) {
  if (val == null) return '--'
  const v = parseFloat(val)
  return (v > 0 ? '+' : '') + v.toFixed(2) + '%'
}

function barWidth(pct) {
  if (pct == null) return '0%'
  const v = Math.abs(parseFloat(pct))
  return Math.min(v * 8, 100) + '%'
}

function splitTags(concept) {
  if (!concept) return []
  return concept.split(',').filter(Boolean)
}

function rankColorClass(rank) {
  if (rank === 1) return 'rank-1'
  if (rank === 2) return 'rank-2'
  if (rank === 3) return 'rank-3'
  return 'rank-normal'
}

function boardTagClass(status) {
  if (!status) return ''
  if (status.includes('涨停')) return 'tag-zt'
  if (status.includes('跌停')) return 'tag-dt'
  if (status.includes('天') || status.includes('连板')) return 'tag-lb'
  return 'tag-other'
}
</script>

<style scoped>
.stock-scroll {
  flex: 1;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--border-color-lighter) transparent;
  background: var(--capital-surface-bg);
}

.stock-scroll::-webkit-scrollbar { width: 4px; }
.stock-scroll::-webkit-scrollbar-thumb { background: var(--border-color-lighter); border-radius: 2px; }

.stock-list { padding: 4px 0; }

.stock-row {
  display: flex;
  align-items: center;
  padding: 14px 22px;
  border-bottom: 1px dashed var(--dash-link);
  cursor: pointer;
  transition: all 0.22s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  gap: 10px;
}

.stock-row:hover {
  background: var(--dash-box-hover);
  transform: translateX(3px);
  box-shadow: inset 3px 0 0 var(--dash-link);
  border-bottom-color: var(--dash-grid-border-accent);
}

.stock-row.row-selected {
  background: var(--dash-box-bg);
  box-shadow: inset 3px 0 0 var(--dash-link);
}

.stock-row.row-up { border-left: 2px solid transparent; }
.stock-row.row-up:hover { border-left-color: rgba(245,108,108,0.3); }
.stock-row.row-down { border-left: 2px solid transparent; }
.stock-row.row-down:hover { border-left-color: rgba(103,194,58,0.3); }

.col-rank { width: 44px; flex-shrink: 0; display: flex; justify-content: center; }
.col-info { flex: 1.4; min-width: 0; }
.col-concepts { flex: 1.2; display: flex; flex-wrap: wrap; gap: 3px; min-width: 0; }
.col-price { width: 76px; text-align: right; flex-shrink: 0; }
.col-change { width: 82px; display: flex; flex-direction: column; align-items: flex-end; gap: 3px; flex-shrink: 0; }

.rank-badge {
  width: 34px; height: 34px; border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
  font-size: calc(var(--dash-content-sm) + 1px); font-weight: 800; color: #fff;
  font-family: var(--font-family-sans); flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.rank-1 { background: linear-gradient(135deg, #f56c6c, #ff6b6b); box-shadow: 0 2px 8px rgba(245,108,108,0.25); font-size: calc(var(--dash-content) + 1px); }
.rank-2 { background: linear-gradient(135deg, #ff8c00, #ffa940); box-shadow: 0 2px 6px rgba(255,140,0,0.2); font-size: calc(var(--dash-content-sm) + 1px); }
.rank-3 { background: linear-gradient(135deg, #409EFF, #69b1ff); box-shadow: 0 2px 6px rgba(64,158,255,0.2); font-size: calc(var(--dash-content-sm) + 1px); }
.rank-normal { background: var(--dash-tab-bg); color: var(--text-color-primary); border: 1px solid var(--dash-grid-border); font-size: var(--dash-content-sm); font-weight: 700; }

.stock-name { font-size: calc(var(--dash-content) + 2px); font-weight: 700; color: var(--text-color-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: flex; align-items: center; gap: 6px; }
.stock-code { font-size: var(--dash-content-sm); color: var(--dash-text-label); font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; margin-top: 2px; font-weight: 600; }

.board-tag { font-size: var(--dash-content-sm); font-weight: 600; padding: 2px 8px; border-radius: 3px; white-space: nowrap; flex-shrink: 0; }
.tag-zt { background: rgba(245, 108, 108, 0.15); color: #f56c6c; border: 1px solid rgba(245,108,108,0.3); }
.tag-dt { background: rgba(103, 194, 58, 0.15); color: #67c23a; border: 1px solid rgba(103,194,58,0.3); }
.tag-lb { background: rgba(212, 107, 8, 0.15); color: #e6a23c; border: 1px solid rgba(212,107,8,0.35); animation: lbGlow 2s ease-in-out infinite; }
.tag-other { background: rgba(64, 158, 255, 0.12); color: #409eff; border: 1px solid rgba(64,158,255,0.25); }

@keyframes lbGlow {
  0%, 100% { box-shadow: 0 0 4px rgba(212,107,8,0.1); }
  50% { box-shadow: 0 0 8px rgba(212,107,8,0.25); }
}

.concept-tag { font-size: var(--dash-content-sm); padding: 3px 10px; border-radius: 3px; background: var(--dash-tab-bg); color: var(--text-color-primary); white-space: nowrap; font-weight: 600; border: 1px solid var(--dash-grid-border); transition: all 0.2s; }
.concept-tag:hover { background: rgba(64, 158, 255, 0.12); color: var(--dash-link); border-color: rgba(64,158,255,0.3); }

.price-val { font-size: calc(var(--dash-content) + 2px); font-weight: 700; color: var(--text-color-primary); font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; }

.change-row { display: flex; align-items: center; gap: 3px; font-size: calc(var(--dash-content) + 2px); font-weight: 700; font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; }
.change-row.rise { color: #f56c6c; }
.change-row.fall { color: #67c23a; }
.change-arrow { font-size: 12px; }

.mini-bar-bg { width: 54px; height: 3px; background: var(--dash-tab-bg); border-radius: 1.5px; overflow: hidden; }
.mini-bar-fill { height: 100%; border-radius: 1.5px; transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1); }
.bar-up { background: linear-gradient(90deg, #fab6b6, #f56c6c); }
.bar-down { background: linear-gradient(90deg, #b3e5b3, #67c23a); margin-left: auto; }

.empty-hint { padding: 60px 20px; text-align: center; }
.empty-tip { font-size: var(--dash-content-sm); color: var(--dash-text-label); margin-top: 8px; font-weight: 600; }

/* Transitions */
.stock-list-enter-active { transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1); }
.stock-list-leave-active { transition: all 0.3s ease; }
.stock-list-enter-from { opacity: 0; transform: translateX(-20px); }
.stock-list-leave-to { opacity: 0; transform: translateX(20px); }
.stock-list-move { transition: transform 0.4s ease; }

@media (max-width: 1400px) { .col-concepts { display: none; } }

.stock-list .stock-row:last-child {
  border-bottom: none;
}

@media (min-width: 1800px) {
  .stock-name { font-size: calc(var(--dash-content) + 3px); }
  .change-row { font-size: calc(var(--dash-content) + 3px); }
  .price-val { font-size: calc(var(--dash-content) + 3px); }
  .stock-row { padding: 16px 26px; }
  .rank-badge { width: 38px; height: 38px; }
}
</style>
