<template>
  <div class="news-cycle-container">
    <!-- 右上角分析日期 -->
    <div class="date-filter-wrap">
      <div class="date-picker-box">
        <span class="label">分析日期</span>
        <el-date-picker
          v-model="analysisDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          :clearable="false"
          :prefix-icon="Calendar"
          class="custom-date-picker"
        />
      </div>
    </div>

    <!-- 顶部汇总卡片 -->
    <el-row :gutter="30" class="summary-row">
      <el-col :span="8">
        <el-card class="summary-card" shadow="never">
          <div class="card-decor bg-pink"></div>
          <div class="summary-content">
            <div class="summary-title">监测题材总数</div>
            <div class="summary-value">
              <span class="num">{{ summaryData.totalMonitored || '--' }}</span>
              <span class="unit">个</span>
            </div>
            <div class="summary-desc text-danger">{{ summaryData.totalDesc || '--' }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card class="summary-card" shadow="never">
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
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card class="summary-card" shadow="never">
          <div class="card-decor bg-orange"></div>
          <div class="summary-content">
            <div class="summary-title">持续热点</div>
            <div class="summary-value">
              <span class="num">{{ summaryData.avgDuration || '--' }}</span>
              <span class="unit">天</span>
            </div>
            <div class="summary-desc text-warning">{{ summaryData.durationDesc || '--' }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 主体分析区域 -->
    <el-card class="main-card" shadow="never">
      <!-- 头部：标题与筛选 -->
      <div class="main-header">
        <div class="header-left">
          <div class="title-with-icon">
            <el-icon color="#409EFC" size="24" class="mr-2"><Collection /></el-icon>
            <span class="title-text">题材周期分析</span>
          </div>
          <el-tag type="info" class="header-tip" effect="plain" round>点击左侧题材查看详情</el-tag>
        </div>
        <div class="header-right">
          <el-radio-group v-model="filterType" class="custom-radio-group">
            <el-radio-button label="all">全部</el-radio-button>
            <el-radio-button label="new">近5日新增</el-radio-button>
            <el-radio-button label="hot">持续热点</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <!-- 内容区：左侧列表 + 右侧详情 -->
      <el-row :gutter="30" class="content-row">
        <!-- 左侧列表 -->
        <el-col :span="10" class="list-col">
          <div class="search-box">
            <el-input
              v-model="searchQuery"
              placeholder="搜索题材名称..."
              prefix-icon="Search"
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
        </el-col>

        <!-- 右侧详情 -->
        <el-col :span="14" class="detail-col">
          <div class="detail-container" v-loading="loadingDetail">
            <template v-if="activeTopicId && detailData">
              <div class="detail-header">题材详情</div>
              
              <!-- 周期信息 -->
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
              
              <!-- 热度评级 -->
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
        </el-col>
      </el-row>
    </el-card>

    <!-- 底部免责声明 -->
    <div class="disclaimer text-center">
      本报告由 AI 辅助生成，数据来源于公开资讯整理。内容仅供参考，不构成任何投资建议。<br/>
      市场有风险，投资需谨慎。请独立判断并自行承担风险。
    </div>

    <!-- 侧边抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="drawerTitle"
      size="800px"
      class="news-cycle-drawer"
    >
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
          <el-table-column prop="price" label="涨停价" width="80" align="center" />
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
import { getNewsCycleSummary, getNewsCycleList, getNewsCycleDetail, getTopicNewsList, getNewsRelatedStocks, getBoardStocks } from '@/api/newsCycle'
import { ElMessage } from 'element-plus'

// 数据状态
const getTodayString = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const analysisDate = ref(getTodayString())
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
    const res = await getNewsCycleSummary()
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
      summaryData.value.totalMonitored = res.data.length
      // 默认选中第一条（可根据需求调整）
      // if (topicList.value.length > 0) {
      //   handleSelectTopic(topicList.value[0])
      // }
    }
  } catch (error) {
    console.error('Failed to fetch list:', error)
    ElMessage.error('获取题材列表失败')
  } finally {
    loadingList.value = false
  }
}

