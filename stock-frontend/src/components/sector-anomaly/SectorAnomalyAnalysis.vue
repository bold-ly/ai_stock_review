<template>
  <section class="sa-card sa-analysis-card" v-loading="loading">
    <div class="sa-card-head">
      <span class="sa-card-title">异动分析</span>
      <el-tag size="small" type="primary" effect="plain">规则归因</el-tag>
    </div>

    <el-empty v-if="!analysis" description="暂无板块异动分析数据" :image-size="60" />

    <div v-else class="an-sections">
      <!-- 1. 触发原因 -->
      <div class="an-block">
        <div class="an-label">⚡ 触发原因</div>
        <ul class="an-list">
          <li v-for="(r, idx) in analysis.trigger_reasons" :key="idx">{{ r }}</li>
        </ul>
      </div>

      <!-- 2. 资金动向 -->
      <div class="an-block">
        <div class="an-label">💰 资金动向</div>
        <div v-if="analysis.capital?.available" class="an-text">
          主力净流入
          <b :class="analysis.capital.main_net_inflow_yi >= 0 ? 'rise' : 'fall'">
            {{ analysis.capital.main_net_inflow_yi >= 0 ? '+' : '' }}{{ analysis.capital.main_net_inflow_yi }} 亿元
          </b>
          <span v-if="analysis.capital.turnover_change_pct != null">
            ，成交额较前日 {{ analysis.capital.turnover_change_pct >= 0 ? '+' : '' }}{{ analysis.capital.turnover_change_pct }}%
          </span>
        </div>
        <div v-else class="an-muted">暂无可用资金数据</div>
      </div>

      <!-- 3. 消息催化 -->
      <div class="an-block">
        <div class="an-label">📰 消息催化</div>
        <div v-if="!analysis.news || analysis.news.length === 0" class="an-muted">
          近7日暂未匹配到相关快讯/公告催化
        </div>
        <div v-else class="an-news-list">
          <div v-for="(n, idx) in analysis.news.slice(0, 3)" :key="idx" class="an-news-item">
            <a
              v-if="n.url"
              :href="n.url"
              target="_blank"
              rel="noopener noreferrer"
              class="an-news-link"
            >
              {{ n.title }}
            </a>
            <span v-else class="an-news-title">{{ n.title }}</span>
            <span class="an-news-meta">{{ n.source }} · {{ n.publish_time }} · {{ n.reason }}</span>
          </div>
        </div>
      </div>

      <!-- 4. 异动强度评估 -->
      <div class="an-block">
        <div class="an-label">
          ★ 强度评级：
          <b class="score-val">{{ analysis.level }}（{{ analysis.score }}/10）</b>
        </div>
        <div class="an-breakdown">
          <div v-for="b in analysis.score_breakdown" :key="b.factor" class="bd-row">
            <span>{{ b.factor }}（{{ b.score }}/{{ b.max }}）</span>
            <span class="bd-basis">{{ b.basis }}</span>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
defineProps({
  analysis: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})
</script>

<style scoped>
.sa-card {
  flex: 1;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  box-sizing: border-box;
  background: var(--dash-surface-card, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sa-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sa-card-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.an-sections {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.an-block {
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--dash-surface-subtle, var(--el-fill-color-lighter));
}
.an-label {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.an-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
}
.an-text {
  font-size: 12.5px;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
}
.an-muted {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.rise { color: #ef4444; }
.fall { color: #10b981; }
.an-news-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.an-news-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.an-news-link {
  font-size: 12.5px;
  color: #2563eb;
  text-decoration: none;
  line-height: 1.4;
}
.an-news-link:hover {
  text-decoration: underline;
}
.an-news-title {
  font-size: 12.5px;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.an-news-meta {
  font-size: 11px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.score-val {
  color: #ef4444;
}
.an-breakdown {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-top: 4px;
}
.bd-row {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.bd-basis {
  text-align: right;
}
</style>
