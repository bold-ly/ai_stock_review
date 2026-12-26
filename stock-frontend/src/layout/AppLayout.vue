<template>
  <div class="app-layout">
    <!-- 左侧导航栏 (Desktop) -->
    <SidebarMenu v-if="!isMobile" />
    
    <!-- 移动端侧边栏抽屉 -->
    <el-drawer
      v-if="isMobile"
      v-model="drawerVisible"
      direction="ltr"
      :with-header="false"
      size="264px"
      class="mobile-sidebar-drawer"
      append-to-body
    >
      <SidebarMenu @close-drawer="drawerVisible = false" />
    </el-drawer>

    <!-- 右侧内容区 -->
    <div class="layout-right" :class="{ 'sidebar-collapsed': collapsed && !isMobile, 'is-mobile': isMobile }">
      <!-- 顶部操作栏 -->
      <TopHeader @toggle-drawer="drawerVisible = true" @open-search="commandPaletteOpen = true" />

      <!-- 顶部动态标签栏 -->
      <DynamicTabs />

      <!-- 内容工作区 -->
      <div class="layout-content" :key="userStore.userInfo?.id || 'guest'">
        <LockOverlay :isLocked="isRouteLocked" :requiredVip="currentRequiredVip">
          <router-view v-slot="{ Component }">
            <keep-alive :max="15">
              <component :is="Component" />
            </keep-alive>
          </router-view>
        </LockOverlay>
      </div>
    </div>

    <!-- 全局命令搜索面板 (Ctrl+K) -->
    <GlobalCommandPalette v-model="commandPaletteOpen" />

    <!-- 全局个股诊断详情抽屉 -->
    <StockDiagnosisDrawer
      v-model="diagnosisDrawerOpen"
      :stock-code="diagnosisStock.code"
      :stock-name="diagnosisStock.name"
      :context-list="diagnosisContextList"
      @select-stock="handleSwitchDiagnosisStock"
    />
  </div>
</template>