// 方法：点击左侧列表项
const handleSelectTopic = async (item) => {
  activeTopicId.value = item.id
  loadingDetail.value = true
  try {
    const res = await getNewsCycleDetail(item.id)
    if (res.code === 200 || res.success) {
      detailData.value = res.data
      // 动态将列表中的当前项信息同步至详情中
      detailData.value.name = item.title
      detailData.value.yearlyNew = item.tags && item.tags.length > 0 ? item.tags[0].label : '0条新闻'
      detailData.value.newsList = item.newsList || []
    }
  } catch (error) {
    console.error('Failed to fetch detail:', error)
    ElMessage.error('获取详情失败')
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
  drawerTitle.value = '相关个股信息'
  loadingDrawer.value = true
  
  try {
    if (detailData.value && detailData.value.name) {
      // 优先调用板块股票接口获取关联股票数据
      const res = await getBoardStocks(detailData.value.name)
      if (res.code === 200 || res.success) {
        // 根据要求，将接口数据映射至现有的字段以展现在如图列表内
        drawerStocksList.value = res.data.map(item => ({
          id: item['序号'],
          name: item['领涨股'] || '--',
          code: '',
          reason: '--',
          date: analysisDate.value || '--',
          price: item['领涨股-最新价'] ? `¥${item['领涨股-最新价']}` : '--',  // 借用领涨股最新价映射涨停价
          consecutive: item['领涨股-涨跌幅'] ? `${item['领涨股-涨跌幅']}%` : '--', // 借用涨跌幅映射连板
          firstTime:  '--',
          turnoverRate: item['涨跌幅'] ? `${item['涨跌幅']}%` : '--' // 借用板块涨幅映射换手率位置
        }))
      }
    } else {
      // 降级使用原默认接口
      const res = await getNewsRelatedStocks(row.id)
      if (res.code === 200) {
        drawerStocksList.value = res.data
      }
    }
  } catch (error) {
    ElMessage.error('获取相关个股失败')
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
  padding: 0;
  
  .text-danger { color: #f56c6c; }
  .text-warning { color: #e6a23c; }
  .font-bold { font-weight: bold; }
  .mr-1 { margin-right: 4px; }
  .mr-2 { margin-right: 8px; }
  .mt-6 { margin-top: 24px; }
  .text-center { text-align: center; }

  /* 日期筛选框 */
  .date-filter-wrap {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 12px;
    
    .date-picker-box {
      display: inline-flex;
      align-items: center;
      background-color: var(--card-bg-color);
      padding: 6px 18px;
      border-radius: 22px;
      box-shadow: 0 2px 12px rgba(0,0,0,0.06);
      font-size: 15px;
      color: var(--text-color-regular);
      border: 1px solid var(--border-color-light);
      transition: all 0.3s ease;
      
      &:hover {
        border-color: #c0c4cc;
        box-shadow: 0 4px 16px rgba(0,0,0,0.08);
      }
      
      .label {
        margin-right: 8px;
        color: var(--text-color-secondary);
        white-space: nowrap;
        font-size: 15px;
      }
      
      .custom-date-picker {
        width: 140px;
        
        :deep(.el-input__wrapper) {
          box-shadow: none !important;
          background: transparent;
          padding: 0 0 0 4px;
          height: 28px;
        }
        
        :deep(.el-input__inner) {
          font-weight: 600;
          color: var(--text-color-primary);
          font-size: 15px;
          cursor: pointer;
          height: 28px;
          line-height: 28px;
        }
        
        :deep(.el-input__prefix) {
          display: none;
        }
        
        :deep(.el-input__suffix) {
          .el-input__suffix-inner {
            .el-icon {
              color: #909399;
              font-size: 15px;
              transition: color 0.2s;
            }
          }
        }
        
        &:hover :deep(.el-input__suffix .el-icon) {
          color: #606266;
        }
      }
    }
  }

  /* 顶部汇总卡片 */
  .summary-row {
    margin-bottom: 24px;
  }
  
  .summary-card {
    position: relative;
    border-radius: 12px;
    overflow: hidden;
    height: 160px;
    border: none;
    box-shadow: 0 4px 16px rgba(0,0,0, 0.04);
    
    .card-decor {
      position: absolute;
      top: 0;
      right: 0;
      width: 170px;
      height: 40px;
      clip-path: polygon(0 0, 100% 0, 100% 100%, 30px 100%);
      
      &.bg-pink { background: linear-gradient(90deg, #F08080 0%, #EA5455 100%); }
      &.bg-blue { background: linear-gradient(90deg, #74C0FC 0%, #409EFF 100%); }
      &.bg-orange { background: linear-gradient(90deg, #FFD07F 0%, #FFA940 100%); }
    }
    
    :deep(.el-card__body) {
      height: 100%;
      padding: 24px 30px;
      box-sizing: border-box;
    }
    
    .summary-content {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      height: 100%;
      
      .summary-title {
        font-size: 16px;
        color: var(--text-color-regular);
      }
      
      .summary-value {
        color: var(--dash-number);
        margin-top: 16px;
        margin-bottom: 16px;
        
        .num {
          font-size: 44px;
          font-weight: bold;
        }
        
        .unit {
          font-size: 16px;
          margin-left: 4px;
        }
      }
      
      .summary-desc {
        font-size: 15px;
        display: flex;
        align-items: center;
        
        .trend-icon {
          margin-right: 4px;
        }
      }
    }
  }

  /* 主体分析区域 */
  .main-card {
    border-radius: 12px;
    min-height: 600px;
    
    .main-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--border-color-lighter);
      margin-bottom: 24px;
      
      .header-left {
        display: flex;
        align-items: center;
        
        .title-with-icon {
          display: flex;
          align-items: center;
          margin-right: 16px;
          
          .title-text {
            font-size: 20px;
            font-weight: bold;
            color: var(--text-color-primary);
          }
        }
        
        .header-tip {
          background-color: var(--dash-box-bg);
          border-color: var(--border-color-lighter);
          color: var(--text-color-secondary);
          font-size: 14px;
        }
      }
      
      .header-right {
        .custom-radio-group {
          :deep(.el-radio-button__inner) {
            border-radius: 16px;
            border: none;
            background: var(--dash-box-bg);
            color: var(--text-color-regular);
            margin-left: 10px;
            padding: 8px 20px;
            box-shadow: none !important;
          }
          :deep(.el-radio-button:first-child .el-radio-button__inner) {
            border-left: none;
          }
          :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
            background-color: #f56c6c;
            color: #fff;
          }
        }
      }
    }

    .content-row {
      .list-col {
        border-right: 1px solid var(--border-color-lighter);
        padding-right: 20px;
        
        .search-box {
          margin-bottom: 20px;
          :deep(.el-input__wrapper) {
            border-radius: 20px;
            background-color: var(--dash-box-bg);
            box-shadow: 0 0 0 1px var(--border-color-light) inset;
          }
          :deep(.el-input__wrapper.is-focus) {
            box-shadow: 0 0 0 1px #f56c6c inset;
          }
        }
        
        .topic-list {
          height: 500px;
          overflow-y: auto;
          padding-right: 10px;
          
          /* 自定义滚动条 */
          &::-webkit-scrollbar {
            width: 6px;
          }
          &::-webkit-scrollbar-thumb {
            background-color: #dcdfe6;
            border-radius: 3px;
          }
          
          .topic-item {
            border: 1px solid var(--border-color-lighter);
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 12px;
            cursor: pointer;
            transition: all 0.3s;
            position: relative;
            background: var(--dash-box-bg);
            
            &::before {
              content: '';
              position: absolute;
              left: -1px;
              top: -1px;
              bottom: -1px;
              width: 6px;
              background-color: transparent;
              border-top-left-radius: 8px;
              border-bottom-left-radius: 8px;
              transition: background-color 0.3s;
            }
            
            &:hover, &.is-active {
              border-color: #f56c6c;
              box-shadow: 0 4px 12px 0 rgba(245, 108, 108, 0.1);
              
              &::before {
                background-color: #f56c6c;
              }
            }
            
            .item-header {
              display: flex;
              align-items: center;
              margin-bottom: 12px;
              
              .item-title {
                font-size: 18px;
                font-weight: bold;
                color: var(--text-color-primary);
                margin-right: 16px;
              }
              
              .item-tags {
                .custom-tag {
                  margin-right: 8px;
                  &.el-tag--danger {
                    background-color: #fef0f0;
                    border-color: #fde2e2;
                    color: #f56c6c;
                  }
                  &.el-tag--warning {
                    background-color: #fdf6ec;
                    border-color: #faecd8;
                    color: #e6a23c;
                  }
                }
              }
            }
            
            .item-reason {
              font-size: 15px;
              color: var(--text-color-secondary);
            }
          }
        }
      }
      
      .detail-col {
        padding-left: 20px;
        
        .detail-container {
          .detail-header {
            font-size: 18px;
            font-weight: bold;
            color: var(--text-color-primary);
            margin-bottom: 24px;
            padding-bottom: 16px;
            border-bottom: 1px solid var(--border-color-lighter);
          }
          
          .detail-section {
            .section-title {
              display: flex;
              align-items: center;
              font-size: 16px;
              color: var(--text-color-regular);
              margin-bottom: 16px;
            }
            
            .info-list {
              border-top: 1px solid var(--border-color-lighter);
              
              .info-row {
                display: flex;
                justify-content: space-between;
                padding: 16px 0;
                border-bottom: 1px solid var(--border-color-lighter);
                font-size: 16px;
                
                .info-label {
                  color: var(--text-color-secondary);
                }
                
                .info-value {
                  color: var(--text-color-primary);
                }
              }
              /* 覆盖年内新增（.clickable-value）的默认灰色样式，保证为红色且无下划线 */
              .info-row .info-value.clickable-value {
                color: #f56c6c;
                text-decoration: none;
              }
            }
            
            .rating-card {
              background-color: var(--dash-box-bg);
              border-radius: 8px;
              padding: 20px;
              
              .rating-title {
                color: #e6a23c;
                font-weight: bold;
                font-size: 17px;
                margin-bottom: 12px;
              }
              
              .rating-desc {
                color: var(--text-color-regular);
                font-size: 15px;
                line-height: 1.6;
              }
            }
          }
        }
      }
    }
  }
  
  .disclaimer {
    margin-top: 24px;
    font-size: 14px;
    color: #999;
    line-height: 1.8;
  }

  .clickable-value {
    cursor: pointer;
    text-decoration: none; /* 去掉下划线 */
    color: #f56c6c; /* 保持红色 */
    transition: opacity 0.3s;
    &:hover {
      opacity: 0.9;
      text-decoration: none;
    }
  }

  /* 抽屉样式 */
  :deep(.news-cycle-drawer) {
    .el-drawer__header {
      margin-bottom: 20px;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--border-color-lighter);
      font-weight: bold;
      color: var(--text-color-primary);
    }
    
    .drawer-tip {
      font-size: 15px;
      color: var(--text-color-secondary);
      margin-bottom: 16px;
    }
    
    .clickable-table {
      cursor: pointer;
      :deep(.el-table__body-wrapper .el-table__row:hover) {
        td {
          background-color: var(--dash-box-hover);
        }
      }
    }
    
    .stock-view-header {
      margin-bottom: 20px;
      
      .current-news-card {
        margin-top: 16px;
        background-color: var(--dash-box-bg);
        border-radius: 8px;
        padding: 16px;
        
        .card-label {
          font-size: 15px;
          color: var(--text-color-secondary);
          margin-bottom: 8px;
        }
        
        .card-content {
          font-size: 18px;
          font-weight: bold;
          color: var(--text-color-primary);
        }
      }
    }
    
    .stock-name {
      color: #409EFF;
      margin-right: 8px;
    }
    
    .stock-code {
      color: #909399;
      font-size: 14px;
    }
    
    .consecutive-tag {
      color: #e6a23c;
      font-weight: bold;
    }
  }
}
</style>