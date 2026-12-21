<template>
  <div class="forex-yield-container">
    <div class="col-left">
      <!-- 美元指数 DXY -->
      <div class="dxy-card clickable" @click="handleDxyClick">
        <div class="dxy-header">
          <span class="us-badge">US</span>
          <span class="dxy-title">美元指数 DXY</span>
          <span class="dxy-status">鹰派</span>
        </div>
        <div class="dxy-value">99.65</div>
        <div class="dxy-desc">今年 99.75 | 昨收 99.75 | 振幅 0.34%</div>
        <div class="dxy-footer">
          <div class="dxy-next">下次决议: 07-31</div>
        </div>
      </div>
      <!-- 人民币汇率 -->
      <el-card class="rmb-card" shadow="hover" :body-style="{ padding: '16px' }">
        <template #header>
          <div class="card-header">
            <div class="header-left">
              <span class="cn-badge">CN</span>
              <span class="header-title">人民币汇率</span>
            </div>
            <span class="hover-show-detail" @click="handleRmbHeaderClick">查看详细</span>
          </div>
        </template>
        <div class="rmb-grid">
          <div class="rmb-item clickable" @click="handleRmbClick('USD/CNH', '6.7591', '+0.01%')">
            <div class="rmb-item-header">
              <span class="rmb-label">USD/CNH</span>
              <span class="rmb-market">HK</span>
            </div>
            <div class="rmb-value">6.7591</div>
            <div class="rmb-change up"><el-icon><CaretTop /></el-icon> +0.01%</div>
          </div>
          <div class="rmb-item clickable" @click="handleRmbClick('USD/CNY', '6.7568', '-0.02%')">
             <div class="rmb-item-header">
              <span class="rmb-label">USD/CNY</span>
              <span class="rmb-market">CN</span>
            </div>
            <div class="rmb-value">6.7568</div>
            <div class="rmb-change down"><el-icon><CaretBottom /></el-icon> -0.02%</div>
          </div>
        </div>
      </el-card>
    </div>

    <div class="col-right">
      <!-- 10年期国债收益率 -->
      <el-card class="yield-card" shadow="hover" :body-style="{ display: 'flex', flexDirection: 'column', flex: 1 }">
        <template #header>
          <div class="card-header">
            <div class="header-left">
              <el-icon class="header-icon"><TrendCharts /></el-icon>
              <span class="header-title">国债收益率（10年期）</span>
            </div>
            <span class="hover-show-detail" @click="handleYieldClick('中国', '2.28%')">查看详细</span>
          </div>
        </template>
        <div class="yield-content">
          <div class="yield-top">
            <div class="yield-box clickable" @click="handleYieldClick('中国', '2.28%')">
              <div class="yield-box-header">
                <span class="yield-country">中国国债</span>
                <span class="yield-market">CN</span>
              </div>
              <div class="yield-val">2.28%</div>
              <div class="yield-change down"><el-icon><CaretBottom /></el-icon> -2bp</div>
              <div class="yield-spread-box">
                <span class="spread-label">中美利差</span>
                <span class="spread-val up">-178bp</span>
              </div>
            </div>
            <div class="yield-box clickable" @click="handleYieldClick('美国', '4.06%')">
              <div class="yield-box-header">
                <span class="yield-country">美国国债</span>
                <span class="yield-market">US</span>
              </div>
              <div class="yield-val">4.06%</div>
              <div class="yield-change up"><el-icon><CaretTop /></el-icon> +3bp</div>
            </div>
          </div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { CaretTop, CaretBottom, TrendCharts } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleDxyClick = () => {
  emit('show-detail', {
    type: 'forex',
    title: '美元指数详情',
    icon: 'TrendCharts'
  })
}

const handleRmbClick = (name, val, change) => {
  emit('show-detail', {
    type: 'forex',
    title: `${name}详情`,
    icon: 'TrendCharts'
  })
}

