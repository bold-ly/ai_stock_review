import { createRouter, createWebHistory } from 'vue-router'
import { getUserInfo } from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { usePreferencesStore } from '@/stores/preferences'
import { captureReferralFromUrl } from '@/utils/referral'


const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Welcome.vue'),
    meta: { title: '欢迎登录', public: true }
  },
  {
    path: '/',
    component: () => import('@/layout/AppLayout.vue'),
    children: [
      // ===== 首页 =====
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '首页', icon: 'HomeFilled', requiredVip: 0 },
      },
      // ===== 自选 =====
      {
        path: 'watchlist',
        name: 'Watchlist',
        component: () => import('@/views/Watchlist.vue'),
        meta: { title: '自选', icon: 'Star', category: '自选', requiredVip: 0 },
      },
      {
        path: 'admin-dashboard',
        name: 'AdminDashboard',
        component: () => import('@/views/AdminDashboard.vue'),
        meta: { title: '站长自用', icon: 'Monitor', admin: true },
      },
      // ===== 宏观 =====
      {
        path: 'macro-data',
        name: 'MacroData',
        component: () => import('@/views/MacroData.vue'),
        meta: { title: '宏观数据看板', icon: 'DataAnalysis', category: '宏观', requiredVip: 0 },
      },
      // ===== 市场 =====
      {
        path: 'market-analysis',
        name: 'MarketAnalysis',
        component: () => import('@/views/MarketAnalysis.vue'),
        meta: { title: '市场分析', icon: 'TrendCharts', category: '市场', requiredVip: 1 },
      },
      {
        path: 'industry-panorama',
        name: 'IndustryPanorama',
        component: () => import('@/views/IndustryPanorama.vue'),
        meta: { title: '行业全景', icon: 'DataBoard', category: '市场', requiredVip: 1 },
      },
      {
        path: 'leader-analysis',
        name: 'LeaderAnalysis',
        component: () => import('@/views/LeaderAnalysis.vue'),
        meta: { title: '领涨股分析', icon: 'TrendCharts', category: '市场', requiredVip: 1 },
      },
      // ===== 新闻 =====
      {
        path: 'capital-flash-news',
        name: 'CapitalFlashNews',
        component: () => import('@/views/CapitalFlashNews.vue'),
        meta: { title: '快讯要闻', icon: 'ChatDotRound', category: '新闻', requiredVip: 1 },
      },
      {
        path: 'news',
        name: 'News',
        component: () => import('@/views/News.vue'),
        meta: { title: '新闻词云图', icon: 'DataBoard', category: '新闻', requiredVip: 0 },
      },
      {
        path: 'news-analysis',
        name: 'NewsAnalysis',
        component: () => import('@/views/NewsAnalysis.vue'),
        meta: { title: 'AI新闻分析', icon: 'Cpu', category: '新闻', requiredVip: 2 },
      },
      {
        path: 'news-intel',
        name: 'NewsIntel',
        component: () => import('@/views/NewsIntel.vue'),
        meta: { title: '新闻情报站', icon: 'Document', category: '新闻', requiredVip: 1 },
      },
      {
        path: 'news-cycle',
        name: 'NewsCycle',
        component: () => import('@/views/NewsCycle.vue'),
        meta: { title: '新闻周期', icon: 'Histogram', category: '新闻', requiredVip: 2 },
      },
      // ===== 资金 =====
      {
        path: 'capital-sector-flow',
        name: 'CapitalSectorFlow',
        component: () => import('@/views/CapitalSectorFlow.vue'),
        meta: { title: '板块资金流向', icon: 'TrendCharts', category: '资金', requiredVip: 2 },
      },
      {
        path: 'capital-stock-flow',
        name: 'CapitalStockFlow',
        component: () => import('@/views/CapitalStockFlow.vue'),
        meta: { title: '个股资金流向', icon: 'DataLine', category: '资金', requiredVip: 1 },
      },
      {
        path: 'capital-seal-fund',
        name: 'CapitalSealFund',
        component: () => import('@/views/CapitalSealFund.vue'),
        meta: { title: '封板资金', icon: 'Top', category: '资金', requiredVip: 1 },
      },
      {
        path: 'capital-dark-pool',
        name: 'CapitalDarkPool',
        component: () => import('@/views/CapitalDarkPool.vue'),
        meta: { title: '暗盘资金', icon: 'Money', category: '资金', requiredVip: 2 },
      },

      {
        path: 'capital-lhb',
        name: 'CapitalLhb',
        component: () => import('@/views/DragonTigerList.vue'),
        meta: { title: '龙虎榜数据', icon: 'Document', category: '资金', requiredVip: 1 },
      },
      {
        path: 'capital-hot-money-lhb',
        name: 'CapitalHotMoneyLhb',
        component: () => import('@/views/CapitalHotMoneyLhb.vue'),
        meta: { title: '游资龙虎榜', icon: 'Medal', category: '资金', requiredVip: 3 },
      },
      {
        path: 'capital-hot-money-direction',
        name: 'CapitalHotMoneyDirection',
        component: () => import('@/views/CapitalHotMoneyDirection.vue'),
        meta: { title: '游资方向', icon: 'Share', category: '资金', requiredVip: 3 },
      },
      {
        path: 'capital-listed-stat',
        name: 'CapitalListedStat',
        component: () => import('@/views/CapitalListedStat.vue'),
        meta: { title: '上榜统计', icon: 'Histogram', category: '资金', requiredVip: 1 },
      },
      {
        path: 'capital-hot-money-stat',
        name: 'CapitalHotMoneyStat',
        component: () => import('@/views/CapitalHotMoneyStat.vue'),
        meta: { title: '游资统计', icon: 'DataAnalysis', category: '资金', requiredVip: 3 },
      },
      {
        path: 'capital-national-team',
        name: 'NationalTeam',
        component: () => import('@/views/NationalTeam.vue'),
        meta: { title: '国家队持仓', icon: 'Aim', category: '资金', requiredVip: 2 },
      },
      {
        path: 'capital-national-team-research',
        name: 'NationalTeamResearch',
        component: () => import('@/views/NationalTeamResearch.vue'),
        meta: { title: '国家队动向', icon: 'DataAnalysis', category: '资金', requiredVip: 2 },
      },
      {
        path: 'capital-daily',
        name: 'CapitalDaily',
        component: () => import('@/views/CapitalDaily.vue'),
        meta: { title: '涨跌停资金', icon: 'DataBoard', category: '资金', requiredVip: 1 },
      },
      // ===== 周期 =====
      {
        path: 'cycle-index',
        name: 'CycleIndex',
        component: () => import('@/views/CycleIndex.vue'),
        meta: { title: '指数周期', icon: 'Histogram', category: '周期', requiredVip: 3 },
      },
      {
        path: 'index-sh-stocks',
        name: 'IndexShStocks',
        component: () => import('@/views/IndexShStocks.vue'),
        meta: { title: '上证(个股)指数', icon: 'TrendCharts', category: '周期', requiredVip: 1 },
      },
      {
        path: 'cycle-sentiment',
        name: 'CycleSentiment',
        component: () => import('@/views/CycleSentiment.vue'),
        meta: { title: '情绪周期', icon: 'DataLine', category: '周期', requiredVip: 2 },
      },
      // ===== 投研 =====
      {
        path: 'industry-chain',
        name: 'IndustryChain',
        component: () => import('@/views/IndustryChainMap.vue'),
        meta: { title: '产业链图谱', icon: 'Connection', category: '投研', requiredVip: 3 },
      },
      // ===== 题材 =====
      {
        path: 'theme-concept',
        name: 'ThemeConcept',
        component: () => import('@/views/ThemeConcept.vue'),
        meta: { title: '概念题材', icon: 'Collection', category: '题材', requiredVip: 0 },
      },
      {
        path: 'theme-constituents',
        name: 'ThemeConstituents',
        component: () => import('@/views/ThemeConstituents.vue'),
        meta: { title: '题材成分股', icon: 'DataBoard', category: '题材', requiredVip: 0 },
      },
      {
        path: 'theme-search',
        name: 'ThemeSearch',
        component: () => import('@/views/ThemeSearch.vue'),
        meta: { title: '题材搜索', icon: 'Search', category: '题材', requiredVip: 0 },
      },
      {
        path: 'theme-trend',
        name: 'ThemeTrend',
        component: () => import('@/views/ThemeTrend.vue'),
        meta: { title: '题材趋势', icon: 'TrendCharts', category: '题材', requiredVip: 1 },
      },
      {
        path: 'theme-echelon',
        name: 'ThemeEchelon',
        component: () => import('@/views/ThemeEchelon.vue'),
        meta: { title: '题材梯队', icon: 'Histogram', category: '题材', requiredVip: 2 },
      },
      {
        path: 'theme-rotation',
        name: 'ThemeRotation',
        component: () => import('@/views/ThemeRotation.vue'),
        meta: { title: '精选板块轮动', icon: 'Refresh', category: '题材', requiredVip: 2 },
      },
      {
        path: 'theme-promotion-board',
        name: 'ThemePromotionBoard',
        component: () => import('@/views/theme-promotion-board/index.vue'),
        meta: { title: '多题材连板晋级看板', icon: 'Rank', category: '题材', requiredVip: 3 },
      },
      {
        path: 'theme-hot-sector-growth',
        name: 'ThemeHotSectorGrowth',
        component: () => import('@/views/ThemeHotSectorGrowth.vue'),
        meta: { title: '热点板块涨幅数据', icon: 'DataLine', category: '题材', requiredVip: 1 },
      },
      // ===== 情绪 =====
      {
        path: 'sentiment-limit-switch',
        name: 'SentimentLimitSwitch',
        component: () => import('@/views/SentimentLimitSwitch.vue'),
        meta: { title: '涨停情绪与切换', icon: 'TrendCharts', category: '情绪', requiredVip: 3 },
      },
      {
        path: 'sentiment-cycle',
        redirect: '/cycle-sentiment'
      },
      {
        path: 'sentiment-short-term',
        name: 'SentimentShortTerm',
        component: () => import('@/views/SentimentShortTerm.vue'),
        meta: { title: '短线交易情绪', icon: 'Histogram', category: '情绪', requiredVip: 2 },
      },
      // ===== 热点 =====
      {
        path: 'hot-day-expectation',
        name: 'HotDayExpectation',
        component: () => import('@/views/HotDayExpectation.vue'),
        meta: { title: '当日 & 预期热点股', icon: 'Document', category: '热点', requiredVip: 2 },
      },
      {
        path: 'hot-tomorrow',
        name: 'HotTomorrow',
        component: () => import('@/views/HotTomorrow.vue'),
        meta: { title: '热点追踪', icon: 'Aim', category: '热点', requiredVip: 3 },
      },
      // ===== 龙头 =====
      {
        path: 'leader-consecutive',
        name: 'LeaderConsecutive',
        component: () => import('@/views/LeaderConsecutive.vue'),
        meta: { title: '连板龙头股票', icon: 'Link', category: '龙头', requiredVip: 0 },
      },
      {
        path: 'leader-limit-up',
        name: 'LeaderLimitUp',
        component: () => import('@/views/LeaderLimitUp.vue'),
        meta: { title: '涨停龙头', icon: 'Medal', category: '龙头', requiredVip: 1 },
      },
      {
        path: 'leader-echelon',
        name: 'LeaderEchelon',
        component: () => import('@/views/LeaderEchelon.vue'),
        meta: { title: '涨停梯队', icon: 'Histogram', category: '龙头', requiredVip: 1 },
      },

      // ===== 趋势 =====
      {
        path: 'trend-increase-analysis',
        name: 'TrendIncreaseAnalysis',
        component: () => import('@/views/TrendIncreaseAnalysis.vue'),
        meta: { title: '涨幅分析', icon: 'DataLine', category: '趋势' },
      },

      // ===== 异动 =====
      {
        path: 'anomaly-monitor',
        name: 'AnomalyMonitor',
        component: () => import('@/views/AnomalyMonitor.vue'),
        meta: { title: '严重异动监控', icon: 'Monitor', category: '异动' },
      },
      {
        path: 'anomaly-workbench',
        name: 'AnomalyWorkbench',
        component: () => import('@/views/AnomalyWorkbench.vue'),
        meta: { title: '实时异动追踪', icon: 'DataAnalysis', category: '异动' },
      },
      {
        path: 'sector-anomaly',
        name: 'SectorAnomalyMonitor',
        component: () => import('@/views/SectorAnomalyMonitor.vue'),
        meta: { title: '板块异动监控', icon: 'TrendCharts', category: '异动' },
      },


      // ===== 保留旧路由 =====
      {
        path: 'popularity-rank',
        name: 'PopularityRank',
        component: () => import('@/views/PopularityRank.vue'),
        meta: { title: 'A股人气排行', icon: 'User', category: '龙头' },
      },
      // ===== 会员中心 =====
      {
        path: 'member-center',
        name: 'MemberCenter',
        component: () => import('@/views/MemberCenter.vue'),
        meta: { title: '会员中心', icon: 'User', category: '用户' },
      },
      // ===== 个人中心 =====
      {
        path: 'profile',
        name: 'Profile',
        component: () => import('@/views/user/Profile.vue'),
        meta: { title: '个人中心', icon: 'User', category: '用户' },
      },
      // ===== 更新日志 =====
      {
        path: 'changelog',
        name: 'Changelog',
        component: () => import('@/views/Changelog.vue'),
        meta: { title: '更新日志', icon: 'Bell', category: '系统', requiredVip: 0 },
      },
    ],
  },
  // ===== 后台管理路由 =====
  {
    path: '/admin',
    component: () => import('@/layout/AdminLayout.vue'),
    redirect: '/admin/dashboard',
    meta: { admin: true },
    children: [
      {
        path: 'dashboard',
        name: 'AdminOverview',
        component: () => import('@/views/admin/Overview.vue'),
        meta: { title: '后台概览', admin: true }
      },
      {
        path: 'logs',
        name: 'AdminLogs',
        component: () => import('@/views/admin/UserLogs.vue'),
        meta: { title: '系统日志', admin: true }
      },
      {
        path: 'users',
        name: 'AdminUsers',
        component: () => import('@/views/admin/Users.vue'),
        meta: { title: '用户列表', admin: true }
      },
      {
        path: 'cdks',
        name: 'AdminCdks',
        component: () => import('@/views/admin/Cdks.vue'),
        meta: { title: '卡密管理', admin: true }
      },
      {
        path: 'referrals',
        name: 'AdminReferrals',
        component: () => import('@/views/admin/Referrals.vue'),
        meta: { title: '推荐拉新管理', admin: true }
      },
      {
        path: 'token-usage',
        name: 'AdminTokenUsage',
        component: () => import('@/views/admin/TokenUsage.vue'),
        meta: { title: 'Token用量统计', admin: true }
      }
    ]
  },
  // ===== 404 兜底路由（必须放最后）=====
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { title: '页面不存在', public: true }
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.beforeEach(async (to, from, next) => {
  captureReferralFromUrl(to.query)
  if (to.meta.title) {
    document.title = `${to.meta.title} - 开宝乐`
  }

  // public 路由（登录页、404页）无需鉴权
  if (to.meta.public) {
    // 已登录用户访问登录页时跳转到默认优先工作台
    const token = localStorage.getItem('auth_token')
    if (to.path === '/login' && token) {
      next(await usePreferencesStore().getResolvedLandingPath())
    } else {
      next()
    }
    return
  }

  const token = localStorage.getItem('auth_token')
  if (!token) {
    next('/login')
    return
  }

  if (to.path === '/') {
    next(await usePreferencesStore().getResolvedLandingPath())
    return
  }

  // 管理员路由：始终以服务端 /api/v1/auth/me 返回的真实身份为准，防止本地篡改 localStorage 绕过
  if (to.matched.some((record) => record.meta?.admin)) {
    try {
      const res = await getUserInfo({ requireLiveData: true, _silent: true })
      const serverUser = res?.success ? res.data : null
      if (serverUser) {
        useUserStore().setUserInfo(serverUser)
      }
      const isAdmin = Boolean(serverUser && (serverUser.is_admin || serverUser.role === 'admin'))
      if (!isAdmin) {
        import('element-plus').then(({ ElMessage }) => {
          ElMessage.error('需要管理员权限才能访问该页面')
        })
        next('/dashboard')
        return
      }
    } catch (_) {
      import('element-plus').then(({ ElMessage }) => {
        ElMessage.error('管理员身份校验失败，请重新登录')
      })
      next('/dashboard')
      return
    }
  }

  next()
})

/**
 * 路由错误处理：捕获懒加载 chunk 失败
 * 常见场景：前端重新部署后，用户浏览器缓存了旧的 HTML，
 * 访问新的路由时 chunk 文件名已变更，导致加载失败。
 */
router.onError((error, to) => {
  const isChunkLoadError =
    error.message.includes('Failed to fetch dynamically imported module') ||
    error.message.includes('Importing a module script failed') ||
    error.message.includes('Unable to preload CSS') ||
    error.name === 'ChunkLoadError'

  if (isChunkLoadError) {
    import('element-plus').then(({ ElMessageBox }) => {
      ElMessageBox.confirm(
        '系统已更新，需要刷新页面以加载最新版本。',
        '版本更新提示',
        {
          confirmButtonText: '立即刷新',
          cancelButtonText: '稍后',
          type: 'warning'
        }
      ).then(() => {
        window.location.reload()
      }).catch(() => {})
    })
  } else {
    console.error('[Router Error]', error)
  }
})

export default router
