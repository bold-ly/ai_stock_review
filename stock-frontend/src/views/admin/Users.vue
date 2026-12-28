<template>
  <div class="users-page" v-loading="loading">
    <el-card shadow="never" class="table-card">
      <template #header>
        <div class="filter-bar">
          <div class="left-filters">
            <el-input
              v-model="filters.keyword"
              placeholder="搜索用户名/邮箱/手机号"
              clearable
              style="width: 250px"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-select v-model="filters.role" placeholder="全部角色" clearable style="width: 150px" @change="handleSearch">
              <el-option label="管理员" value="admin" />
              <el-option label="普通用户" value="user" />
            </el-select>

            <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 150px" @change="handleSearch">
              <el-option label="正常" value="1" />
              <el-option label="禁用" value="0" />
            </el-select>

            <el-select v-model="filters.vip_level" placeholder="VIP等级" clearable style="width: 150px" @change="handleSearch">
              <el-option label="VIP 0 (普通)" value="0" />
              <el-option label="VIP 1" value="1" />
              <el-option label="VIP 2" value="2" />
              <el-option label="VIP 3" value="3" />
            </el-select>

            <el-button type="primary" plain @click="handleSearch">
              筛选
            </el-button>
          </div>
          <div class="right-actions">
            <el-button type="primary" @click="openAddDialog">
              <el-icon><Plus /></el-icon> 添加用户
            </el-button>
          </div>
        </div>
      </template>

      <el-table :data="users" style="width: 100%" stripe border>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column label="用户信息" min-width="200">
          <template #default="{ row }">
            <div class="user-info-col">
              <el-avatar :size="32" :src="resolveUserAvatar(row.avatar)" />
              <div class="user-details">
                <span class="user-name">{{ row.username }}</span>
                <span class="user-contact">{{ row.email || row.phone || '无联系方式' }}</span>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="角色" width="120">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' || row.is_admin === 1 ? 'danger' : 'info'" size="small" effect="light">
              {{ row.role === 'admin' || row.is_admin === 1 ? '管理员' : '普通用户' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="VIP信息" width="150">
          <template #default="{ row }">
            <el-tag :type="row.vip_level > 0 ? 'warning' : 'info'" size="small" effect="dark">
              VIP {{ row.vip_level || 0 }}
            </el-tag>
            <div class="vip-expire" v-if="row.vip_level > 0">
              到期: {{ row.vip_expire_at || '永久' }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="注册时间" width="180" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-switch
              v-model="row.is_active"
              :active-value="1"
              :inactive-value="0"
              inline-prompt
              active-text="正常"
              inactive-text="禁用"
              @change="(val) => handleStatusChange(row, val)"
            />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEditDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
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

    <!-- 添加/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑用户' : '添加用户'"
      width="500px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="请输入用户名" :disabled="isEdit" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!isEdit">
          <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-radio-group v-model="form.role">
            <el-radio label="user">普通用户</el-radio>
            <el-radio label="admin">管理员</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="submitForm" :loading="submitLoading">
            确认
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { getAdminUsers, createAdminUser, updateAdminUser, deleteAdminUser } from '@/api/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus } from '@element-plus/icons-vue'
import { resolveUserAvatar } from '@/utils/profileCenter'

const loading = ref(false)
const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)

const filters = reactive({
  keyword: '',
  role: '',
  status: '',
  vip_level: ''
})

const loadData = async () => {
  loading.value = true
  try {
    const params = {
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value,
      keyword: filters.keyword,
      role: filters.role,
      status: filters.status,
      vip_level: filters.vip_level
    }
    const res = await getAdminUsers(params)
    if (res.success) {
      users.value = res.data.list
      total.value = res.data.total
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('加载用户列表失败')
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

// 状态快捷切换
const handleStatusChange = async (row, val) => {
  try {
    const res = await updateAdminUser(row.id, { is_active: val })
    if (res.success) {
      ElMessage.success('状态更新成功')
    } else {
      row.is_active = val === 1 ? 0 : 1 // 回滚状态
      ElMessage.error(res.message || '状态更新失败')
    }
  } catch (error) {
    row.is_active = val === 1 ? 0 : 1 // 回滚状态
    ElMessage.error('请求失败')
  }
}

// 删除用户
const handleDelete = (row) => {
  ElMessageBox.confirm(
    `确定要永久删除用户 "${row.username}" 吗？此操作不可恢复。`,
    '删除警告',
    {
      confirmButtonText: '确定删除',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(async () => {
    try {
      const res = await deleteAdminUser(row.id)
      if (res.success) {
        ElMessage.success('删除成功')
        loadData()
      } else {
        ElMessage.error(res.message || '删除失败')
      }
    } catch (error) {
      ElMessage.error('请求失败')
    }
  }).catch(() => {})
}

// 表单相关
const dialogVisible = ref(false)
const isEdit = ref(false)
const submitLoading = ref(false)
const formRef = ref(null)
const form = reactive({
  id: null,
  username: '',
  password: '',
  email: '',
  phone: '',
  role: 'user'
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: !isEdit.value, message: '请输入密码', trigger: 'blur' }]
}

const openAddDialog = () => {
  isEdit.value = false
  form.id = null
  form.username = ''
  form.password = ''
  form.email = ''
  form.phone = ''
  form.role = 'user'
  dialogVisible.value = true
}

const openEditDialog = (row) => {
  isEdit.value = true
  form.id = row.id
  form.username = row.username
  form.password = '' // 留空表示不修改
  form.email = row.email || ''
  form.phone = row.phone || ''
  form.role = row.role === 'admin' || row.is_admin === 1 ? 'admin' : 'user'
  dialogVisible.value = true
}

const submitForm = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      submitLoading.value = true
      try {
        const payload = {
          email: form.email,
          phone: form.phone,
          role: form.role,
          is_admin: form.role === 'admin' ? 1 : 0
        }
        
        let res;
        if (isEdit.value) {
          if (form.password) payload.password = form.password
          res = await updateAdminUser(form.id, payload)
        } else {
          payload.username = form.username
          payload.password = form.password
          res = await createAdminUser(payload)
        }
        
        if (res.success) {
          ElMessage.success(isEdit.value ? '修改成功' : '添加成功')
          dialogVisible.value = false
          loadData()
        } else {
          ElMessage.error(res.message || '操作失败')
        }
      } catch (error) {
        ElMessage.error('请求异常')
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
.users-page {
  width: 100%;
}

.table-card {
  min-height: 500px;
}

.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
}

.left-filters {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.user-info-col {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-details {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-weight: bold;
  font-size: 14px;
  color: var(--dash-text-label, #303133);
}

.user-contact,
.vip-expire,
.form-tip {
  font-size: 12px;
  color: var(--dash-text-sub, #909399);
}

.vip-expire,
.form-tip {
  margin-top: 4px;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}
</style>
