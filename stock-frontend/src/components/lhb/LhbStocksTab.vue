<template>
  <div class="lhb-stocks-tab">
    <div class="sub-module-nav">
      <button
        v-for="mod in modules"
        :key="mod.key"
        type="button"
        class="sub-mod-btn"
        :class="{ active: activeModule === mod.key }"
        @click="selectModule(mod.key)"
      >
        <span>{{ mod.label }}</span>
        <span v-if="mod.vip3" class="vip3-badge">VIP3</span>
      </button>
    </div>

    <div class="sub-module-body">
      <LhbStockStatPanel
        v-if="visited.has('stock_stat')"
        v-show="activeModule === 'stock_stat'"
        ref="stockStatRef"
      />
      <LhbOrgTradesPanel
        v-if="visited.has('org_trades')"
        v-show="activeModule === 'org_trades'"
        ref="orgTradesRef"
      />
      <LhbOrgSeatsPanel
        v-if="visited.has('org_seats')"
        v-show="activeModule === 'org_seats'"
        ref="orgSeatsRef"
      />
      <LhbActiveYybPanel
        v-if="visited.has('active_yyb')"
        v-show="activeModule === 'active_yyb'"
        ref="activeYybRef"
      />
      <LhbYybReturnPanel
        v-if="visited.has('yyb_return')"
        v-show="activeModule === 'yyb_return'"
        ref="yybReturnRef"
      />
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import LhbStockStatPanel from './LhbStockStatPanel.vue'
import LhbOrgTradesPanel from './LhbOrgTradesPanel.vue'
import LhbOrgSeatsPanel from './LhbOrgSeatsPanel.vue'
import LhbActiveYybPanel from './LhbActiveYybPanel.vue'
import LhbYybReturnPanel from './LhbYybReturnPanel.vue'

const modules = [
  { key: 'stock_stat', label: '个股龙虎榜统计', vip3: false },
  { key: 'org_trades', label: '机构买卖情况', vip3: false },
  { key: 'org_seats', label: '机构席位买卖追踪', vip3: false },
  { key: 'active_yyb', label: '每日活跃营业部', vip3: true },
  { key: 'yyb_return', label: '营业部回报排行', vip3: true },
]

const activeModule = ref('stock_stat')
const visited = reactive(new Set(['stock_stat']))

const stockStatRef = ref(null)
const orgTradesRef = ref(null)
const orgSeatsRef = ref(null)
const activeYybRef = ref(null)
const yybReturnRef = ref(null)

function selectModule(key) {
  activeModule.value = key
  visited.add(key)
}

function refreshActive(silent = true) {
  const refMap = {
    stock_stat: stockStatRef.value,
    org_trades: orgTradesRef.value,
    org_seats: orgSeatsRef.value,
    active_yyb: activeYybRef.value,
    yyb_return: yybReturnRef.value,
  }
  return refMap[activeModule.value]?.refresh?.(silent)
}

defineExpose({ refresh: refreshActive })
</script>

<style scoped lang="scss">
.lhb-stocks-tab {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sub-module-nav {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
}

.sub-mod-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s;
}

.sub-mod-btn:hover {
  border-color: var(--dash-link);
  color: var(--dash-link);
}

.sub-mod-btn.active {
  background: var(--dash-link);
  border-color: var(--dash-link);
  color: #fff;
}

.vip3-badge {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
}

.sub-mod-btn.active .vip3-badge {
  background: rgba(255, 255, 255, 0.25);
  color: #fff;
}
</style>
