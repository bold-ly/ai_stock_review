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
    path: '/custom',
    name: 'Custom',
    component: () => import('@/views/Custom.vue'),
    meta: {
      title: '自定义模块'
    }
  },
  {
    path: '/test',
    name: 'Test',
    component: () => import('@/components/test/DataMappingTest.vue'),
    meta: {
      title: '数据字段映射测试'
    }
  },
  {
    path: '/test-distribution',
    name: 'TestDistribution',
    component: () => import('@/views/TestDistribution.vue'),
    meta: {
      title: '涨跌分布数据测试'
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