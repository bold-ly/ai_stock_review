<template>
  <div class="theme-echelon-page">
    <!-- 顶部操作栏 -->
    <header class="page-header header-actions">
      <el-date-picker
        v-model="currentDate"
        type="date"
        placeholder="选择日期"
        format="YYYY-MM-DD"
        value-format="YYYY-MM-DD"
        class="date-picker"
        @change="fetchData"
      />
      <el-button @click="refreshData" class="refresh-btn">
        <el-icon><Refresh /></el-icon> 刷新
      </el-button>
    </header>

    <!-- 主内容区：统计 + 图例 + 梯队列表统一外框 -->
    <section class="main-panel">
      <!-- 统计卡片区 -->
      <div class="stats-panel">
        <div class="stats-row" v-loading="statsLoading">
      <div class="stat-card stat-card-0">
        <div class="stat-icon-wrapper red">
          <i class="el-icon">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M4 19V5C4 4.44772 4.44772 4 5 4H19" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M7 15L12 10L16 14L21 9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </i>
        </div>
        <div class="stat-content">
          <div class="stat-title">今日涨停总数</div>
          <div class="stat-value text-red">{{ statsData.limitUpCount }}</div>
        </div>
      </div>

      <div class="stat-card stat-card-1">
        <div class="stat-icon-wrapper blue">
          <i class="el-icon">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M21 9L15 3M21 9H15M21 9L11 19L6 14L3 17" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </i>
        </div>
        <div class="stat-content">
          <div class="stat-title">上涨概念</div>
          <div class="stat-value text-blue">{{ statsData.upSectorCount }}</div>
        </div>
      </div>

      <div class="stat-card stat-card-2">
        <div class="stat-icon-wrapper yellow">
          <i class="el-icon">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M3 12H6L9 3L15 21L18 12H21" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </i>
        </div>
        <div class="stat-content">
          <div class="stat-title">活跃题材</div>
          <div class="stat-value text-yellow">{{ statsData.activeThemeCount }}</div>
        </div>
      </div>
        </div>
      </div>

      <!-- 梯队图例与说明 -->
      <div class="legend-panel">
        <div class="echelon-legend">
          <div class="legend-item">
            <div class="color-block is-lianban"></div>
            <span>今日首封涨停股</span>
          </div>
          <div class="legend-divider">|</div>
          <div class="legend-item">
            <div class="color-block is-new"></div>
            <span>今日新涨停股</span>
          </div>
          <div class="legend-divider">|</div>
          <div class="legend-item">
            <div class="color-block is-yesterday"></div>
            <span>昨日涨停股（今日未涨停）</span>
          </div>
          <div class="legend-divider">&nbsp;</div>
          <div class="legend-item text-muted">
            <el-icon><MagicStick /></el-icon>
            <span>题材内按首封时间排序</span>
          </div>
        </div>
      </div>

      <!-- 梯队列表主体区 -->
      <div class="echelon-panel">
        <div class="echelon-container" v-loading="listLoading">
          <div class="echelon-header">
            <div class="header-col-left">板块名称</div>
            <div class="header-col-right">涨停股票明细</div>
          </div>

          <div class="echelon-body">
            <div class="echelon-row" v-for="(sector, index) in listData" :key="sector.id">
              <div class="sector-info">
                <div class="sector-rank">{{ index + 1 }}</div>
                <div class="sector-details">
                  <div class="sector-name">{{ sector.name }}</div>
                  <div class="sector-counts">
                    <span class="count-today">今日 <span class="text-red">{{ sector.todayCount }}</span> 个</span>
                    <span class="count-yesterday">昨日 {{ sector.yesterdayCount }}个</span>
                  </div>
                </div>
              </div>

              <div class="stocks-scroll-wrapper">
                <div class="stock-col" v-for="(pair, idx) in sector.stockPairs" :key="idx">
                  <template v-if="pair.today">
                    <div class="stock-card" :class="getStockTypeClass(pair.today.type)">
                      <div class="stock-card-left">
                        <div class="stock-name">{{ pair.today.name }}</div>
                        <div class="stock-info-row">
                          <span class="stock-code">{{ pair.today.code }}</span>
                          <span v-if="pair.today.time" class="stock-divider">|</span>
                          <span v-if="pair.today.time" class="stock-time">首封 {{ pair.today.time }}</span>
                        </div>
                      </div>
                      <div class="stock-card-right">
                        <span class="stock-badge">{{ pair.today.desc }}</span>
                      </div>
                    </div>
                  </template>
                  <template v-else>
                    <div class="stock-card-empty"></div>
                  </template>

                  <template v-if="pair.today && pair.yesterday">
                    <div class="stock-card" :class="getStockTypeClass(pair.yesterday.type)">
                      <div class="stock-card-left">
                        <div class="stock-name">{{ pair.yesterday.name }}</div>
                        <div class="stock-info-row">
                          <span class="stock-code">{{ pair.yesterday.code }}</span>
                          <span v-if="pair.yesterday.time" class="stock-divider">|</span>
                          <span v-if="pair.yesterday.time" class="stock-time">首封 {{ pair.yesterday.time }}</span>
                        </div>
                      </div>
                      <div class="stock-card-right">
                        <span class="stock-badge">{{ pair.yesterday.desc }}</span>
                      </div>
                    </div>
                  </template>
                </div>
              </div>
            </div>
            <el-empty v-if="listData.length === 0" description="暂无数据" />
          </div>

          <div class="footer-pagination">
            <div class="sort-rule">
              排序规则：同一题材内按首封时间升序，首封相同时按连板数降序排列
            </div>
            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :page-sizes="[10, 20, 50, 100]"
              layout="total, sizes, prev, pager, next, jumper"
              :total="totalCount"
              @size-change="handleSizeChange"
              @current-change="handleCurrentChange"
            />
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Refresh, MagicStick } from '@element-plus/icons-vue'
import { getThemeEchelonStats, getThemeEchelonList } from '@/api/themeEchelon'

