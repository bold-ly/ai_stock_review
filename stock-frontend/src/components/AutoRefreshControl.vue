<template>
  <div class="auto-refresh-control">
    <el-popover
      placement="bottom-end"
      :width="300"
      trigger="click"
      popper-class="refresh-control-popper"
    >
      <template #reference>
        <div
          class="refresh-pill"
          :class="{
            'is-refreshing': refreshStore.isRefreshing,
            'is-paused': !refreshStore.enabled || (!refreshStore.isTrading && !refreshStore.forceTrading)
          }"
          :title="'自动刷新: ' + refreshStore.statusInfo.text"
        >
          <!-- 刷新中旋转动画或计时器图标 -->
          <el-icon class="pill-icon" :class="{ 'spin-anim': refreshStore.isRefreshing }">
            <Refresh v-if="refreshStore.isRefreshing" />
            <Timer v-else />
          </el-icon>

          <!-- 倒计时数字或状态文本 -->
          <span class="pill-badge">
            <template v-if="refreshStore.isRefreshing">
              更新中
            </template>
            <template v-else-if="!refreshStore.enabled">
              已暂停
            </template>
            <template v-else-if="!refreshStore.isTrading && !refreshStore.forceTrading">
              休市
            </template>
            <template v-else>
              {{ refreshStore.countdown }}s
            </template>
          </span>

          <!-- 环形微进度指示 (微型进度条) -->
          <div
            v-if="refreshStore.enabled && (refreshStore.isTrading || refreshStore.forceTrading)"
            class="pill-progress-bar"
            :style="{ width: refreshStore.progressPercent + '%' }"
          ></div>
        </div>
      </template>

      <!-- 弹出层设置面板 -->
      <div class="refresh-panel">
        <div class="panel-header">
          <span class="panel-title">自动刷新调度器</span>
          <el-tag size="small" class="status-tag" :type="refreshStore.statusInfo.statusType" effect="dark" round>
            {{ refreshStore.statusInfo.text }}
          </el-tag>
        </div>

        <div class="panel-row">
          <span class="row-label">自动刷新</span>
          <el-switch
            :model-value="refreshStore.enabled"
            @update:model-value="refreshStore.setEnabled"
            active-text="开启"
            inactive-text="关闭"
            inline-prompt
          />
        </div>

        <div class="panel-row">
          <span class="row-label">刷新间隔</span>
          <el-radio-group
            :model-value="refreshStore.interval"
            @update:model-value="refreshStore.setIntervalSec"
            size="small"
            class="interval-radio-group"
          >
            <el-radio-button :value="10">10s</el-radio-button>
            <el-radio-button :value="15">15s</el-radio-button>
            <el-radio-button :value="30">30s</el-radio-button>
            <el-radio-button :value="60">60s</el-radio-button>
          </el-radio-group>
        </div>

        <div class="panel-row">
          <span class="row-label">
            忽略休市
            <el-tooltip content="开启后在夜间和周末也持续执行刷新（适合复盘与调试）" placement="top">
              <el-icon class="help-icon"><QuestionFilled /></el-icon>
            </el-tooltip>
          </span>
          <el-switch
            :model-value="refreshStore.forceTrading"
            @update:model-value="refreshStore.setForceTrading"
            size="small"
          />
        </div>

        <div class="panel-footer">
          <el-button
            type="primary"
            size="small"
            class="manual-refresh-btn"
            :loading="refreshStore.isRefreshing"
            @click="handleManualRefresh"
          >
            立即刷新当前页
          </el-button>
          <div class="panel-tips">
            * 切换到后台标签页时自动挂起休眠，保护系统资源
          </div>
        </div>
      </div>
    </el-popover>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { Refresh, Timer, QuestionFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRefreshStore } from '@/stores/refresh'

const refreshStore = useRefreshStore()

onMounted(() => {
  refreshStore.initMasterClock()
})

const handleManualRefresh = async () => {
  await refreshStore.triggerManualRefresh()
  ElMessage.success('已触发即时刷新')
}
</script>

<style scoped>
.auto-refresh-control {
  display: inline-flex;
  align-items: center;
  margin-right: 12px;
}

.refresh-pill {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  background: var(--surface-muted-bg);
  border: 1px solid var(--border-color-light);
  cursor: pointer;
  user-select: none;
  overflow: hidden;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  font-size: 12px;
  color: var(--text-color-regular);
}

.refresh-pill:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}

.refresh-pill.is-refreshing {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}

.refresh-pill.is-paused {
  opacity: 0.7;
}

.pill-icon {
  font-size: 13px;
}

.pill-badge {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  min-width: 24px;
  text-align: center;
}

.pill-progress-bar {
  position: absolute;
  bottom: 0;
  left: 0;
  height: 2px;
  background: var(--el-color-primary);
  transition: width 1s linear;
}

.spin-anim {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* 弹出面板样式 */
.refresh-panel {
  padding: 4px;
}

.panel-header {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color-primary);
  line-height: 1.3;
  white-space: nowrap;
}

.status-tag {
  max-width: 100%;
  white-space: nowrap;
}

.panel-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--text-color-regular);
}

.row-label {
  display: flex;
  align-items: center;
  gap: 4px;
}

.help-icon {
  font-size: 13px;
  color: var(--text-color-secondary);
  cursor: help;
}

.interval-radio-group :deep(.el-radio-button__inner) {
  padding: 4px 8px;
  font-size: 12px;
}

.panel-footer {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color-light);
}

.manual-refresh-btn {
  width: 100%;
}

.panel-tips {
  margin-top: 8px;
  font-size: 11px;
  color: var(--text-color-secondary);
  line-height: 1.5;
  text-align: center;
  white-space: nowrap;
}
</style>
