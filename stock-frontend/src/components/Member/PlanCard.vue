<template>
  <div class="plan-card" :class="{ 'is-recommend': plan.isRecommend }">
    <!-- 右上角角标 -->
    <div v-if="plan.isRecommend" class="corner-tag tag-recommend">
      <el-icon><Star /></el-icon> 推荐
    </div>
    <div v-if="plan.isSuperValue" class="corner-tag tag-super">
      <el-icon><Discount /></el-icon> 超值
    </div>

    <!-- 卡片头部：等级与价格 -->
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

    <!-- 权益列表 -->
    <div class="features-list">
      <div v-for="(feature, index) in plan.cardFeatures" :key="index" class="feature-item">
        <el-icon class="check-icon"><Check /></el-icon>
        <span class="feature-text">{{ feature }}</span>
      </div>
    </div>

    <!-- 购买按钮 -->
    <div class="card-footer">
      <el-button 
        class="buy-btn" 
        :class="plan.isRecommend ? 'btn-recommend' : 'btn-normal'"
        @click="$emit('buy', plan)"
      >
        立即购买
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { Star, Discount, Trophy, Check } from '@element-plus/icons-vue'

defineProps({
  plan: {
    type: Object,
    required: true
  }
})

defineEmits(['buy'])
</script>

<style scoped>
.plan-card {
  position: relative;
  background: var(--capital-surface-bg);
  border-radius: 12px;
  padding: 30px 20px;
  border: 1px solid var(--border-color-lighter);
  transition: all 0.3s ease;
  display: flex;
  flex-direction: column;
  height: 100%;
}

/* 悬浮效果：上浮、橙色边框、阴影 */
.plan-card:hover {
  transform: translateY(-8px);
  border-color: #f3a953;
  box-shadow: 0 12px 24px rgba(243, 169, 83, 0.15);
  z-index: 2;
}

/* 推荐方案默认就有橙色边框 */
.plan-card.is-recommend {
  border: 2px solid #f3a953;
  transform: scale(1.05);
  z-index: 1;
}

.plan-card.is-recommend:hover {
  transform: scale(1.05) translateY(-8px);
}

.corner-tag {
  position: absolute;
  top: 0;
  right: 0;
  padding: 6px 12px;
  border-bottom-left-radius: 12px;
  border-top-right-radius: 12px;
  font-size: 12px;
  font-weight: bold;
  display: flex;
  align-items: center;
  gap: 4px;
}

.tag-recommend {
  background: #303133;
  color: #f3a953;
}

.tag-super {
  background: rgba(230, 162, 60, 0.15);
  color: #e6a23c;
}

.plan-header {
  text-align: center;
  margin-bottom: 30px;
  margin-top: 10px;
}

.vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: #4a4a4a;
  color: #fff;
  padding: 4px 16px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: bold;
  font-style: italic;
  margin-bottom: 20px;
}

.vip-badge.svip {
  background: linear-gradient(135deg, #6b52ae, #483382);
}

.price-box {
  color: var(--text-color-primary);
  margin-bottom: 10px;
}

.currency {
  font-size: 18px;
  font-weight: bold;
}

.amount {
  font-size: 42px;
  font-weight: bold;
}

.unit {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.subtitle {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.features-list {
  flex: 1;
  margin-bottom: 30px;
}

.feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 16px;
  font-size: 13px;
  color: var(--text-color-regular);
  line-height: 1.5;
}

.check-icon {
  color: #f56c6c;
  font-size: 16px;
  margin-top: 2px;
  font-weight: bold;
}

.card-footer {
  margin-top: auto;
}

.buy-btn {
  width: 100%;
  height: 44px;
  border-radius: 6px;
  font-size: 16px;
  font-weight: bold;
  border: none;
}

.btn-normal {
  background: rgba(230, 162, 60, 0.15);
  color: #e6a23c;
  border: 1px solid rgba(230, 162, 60, 0.35);
}

.btn-normal:hover {
  background: rgba(230, 162, 60, 0.25);
  color: #e6a23c;
}

.btn-recommend {
  background: #f3a953;
  color: #fff;
}

.btn-recommend:hover {
  background: #e6963e;
}
</style>
