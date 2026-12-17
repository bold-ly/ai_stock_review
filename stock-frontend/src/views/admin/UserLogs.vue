<template>
  <div class="user-logs-page" v-loading="loading">
    <el-card shadow="never" class="logs-card">
      <template #header>
        <div class="card-header">
          <span>登录与使用记录</span>
          <el-button @click="loadData" type="primary" link>
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <el-table :data="logs" style="width: 100%" stripe border>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="username" label="用户名" width="150" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        <el-table-column prop="action_type" label="活动类型" width="120">
          <template #default="{ row }">
            <el-tag :type="row.action_type === '注册' ? 'success' : 'info'" size="small">
              {{ row.action_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="IP 地址" width="150" />
        <el-table-column prop="created_at" label="时间" width="180" />
        <el-table-column prop="status" label="状态" width="150">
          <template #default="{ row }">
            <span :class="row.status === '成功' ? 'text-success' : 'text-danger'">
              {{ row.status }}
            </span>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-container">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="total"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getRecentUserLogs } from '@/api/admin'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'

const loading = ref(false)
const logs = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)

const loadData = async () => {
  loading.value = true
  try {
    const params = {
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value
    }
    const res = await getRecentUserLogs(params)
    if (res.success) {
      logs.value = res.data.list
      total.value = res.data.total
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('加载日志失败')
  } finally {
    loading.value = false
  }
}

const handleSizeChange = (val) => {
  pageSize.value = val
  loadData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  loadData()
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.user-logs-page {
  width: 100%;
}

.logs-card {
  min-height: 500px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
  color: var(--dash-text-label, #303133);
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.text-success { color: var(--el-color-success, #67C23A); }
.text-danger { color: var(--el-color-danger, #F56C6C); }
</style>
