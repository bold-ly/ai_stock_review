<template>
  <el-card class="macro-card dxy-card" shadow="hover">
    <div class="dxy-header">
      <div class="header-left">
        <span class="icon-us">us</span>
        <span class="header-title">美元指数 DXY</span>
      </div>
      <div class="header-tag">黄池</div>
    </div>
    <div class="dxy-body">
      <div class="dxy-value">99.65</div>
      <div class="dxy-desc">
        <span>今开 99.75</span>
        <span class="divider">|</span>
        <span>昨收 99.75</span>
        <span class="divider">|</span>
        <span>振幅 0.34%</span>
      </div>
    </div>
  </el-card>
</template>

<script setup>
</script>

<style scoped>
.dxy-card {
  background: var(--macro-dxy-bg);
  color: var(--macro-dxy-text);
  border-radius: var(--macro-inner-radius, 8px);
  height: 100%;
}

.dxy-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-left {
  display: flex;
  align-items: center;
}

.icon-us {
  font-size: var(--macro-dxy-icon, 17px);
  font-weight: 700;
  font-style: italic;
  margin-right: 10px;
  background-color: var(--macro-dxy-icon-bg);
  color: var(--macro-dxy-text);
  padding: 3px 8px;
  border-radius: 4px;
}

.header-title {
  font-size: var(--macro-card-title, 22px);
  font-weight: 700;
  color: var(--macro-dxy-text);
}

.header-tag {
  background-color: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
  padding: 3px 10px;
  border-radius: 12px;
  font-size: var(--macro-change, 16px);
  font-weight: 700;
}

.dxy-value {
  font-size: var(--macro-value-xl, 44px);
  font-weight: 700;
  margin-bottom: 14px;
  font-family: Arial, sans-serif;
  color: var(--macro-dxy-text);
}

.dxy-desc {
  font-size: var(--macro-body, 17px);
  color: var(--macro-dxy-subtext);
  display: flex;
  align-items: center;
  font-weight: 500;
}

.divider {
  margin: 0 10px;
  color: var(--macro-dxy-divider);
}
</style>
