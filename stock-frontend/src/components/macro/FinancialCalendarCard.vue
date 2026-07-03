<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><Calendar /></el-icon>
          <span class="header-title">今日财经日历 · {{ currentDate }}</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详细</span>
      </div>
    </template>

    <div class="table-container">
      <el-table 
        :data="calendarEvents" 
        style="width: 100%" 
        size="small" 
        :show-header="false"
        @row-click="handleRowClick"
        row-class-name="clickable-row"
      >
        <el-table-column prop="time" width="60" />
        <el-table-column prop="country" width="40">
          <template #default="scope">
            <span class="country-code">{{ scope.row.country }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="event" />
        <el-table-column prop="previous" align="right" width="60" />
        <el-table-column prop="forecast" align="right" width="60" />
        <el-table-column prop="actual" align="right" width="60">
          <template #default="scope">
            <span :class="scope.row.actualClass">{{ scope.row.actual }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { Calendar } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'calendar',
    title: '今日财经日历详情',
    icon: 'Calendar'
  })
}

const handleRowClick = (row) => {
  emit('show-detail', {
    type: 'calendar',
    title: row.event,
    icon: 'Calendar'
  })
}

const currentDate = ref('2026-06-16')

const calendarEvents = ref([
  { time: '09:30', country: 'CN', event: '5月房价指数同比', previous: '-3.4%', forecast: '-3.5%', actual: '-3.5%', actualClass: 'up-text' },
  { time: '10:00', country: 'CN', event: '5月工业增加值同比', previous: '4.3%', forecast: '4.7%', actual: '4.1%', actualClass: 'up-text' },
  { time: '10:00', country: 'CN', event: '5月社会消费品零售同比', previous: '0%', forecast: '0.8%', actual: '0.2%', actualClass: 'up-text' },
  { time: '20:30', country: 'US', event: '5月营建许可月率', previous: '4.4%', forecast: '-0.8%', actual: '待发布', actualClass: 'down-text' }
])
</script>

<style scoped>
.macro-card {
  height: 100%;
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 15px;
  color: #409eff;
  cursor: pointer;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.header-icon {
  margin-right: 8px;
  color: #f56c6c;
  font-size: 20px;
}

.country-code {
  color: #909399;
  font-size: 14px;
}

.up-text {
  color: #f56c6c;
  font-weight: bold;
}

.down-text {
  color: #67c23a;
  font-weight: bold;
}

.table-container {
  padding-bottom: 10px;
}

:deep(.clickable-row) {
  cursor: pointer;
  transition: background-color 0.2s;
}

:deep(.clickable-row:hover) {
  background-color: var(--dash-box-hover);
}

:deep(.el-table__row > td) {
  padding: 12px 0;
  border-bottom: 1px dashed var(--border-color-lighter);
}

:deep(.el-table__row:last-child > td) {
  border-bottom: none;
}
</style>
