import { createRouter, createWebHistory } from 'vue-router'

const PLACEHOLDER = () => import('@/views/Placeholder.vue')

const routes = [
  {
    path: '/',
    component: () => import('@/layout/AppLayout.vue'),
    redirect: '/dashboard',
    children: [
      // ===== 首页 =====
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '首页', icon: 'HomeFilled' },
      },
      // ===== 新闻 =====
      {
        path: 'news',
        name: 'News',
        component: () => import('@/views/News.vue'),
        meta: { title: '新闻词云图', icon: 'DataBoard', category: '新闻' },
      },
      {
        path: 'news-analysis',
        name: 'NewsAnalysis',
        component: () => import('@/views/NewsAnalysis.vue'),
        meta: { title: 'AI新闻分析', icon: 'Cpu', category: '新闻' },
      },
      {
        path: 'news-intel',
        name: 'NewsIntel',
        component: () => import('@/views/NewsIntel.vue'),
        meta: { title: '新闻情报站', icon: 'Document', category: '新闻' },
      },
      {
        path: 'news-cycle',
        name: 'NewsCycle',
        component: () => import('@/views/NewsCycle.vue'),
        meta: { title: '新闻周期', icon: 'Histogram', category: '新闻' },
      },
      // ===== 资金 =====
      {
        path: 'capital-sector-flow',
        name: 'CapitalSectorFlow',
        component: () => import('@/views/CapitalSectorFlow.vue'),
        meta: { title: '板块资金流向', icon: 'TrendCharts', category: '资金' },
      },
      {
        path: 'capital-seal-fund',
        name: 'CapitalSealFund',
        component: () => import('@/views/CapitalSealFund.vue'),
        meta: { title: '封板资金', icon: 'Top', category: '资金' },
      },
      {
        path: 'capital-daily',
        name: 'CapitalDaily',
        component: PLACEHOLDER,
        meta: { title: '每日资金', icon: 'Timer', category: '资金' },
      },
      {
        path: 'capital-lhb',
        name: 'CapitalLhb',
        component: () => import('@/views/DragonTigerList.vue'),
        meta: { title: '龙虎榜数据', icon: 'Document', category: '资金' },
      },
      {
        path: 'capital-hot-money-lhb',
        name: 'CapitalHotMoneyLhb',
        component: () => import('@/views/CapitalHotMoneyLhb.vue'),
        meta: { title: '游资龙虎榜', icon: 'Medal', category: '资金' },
      },
      {
        path: 'capital-hot-money-direction',
        name: 'CapitalHotMoneyDirection',
        component: () => import('@/views/CapitalHotMoneyDirection.vue'),
        meta: { title: '游资方向', icon: 'Share', category: '资金' },
      },
      {
        path: 'capital-listed-stat',
        name: 'CapitalListedStat',
        component: () => import('@/views/CapitalListedStat.vue'),
        meta: { title: '上榜统计', icon: 'Histogram', category: '资金' },
      },
      {
        path: 'capital-hot-money-stat',
        name: 'CapitalHotMoneyStat',
        component: () => import('@/views/CapitalHotMoneyStat.vue'),
        meta: { title: '游资统计', icon: 'DataAnalysis', category: '资金' },
      },
      {
        path: 'capital-daily',
        name: 'CapitalDaily',
        component: () => import('@/views/CapitalDaily.vue'),
        meta: { title: '每日数据', icon: 'DataBoard', category: '资金' },
      },
      // ===== 指数 =====
      {
        path: 'index-sh-stocks',
        name: 'IndexShStocks',
        component: () => import('@/views/IndexShStocks.vue'),
        meta: { title: '上证(个股)指数', icon: 'TrendCharts', category: '指数' },
      },
      {
        path: 'index-market',
        name: 'IndexMarket',
        component: PLACEHOLDER,
        meta: { title: '大盘指数', icon: 'Odometer', category: '指数' },
      },
      {
        path: 'index-sentiment',
        name: 'IndexSentiment',
        component: PLACEHOLDER,
        meta: { title: '情绪指数', icon: 'Bell', category: '指数' },
      },
      {
        path: 'index-sector',
        name: 'IndexSector',
        component: PLACEHOLDER,
        meta: { title: '行业指数', icon: 'Grid', category: '指数' },
      },
      {
        path: 'index-hot-money-increase',
        name: 'IndexHotMoneyIncrease',
        component: () => import('@/views/IndexHotMoneyIncrease.vue'),
        meta: { title: '市场总涨幅', icon: 'TrendCharts', category: '指数' },
      },
      // ===== 题材 =====
      {
        path: 'theme-concept',
        name: 'ThemeConcept',
        component: () => import('@/views/ThemeConcept.vue'),
        meta: { title: '概念题材', icon: 'Collection', category: '题材' },
      },
      {
        path: 'theme-echelon',
        name: 'ThemeEchelon',
        component: () => import('@/views/ThemeEchelon.vue'),
        meta: { title: '题材梯队', icon: 'Histogram', category: '题材' },
      },
      {
        path: 'theme-trend',
        name: 'ThemeTrend',
        component: () => import('@/views/ThemeTrend.vue'),
        meta: { title: '题材趋势', icon: 'TrendCharts', category: '题材' },
      },
      {
        path: 'theme-rotation',
        name: 'ThemeRotation',
        component: () => import('@/views/ThemeRotation.vue'),
        meta: { title: '精选板块轮动', icon: 'Refresh', category: '题材' },
      },
      {
        path: 'theme-hot-sector-growth',
        name: 'ThemeHotSectorGrowth',
        component: () => import('@/views/ThemeHotSectorGrowth.vue'),
        meta: { title: '热点板块涨幅数据', icon: 'DataLine', category: '题材' },
      },
      {
        path: 'theme-search',
        name: 'ThemeSearch',
        component: () => import('@/views/ThemeSearch.vue'),
        meta: { title: '题材搜索', icon: 'Search', category: '题材' },
      },
      // ===== 情绪 =====
      {
        path: 'sentiment-market',
        name: 'SentimentMarket',
        component: PLACEHOLDER,
        meta: { title: '市场情绪', icon: 'DataLine', category: '情绪' },
      },
      {
        path: 'sentiment-limit-up',
        name: 'SentimentLimitUp',
        component: PLACEHOLDER,
        meta: { title: '涨停情绪', icon: 'Top', category: '情绪' },
      },
      {
        path: 'sentiment-limit-down',
        name: 'SentimentLimitDown',
        component: PLACEHOLDER,
        meta: { title: '炸板情绪', icon: 'Bottom', category: '情绪' },
      },
      {
        path: 'sentiment-limit-switch',
        name: 'SentimentLimitSwitch',
        component: () => import('@/views/SentimentLimitSwitch.vue'),
        meta: { title: '涨停情绪与切换', icon: 'TrendCharts', category: '情绪' },
      },
      {
        path: 'sentiment-cycle',
        name: 'SentimentCycle',
        component: () => import('@/views/SentimentCycle.vue'),
        meta: { title: '情绪周期图', icon: 'TrendCharts', category: '情绪' },
      },
      {
        path: 'sentiment-short-term',
        name: 'SentimentShortTerm',
        component: () => import('@/views/SentimentShortTerm.vue'),
        meta: { title: '短线交易情绪', icon: 'Histogram', category: '情绪' },
      },
      // ===== 热点 =====
      {
        path: 'hot-focus',
        name: 'HotFocus',
        component: PLACEHOLDER,
        meta: { title: '热点聚焦', icon: 'Aim', category: '热点' },
      },
      {
        path: 'hot-ranking',
        name: 'HotRanking',
        component: PLACEHOLDER,
        meta: { title: '热点排行', icon: 'Rank', category: '热点' },
      },
      {
        path: 'hot-evolution',
        name: 'HotEvolution',
        component: PLACEHOLDER,
        meta: { title: '热点演化', icon: 'Share', category: '热点' },
      },
      {
        path: 'hot-day-expectation',
        name: 'HotDayExpectation',
        component: () => import('@/views/HotDayExpectation.vue'),
        meta: { title: '当日 & 预期热点股', icon: 'Document', category: '热点' },
      },
      // ===== 龙头 =====
      {
        path: 'leader-core',
        name: 'LeaderCore',
        component: PLACEHOLDER,
        meta: { title: '核心龙头', icon: 'CircleCheck', category: '龙头' },
      },
      {
        path: 'leader-popularity',
        name: 'LeaderPopularity',
        component: PLACEHOLDER,
        meta: { title: '人气龙头', icon: 'User', category: '龙头' },
      },
      {
        path: 'leader-streak',
        name: 'LeaderStreak',
        component: PLACEHOLDER,
        meta: { title: '连板龙头', icon: 'Link', category: '龙头' },
      },
      // ===== 趋势 =====
      {
        path: 'trend-sector',
        name: 'TrendSector',
        component: PLACEHOLDER,
        meta: { title: '行业趋势', icon: 'TrendCharts', category: '趋势' },
      },
      {
        path: 'trend-cycle',
        name: 'TrendCycle',
        component: PLACEHOLDER,
        meta: { title: '市场周期', icon: 'Clock', category: '趋势' },
      },
      {
        path: 'trend-style',
        name: 'TrendStyle',
        component: PLACEHOLDER,
        meta: { title: '风格趋势', icon: 'Brush', category: '趋势' },
      },
      // ===== 异动 =====
      {
        path: 'anomaly-monitor',
        name: 'AnomalyMonitor',
        component: () => import('@/views/AnomalyMonitor.vue'),
        meta: { title: '严重异动监控', icon: 'Monitor', category: '异动' },
      },
      {
        path: 'abnormal-seal-board',
        name: 'AbnormalSealBoard',
        component: PLACEHOLDER,
        meta: { title: '个股封板信息', icon: 'Top', category: '异动' },
      },
      // ===== 避雷 =====
      {
        path: 'risk-warning',
        name: 'RiskWarning',
        component: PLACEHOLDER,
        meta: { title: '风险预警', icon: 'WarnTriangleFilled', category: '避雷' },
      },
      {
        path: 'risk-inquiry',
        name: 'RiskInquiry',
        component: PLACEHOLDER,
        meta: { title: '监管问询', icon: 'QuestionFilled', category: '避雷' },
      },
      {
        path: 'risk-performance',
        name: 'RiskPerformance',
        component: PLACEHOLDER,
        meta: { title: '业绩暴雷', icon: 'CircleClose', category: '避雷' },
      },
      // ===== 保留旧路由 =====
      {
        path: 'popularity-rank',
        name: 'PopularityRank',
        component: () => import('@/views/PopularityRank.vue'),
        meta: { title: 'A股人气排行', icon: 'User', category: '龙头' },
      },
      {
        path: 'custom',
        name: 'Custom',
        component: PLACEHOLDER,
        meta: { title: '自定义模块', icon: 'Tools' },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.beforeEach((to, from, next) => {
  if (to.meta.title) {
    document.title = `${to.meta.title} - 股市复盘系统`
  }
  next()
})

export default router