const handleRmbHeaderClick = () => {
  emit('show-detail', {
    type: 'forex',
    title: '人民币汇率详情',
    icon: 'TrendCharts'
  })
}

const handleYieldClick = (country, val) => {
  emit('show-detail', {
    type: 'yield',
    title: `${country === '中美利差' ? '中美利差' : country + '国债'}详情`,
    icon: 'DataLine'
  })
}
</script>

<style scoped>
.forex-yield-container {
  display: flex;
  gap: 20px;
  height: 100%;
}

.col-left {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.col-right {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* DXY Card */
.dxy-card {
  background: #1a2233;
  border-radius: 8px;
  padding: 24px;
  color: white;
  display: flex;
  flex-direction: column;
  position: relative;
  overflow: hidden;
  box-shadow: 0 4px 15px rgba(0,0,0,0.1);
  height: 180px;
}

.clickable {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.clickable:hover {
  transform: translateY(-2px);
  opacity: 0.95;
}

.dxy-header {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
}

.us-badge {
  background-color: rgba(255,255,255,0.1);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: bold;
  margin-right: 8px;
}

.dxy-title {
  font-size: 16px;
  font-weight: bold;
}

.dxy-status {
  margin-left: auto;
  background-color: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 14px;
}

.dxy-value {
  font-size: 36px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  margin-bottom: 8px;
}

.dxy-desc {
  font-size: 14px;
  color: rgba(255,255,255,0.6);
  margin-bottom: auto;
}

.dxy-footer {
  font-size: 14px;
  color: rgba(255,255,255,0.6);
}

/* Right Cards */
.rmb-card, .yield-card {
  border-radius: 8px;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
  font-size: 16px;
  color: var(--text-color-primary);
}

.header-left {
  display: flex;
  align-items: center;
}

.cn-badge {
  background-color: var(--dash-box-hover);
  color: var(--text-color-secondary);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: bold;
  margin-right: 8px;
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 15px;
  color: #409eff;
  cursor: pointer;
}

.rmb-card:hover .hover-show-detail,
.yield-card:hover .hover-show-detail {
  opacity: 1;
}

.header-icon {
  margin-right: 8px;
  color: #67c23a;
  font-size: 20px;
}

.rmb-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  flex: 1;
}

.rmb-item {
  background-color: var(--dash-box-bg);
  border-radius: 6px;
  padding: 16px;
  display: flex;
  flex-direction: column;
}

.rmb-item-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
}

.rmb-label {
  font-size: 15px;
  color: var(--text-color-secondary);
}

.rmb-market {
  font-size: 14px;
  font-weight: bold;
  color: var(--text-color-regular);
}

.rmb-value {
  font-size: 22px;
  font-weight: bold;
  color: var(--dash-number);
  margin-bottom: 4px;
}

.rmb-change {
  font-size: 14px;
  font-weight: bold;
  display: flex;
  align-items: center;
}

.yield-content {
  display: flex;
  flex-direction: column;
  flex: 1;
}

.yield-top {
  display: flex;
  gap: 16px;
  align-items: stretch;
}

.yield-box {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
  display: flex;
  flex-direction: column;
}

.yield-box-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
}

.yield-country {
  font-size: 15px;
  color: var(--text-color-regular);
}

.yield-market {
  font-size: 14px;
  font-weight: bold;
  color: var(--text-color-primary);
}

.yield-val {
  font-size: 32px;
  font-weight: bold;
  color: var(--dash-number);
  margin-bottom: 4px;
}

.yield-change {
  font-size: 14px;
  font-weight: bold;
  display: flex;
  align-items: center;
  margin-bottom: auto; /* push the spread box to the bottom */
}

.yield-spread-box {
  background-color: var(--dash-metric-bg);
  border: 1px solid var(--dash-metric-border);
  border-radius: 4px;
  padding: 8px 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16px;
}

.spread-label {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.spread-val {
  font-size: 15px;
  font-weight: bold;
}

.up { color: #f56c6c; }
.down { color: #67c23a; }
</style>
