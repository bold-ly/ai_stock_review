<template>
  <div class="switching-node-list">
    <el-table
      :data="sortedData"
      style="width: 100%"
      class="custom-table"
      row-key="date"
      :expand-row-keys="expandedRowKeys"
      @expand-change="handleExpandChange"
    >
      <el-table-column type="expand">
        <template #default="props">
          <div v-if="props.row.details" class="expanded-details">
            <!-- 炸板率 / 空间板 -->
            <div v-if="props.row.details.boomRate" class="detail-block">
              <div class="detail-header">
                <span class="detail-badge detail-badge--warning">炸板率偏高 / 空间板回落</span>
              </div>
              <div class="detail-table">
                <div class="row">
                  <div class="cell header-cell w-25">炸板率</div>
                  <div class="cell content-cell w-25">{{ props.row.details.boomRate.current }}</div>
                  <div class="cell header-cell w-25">空间板</div>
                  <div class="cell content-cell w-25">{{ props.row.details.boomRate.spaceBoard || '--' }}</div>
                </div>
                <div class="row" v-if="props.row.details.boomRate.limitUpCount">
                  <div class="cell header-cell w-25">当日涨停家数</div>
                  <div class="cell content-cell w-75">{{ props.row.details.boomRate.limitUpCount }}</div>
                </div>
              </div>
            </div>

            <!-- 龙头断层 -->
            <div v-if="props.row.details.leaderFaults && props.row.details.leaderFaults.length" class="detail-block">
              <div class="detail-header">
                <span class="detail-badge detail-badge--danger">题材龙头高度断层</span>
                <span class="detail-hint">昨龙头板块今最高连板 &lt; 2</span>
              </div>
              <div class="detail-table">
                <div class="row row-head">
                  <div class="cell header-cell w-25">板块</div>
                  <div class="cell header-cell w-25">昨最高板</div>
                  <div class="cell header-cell w-25">今最高板</div>
                  <div class="cell header-cell w-25">状态</div>
                </div>
                <div class="row" v-for="(fault, idx) in props.row.details.leaderFaults" :key="idx">
                  <div class="cell content-cell w-25">{{ fault.sector }}</div>
                  <div class="cell content-cell w-25">{{ fault.prevMaxBoard }}板</div>
                  <div class="cell content-cell w-25">{{ fault.nowMaxBoard }}板</div>
                  <div class="cell content-cell w-25 text-red">断层</div>
                </div>
              </div>
            </div>
          </div>
          <div v-else class="text-center text-muted p-4">
            暂无详细数据
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="date" label="日期" width="150" align="center" />
      <el-table-column label="命中规则" width="250" align="center" class-name="col-rules" label-class-name="col-rules-header">
        <template #default="scope">
          <div class="rules-list">
            <span
              v-for="(rule, index) in scope.row.rules"
              :key="index"
              class="rule-line"
            >
              {{ rule }}
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="summary" label="题材/数据概要 (涨停原因维度)">
        <template #default="scope">
          <div class="summary-text">{{ scope.row.summary }}</div>
        </template>
      </el-table-column>
    </el-table>
    
    <!-- Pagination -->
    <div class="pagination-bar text-right">
      <el-pagination
        layout="total, sizes, prev, pager, next, jumper"
        :total="sortedData.length"
        :page-sizes="[10, 20, 50, 100]"
        :page-size="20"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

// 保证第一行始终看到最新一天的数据（按日期倒序）
const sortedData = computed(() => {
  if (!props.data || !props.data.length) return []
  return [...props.data].sort((a, b) => (b.date || '').localeCompare(a.date || ''))
})

const expandedRowKeys = ref([])

const handleExpandChange = (_row, expandedRows) => {
  expandedRowKeys.value = expandedRows.map(r => r.date)
}
</script>

<style scoped lang="scss">
$switching-body: calc(var(--dash-content) + 2px);
$switching-head: calc(var(--dash-content) + 4px);
$switching-detail-head: calc(var(--dash-content) + 6px);

.switching-node-list {
  background: transparent;
  border-radius: 8px;
  padding: 0;
}

.rules-list {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  background: transparent !important;
  padding: 2px 4px;
}

.rule-line {
  display: inline-block;
  width: fit-content;
  max-width: 100%;
  white-space: normal;
  text-align: center;
  font-size: $switching-body;
  font-weight: 700;
  line-height: 1.4;
  padding: 5px 14px;
  margin: 0;
  border-radius: 10px;
  background: color-mix(in srgb, var(--dash-link) 12%, transparent) !important;
  border: 1.5px solid color-mix(in srgb, var(--dash-link) 36%, transparent);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--dash-link) 10%, transparent);
  color: var(--dash-link);
}

.expanded-details {
  width: 100%;
  background: transparent;
}

.detail-block {
  & + .detail-block {
    margin-top: 14px;
    padding-top: 14px;
    border-top: 2px solid var(--dash-grid-border);
  }
}

