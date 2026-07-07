<template>
  <el-card class="macro-card stat-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="8" fill="#Fdf1e6"/>
              <path d="M9 4C6.24 4 4 6.24 4 9C4 11.76 6.24 14 9 14C11.76 14 14 11.76 14 9C14 6.24 11.76 4 9 4ZM9 13C6.79 13 5 11.21 5 9C5 6.79 6.79 5 9 5C11.21 5 13 6.79 13 9C13 11.21 11.21 13 9 13Z" fill="#e6a23c"/>
              <path d="M9 7C7.9 7 7 7.9 7 9C7 10.1 7.9 11 9 11C10.1 11 11 10.1 11 9C11 7.9 10.1 7 9 7Z" fill="#e6a23c"/>
            </svg>
          </el-icon>
          <span class="header-title">公募基金整体仓位</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <div class="panel-title">股票型 · 混合型仓位走势</div>
      <div class="chart-empty">演示数据待接入，暂无走势图</div>
    </div>
  </el-card>
</template>

<style scoped>
.stat-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  align-items: center;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.header-icon {
  margin-right: 8px;
  font-size: 20px;
}

.chart-only {
  cursor: default;
}

.chart-empty {
  height: 280px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-muted);
  font-size: var(--macro-body, 21px);
}
</style>
