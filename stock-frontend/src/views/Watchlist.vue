<template>
  <div class="watchlist-page">
    <!-- 顶部 4 张概览卡片 -->
    <div class="summary-grid">
      <el-card shadow="never" class="summary-card">
        <div class="summary-label">自选股总数</div>
        <div class="summary-value">{{ summary.total }} 只</div>
        <div class="summary-sub">云端同步 · 点击行查看站内诊断</div>
      </el-card>
      <el-card shadow="never" class="summary-card">
        <div class="summary-label">今日涨停 / 大涨(&ge;5%)</div>
        <div class="summary-value val-rise">{{ summary.strongCount }} 只</div>
        <div class="summary-sub">含连板晋级标的</div>
      </el-card>
      <el-card shadow="never" class="summary-card">
        <div class="summary-label">异动红线预警</div>
        <div class="summary-value val-warn">{{ summary.anomalyCount }} 只</div>
        <div class="summary-sub">需重点防范监管问询</div>
      </el-card>
      <el-card shadow="never" class="summary-card">
        <div class="summary-label">近10日龙虎榜上榜</div>
        <div class="summary-value val-primary">{{ summary.lhbCount }} 只</div>
        <div class="summary-sub">活跃资金介入关注</div>
      </el-card>
    </div>

    <!-- 主面板：添加自选 + 分组筛选 + 表格 -->
    <el-card shadow="never" class="main-card">
      <div class="toolbar">
        <div class="group-tabs">
          <el-radio-group v-model="activeGroup" size="small">
            <el-radio-button label="全部" />
            <el-radio-button v-for="g in GROUPS" :key="g" :label="g" />
          </el-radio-group>
        </div>

        <div class="add-bar">
          <el-select v-model="addGroupName" size="small" style="width: 110px">
            <el-option v-for="g in GROUPS" :key="g" :label="g" :value="g" />
          </el-select>
          <el-autocomplete
            v-model="searchKeyword"
            :fetch-suggestions="queryStockSuggestions"
            placeholder="输入6位代码或名称添加自选"
            size="small"
            clearable
            style="width: 240px"
            @select="handleSelectAdd"
          >
            <template #default="{ item }">
              <div class="suggest-row">
                <span>{{ item.name }} ({{ item.code }})</span>
                <span :class="item.changePct >= 0 ? 'val-rise' : 'val-fall'">
                  {{ item.changePct >= 0 ? '+' : '' }}{{ Number(item.changePct).toFixed(2) }}%
                </span>
              </div>
            </template>
          </el-autocomplete>
          <el-button size="small" :icon="Refresh" :loading="loading" @click="fetchWatchlist">
            刷新
          </el-button>
        </div>
      </div>

      <el-table
        v-loading="loading"
        :data="filteredItems"
        border
        stripe
        empty-text="暂无自选股，请在右上角输入代码或名称添加"
        @row-click="openRowDiagnosis"
      >
        <el-table-column label="股票名称 / 代码" min-width="150">
          <template #default="{ row }">
            <div class="stock-cell">
              <span class="stock-name">{{ row.name }}</span>
              <span class="stock-code">{{ row.code }}</span>
              <el-tag v-if="row.boardTag" type="danger" size="small" effect="light">
                {{ row.boardTag }}
              </el-tag>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="price" label="最新价" width="100" align="right">
          <template #default="{ row }">
            {{ row.price ? row.price.toFixed(2) : '--' }}
          </template>
        </el-table-column>

        <el-table-column prop="changePct" label="涨跌幅" width="105" align="right" sortable>
          <template #default="{ row }">
            <span :class="row.changePct > 0 ? 'val-rise' : (row.changePct < 0 ? 'val-fall' : '')">
              {{ row.changePct >= 0 ? '+' : '' }}{{ row.changePct.toFixed(2) }}%
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="turnover" label="成交额" width="105" align="right" />

        <el-table-column label="所属概念" min-width="180">
          <template #default="{ row }">
            <div class="tag-wrap">
              <el-tag v-for="c in (row.concepts || [])" :key="c" size="small" effect="plain">
                {{ c }}
              </el-tag>
              <span v-if="!row.concepts?.length" class="muted">--</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="异动 / 资金" width="160" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.anomalyLevel === 'danger'" type="danger" size="small">严重异动</el-tag>
            <el-tag v-else-if="row.anomalyLevel === 'warn'" type="warning" size="small">接近异动</el-tag>
            <el-tag v-else type="success" size="small" effect="plain">正常</el-tag>
            <el-tag v-if="row.hasLhb" type="primary" size="small" effect="plain" style="margin-left: 4px">
              龙虎榜
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="分组" width="130" align="center">
          <template #default="{ row }">
            <div @click.stop>
              <el-select
                :model-value="row.groupName"
                size="small"
                @change="(val) => handleChangeGroup(row, val)"
              >
                <el-option v-for="g in GROUPS" :key="g" :label="g" :value="g" />
              </el-select>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="145" align="center" fixed="right">
          <template #default="{ row }">
            <div @click.stop class="op-btns">
              <el-button type="primary" link size="small" @click="openRowDiagnosis(row)">
                诊断
              </el-button>
              <el-button type="danger" link size="small" @click="handleDelete(row)">
                移出
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 站内个股诊断抽屉 -->
    <StockDiagnosisDrawer
      v-model="drawerVisible"
      :stock-code="drawerCode"
      :stock-name="drawerName"
      @watchlist-changed="fetchWatchlist"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import StockDiagnosisDrawer from '@/components/StockDiagnosisDrawer.vue'
