<template>
  <div class="echelon-matrix-container">
    <div class="matrix-header">
      <div class="filter-group">
        <span class="filter-label"><el-icon><Filter /></el-icon> 选择日期</span>
        <el-date-picker
          v-model="queryParams.date"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker"
        />
        <span class="filter-label ml-4">查询天数</span>
        <el-radio-group v-model="queryParams.days" class="days-group">
          <el-radio-button label="30">30天</el-radio-button>
          <el-radio-button label="90">90日</el-radio-button>
          <el-radio-button label="120">120日</el-radio-button>
        </el-radio-group>
        <el-button type="primary" @click="fetchData" class="ml-4">查询</el-button>
        <span class="header-tip ml-4">表格显示以 {{ queryParams.date || '当前选择' }} 为结束日期的前{{ queryParams.days }}天的涨停梯队分布，固定显示1-15板，点击单元格查看个股详情</span>
      </div>
    </div>

    <div class="legend-bar">
      <div class="legends">
        <div 
          v-for="i in 6" :key="i"
          class="legend-item"
          :class="{ 'is-disabled': !activeTypes.includes(i) }"
          @click="toggleType(i)"
        >
          <div class="color-box" :class="'type-' + i"></div>
          <span>{{ i }}板</span>
        </div>
        <span class="legend-tip">注：该表可通过点击图标控制是否显示对应颜色（要做交互），被点击关闭的要由原来的颜色变白底黑字</span>
      </div>
      <div class="legend-action">点击查看股票详情</div>
    </div>

    <div class="matrix-body" v-loading="loading">
      <div class="matrix-table-wrapper">
        <table class="matrix-table">
          <thead>
            <tr>
              <th class="sticky-col">日期</th>
              <th v-for="date in matrixData.dates" :key="date">| {{ date }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, rIndex) in matrixData.rows" :key="rIndex">
              <td class="sticky-col font-bold">{{ row.level }}</td>
              <td v-for="(cell, cIndex) in row.cells" :key="cIndex">
                <div v-if="cell && isTypeActive(rIndex + 1)" class="cell-box" :class="getCellClass(cell, rIndex + 1)" :title="cell.text">
                  {{ cell.text }}
                </div>
                <div v-else-if="cell && !isTypeActive(rIndex + 1)" class="cell-hidden"></div>
                <div v-else class="cell-empty">-</div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { Filter } from '@element-plus/icons-vue'
import { getEchelonMatrix } from '@/api/leaderEchelon'

const queryParams = reactive({
  date: new Date().toISOString().slice(0, 10),
  days: '30'
})

const loading = ref(false)
const matrixData = ref({ dates: [], rows: [] })
const activeTypes = ref([1, 2, 3, 4, 5, 6])

const toggleType = (type) => {
  const index = activeTypes.value.indexOf(type)
  if (index > -1) {
    activeTypes.value.splice(index, 1)
  } else {
    activeTypes.value.push(type)
  }
}

const getCellClass = (cell, boardLevel) => {
  // 根据行板级确定颜色类型：1~6板各自对应 type-1~type-6，7板以上用 type-6
  const type = Math.min(boardLevel, 6)
  return `type-${type}-bg`
}

const isTypeActive = (boardLevel) => {
  const type = Math.min(boardLevel, 6)
  return activeTypes.value.includes(type)
}

const fetchData = async () => {
  loading.value = true
  try {
    const res = await getEchelonMatrix(queryParams)
    if (res.success) {
      matrixData.value = res.data
    }
  } catch (error) {
    console.error('获取矩阵数据失败', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.echelon-matrix-container {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 20px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.matrix-header {
  margin-bottom: 16px;
}
.filter-group {
  display: flex;
  align-items: center;
}
.filter-label {
  font-size: 14px;
  color: #606266;
  margin-right: 8px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.ml-4 { margin-left: 16px; }
.date-picker { width: 150px; }
.days-group { margin-left: 8px; }
.header-tip {
  font-size: 13px;
  color: #909399;
}

.legend-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  border-top: 1px solid #ebeef5;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 16px;
}
.legends {
  display: flex;
  align-items: center;
  gap: 16px;
}
.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  cursor: pointer;
  user-select: none;
}
.color-box {
  width: 16px;
  height: 16px;
  border-radius: 2px;
}
.legend-tip {
  font-size: 12px;
  color: #f56c6c;
  margin-left: 16px;
}
.legend-action {
  font-size: 13px;
  color: #909399;
}

/* Color definitions */
.type-1, .type-1-bg { background-color: #f56c6c; color: #fff; }
.type-2, .type-2-bg { background-color: #8e44ad; color: #fff; }
.type-3, .type-3-bg { background-color: #e6a23c; color: #fff; }
.type-4, .type-4-bg { background-color: #3498db; color: #fff; }
.type-5, .type-5-bg { background-color: #2ecc71; color: #fff; }
.type-6, .type-6-bg { background-color: #1abc9c; color: #fff; }

.legend-item.is-disabled .color-box {
  background-color: #f0f2f5 !important;
  border: 1px solid #dcdfe6;
}

.matrix-table-wrapper {
  width: 100%;
  overflow-x: auto;
}
.matrix-table {
  width: 100%;
  border-collapse: collapse;
  text-align: center;
  font-size: 13px;
  white-space: nowrap;
}
.matrix-table th {
  padding: 12px 8px;
  color: #909399;
  font-weight: normal;
  border-bottom: 1px solid #ebeef5;
}
.matrix-table td {
  padding: 8px;
  border-bottom: 1px solid #f5f7fa;
  min-width: 80px;
  vertical-align: middle;
}
.sticky-col {
  position: sticky;
  left: 0;
  background-color: #fff;
  z-index: 1;
  text-align: left;
  padding-left: 16px !important;
  width: 60px;
  color: #303133;
}
.font-bold {
  font-weight: bold;
}
.cell-box {
  padding: 6px 4px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
  font-weight: 500;
  word-wrap: break-word;
  white-space: normal;
  max-width: 100px;
  margin: 0 auto;
  line-height: 1.3;
}
.cell-box:hover {
  opacity: 0.8;
}
.cell-hidden {
  min-height: 20px;
}
.default-cell {
  background-color: transparent;
  color: #303133;
  font-weight: bold;
}
.disabled-cell {
  background-color: #fff;
  color: #303133;
  border: 1px solid #dcdfe6;
}
.cell-empty {
  color: #c0c4cc;
}
</style>