import { getLatestDate } from '@/utils/dateDefaults'

const currentDate = ref(getLatestDate())
const statsLoading = ref(false)
const listLoading = ref(false)

const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)

const statsData = ref({
  limitUpCount: 0,
  upSectorCount: 0,
  activeThemeCount: 0
})

const listData = ref([])

const getStockTypeClass = (type) => {
  const classMap = {
    'lianban': 'is-lianban',
    'new': 'is-new',
    'yesterday': 'is-yesterday'
  }
  return classMap[type] || ''
}

const getTextColorClass = (type) => {
  const classMap = {
    'lianban': 'text-red',
    'new': 'text-blue',
    'yesterday': 'text-yellow'
  }
  return classMap[type] || ''
}

const fetchStats = async () => {
  statsLoading.value = true
  try {
    const res = await getThemeEchelonStats(currentDate.value)
    if (res && res.success) {
      statsData.value = res.data
    }
  } catch (error) {
    console.error('获取题材梯队统计失败:', error)
  } finally {
    statsLoading.value = false
  }
}

const fetchList = async () => {
  listLoading.value = true
  try {
    const res = await getThemeEchelonList({
      date: currentDate.value,
      page: currentPage.value,
      pageSize: pageSize.value
    })
    if (res && res.success) {
      listData.value = res.data.list || []
      totalCount.value = res.data.total || 0
    }
  } catch (error) {
    console.error('获取题材梯队列表失败:', error)
  } finally {
    listLoading.value = false
  }
}

const fetchData = () => {
  fetchStats()
  fetchList()
}

const refreshData = () => {
  fetchData()
}

const handleSizeChange = (val) => {
  pageSize.value = val
  fetchList()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchList()
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.theme-echelon-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background-color: var(--page-bg-color);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

.page-header,
.main-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.25),
    0 2px 16px rgba(59, 113, 255, 0.18);
}

.main-panel {
  display: flex;
  flex-direction: column;
}

.stats-panel,
.legend-panel,
.echelon-panel {
  flex-shrink: 0;
  border: none;
  border-radius: 0;
  box-shadow: none;
  background: transparent;
  overflow: visible;
}