import {
  getWatchlist,
  searchWatchlistStocks,
  addWatchlist,
  removeWatchlist,
  updateWatchlistGroup,
} from '@/api/watchlist'

const GROUPS = ['主线核心', '短线观察', '异动预警']

const loading = ref(false)
const items = ref([])
const summary = ref({ total: 0, strongCount: 0, anomalyCount: 0, lhbCount: 0 })
const activeGroup = ref('全部')
const addGroupName = ref('主线核心')
const searchKeyword = ref('')

const drawerVisible = ref(false)
const drawerCode = ref('')
const drawerName = ref('')

const filteredItems = computed(() => {
  if (activeGroup.value === '全部') return items.value
  return items.value.filter((i) => i.groupName === activeGroup.value)
})

async function fetchWatchlist() {
  loading.value = true
  try {
    const res = await getWatchlist()
    if (res && res.success && res.data) {
      items.value = res.data.items || []
      summary.value = res.data.summary || { total: 0, strongCount: 0, anomalyCount: 0, lhbCount: 0 }
    }
  } catch (e) {
    ElMessage.warning('加载自选股失败')
  } finally {
    loading.value = false
  }
}

async function queryStockSuggestions(queryString, cb) {
  const q = (queryString || '').trim()
  if (!q) {
    cb([])
    return
  }
  try {
    const res = await searchWatchlistStocks(q)
    cb(res && res.success ? res.data || [] : [])
  } catch {
    cb([])
  }
}

async function handleSelectAdd(item) {
  try {
    const res = await addWatchlist({
      code: item.code,
      name: item.name,
      group_name: addGroupName.value,
    })
    if (res && res.success) {
      ElMessage.success(`已将 ${item.name} 加入「${addGroupName.value}」`)
      searchKeyword.value = ''
      fetchWatchlist()
    }
  } catch {
    // 超过 VIP0 15只上限时由 request.js 拦截提示
  }
}

async function handleChangeGroup(row, newGroup) {
  const res = await updateWatchlistGroup(row.code, newGroup)
  if (res && res.success) {
    row.groupName = newGroup
    ElMessage.success('分组已更新')
  }
}

async function handleDelete(row) {
  const res = await removeWatchlist(row.code)
  if (res && res.success) {
    ElMessage.success(`已移出 ${row.name}`)
    fetchWatchlist()
  }
}

function openRowDiagnosis(row) {
  drawerCode.value = row.code
  drawerName.value = row.name
  drawerVisible.value = true
}

onMounted(() => {
  fetchWatchlist()
})
</script>

<style scoped>
.watchlist-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;
}
.summary-card {
  border-radius: 10px;
}
.summary-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.summary-value {
  font-size: 24px;
  font-weight: 700;
  margin-top: 6px;
}
.summary-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}
.main-card {
  border-radius: 10px;
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}
.add-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.suggest-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
}
.stock-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}
.stock-name {
  font-weight: 600;
  color: var(--el-color-primary);
}
.stock-code {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.op-btns {
  display: flex;
  justify-content: center;
  gap: 8px;
}
.val-rise {
  color: #ef4444;
  font-weight: 600;
}
.val-fall {
  color: #10b981;
  font-weight: 600;
}
.val-warn {
  color: #f59e0b;
}
.val-primary {
  color: var(--el-color-primary);
}
.muted {
  color: var(--el-text-color-secondary);
}
</style>