<script setup>
import { computed, ref, provide, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import SidebarMenu from './SidebarMenu.vue'
import TopHeader from './TopHeader.vue'
import DynamicTabs from './DynamicTabs.vue'
import LockOverlay from '@/components/LockOverlay.vue'
import StockDiagnosisDrawer from '@/components/StockDiagnosisDrawer.vue'
import GlobalCommandPalette from '@/components/GlobalCommandPalette.vue'
import { useMenu } from '@/composables/useMenu'
import { useMobile } from '@/composables/useMobile'
import { useRecentStocks } from '@/composables/useRecentStocks'
import { useUserStore } from '@/stores/user'
import { normalizeStockCode } from '@/utils/stockUtils'
import { parseUtcTimestamp } from '@/utils/utcTime'
import { ElNotification, ElMessage } from 'element-plus'


const { collapsed } = useMenu()
const { isMobile } = useMobile()
const drawerVisible = ref(false)
const route = useRoute()
const userStore = useUserStore()

const isRouteLocked = computed(() => {
  const reqVip = route.meta.requiredVip || 0
  const userVip = userStore.userInfo?.is_admin ? 99 : (userStore.userInfo?.vip_level || 0)
  return userVip < reqVip
})

const currentRequiredVip = computed(() => route.meta.requiredVip || 0)

const checkTrialNotification = () => {
  if (!userStore.userInfo) return;
  const { is_trialing, trial_expire_at } = userStore.userInfo;
  const uid = userStore.userInfo.id;
  
  if (is_trialing) {
    const hasSeenStart = localStorage.getItem(`trial_start_${uid}`);
    if (!hasSeenStart) {
      ElNotification({
        title: '🎉 专属福利！',
        message: '已为您自动开启 7 天 SVIP 全功能体验，快去探索吧！',
        type: 'success',
        duration: 8000,
      });
      localStorage.setItem(`trial_start_${uid}`, '1');
    }
  } else if (!is_trialing && trial_expire_at) {
    const hasSeenEnd = localStorage.getItem(`trial_end_${uid}`);
    if (!hasSeenEnd) {
      const expiredDate = new Date(parseUtcTimestamp(trial_expire_at));
      const now = new Date();
      if ((now - expiredDate) < 7 * 24 * 60 * 60 * 1000) {
        ElNotification({
          title: '⚠️ 体验结束提醒',
          message: '您的 7 天 SVIP 体验已结束，已为您恢复原有功能权限。订阅 SVIP 即可永久解锁所有深度研报与高级图谱！',
          type: 'warning',
          duration: 0,
        });
        localStorage.setItem(`trial_end_${uid}`, '1');
      }
    }
  }
}

watch(() => userStore.userInfo, checkTrialNotification, { immediate: true })


// Provide isMobile to child components if they need it
provide('isMobile', isMobile)

// 全局个股诊断抽屉调用入口 & 命令面板
const commandPaletteOpen = ref(false)
const diagnosisDrawerOpen = ref(false)
const diagnosisStock = ref({ code: '', name: '' })
const diagnosisContextList = ref([])
const { recordStock } = useRecentStocks()

const normalizeDiagnosisContext = (items) => {
  if (!Array.isArray(items)) return []
  const seen = new Set()
  const out = []
  for (const item of items) {
    const rawCode = typeof item === 'string' ? item : (item?.code || item?.stockCode || item?.symbol)
    const clean = normalizeStockCode(rawCode)
    if (!clean || seen.has(clean)) continue
    seen.add(clean)
    const rawName = typeof item === 'object' && item ? (item.name || item.stockName || '') : ''
    out.push({ code: clean, name: String(rawName).trim() })
  }
  return out
}

const openStockDiagnosis = (code, name = '', contextList = []) => {
  const cleanCode = normalizeStockCode(code)
  if (!cleanCode) {
    ElMessage.warning('暂无有效股票代码')
    return
  }
  const cleanName = name ? String(name).trim() : ''
  diagnosisStock.value = {
    code: cleanCode,
    name: cleanName,
  }
  const normalizedList = normalizeDiagnosisContext(contextList)
  if (normalizedList.length) {
    diagnosisContextList.value = normalizedList
  } else {
    // 若未传入上下文列表，保留当前上下文（若当前代码就在旧上下文中则不覆盖，以便继续上下翻看）
    const inExisting = diagnosisContextList.value.some((item) => item.code === cleanCode)
    if (!inExisting) diagnosisContextList.value = []
  }
  recordStock(cleanCode, cleanName)
  diagnosisDrawerOpen.value = true
}

const handleSwitchDiagnosisStock = (stock) => {
  if (!stock?.code) return
  const cleanCode = normalizeStockCode(stock.code)
  if (!cleanCode) return
  const cleanName = stock.name ? String(stock.name).trim() : ''
  diagnosisStock.value = { code: cleanCode, name: cleanName }
  recordStock(cleanCode, cleanName)
}
provide('openStockDiagnosis', openStockDiagnosis)

// 全局路由拦截：解决 keep-alive 导致所有包含 ECharts 图表的页面切回时白屏的问题
watch(
  () => route.path,
  async () => {
    await nextTick()
    // 给一点延迟确保从缓存挂载完毕
    setTimeout(() => {
      window.dispatchEvent(new Event('resize'))
    }, 150)
  }
)
</script>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--bg-color);
}

.layout-right {
  margin-left: 264px;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  transition: margin-left 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

.layout-right.sidebar-collapsed {
  margin-left: 64px;
}

.layout-right.is-mobile {
  margin-left: 0 !important;
}

.layout-content {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  background: var(--page-bg-color);
  border-top: 2px solid var(--content-top-border, transparent);
  box-shadow: inset 0 3px 6px var(--content-top-highlight, transparent);
}
</style>
<style>
/* 移动端 Drawer 样式覆盖 */
.mobile-sidebar-drawer .el-drawer__body {
  padding: 0;
}
</style>
