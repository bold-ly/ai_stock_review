<template>
  <div class="news-cycle-container">
    <!-- 顶部汇总看板 -->
    <div class="overview-panel">
      <div class="summary-grid">
        <div class="summary-cell">
          <div class="card-decor bg-pink"></div>
          <div class="summary-content">
            <div class="summary-title">监测题材总数</div>
            <div class="summary-value">
              <span class="num">{{ summaryData.totalMonitored || '--' }}</span>
              <span class="unit">个</span>
            </div>
            <div class="summary-desc text-danger">{{ summaryData.totalDesc || '--' }}</div>
          </div>
        </div>
        <div class="summary-cell">
          <div class="card-decor bg-blue"></div>
          <div class="summary-content">
            <div class="summary-title">近5日新增题材</div>
            <div class="summary-value">
              <span class="num">{{ summaryData.newIn5Days || '--' }}</span>
              <span class="unit">个</span>
            </div>
            <div class="summary-desc text-danger">
              <el-icon v-if="summaryData.newTrend === 'up'" class="trend-icon"><CaretTop /></el-icon>
              {{ summaryData.newDesc || '--' }}
            </div>
          </div>
        </div>
        <div class="summary-cell">
          <div class="card-decor bg-orange"></div>
          <div class="summary-content">
            <div class="summary-title">持续热点</div>
            <div class="summary-value">
              <span class="num">{{ summaryData.avgDuration || '--' }}</span>
              <span class="unit">天</span>
            </div>
            <div class="summary-desc text-warning">{{ summaryData.durationDesc || '--' }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 主体分析区域 -->
    <div class="main-panel">
      <div class="main-header">
        <div class="header-left">
          <div class="title-with-icon">
            <el-icon color="var(--dash-link)" :size="22" class="mr-2"><Collection /></el-icon>
            <span class="title-text">题材周期分析</span>
          </div>
          <div class="header-date-group">
            <span class="date-label">分析日期</span>
            <el-date-picker
              v-model="analysisDate"
              type="date"
              placeholder="选择日期"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              size="small"
              :clearable="false"
              :prefix-icon="Calendar"
              class="cycle-date-picker"
            />
          </div>
          <span class="header-tip">点击左侧题材查看详情</span>
        </div>
        <div class="header-right">
          <el-radio-group v-model="filterType" class="custom-radio-group">
            <el-radio-button label="all">全部</el-radio-button>
            <el-radio-button label="new">近5日新增</el-radio-button>
            <el-radio-button label="hot">持续热点</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <div class="content-grid">
        <!-- 左侧列表 -->
        <div class="list-col">
          <div class="search-box">
            <el-input
              v-model="searchQuery"
              placeholder="搜索题材名称..."
              :prefix-icon="Search"
              clearable
            />
          </div>

          <div class="topic-list" v-loading="loadingList">
            <div
              v-for="item in filteredList"
              :key="item.id"
              class="topic-item"
              :class="{ 'is-active': activeTopicId === item.id }"
              @click="handleSelectTopic(item)"
            >
              <div class="item-header">
                <span class="item-title">{{ item.title }}</span>
                <div class="item-tags">
                  <el-tag
                    v-for="(tag, index) in item.tags"
                    :key="index"
                    :type="tag.type"
                    size="small"
                    effect="light"
                    round
                    class="custom-tag"
                  >
                    {{ tag.label }}
                  </el-tag>
                </div>
              </div>
              <div class="item-reason">涨停题材原因：{{ item.reason }}</div>
            </div>
            <el-empty v-if="filteredList.length === 0" description="暂无符合条件的题材数据" />
          </div>
        </div>

        <!-- 右侧详情 -->
        <div class="detail-col">
          <div class="detail-container" v-loading="loadingDetail">
            <template v-if="activeTopicId && detailData">
              <div class="detail-header">题材详情</div>

              <div class="detail-section">
                <div class="section-title">
                  <el-icon color="#E6A23C" class="mr-1"><Timer /></el-icon>
                  周期信息
                </div>
                <div class="info-list">
                  <div class="info-row">
                    <span class="info-label">题材名称</span>
                    <span class="info-value font-bold">{{ detailData.name }}</span>
                  </div>
                  <div class="info-row">
                    <span class="info-label">持续天数</span>
                    <span class="info-value font-bold">{{ detailData.duration }}</span>
                  </div>
                  <div class="info-row">
                    <span class="info-label">年内统计</span>
                    <span class="info-value">{{ detailData.yearlyStats }}</span>
                  </div>
                  <div class="info-row">
                    <span class="info-label">年内新增</span>
                    <span class="info-value text-danger font-bold clickable-value" @click="openNewsDrawer">{{ detailData.yearlyNew }}</span>
                  </div>
                  <div class="info-row">
                    <span class="info-label">年内首先</span>
                    <span class="info-value font-bold">{{ detailData.yearlyFirst }}</span>
                  </div>
                </div>
              </div>

              <div class="detail-section mt-6">
                <div class="section-title">
                  <el-icon color="#E6A23C" class="mr-1"><StarFilled /></el-icon>
                  热度评级
                </div>
                <div class="rating-card">
                  <div class="rating-title">{{ detailData.heatLevel }}</div>
                  <div class="rating-desc">{{ detailData.heatDesc }}</div>
                </div>
              </div>
            </template>
            <template v-else>
              <el-empty description="请点击左侧题材查看详情分析" />
            </template>
          </div>
        </div>
      </div>
    </div>

    <div class="disclaimer text-center">
      本报告由 AI 辅助生成，数据来源于公开资讯整理。内容仅供参考，不构成任何投资建议。<br/>
      市场有风险，投资需谨慎。请独立判断并自行承担风险。
    </div>

    <!-- 侧边抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="drawerTitle"
      :size="cycleDrawerSize"
      class="news-cycle-drawer"
      :class="{ 'is-resizing-drawer': isCycleResizing }"
    >
      <DrawerResizeHandle
        side="right"
        :active="isCycleResizing"
        :value="cycleDrawerWidth"
        :min="cycleMinWidth"
        :max="cycleMaxWidth"
        label="拖拽调整新闻周期侧栏宽度"
        @resize-start="startCycleResize"
        @reset="resetCycleWidth"
        @keydown="handleCycleResizeKeydown"
      />
      <template v-if="drawerMode === 'news'">
        <div class="drawer-tip">点击任意新闻查看相关个股 ↓</div>
        <el-table 
          :data="drawerNewsList" 
          v-loading="loadingDrawer"
          stripe
          @row-click="handleNewsClick"
          class="clickable-table"
        >
          <el-table-column prop="index" label="序号" width="80" align="center" />
          <el-table-column prop="content" label="新闻内容" min-width="200" />
          <el-table-column prop="firstTime" label="首次出现" width="120" align="center" />
          <el-table-column prop="lastTime" label="最后出现" width="120" align="center" />
        </el-table>
      </template>
      <template v-else-if="drawerMode === 'stocks'">
        <div class="stock-view-header">
          <el-button link type="primary" @click="backToNews">← 返回新闻列表</el-button>
          <div class="current-news-card">
            <div class="card-label">当前新闻</div>
            <div class="card-content">{{ currentNews?.content }}</div>
          </div>
        </div>
        <el-table 
          :data="drawerStocksList" 
          v-loading="loadingDrawer"
          stripe
        >
          <el-table-column label="个股" width="150">
            <template #default="scope">
              <span class="stock-name">{{ scope.row.name }}</span>
              <span class="stock-code">{{ scope.row.code }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="涨停原因" min-width="150" />
          <el-table-column prop="date" label="日期" width="100" align="center" />
          <el-table-column prop="price" label="涨停价" width="90" align="center">
            <template #default="scope">
              {{ scope.row.price && scope.row.price !== '--' ? `¥${scope.row.price}` : '--' }}
            </template>
          </el-table-column>
          <el-table-column prop="consecutive" label="连板" width="60" align="center">
            <template #default="scope">
              <span class="consecutive-tag">{{ scope.row.consecutive }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="firstTime" label="首封" width="100" align="center" />
          <el-table-column prop="turnoverRate" label="换手率" width="100" align="center" />
        </el-table>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { CaretTop, Search, Timer, StarFilled, Collection, Calendar } from '@element-plus/icons-vue'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: cycleDrawerWidth,
  drawerSize: cycleDrawerSize,
  isResizing: isCycleResizing,
  minWidth: cycleMinWidth,
  maxWidth: cycleMaxWidth,
  startResize: startCycleResize,
  resetWidth: resetCycleWidth,
  handleResizeKeydown: handleCycleResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_news_cycle',
  defaultWidth: 800,
  minWidth: 520,
  maxWidth: 1280,
  side: 'right',
})
import { getNewsCycleSummary, getNewsCycleList, getNewsCycleDetail, getNewsRelatedStocks, getBoardStocks } from '@/api/newsCycle'
import { isRequestCanceled } from '@/utils/request'
import { ElMessage } from 'element-plus'

import { getLatestDate } from '@/utils/dateDefaults'

// 数据状态
const analysisDate = ref(getLatestDate())
const summaryData = ref({})
const topicList = ref([])
const detailData = ref(null)

// 筛选与交互状态
const filterType = ref('all')
const searchQuery = ref('')
const activeTopicId = ref(null)
const loadingList = ref(false)
const loadingDetail = ref(false)

// 抽屉状态
const drawerVisible = ref(false)
const drawerTitle = ref('')
const drawerMode = ref('news') // 'news' or 'stocks'
const drawerNewsList = ref([])
const drawerStocksList = ref([])
const currentNews = ref(null)
const loadingDrawer = ref(false)

// 计算属性：过滤后的列表
const filteredList = computed(() => {
  let list = topicList.value

  // 类别筛选
  if (filterType.value === 'new') {
    list = list.filter(item => item.tags.some(tag => tag.label.includes('新增')))
  } else if (filterType.value === 'hot') {
    list = list.filter(item => item.tags.some(tag => tag.label.includes('持续')))
  }

  // 关键词搜索
  if (searchQuery.value) {
    const keyword = searchQuery.value.toLowerCase()
    list = list.filter(item => item.title.toLowerCase().includes(keyword))
  }

  return list
})

// 方法：获取汇总数据
const fetchSummary = async () => {
  try {
    const res = await getNewsCycleSummary({ date: analysisDate.value })
    if (res.code === 200 || res.success) {
      summaryData.value = res.data
    }
  } catch (error) {
    console.error('Failed to fetch summary:', error)
  }
}

// 方法：获取列表数据
const fetchList = async () => {
  loadingList.value = true
  try {
    const res = await getNewsCycleList({ date: analysisDate.value })
    if (res.code === 200 || res.success) {
      topicList.value = res.data
      if (res.data.length > 0 && (!activeTopicId.value || !topicList.value.some(t => t.id === activeTopicId.value))) {
        handleSelectTopic(res.data[0])
      }
    }
  } catch (error) {
    console.error('Failed to fetch list:', error)
    ElMessage.warning('获取题材列表失败')
  } finally {
    loadingList.value = false
  }
}

// 方法：点击左侧列表项
const handleSelectTopic = async (item) => {
  activeTopicId.value = item.id
  loadingDetail.value = true
  try {
    const res = await getNewsCycleDetail({ name: item.title, date: analysisDate.value })
    if (res.code === 200 || res.success) {
      detailData.value = {
        ...res.data,
        name: item.title,
        yearlyNew: `${item.newsCount || 0}条新闻`,
        newsList: item.newsList || []
      }
    }
  } catch (error) {
    console.error('Failed to fetch detail:', error)
    ElMessage.warning('获取详情失败')
  } finally {
    loadingDetail.value = false
  }
}

// 方法：打开抽屉
const openNewsDrawer = async () => {
  if (!activeTopicId.value || !detailData.value) return
  
  drawerMode.value = 'news'
  drawerTitle.value = `新闻周期详情 - ${detailData.value.name} (${detailData.value.yearlyNew})`
  drawerVisible.value = true
  
  if (detailData.value.newsList && detailData.value.newsList.length > 0) {
    drawerNewsList.value = detailData.value.newsList.map((news, index) => ({
      id: news.id || `news_${index}`,
      index: index + 1,
      content: news.title || news.content,
      firstTime: news.publish_time || news.date || '--',
      lastTime: news.publish_time || news.date || '--',
      ...news
    }))
  } else {
    drawerNewsList.value = []
  }
}

// 方法：点击新闻查看个股
const handleNewsClick = async (row) => {
  currentNews.value = row
  drawerMode.value = 'stocks'
  drawerTitle.value = `相关个股信息 - ${detailData.value?.name || ''}`
  loadingDrawer.value = true
  
  try {
    const boardName = detailData.value ? detailData.value.name : ''
    const res = await getBoardStocks({
      board_name: boardName,
      date: analysisDate.value,
      news_id: row.id
    })
    if (res.code === 200 || res.success) {
      drawerStocksList.value = res.data
    } else {
      drawerStocksList.value = []
    }
  } catch (error) {
    console.error('Failed to fetch related stocks:', error)
    ElMessage.warning('获取相关个股失败')
  } finally {
    loadingDrawer.value = false
  }
}
// 方法：返回新闻列表
const backToNews = () => {
  drawerMode.value = 'news'
  drawerTitle.value = `新闻周期详情 - ${detailData.value.name} (${detailData.value.yearlyNew})`
}

watch(analysisDate, () => {
  fetchSummary()
  fetchList()
})

onMounted(() => {
  fetchSummary()
  fetchList()
})
</script>

<style scoped lang="scss">
.news-cycle-container {
  padding: 24px;
  min-height: 100%;
  background: var(--page-bg-color);

  .text-danger { color: #f56c6c; }
  .text-warning { color: #e6a23c; }
  .font-bold { font-weight: 700; }
  .mr-1 { margin-right: 4px; }
  .mr-2 { margin-right: 8px; }
  .mt-6 { margin-top: 20px; }
  .text-center { text-align: center; }

  /* 顶部汇总看板 */
  .overview-panel {
    margin-bottom: 20px;
    border: 3px solid var(--dash-grid-border-accent);
    border-radius: 8px;
    overflow: hidden;
    background: var(--card-bg-color);
    box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
  }

  .summary-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
  }

  .summary-cell {
    position: relative;
    min-height: 148px;
    padding: 20px 24px;
    overflow: hidden;
  }

  .summary-cell:not(:last-child)::after {
    content: '';
    position: absolute;
    top: 12px;
    right: 0;
    bottom: 12px;
    width: 3px;
    background: var(--dash-grid-v-line);
    border-radius: 2px;
    pointer-events: none;
    z-index: 2;
  }

  .card-decor {
    position: absolute;
    top: 0;
    right: 0;
    width: 150px;
    height: 36px;
    clip-path: polygon(0 0, 100% 0, 100% 100%, 28px 100%);

    &.bg-pink { background: linear-gradient(90deg, #F08080 0%, #EA5455 100%); }
    &.bg-blue { background: linear-gradient(90deg, #74C0FC 0%, #409EFF 100%); }
    &.bg-orange { background: linear-gradient(90deg, #FFD07F 0%, #FFA940 100%); }
  }

  .summary-content {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
    position: relative;
    z-index: 1;

    .summary-title {
      font-size: var(--dash-label);
      color: var(--dash-text-label);
    }

    .summary-value {
      color: var(--dash-number);
      margin: 12px 0;

      .num {
        font-size: var(--dash-number-stat);
        font-weight: 800;
        font-family: var(--font-family-sans);
        font-variant-numeric: tabular-nums;
      }

      .unit {
        font-size: var(--dash-content);
        margin-left: 4px;
        color: var(--dash-text-sub);
      }
    }

    .summary-desc {
      font-size: var(--dash-content-sm);
      display: flex;
      align-items: center;

      .trend-icon {
        margin-right: 4px;
      }
    }
  }

  /* 主体分析面板 */
  .main-panel {
    border: 3px solid var(--dash-grid-border-accent);
    border-radius: 8px;
    overflow: hidden;
    background: var(--card-bg-color);
    box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
    min-height: 600px;
  }

  .main-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    padding: 14px 20px;
    border-bottom: 3px solid transparent;
    border-image: var(--dash-section-header-line) 1;
  }

  .header-left {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
    min-width: 0;
  }

  .title-with-icon {
    display: flex;
    align-items: center;

    .title-text {
      font-size: var(--dash-card-title);
      font-weight: 600;
      color: var(--text-color-primary);
    }
  }

  .header-date-group {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding-left: 12px;
    border-left: 2px solid var(--dash-grid-border);
  }

  .date-label {
    font-size: var(--dash-content-sm);
    color: var(--dash-text-label);
    white-space: nowrap;
  }

  .cycle-date-picker {
    width: 168px;
  }

  .cycle-date-picker :deep(.el-input__wrapper) {
    background-color: var(--dash-box-bg);
    box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
  }

  .cycle-date-picker :deep(.el-input__inner),
  .cycle-date-picker :deep(input) {
    color: var(--dash-text-label) !important;
    font-size: var(--dash-content);
    font-weight: 600;
  }

  .cycle-date-picker :deep(.el-input__prefix),
  .cycle-date-picker :deep(.el-input__suffix) {
    color: var(--dash-link);
  }

  .header-tip {
    font-size: var(--dash-content-sm);
    color: var(--dash-text-sub);
    padding: 4px 12px;
    border-radius: 14px;
    background: var(--dash-box-bg);
    border: 1px solid var(--dash-grid-border);
  }

  .header-right {
    flex-shrink: 0;

    .custom-radio-group {
      :deep(.el-radio-button__inner) {
        border-radius: 16px;
        border: 1px solid var(--dash-grid-border);
        background: var(--dash-box-bg);
        color: var(--dash-text-label);
        margin-left: 8px;
        padding: 6px 16px;
        font-size: var(--dash-content-sm);
        box-shadow: none !important;
      }

      :deep(.el-radio-button:first-child .el-radio-button__inner) {
        border-left: 1px solid var(--dash-grid-border);
        margin-left: 0;
      }

      :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
        background-color: #f56c6c;
        border-color: #f56c6c;
        color: #fff;
      }
    }
  }

  .content-grid {
    display: grid;
    grid-template-columns: 2fr 3fr;
    gap: 0;
    min-height: 520px;
  }

  .list-col {
    position: relative;
    padding: 16px 20px 20px;
    min-width: 0;
  }

  .list-col::after {
    content: '';
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: 3px;
    background: var(--dash-grid-v-line);
    border-radius: 2px;
    pointer-events: none;
    z-index: 2;
  }

  .search-box {
    margin-bottom: 14px;

    :deep(.el-input__wrapper) {
      border-radius: 8px;
      background-color: var(--dash-box-bg);
      box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
    }

    :deep(.el-input__inner) {
      font-size: var(--dash-content);
      color: var(--dash-text-label);
    }

    :deep(.el-input__wrapper.is-focus) {
      box-shadow: 0 0 0 1px var(--dash-link) inset;
    }
  }

  .topic-list {
    height: 500px;
    overflow-y: auto;
    padding-right: 6px;

    &::-webkit-scrollbar {
      width: 6px;
    }

    &::-webkit-scrollbar-thumb {
      background-color: var(--dash-grid-border);
      border-radius: 3px;
    }

    .topic-item {
      border: 1px solid var(--dash-grid-border);
      border-radius: 8px;
      padding: 14px 16px;
      margin-bottom: 10px;
      cursor: pointer;
      transition: all 0.2s;
      position: relative;
      background: var(--dash-box-bg);

      &::before {
        content: '';
        position: absolute;
        left: -1px;
        top: -1px;
        bottom: -1px;
        width: 4px;
        background-color: transparent;
        border-top-left-radius: 8px;
        border-bottom-left-radius: 8px;
        transition: background-color 0.2s;
      }

      &:hover,
      &.is-active {
        border-color: #f56c6c;
        box-shadow: 0 2px 10px rgba(245, 108, 108, 0.12);

        &::before {
          background-color: #f56c6c;
        }
      }

      .item-header {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 8px;

        .item-title {
          font-size: var(--dash-label);
          font-weight: 600;
          color: var(--text-color-primary);
        }

        .item-tags .custom-tag {
          margin-right: 6px;
        }
      }

      .item-reason {
        font-size: var(--dash-content);
        color: var(--dash-text-sub);
        line-height: 1.5;
      }
    }
  }

  .detail-col {
    padding: 16px 20px 20px;
    min-width: 0;
  }

  .detail-container {
    .detail-header {
      font-size: var(--dash-card-title);
      font-weight: 600;
      color: var(--text-color-primary);
      margin-bottom: 18px;
      padding-bottom: 12px;
      border-bottom: 3px solid transparent;
      border-image: var(--dash-section-header-line) 1;
    }

    .detail-section {
      .section-title {
        display: flex;
        align-items: center;
        font-size: var(--dash-label);
        color: var(--text-color-primary);
        font-weight: 600;
        margin-bottom: 12px;
      }

      .info-list {
        border-top: 3px solid transparent;
        border-image: var(--dash-grid-h-line) 1;

        .info-row {
          display: flex;
          justify-content: space-between;
          gap: 16px;
          padding: 12px 0;
          border-bottom: 1px solid var(--dash-grid-border);
          font-size: var(--dash-content);

          .info-label {
            color: var(--dash-text-label);
            flex-shrink: 0;
          }

          .info-value {
            color: var(--text-color-primary);
            text-align: right;
          }

          .info-value.clickable-value {
            color: #f56c6c;
            text-decoration: none;
          }
        }
      }

      .rating-card {
        background-color: var(--dash-box-bg);
        border-radius: 8px;
        padding: 16px;
        border: 1px solid var(--dash-grid-border);

        .rating-title {
          color: #e6a23c;
          font-weight: 600;
          font-size: var(--dash-label);
          margin-bottom: 8px;
        }

        .rating-desc {
          color: var(--dash-text-sub);
          font-size: var(--dash-content);
          line-height: 1.6;
        }
      }
    }
  }

  .disclaimer {
    margin-top: 20px;
    font-size: var(--dash-content-sm);
    color: var(--dash-text-sub);
    line-height: 1.8;
  }

  .clickable-value {
    cursor: pointer;
    text-decoration: none;
    color: #f56c6c;
    transition: opacity 0.2s;

    &:hover {
      opacity: 0.9;
      text-decoration: none;
    }
  }

  :deep(.news-cycle-drawer) {
    .el-drawer__header {
      margin-bottom: 16px;
      padding-bottom: 14px;
      border-bottom: 3px solid transparent;
      border-image: var(--dash-section-header-line) 1;
      font-weight: 600;
      font-size: var(--dash-card-title);
      color: var(--text-color-primary);
    }

    .drawer-tip {
      font-size: var(--dash-content);
      color: var(--dash-text-sub);
      margin-bottom: 12px;
    }

    .clickable-table {
      cursor: pointer;

      :deep(.el-table__body-wrapper .el-table__row:hover) td {
        background-color: var(--dash-box-hover);
      }
    }

    .stock-view-header {
      margin-bottom: 16px;

      .current-news-card {
        margin-top: 12px;
        background-color: var(--dash-box-bg);
        border-radius: 8px;
        padding: 14px;
        border: 1px solid var(--dash-grid-border);

        .card-label {
          font-size: var(--dash-content-sm);
          color: var(--dash-text-label);
          margin-bottom: 6px;
        }

        .card-content {
          font-size: var(--dash-label);
          font-weight: 600;
          color: var(--text-color-primary);
        }
      }
    }

    .stock-name {
      color: var(--dash-link);
      margin-right: 8px;
    }

    .stock-code {
      color: var(--dash-text-code);
      font-size: var(--dash-content-sm);
    }

    .consecutive-tag {
      color: #e6a23c;
      font-weight: 600;
    }
  }
}

@media (max-width: 1200px) {
  .news-cycle-container {
    .summary-grid {
      grid-template-columns: 1fr;
    }

    .summary-cell:not(:last-child)::after {
      top: auto;
      left: 12px;
      right: 12px;
      bottom: 0;
      width: auto;
      height: 3px;
      background: var(--dash-grid-h-line);
    }

    .content-grid {
      grid-template-columns: 1fr;
    }

    .list-col::after {
      top: auto;
      left: 16px;
      right: 16px;
      bottom: 0;
      width: auto;
      height: 3px;
      background: var(--dash-grid-h-line);
    }
  }
}

@media (max-width: 768px) {
  .news-cycle-container {
    padding: 16px;

    .main-header {
      flex-direction: column;
      align-items: flex-start;
    }

    .header-date-group {
      border-left: none;
      padding-left: 0;
    }

    .topic-list {
      height: 360px;
    }
  }
}
</style>