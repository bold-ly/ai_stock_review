<template>
  <el-dialog
    v-model="dialogVisible"
    width="66%"
    :show-close="true"
    destroy-on-close
    class="kpl-theme-dialog"
    @closed="handleClosed"
  >
    <div v-loading="loading" class="dialog-content">
      <template v-if="detailData">
        <!-- 头部信息 -->
        <div class="header-info">
          <div class="time-info">
            <span>{{ detailData.createTime }}</span>
            <span class="pull-right">{{ detailData.updateTime }}</span>
          </div>
          <div class="theme-title-box">
            <h2 class="theme-title">{{ detailData.title }}</h2>
          </div>
        </div>

        <!-- 题材详情 - 题材新闻 -->
        <div class="section">
          <h3 class="section-title">题材详情</h3>
          <h4 class="sub-title">题材新闻：</h4>
          <ul class="news-list">
            <li v-for="(news, index) in detailData.news" :key="index" class="news-item">
              {{ news.date }}，{{ news.content }}
            </li>
          </ul>
        </div>

        <!-- 题材介绍 -->
        <div class="section">
          <h4 class="sub-title">题材介绍：</h4>
          <div class="intro-content">
            <p v-for="(paragraph, index) in formattedIntro" :key="index">
              {{ paragraph }}
            </p>
          </div>
        </div>

        <!-- 相关股票 -->
        <div class="section">
          <h3 class="section-title">相关股票</h3>
          
          <div v-for="(group, gIndex) in detailData.stockGroups" :key="gIndex" class="stock-group">
            <div class="group-header">
              <span class="group-name">{{ group.groupName }}</span>
              <span class="group-count">({{ group.count }}只股票)</span>
            </div>
            
            <table class="stock-table">
              <thead>
                <tr>
                  <th class="col-code">股票代码</th>
                  <th class="col-name">股票名称</th>
                  <th class="col-reason">关联原因</th>
                  <th class="col-heat">热度 <el-icon class="sort-icon"><Sort /></el-icon></th>
                  <th class="col-ishot">是否热门</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stock in group.stocks" :key="stock.stockCode">
                  <td class="cell-code">{{ stock.stockCode }}</td>
                  <td class="cell-name"><span class="stock-link">{{ stock.stockName }}</span></td>
                  <td class="cell-reason">
                    <el-tooltip
                      effect="dark"
                      :content="stock.reason"
                      placement="top"
                      :max-width="400"
                    >
                      <div class="text-truncate">{{ stock.reason }}</div>
                    </el-tooltip>
                  </td>
                  <td class="cell-heat">
                    <span :class="{'high-heat': stock.heat > 1000}">{{ stock.heat }}</span>
                  </td>
                  <td class="cell-ishot">{{ stock.isHot }}</td>
                </tr>
              </tbody>
            </table>
            <!-- 组内分页 (截图里有显示分页，这里模拟一个) -->
            <div class="group-pagination" v-if="group.count > 0">
              <span class="total-text">共 {{ group.count }} 只股票</span>
              <el-pagination
                layout="prev, pager, next, sizes"
                :total="group.count"
                :page-size="20"
                :page-sizes="[20, 50]"
                small
              />
            </div>
          </div>
        </div>
      </template>
      <div v-else-if="!loading" class="empty-data">
        暂无该题材详情数据
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { Sort } from '@element-plus/icons-vue'
import { getKplThemeDetail } from '@/api/themeSearch'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  keyword: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:visible'])

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val)
})

const loading = ref(false)
const detailData = ref(null)

const formattedIntro = computed(() => {
  if (!detailData.value || !detailData.value.introduction) return []
  return detailData.value.introduction.split('\n').filter(p => p.trim() !== '')
})

const fetchData = async () => {
  if (!props.keyword) return
  
  loading.value = true
  try {
    const res = await getKplThemeDetail(props.keyword)
    if (res && res.success) {
      detailData.value = res.data
    } else {
      detailData.value = null
    }
  } catch (error) {
    console.error('获取KPL题材详情失败:', error)
    detailData.value = null
  } finally {
    loading.value = false
  }
}

watch(() => props.visible, (newVal) => {
  if (newVal) {
    fetchData()
  } else {
    // Reset data when closing to prevent flicker on next open
    setTimeout(() => {
      detailData.value = null
    }, 300)
  }
})

const handleClosed = () => {
  emit('update:visible', false)
}
</script>

<style scoped>
.kpl-theme-dialog :deep(.el-dialog__header) {
  display: none; /* 隐藏默认头部 */
}

.kpl-theme-dialog :deep(.el-dialog__body) {
  padding: 30px 40px;
  max-height: 80vh;
  overflow-y: auto;
}

.dialog-content {
  color: #333;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  line-height: 1.6;
}

/* 头部信息 */
.header-info {
  margin-bottom: 24px;
}

.time-info {
  display: flex;
  justify-content: space-between;
  color: #999;
  font-size: 13px;
  margin-bottom: 12px;
}

.theme-title-box {
  background-color: #c91b26;
  color: white;
  padding: 16px 20px;
  border-radius: 4px;
  margin-bottom: 24px;
}

.theme-title {
  margin: 0;
  font-size: 20px;
  font-weight: bold;
}

/* 区块样式 */
.section {
  margin-bottom: 30px;
}

.section-title {
  font-size: 16px;
  font-weight: bold;
  color: #333;
  margin-bottom: 16px;
}

.sub-title {
  font-size: 15px;
  font-weight: bold;
  color: #333;
  margin-bottom: 12px;
}

/* 新闻列表 */
.news-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.news-item {
  margin-bottom: 12px;
  font-size: 14px;
  color: #444;
  text-align: justify;
}

/* 介绍内容 */
.intro-content p {
  margin-top: 0;
  margin-bottom: 12px;
  font-size: 14px;
  color: #444;
  text-align: justify;
}

/* 股票组 */
.stock-group {
  margin-bottom: 24px;
}

.group-header {
  background-color: #f0f9eb;
  padding: 10px 16px;
  border-left: 4px solid #67c23a;
  border-top: 1px solid #e1f3d8;
  border-right: 1px solid #e1f3d8;
  display: flex;
  align-items: center;
}

.group-name {
  font-weight: bold;
  color: #333;
  margin-right: 8px;
}

.group-count {
  color: #67c23a;
  font-size: 14px;
}

/* 表格 */
.stock-table {
  width: 100%;
  border-collapse: collapse;
  border: 1px solid #ebeef5;
}

.stock-table th {
  background-color: #fafafa;
  color: #606266;
  font-weight: 600;
  text-align: left;
  padding: 10px 12px;
  font-size: 13px;
  border-bottom: 1px solid #ebeef5;
}

.stock-table td {
  padding: 10px 12px;
  font-size: 13px;
  border-bottom: 1px solid #ebeef5;
  color: #606266;
}

.stock-table tr:hover {
  background-color: #f5f7fa;
}

.col-code { width: 80px; }
.col-name { width: 100px; }
.col-reason { width: auto; }
.col-heat { width: 80px; }
.col-ishot { width: 80px; }

.stock-link {
  color: #409eff;
  cursor: pointer;
}

.stock-link:hover {
  text-decoration: underline;
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 400px;
}

.high-heat {
  color: #f56c6c;
}

.sort-icon {
  vertical-align: middle;
  cursor: pointer;
  color: #c0c4cc;
}

/* 分页 */
.group-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  padding: 12px 0;
  gap: 10px;
}

.total-text {
  font-size: 13px;
  color: #606266;
}

.empty-data {
  text-align: center;
  padding: 40px 0;
  color: #909399;
}
</style>
