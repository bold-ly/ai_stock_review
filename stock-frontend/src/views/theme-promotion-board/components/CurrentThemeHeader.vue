<template>
  <div class="panel-card current-theme">
    <div class="panel-header">
      <el-checkbox checked disabled class="theme-checkbox"></el-checkbox>
      当前题材 · <span class="theme-name">{{ data ? data.name : '--' }}</span>
    </div>

    <div class="theme-stats" v-if="data">
      <div class="stat-box">
        <div class="stat-val text-yellow">{{ data.limitUpCount }}</div>
        <div class="stat-label">涨停家数</div>
      </div>
      <div class="stat-box">
        <div class="stat-val text-red">{{ data.leaderHeight }}</div>
        <div class="stat-label">龙头高度</div>
      </div>
      <div class="stat-box">
        <div class="stat-val text-gray">{{ data.leaderSeal }}</div>
        <div class="stat-label">龙头封单</div>
      </div>
      <div class="stat-box">
        <div class="stat-val text-blue">{{ data.sectorChange }}</div>
        <div class="stat-label">板块指数</div>
      </div>
    </div>

    <div class="role-list" v-if="data">
      <!-- 龙头 -->
      <a 
        class="role-card role-leader stock-link" 
        v-if="data.leaderInfo"
        href="javascript:void(0)"
        @click.prevent.stop="openStockDiagnosis?.(data.leaderInfo.code, data.leaderInfo.name)"
        style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
      >
        <div class="role-header">
          <span class="role-name"><el-icon><StarFilled /></el-icon> {{ data.leaderInfo.name }}</span>
          <div class="role-tags">
            <span class="tag-red">龙头</span>
            <span class="tag-outline-red">{{ data.leaderInfo.height }}</span>
          </div>
        </div>
        <div class="role-desc">
          封板: {{ data.leaderInfo.time }} | 封单: {{ data.leaderInfo.seal }} | 换手: {{ data.leaderInfo.turnover }} | 特大单: {{ data.leaderInfo.bigOrder }}
        </div>
      </a>

      <!-- 中军 -->
      <a 
        class="role-card role-main stock-link" 
        v-if="data.mainInfo"
        href="javascript:void(0)"
        @click.prevent.stop="openStockDiagnosis?.(data.mainInfo.code, data.mainInfo.name)"
        style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
      >
        <div class="role-header">
          <span class="role-name"><el-icon><OfficeBuilding /></el-icon> {{ data.mainInfo.name }}</span>
          <div class="role-tags">
            <span class="tag-purple">中军</span>
          </div>
        </div>
        <div class="role-desc">
          涨幅: {{ data.mainInfo.change }} | 流入: {{ data.mainInfo.flow }} | 换手: {{ data.mainInfo.turnover }}
        </div>
      </a>

      <!-- 核心 -->
      <a 
        class="role-card role-core stock-link" 
        v-if="data.coreInfo"
        href="javascript:void(0)"
        @click.prevent.stop="openStockDiagnosis?.(data.coreInfo.code, data.coreInfo.name)"
        style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
      >
        <div class="role-header">
          <span class="role-name"><el-icon><Star /></el-icon> {{ data.coreInfo.name }}</span>
          <div class="role-tags">
            <span class="tag-cyan">核心</span>
          </div>
        </div>
        <div class="role-desc">
          5日 {{ data.coreInfo.d5 }} · 10日 {{ data.coreInfo.d10 }} · 20日 {{ data.coreInfo.d20 }} | 涨停 {{ data.coreInfo.limitUpStr }} | 换手: {{ data.coreInfo.turnover }}
        </div>
      </a>
    </div>
  </div>
</template>

<script setup>
import { inject } from 'vue'
import { StarFilled, OfficeBuilding, Star } from '@element-plus/icons-vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

defineProps({
  data: {
    type: Object,
    default: null
  }
})
</script>

<style scoped lang="scss">
.current-theme {
  .panel-header {
    margin-bottom: 16px;
    
    .theme-checkbox {
      margin-right: 8px;
    }
    
    .theme-name {
      color: #E6A23C;
      font-weight: bold;
      margin-left: 4px;
    }
  }

  .theme-stats {
    display: flex;
    justify-content: space-between;
    margin-bottom: 20px;
  }

  .stat-box {
    flex: 1;
    text-align: center;
    border-right: 1px solid #ebeef5;
    &:last-child {
      border-right: none;
    }
  }

  .stat-val {
    font-size: 20px;
    font-weight: bold;
    margin-bottom: 4px;
  }
  .stat-label {
    font-size: 12px;
    color: #909399;
  }

  .text-yellow { color: #E6A23C; }
  .text-red { color: #F56C6C; }
  .text-gray { color: #909399; }
  .text-blue { color: #409EFF; }

  .role-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .role-card {
    border: 1px solid #ebeef5;
    border-radius: 4px;
    padding: 10px 12px;
    
    &.role-leader {
      border-color: #fde2e2;
      background: #fffafa;
      .role-name { color: #F56C6C; }
    }
    &.role-main {
      border-color: #e9e9eb;
      background: #fdfcff;
      .role-name { color: #9c27b0; }
    }
    &.role-core {
      border-color: #e1f3d8;
      background: #f8ffff;
      .role-name { color: #00bcd4; }
    }
  }

  .role-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6px;
  }

  .role-name {
    font-size: 15px;
    font-weight: bold;
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .role-tags {
    display: flex;
    gap: 6px;
    font-size: 12px;

    span {
      padding: 1px 6px;
      border-radius: 2px;
    }

    .tag-red { background: #F56C6C; color: #fff; }
    .tag-outline-red { border: 1px solid #F56C6C; color: #F56C6C; }
    .tag-purple { background: #e1bee7; color: #8e24aa; }
    .tag-cyan { background: #b2ebf2; color: #0097a7; }
  }

  .role-desc {
    font-size: 12px;
    color: #909399;
    line-height: 1.4;
  }
}
</style>