.stats-panel {
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.legend-panel {
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.header-actions {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  padding: 18px 22px;
  gap: 14px;
}

.date-picker {
  width: 160px;
}

.date-picker :deep(.el-input__inner) {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
}

.refresh-btn {
  color: #fff;
  background-color: var(--dash-link);
  border-color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.stats-row {
  display: flex;
  gap: 0;
}

.stat-card {
  flex: 1;
  display: flex;
  position: relative;
  align-items: center;
  padding: 24px 30px;
  background: transparent;
  border: none;
  border-radius: 0;
  box-shadow: none;
  overflow: hidden;
}

.stat-card:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 16px;
  right: 0;
  bottom: 16px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.stat-icon-wrapper {
  position: absolute;
  right: -20px;
  top: 50%;
  transform: translateY(-50%);
  width: 120px;
  height: 120px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0.15;
}

.stat-icon-wrapper i {
  font-size: 60px;
}

.stat-icon-wrapper.red { background-color: #F56C6C; color: #F56C6C; }
.stat-icon-wrapper.blue { background-color: var(--dash-link); color: var(--dash-link); }
.stat-icon-wrapper.yellow { background-color: #E6A23C; color: #E6A23C; }

.stat-content {
  position: relative;
  z-index: 1;
}

.stat-title {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  margin-bottom: 10px;
  font-weight: 700;
}

.stat-value {
  font-size: var(--dash-number-stat);
  font-weight: 800;
}

.text-red { color: #F56C6C !important; }
.text-blue { color: var(--dash-link) !important; }
.text-yellow { color: #E6A23C !important; }
.text-muted { color: var(--dash-text-label); font-size: var(--dash-content-sm); font-weight: 600; }

.legend-panel {
  padding: 0;
}

/* 梯队图例 */
.echelon-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  background: transparent;
  padding: 16px 22px;
  border: none;
  border-radius: 0;
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
}

.legend-item {
  display: flex;
  align-items: center;
}

.legend-divider {
  margin: 0 12px;
  color: var(--dash-grid-border);
}

.color-block {
  width: 5px;
  height: 18px;
  margin-right: 8px;
  border-radius: 2px;
}

.echelon-panel {
  padding: 0;
}

/* 列表区 */
.echelon-container {
  background: transparent;
  border: none;
  border-radius: 0;
  box-shadow: none;
}

.echelon-header {
  display: flex;
  background-color: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
  padding: 16px 0;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.header-col-left {
  width: 220px;
  padding-left: 30px;
  flex-shrink: 0;
  position: relative;
  box-sizing: border-box;
}

.header-col-left::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.header-col-right {
  flex: 1;
  padding-left: 24px;
  box-sizing: border-box;
}

.echelon-body {
  padding-bottom: 0;
}

.echelon-row {
  display: flex;
  border-bottom: 1px solid var(--dash-grid-border);
  padding: 0;
}

.echelon-row:last-child {
  border-bottom: none;
}

.sector-info {
  display: flex;
  width: 220px;
  flex-shrink: 0;
  padding-left: 20px;
  padding-top: 18px;
  padding-bottom: 18px;
  align-items: center;
  position: relative;
  box-sizing: border-box;
}

.sector-info::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.sector-rank {
  width: 32px;
  height: 32px;
  background-color: var(--dash-link);
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  margin-right: 14px;
  flex-shrink: 0;
}

.sector-name {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 4px;
}

.sector-counts {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
}

.count-today {
  margin-right: 10px;
}

.stocks-scroll-wrapper {
  flex: 1;
  display: flex;
  overflow-x: auto;
  gap: 0;
  padding-right: 20px;
}

.stocks-scroll-wrapper::-webkit-scrollbar {
  height: 6px;
}
.stocks-scroll-wrapper::-webkit-scrollbar-thumb {
  background-color: var(--dash-grid-border);
  border-radius: 3px;
}
.stocks-scroll-wrapper::-webkit-scrollbar-track {
  background-color: var(--dash-box-bg);
}

.stock-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex-shrink: 0;
  width: 280px;
  padding: 18px 22px;
  border-right: 1px solid var(--dash-grid-border);
  justify-content: center;
  box-sizing: border-box;
}

.stock-card-empty {
  height: 76px;
  width: 100%;
  box-sizing: border-box;
  pointer-events: none;
}

.stock-card {
  width: 100%;
  box-sizing: border-box;
  padding: 14px 16px;
  border-radius: 8px;
  border-left: 4px solid;
  flex-shrink: 0;
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  align-items: center;
  height: 76px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  background-color: var(--dash-box-bg);
  transition: all 0.2s ease-in-out;
}

.stock-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.08);
}

.stock-card-left {
  display: flex;
  flex-direction: column;
  gap: 4px;
  justify-content: center;
  overflow: hidden;
  flex: 1;
  margin-right: 8px;
}

.stock-name {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stock-info-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
}

.stock-divider {
  color: var(--dash-grid-border);
}

.stock-time {
  color: var(--dash-text-label);
}

.stock-card-right {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.stock-badge {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 12px;
  background-color: #feecef;
  color: #f56c6c;
  white-space: nowrap;
  border: 1px solid rgba(245, 108, 108, 0.15);
}

.footer-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 22px;
  border-top: 1px solid var(--dash-grid-border);
  background-color: transparent;
  border-radius: 0;
  flex-wrap: wrap;
  gap: 12px;
}

.sort-rule {
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

.is-lianban {
  border-left-color: #F56C6C;
  background-color: rgba(245, 108, 108, 0.12);
}

.is-new {
  border-left-color: var(--dash-link);
  background-color: rgba(59, 113, 255, 0.12);
}

.is-yesterday {
  border-left-color: #E6A23C;
  background-color: rgba(230, 162, 60, 0.12);
}

.color-block.is-lianban { background-color: #F56C6C; }
.color-block.is-new { background-color: var(--dash-link); }
.color-block.is-yesterday { background-color: #E6A23C; }

@media (max-width: 768px) {
  .stats-row {
    flex-direction: column;
  }

  .stat-card::after {
    display: none;
  }
}
</style>