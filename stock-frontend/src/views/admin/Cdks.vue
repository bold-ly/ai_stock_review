<template>
  <div class="cdks-page" v-loading="loading">
    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="filter-bar" style="display: flex; justify-content: space-between;">
          <div class="left-filters" style="display: flex; gap: 10px;">
            <el-input
              v-model="filters.keyword"
              placeholder="搜索卡密"
              clearable
              style="width: 250px"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-select v-model="filters.is_used" placeholder="状态" clearable style="width: 120px" @change="handleSearch">
              <el-option label="全部状态" value="" />
              <el-option label="已核销" value="1" />
              <el-option label="未使用" value="0" />
            </el-select>

            <el-button type="primary" plain @click="handleSearch">筛选</el-button>
          </div>
          <div class="right-actions">
            <el-button type="primary" @click="dialogVisible = true">
              <el-icon><Plus /></el-icon> 批量生成卡密
            </el-button>
          </div>
        </div>
      </template>

      <el-table :data="cdks" style="width: 100%" stripe border>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="cdk_code" label="卡密" min-width="220">
          <template #default="{ row }">
            <span style="font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; font-size: 14px; font-weight: bold;">{{ row.cdk_code }}</span>
            <el-button link type="primary" size="small" @click="copyCode(row.cdk_code)" style="margin-left: 10px;">复制</el-button>
          </template>
        </el-table-column>
        <el-table-column label="包含权益" width="150">
          <template #default="{ row }">
            <el-tag :type="row.vip_level > 0 ? 'warning' : 'info'" size="small" effect="dark">
              VIP {{ row.vip_level }}
            </el-tag>
            <span class="cdk-duration">+{{ row.duration_days }}天</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_used === 1 ? 'success' : 'info'" size="small" effect="plain">
              {{ row.is_used === 1 ? '已核销' : '未使用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="核销信息" min-width="200">
          <template #default="{ row }">
            <div v-if="row.is_used === 1">
              <div><span class="cdk-muted">账号:</span> {{ row.used_by_username || '未知' }}</div>
              <div class="cdk-time">{{ row.used_at }}</div>
            </div>
            <div v-else class="cdk-empty">-</div>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="生成时间" width="170" />
      </el-table>

      <div class="pagination-container" style="margin-top: 20px; display: flex; justify-content: flex-end;">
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

    <el-dialog
      v-model="dialogVisible"
      title="批量生成卡密"
      width="500px"
      destroy-on-close
    >
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="生成数量" prop="count">
          <el-input-number v-model="form.count" :min="1" :max="100" />
        </el-form-item>
        
        <el-form-item label="VIP等级" prop="vipLevel">
          <el-select v-model="form.vipLevel" placeholder="请选择">
            <el-option label="VIP1" :value="1" />
            <el-option label="VIP2" :value="2" />
            <el-option label="VIP3" :value="3" />
            <el-option label="SVIP" :value="4" />
          </el-select>
        </el-form-item>
        
        <el-form-item label="有效天数" prop="durationDays">
          <el-input-number v-model="form.durationDays" :min="1" :max="3650" />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="generateCdks" :loading="submitLoading">
            生成卡密
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Plus } from '@element-plus/icons-vue'
import request from '@/utils/request'
import { getAdminCdks } from '@/api/admin'

const loading = ref(false)
const dialogVisible = ref(false)
const submitLoading = ref(false)

const cdks = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)

const filters = reactive({
  keyword: '',
  is_used: ''
})

const formRef = ref(null)
const form = ref({
  count: 1,
  vipLevel: 3,
  durationDays: 365
})

const rules = {
  count: [{ required: true, message: '请填写数量', trigger: 'blur' }],
  vipLevel: [{ required: true, message: '请选择等级', trigger: 'change' }],
  durationDays: [{ required: true, message: '请填写天数', trigger: 'blur' }]
}

const loadData = async () => {
  loading.value = true
  try {
    const params = {
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value,
      keyword: filters.keyword,
      is_used: filters.is_used
    }
    const res = await getAdminCdks(params)
    if (res.success || res.code === 200) {
      cdks.value = res.data?.list || []
      total.value = res.data?.total || 0
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.message || '获取列表失败')
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  currentPage.value = 1
  loadData()
}

const handleSizeChange = (val) => {
  pageSize.value = val
  loadData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  loadData()
}

const copyCode = (code) => {
  navigator.clipboard.writeText(code).then(() => {
    ElMessage.success('已复制卡密')
  }).catch(() => {
    ElMessage.error('复制失败')
  })
}

const generateCdks = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      submitLoading.value = true
      try {
        const res = await request.post('/api/v1/auth/admin/generate-cdk', {
          count: form.value.count,
          vip_level: form.value.vipLevel,
          duration_days: form.value.durationDays
        })
        if (res.success || res.code === 200) {
          ElMessage.success('卡密生成成功')
          dialogVisible.value = false
          handleSearch()
        } else {
          ElMessage.error(res.message || '生成失败')
        }
      } catch (error) {
        ElMessage.error(error.response?.data?.detail || '接口异常')
      } finally {
        submitLoading.value = false
      }
    }
  })
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.cdks-page {
  width: 100%;
}

.cdk-duration {
  margin-left: 5px;
  font-size: 12px;
  color: var(--dash-text-sub, #606266);
}

.cdk-muted,
.cdk-time {
  color: var(--dash-text-sub, #909399);
}

.cdk-time {
  font-size: 12px;
}

.cdk-empty {
  color: var(--el-text-color-placeholder, #c0c4cc);
}
</style>
