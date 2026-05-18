import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '@/views/Dashboard.vue'

const routes = [
  {
    path: '/',
    name: 'Dashboard',
    component: Dashboard,
    meta: {
      title: '股市复盘系统'
    }
  },
  {
    path: '/news',
    name: 'News',
    component: () => import('@/views/News.vue'),
    meta: {
      title: '新闻词云图'
    }
  },
  {
    path: '/news-analysis',
    name: 'NewsAnalysis',
    component: () => import('@/views/NewsAnalysis.vue'),
    meta: {
      title: 'AI新闻分析'
    }
  },
  {
    path: '/popularity-rank',
    name: 'PopularityRank',
    component: () => import('@/views/PopularityRank.vue'),
    meta: {
      title: 'A股人气排行榜'
    }
  },
  {
    path: '/anomaly-monitor',
    name: 'AnomalyMonitor',
    component: () => import('@/views/AnomalyMonitor.vue'),
    meta: {
      title: '严重异动监控'
    }
  },
  {
    path: '/custom',
    name: 'Custom',
    component: () => import('@/views/Custom.vue'),
    meta: {
      title: '自定义模块'
    }
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  // 设置页面标题
  if (to.meta.title) {
    document.title = to.meta.title
  }
  next()
})

export default router