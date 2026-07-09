<template>
  <div
    class="plan-card"
    :class="{ 'is-recommend': plan.isRecommend }"
    role="button"
    tabindex="0"
    @click="handleBuy"
    @keyup.enter="handleBuy"
  >
    <div v-if="plan.isRecommend" class="corner-tag tag-recommend">
      <el-icon><Star /></el-icon> 推荐
    </div>
    <div v-if="plan.isSuperValue" class="corner-tag tag-super">
      <el-icon><Discount /></el-icon> 超值
    </div>

    <div class="plan-header">
      <div class="vip-badge" :class="plan.id">
        <el-icon class="diamond-icon"><Trophy /></el-icon>
        {{ plan.title }}
      </div>
      <div class="price-box">
        <span class="currency">¥</span>
        <span class="amount">{{ plan.price }}</span>
        <span class="unit">{{ plan.unit }}</span>
      </div>
      <div class="subtitle">{{ plan.subtitle }}</div>
    </div>

    <div class="features-list">
      <div v-for="(feature, index) in plan.cardFeatures" :key="index" class="feature-item">
        <el-icon class="check-icon"><Check /></el-icon>
        <span class="feature-text">{{ feature }}</span>
      </div>
    </div>

    <div class="card-footer">
      <el-button
        class="buy-btn"
        :class="plan.isRecommend ? 'btn-recommend' : 'btn-normal'"
        @click.stop="handleBuy"
      >
        立即购买
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { Star, Discount, Trophy, Check } from '@element-plus/icons-vue'

const props = defineProps({
  plan: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['buy'])

function handleBuy() {
  emit('buy', props.plan)
}
</script>

<style scoped>
.plan-card {
  position: relative;
  background: var(--card-bg-color);
  border-radius: 8px;
  padding: 26px 18px 22px;
  border: 2px solid var(--dash-grid-border);
  transition: border-color 0.3s ease, box-shadow 0.3s ease, transform 0.3s ease;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  cursor: pointer;
}

.plan-card:hover {
  transform: translateY(-4px);
  border-color: var(--dash-grid-border-accent);
  box-shadow: 0 4px 16px rgba(59, 113, 255, 0.12);
  z-index: 2;
}

.plan-card.is-recommend {
  border: 2px solid #f3a953;
  box-shadow: 0 0 0 1px rgba(243, 169, 83, 0.2);
}

.plan-card.is-recommend:hover {
  transform: translateY(-4px);
  border-color: #f3a953;
  box-shadow: 0 6px 20px rgba(243, 169, 83, 0.2);
}

.corner-tag {
  position: absolute;
  top: 0;
  right: 0;
  padding: 6px 12px;
  border-bottom-left-radius: 8px;
  border-top-right-radius: 8px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 4px;
}

.tag-recommend {
  background: var(--dash-box-bg);
  border-left: 1px solid #f3a953;
  border-bottom: 1px solid #f3a953;
  color: #f3a953;
}

.tag-super {
  background: rgba(230, 162, 60, 0.12);
  border-left: 1px solid rgba(230, 162, 60, 0.4);
  border-bottom: 1px solid rgba(230, 162, 60, 0.4);
  color: #e6a23c;
}

.plan-header {
  text-align: center;
  margin-bottom: 24px;
  margin-top: 8px;
  padding-bottom: 20px;
  border-bottom: 1px dashed var(--dash-link);
}

.vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--text-color-primary);
  padding: 6px 16px;
  border-radius: 20px;
  font-size: var(--dash-content);
  font-weight: 700;
  margin-bottom: 18px;
}

.vip-badge.svip {
  background: rgba(107, 82, 174, 0.15);
  border-color: rgba(107, 82, 174, 0.4);
  color: #9b7fd4;
}

.price-box {
  color: var(--text-color-primary);
  margin-bottom: 8px;
}

.currency {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.amount {
  font-size: var(--dash-number-metric);
  font-weight: 700;
}

.unit {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.subtitle {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.features-list {
  flex: 1;
  margin-bottom: 24px;
}

.feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 0;
  font-size: var(--dash-content-sm);
  color: var(--text-color-primary);
  font-weight: 600;
  line-height: 1.6;
  border-bottom: 1px dashed var(--dash-link);
}

.feature-item:last-child {
  border-bottom: none;
}

.check-icon {
  color: #f56c6c;
  font-size: calc(var(--dash-content) + 1px);
  margin-top: 2px;
  flex-shrink: 0;
}

.card-footer {
  margin-top: auto;
  padding-top: 16px;
  border-top: 1px dashed var(--dash-link);
}

.buy-btn {
  width: 100%;
  height: 46px;
  border-radius: 8px;
  font-size: var(--dash-content);
  font-weight: 700;
  border: none;
}

.btn-normal {
  background: rgba(230, 162, 60, 0.12);
  color: #e6a23c;
  border: 2px solid rgba(230, 162, 60, 0.35) !important;
}

.btn-normal:hover {
  background: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
}

.btn-recommend {
  background: #f3a953;
  color: #fff;
}

.btn-recommend:hover {
  background: #e6963e;
  color: #fff;
}
</style>
