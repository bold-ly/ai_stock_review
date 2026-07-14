<template>
  <div class="theme-search-page">
    
    <!-- 上半部分：KPL题材库 -->
    <div class="search-module kpl-module">
      <h2 class="module-title">KPL题材库</h2>
      <div class="search-box">
        <el-input
          v-model="kplKeyword"
          placeholder="输入题材名称进行搜索，支持自动完成功能"
          class="custom-search-input"
          @keyup.enter="handleKplSearch"
        >
          <template #suffix>
            <el-icon class="search-icon" @click="handleKplSearch"><Search /></el-icon>
          </template>
        </el-input>
      </div>
    </div>

    <!-- 下半部分：题材搜索 -->
    <div class="search-module theme-module">
      <h2 class="module-title">题材搜索</h2>
      <div class="search-box with-button">
        <el-input
          v-model="themeKeyword"
          placeholder="输入关键词如“机器人”搜索单个题材，输入“机器人,芯片”搜索多个题材"
          class="custom-search-input"
          @keyup.enter="handleThemeSearch"
        />
        <el-button type="primary" class="search-btn" @click="handleThemeSearch">
          <el-icon><Search /></el-icon> 搜索
        </el-button>
      </div>
      <div class="search-hint">
        <el-icon><Warning /></el-icon> 搜索说明：输入关键词如“机器人”搜索单个题材，输入“机器人,芯片”搜索多个题材
      </div>

      <!-- 搜索结果表格 -->
      <div v-if="hasSearchedTheme" class="search-result-area">
        <div class="result-header">
          <div class="result-count">
            <el-icon><Document /></el-icon> 搜索结果：共 {{ totalCount }} 条数据
          </div>
          <div class="result-tip">
            <el-icon><Warning /></el-icon> 提示：前三列（最后涨停时间-股票代码-股票名称）已锁定，其他列可横向滚动，支持排序
          </div>
        </div>

        <div class="table-wrap">
          <table class="result-table">
            <thead>
              <tr>
                <th class="col-fixed col-time">最后涨停时间 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-fixed col-code">股票代码 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-fixed col-name">股票名称 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-biz">主营业务 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-theme">题材 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-limitinfo">涨停信息 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-limitreason">涨停原因 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-limitexp">涨停解读 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-sectorreason">板块原因 <el-icon class="sort-icon"><Sort /></el-icon></th>
                <th class="col-scroll col-limitanalysis">涨停分析 <el-icon class="sort-icon"><Sort /></el-icon></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingTheme" class="empty-row">
                <td colspan="10">加载中...</td>
              </tr>
              <tr v-else-if="themeList.length === 0" class="empty-row">
                <td colspan="10">暂无数据</td>
              </tr>
              <tr v-for="row in themeList" :key="row.stockCode" class="data-row">
                <td class="col-fixed col-time"><span class="time-text">{{ row.lastLimitTime }}</span></td>
                <td class="col-fixed col-code"><span class="code-text">{{ row.stockCode }}</span></td>
                <td class="col-fixed col-name"><span class="stock-link">{{ row.stockName }}</span></td>
                
                <td class="col-scroll col-biz">
                  <el-tooltip effect="dark" :content="row.mainBusiness" placement="top" :max-width="400">
                    <div class="text-truncate">{{ row.mainBusiness }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-theme">
                  <el-tooltip effect="dark" :content="row.theme" placement="top" :max-width="400">
                    <div class="text-truncate theme-text">{{ row.theme }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-limitinfo">
                  <el-tooltip effect="dark" :content="row.limitInfo" placement="top" :max-width="400">
                    <div class="text-truncate limit-info-badge" v-if="row.limitInfo !== '-'">{{ row.limitInfo }}</div>
                    <div v-else>-</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-limitreason">
                  <el-tooltip effect="dark" :content="row.limitReason" placement="top" :max-width="400">
                    <div class="text-truncate reason-text">{{ row.limitReason }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-limitexp">
                  <el-tooltip effect="dark" :content="row.limitExplanation" placement="top" :max-width="400">
                    <div class="text-truncate">{{ row.limitExplanation }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-sectorreason">
                  <el-tooltip effect="dark" :content="row.sectorReason" placement="top" :max-width="400">
                    <div class="text-truncate sector-reason-text">{{ row.sectorReason }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-limitanalysis">
                  <el-tooltip effect="dark" :content="row.limitAnalysis" placement="top" :max-width="400">
                    <div class="text-truncate theme-text">{{ row.limitAnalysis }}</div>
                  </el-tooltip>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="table-pagination">
          <span class="total-text">第 {{(currentPage-1)*pageSize + 1}}-{{Math.min(currentPage*pageSize, totalCount)}} 条，共 {{ totalCount }} 条数据</span>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[20, 50, 100]"
            :total="totalCount"
            layout="prev, pager, next, sizes, jumper"
            background
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
    </div>

    <!-- KPL题材库弹窗 -->
    <KplThemeDialog
      v-model:visible="kplDialogVisible"
      :keyword="currentKplKeyword"
    />

  </div>
</template>

<script setup>
import { ref } from 'vue'
import { Search, Sort, Warning, Document } from '@element-plus/icons-vue'
import KplThemeDialog from '@/components/theme/KplThemeDialog.vue'
import { searchThemeStocks } from '@/api/themeSearch'

// KPL题材库相关
const kplKeyword = ref('')
const kplDialogVisible = ref(false)
const currentKplKeyword = ref('')

const handleKplSearch = () => {
  if (!kplKeyword.value.trim()) return
  currentKplKeyword.value = kplKeyword.value.trim()
  kplDialogVisible.value = true
}

// 题材搜索相关
const themeKeyword = ref('')
const hasSearchedTheme = ref(false)
const loadingTheme = ref(false)
const themeList = ref([])
const currentPage = ref(1)
const pageSize = ref(50)
const totalCount = ref(0)

const fetchThemeData = async () => {
  loadingTheme.value = true
  hasSearchedTheme.value = true
  try {
    const res = await searchThemeStocks({
      keyword: themeKeyword.value.trim(),
      page: currentPage.value,
      pageSize: pageSize.value
    })
    if (res && res.success) {
      themeList.value = res.data.items || []
      totalCount.value = res.data.total || 0
    }
  } catch (error) {
    console.error('搜索题材失败:', error)
    themeList.value = []
  } finally {
    loadingTheme.value = false
  }
}

const handleThemeSearch = () => {
  if (!themeKeyword.value.trim()) return
  currentPage.value = 1
  fetchThemeData()
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
  fetchThemeData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchThemeData()
}
</script>

<style scoped>
.theme-search-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  display: flex;
  flex-direction: column;
  gap: 20px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  box-sizing: border-box;
}

.search-module {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
  padding: 32px 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.module-title {
  color: var(--dash-link);
  font-size: var(--dash-card-title);
  font-weight: 700;
  margin-bottom: 28px;
  margin-top: 0;
}

.search-box {
  width: 680px;
  max-width: 100%;
}

.custom-search-input :deep(.el-input__wrapper) {
  border-radius: 22px;
  padding: 0 24px;
  height: 48px;
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
  font-size: var(--dash-content);
}

.custom-search-input :deep(.el-input__inner) {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
}

.custom-search-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--dash-link) inset;
}

.search-icon {
  font-size: 22px;
  color: var(--dash-link);
  cursor: pointer;
}

.with-button {
  display: flex;
  align-items: center;
}

.with-button .custom-search-input :deep(.el-input__wrapper) {
  border-radius: 22px 0 0 22px;
}

.search-btn {
  border-radius: 0 22px 22px 0;
  height: 48px;
  padding: 0 28px;
  background-color: var(--dash-link);
  border-color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 600;
}

.search-hint {
  margin-top: 16px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
}

.search-result-area {
  width: 100%;
  margin-top: 32px;
  border-top: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  padding-top: 20px;
}

.result-header {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
  font-size: var(--dash-content-sm);
}

.result-count {
  color: #67c23a;
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  font-size: var(--dash-content);
}

.result-tip {
  color: #e6a23c;
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--dash-grid-border);
  border-right: none;
}

.result-table {
  width: 100%;
  min-width: 1600px;
  border-collapse: collapse;
  table-layout: fixed;
}

.result-table th,
.result-table td {
  padding: 14px 12px;
  border-bottom: 1px solid var(--dash-grid-border);
  border-right: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content);
  font-weight: 600;
  text-align: left;
  vertical-align: middle;
  color: var(--text-color-primary);
}

.result-table th {
  background-color: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.result-table tbody tr:hover {
  background-color: var(--dash-box-hover);
}

.empty-row td {
  text-align: center;
  padding: 40px 0;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
}

.col-fixed {
  position: sticky;
  background-color: inherit;
  z-index: 1;
}

.result-table th.col-fixed {
  background-color: var(--dash-box-bg);
  z-index: 2;
}

.col-time { left: 0; width: 120px; }
.col-code { left: 120px; width: 88px; }
.col-name { left: 208px; width: 96px; }

.col-name {
  border-right: 3px solid transparent !important;
  border-image: var(--dash-grid-v-line) 1 !important;
}

.col-biz { width: 190px; }
.col-theme { width: 190px; }
.col-limitinfo { width: 108px; }
.col-limitreason { width: 108px; }
.col-limitexp { width: 190px; }
.col-sectorreason { width: 190px; }
.col-limitanalysis { width: 190px; }

.sort-icon {
  color: var(--dash-link);
  cursor: pointer;
  vertical-align: middle;
  font-size: var(--dash-content-sm);
}

.time-text {
  color: var(--dash-link);
  font-weight: 700;
}

.code-text {
  color: var(--text-color-primary);
  font-weight: 700;
}

.stock-link {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
}

.stock-link:hover {
  text-decoration: underline;
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.theme-text {
  color: #67c23a;
  font-weight: 600;
}

.limit-info-badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 4px;
  border: 1px solid #e6a23c;
  color: #e6a23c;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  background-color: rgba(230, 162, 60, 0.12);
}

.reason-text {
  color: #f56c6c;
  font-size: var(--dash-content);
  font-weight: 600;
}

.sector-reason-text {
  color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 600;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 20px;
  gap: 16px;
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>
