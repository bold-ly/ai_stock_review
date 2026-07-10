<template>
  <div class="panel-card stock-score">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#F56C6C"><UserFilled /></el-icon>
      个股晋级评分 · 
      <span class="text-red">{{ data ? data.stockName : '--' }}</span>
      <span class="badge" v-if="data">{{ data.role }}</span>
    </div>
    
    <div class="score-content" v-if="data">
      <div class="score-left">
        <div class="total-score text-red">{{ data.total }}</div>
      </div>
      <div class="score-right">
        <div class="score-item">
          <span class="score-label text-green">情绪环境</span>
          <el-progress :percentage="(data.environment.value / data.environment.max) * 100" :show-text="false" color="#67C23A" class="progress-bar" />
          <span class="score-val text-green">{{ data.environment.value }}/{{ data.environment.max }}</span>
        </div>
        <div class="score-item">
          <span class="score-label text-yellow">题材强度</span>
          <el-progress :percentage="(data.theme.value / data.theme.max) * 100" :show-text="false" color="#E6A23C" class="progress-bar" />
          <span class="score-val text-yellow">{{ data.theme.value }}/{{ data.theme.max }}</span>
        </div>
        <div class="score-item">
          <span class="score-label text-blue">个股强度</span>
          <el-progress :percentage="(data.stock.value / data.stock.max) * 100" :show-text="false" color="#409EFF" class="progress-bar" />
          <span class="score-val text-blue">{{ data.stock.value }}/{{ data.stock.max }}</span>
        </div>
        <div class="score-item">
          <span class="score-label text-cyan">技术位置</span>
          <el-progress :percentage="(data.technical.value / data.technical.max) * 100" :show-text="false" color="#00bcd4" class="progress-bar" />
          <span class="score-val text-cyan">{{ data.technical.value }}/{{ data.technical.max }}</span>
        </div>
        <div class="score-item">
          <span class="score-label text-purple">竞价质量</span>
          <el-progress :percentage="(data.auction.value / data.auction.max) * 100" :show-text="false" color="#9c27b0" class="progress-bar" />
          <span class="score-val text-purple">{{ data.auction.value }}/{{ data.auction.max }}</span>
        </div>
        <div class="score-item">
          <span class="score-label text-cyan2">封单健康度</span>
          <el-progress :percentage="(data.seal.value / data.seal.max) * 100" :show-text="false" color="#009688" class="progress-bar" />
          <span class="score-val text-cyan2">{{ data.seal.value }}/{{ data.seal.max }}</span>
        </div>
      </div>
    </div>

    <div class="conclusion-box" v-if="data">
      <el-icon class="close-icon"><CloseBold /></el-icon>
      {{ data.conclusion }}
    </div>
  </div>
</template>

<script setup>
import { UserFilled, CloseBold } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Object,
    default: null
  }
})
</script>

<style scoped lang="scss">
.stock-score {
  .panel-header {
    .text-red {
      color: #F56C6C;
      font-weight: bold;
    }
    .badge {
      margin-left: auto;
      border: 1px solid #F56C6C;
      color: #F56C6C;
      font-size: 12px;
      padding: 1px 6px;
      border-radius: 4px;
    }
  }

  .score-content {
    display: flex;
    align-items: center;
    margin-bottom: 12px;
  }

  .score-left {
    flex: 0 0 100px;
    display: flex;
    align-items: center;
    justify-content: center;
    
    .total-score {
      font-size: 32px;
      font-weight: bold;
    }
  }

  .score-right {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .score-item {
    display: flex;
    align-items: center;
    font-size: 12px;
  }

  .score-label {
    width: 70px;
  }

  .progress-bar {
    flex: 1;
    margin: 0 10px;
  }

  .score-val {
    width: 40px;
    text-align: right;
  }

  .text-red { color: #F56C6C; }
  .text-green { color: #67C23A; }
  .text-yellow { color: #E6A23C; }
  .text-blue { color: #409EFF; }
  .text-cyan { color: #00bcd4; }
  .text-purple { color: #9c27b0; }
  .text-cyan2 { color: #009688; }

  .conclusion-box {
    margin-top: auto;
    background: #fef0f0;
    border: 1px solid #fde2e2;
    color: #F56C6C;
    padding: 10px;
    border-radius: 4px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: bold;
    gap: 6px;
  }
}
</style>
