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
  background-color: var(--macro-dxy-bg);
  color: var(--macro-dxy-text);
  border: none;
  border-radius: 8px;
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
  font-size: 16px;
  font-weight: bold;
  font-style: italic;
  margin-right: 8px;
  background-color: rgba(255, 255, 255, 0.1);
  padding: 2px 6px;
  border-radius: 4px;
}

.header-title {
  font-size: 18px;
  font-weight: bold;
}

.header-tag {
  background-color: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: bold;
}

.dxy-value {
  font-size: 36px;
  font-weight: bold;
  margin-bottom: 12px;
  font-family: Arial, sans-serif;
}

.dxy-desc {
  font-size: 15px;
  color: var(--macro-dxy-subtext);
  display: flex;
  align-items: center;
}

.divider {
  margin: 0 8px;
  color: #4a5468;
}
</style>