.detail-header {
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
}

.detail-badge {
  display: inline-block;
  font-size: $switching-body;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 4px;
  border: 1px solid transparent;
}

.detail-badge--warning {
  background: rgba(230, 162, 60, 0.1);
  border-color: rgba(230, 162, 60, 0.5);
  color: #e6a23c;
}

.detail-badge--danger {
  background: rgba(245, 108, 108, 0.1);
  border-color: rgba(245, 108, 108, 0.5);
  color: #f56c6c;
}

.detail-hint {
  font-size: $switching-body;
  color: var(--dash-text-sub);
  font-weight: 600;
}

.detail-table {
  width: 100%;
  border: 3px solid var(--dash-grid-border-accent);
  font-size: var(--dash-content);
  border-radius: 6px;
  overflow: hidden;
  background: transparent;

  .row {
    display: flex;
    border-bottom: 2px solid var(--detail-grid-line, var(--dash-grid-border));

    &:last-child {
      border-bottom: none;
    }
  }

  .row-head {
    background: transparent;
  }

  .cell {
    padding: 10px 12px;
    border-right: 2px solid var(--detail-grid-line, var(--dash-grid-border));
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    background: transparent !important;

    &:last-child {
      border-right: none;
    }
  }

  .header-cell {
    color: var(--dash-text-label);
    font-size: $switching-detail-head;
    font-weight: 800;
    letter-spacing: 0.02em;
  }

  .row-head .header-cell {
    padding-top: 12px;
    padding-bottom: 12px;
    border-bottom: 3px solid var(--dash-grid-border-accent);
  }

  .content-cell {
    color: var(--text-color-primary);
    font-size: $switching-body;
    font-weight: 600;
  }
}

.summary-text {
  font-size: $switching-body;
  line-height: 1.7;
  color: var(--text-color-primary);
  font-weight: 600;
}

.text-center { text-align: center; }
.text-right { text-align: right; }
.text-muted { color: var(--text-color-secondary); }
.text-red { color: #f56c6c; }
.p-4 { padding: 16px; }
.w-25 { width: 25%; }
.w-75 { width: 75%; }

.custom-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--card-bg-color);
  --el-table-expanded-cell-bg-color: var(--card-bg-color);
  --el-table-row-hover-bg-color: var(--card-bg-color);
  --el-fill-color-light: var(--card-bg-color);
  --el-fill-color-lighter: var(--card-bg-color);
  --detail-grid-line: var(--dash-grid-border);

  font-size: $switching-body;
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  overflow: hidden;
  background-color: var(--card-bg-color);

  :deep(.el-table__inner-wrapper),
  :deep(.el-table__body-wrapper),
  :deep(.el-table__header-wrapper) {
    background-color: var(--card-bg-color);
  }

  :deep(.el-table__header th.el-table__cell) {
    font-size: $switching-head;
    font-weight: 700;
    color: var(--text-color-primary);
    background-color: var(--card-bg-color) !important;
    height: 56px;
    border-bottom: 3px solid transparent !important;
    border-image: var(--dash-section-header-line) 1 !important;
  }

  :deep(.el-table__body td.el-table__cell),
  :deep(.col-rules.el-table__cell),
  :deep(.col-rules-header.el-table__cell) {
    font-size: $switching-body;
    font-weight: 600;
    padding: 12px 10px !important;
    color: var(--text-color-primary);
    background-color: var(--card-bg-color) !important;
    border-bottom: 1px dashed var(--dash-grid-border) !important;
  }

  :deep(.el-table__body td.el-table__cell .cell),
  :deep(.col-rules .cell) {
    background-color: transparent !important;
  }

  :deep(.rules-list) {
    background-color: transparent !important;
  }

  :deep(.el-table__body tr:last-child td) {
    border-bottom: none !important;
  }

  :deep(.el-table__body tr:hover > td.el-table__cell) {
    background-color: var(--card-bg-color) !important;
    border-bottom-color: var(--dash-grid-border) !important;
  }

  :deep(.el-table__expanded-cell.el-table__cell) {
    padding: 12px 16px !important;
    background-color: var(--card-bg-color) !important;
    font-size: $switching-body;
  }

  :deep(.el-table__row) {
    background-color: var(--card-bg-color);
  }
}

:global(html.dark[data-theme='tech'] .switching-node-list .custom-table),
:global(html.dark[data-theme='tech'] .switching-node-list .detail-table) {
  --detail-grid-line: rgba(88, 166, 255, 0.42);
}

.pagination-bar {
  margin-top: 16px;
  background: transparent !important;

  :deep(.el-pagination) {
    font-size: var(--dash-content-sm);
  }

  :deep(.el-pagination__total),
  :deep(.el-pagination__sizes),
  :deep(.el-pager li),
  :deep(.el-pagination__jump) {
    font-size: var(--dash-content-sm);
    font-weight: 600;
    color: var(--dash-text-label);
  }
}
</style>
