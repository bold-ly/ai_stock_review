import { createApp } from 'vue'
import App from './App.vue'
import router from './router'

// Element Plus
import ElementPlus, { ElMessage } from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

// 自定义样式
import '@/styles/index.scss'
import { initTheme } from '@/composables/useTheme'
import { setupEChartsGlobalFont } from '@/utils/echartsFont'

setupEChartsGlobalFont()

const app = createApp(App)

import { createPinia } from 'pinia'
const pinia = createPinia()
app.use(pinia)

initTheme()

// 注册Element Plus图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(ElementPlus)
app.use(router)

// 退出登录静默窗口期保护：屏蔽由中止在途请求或失权触发的 warning/error/info 弹框
;['warning', 'error', 'info'].forEach((level) => {
  const orig = ElMessage[level]
  if (typeof orig === 'function') {
    ElMessage[level] = (...args) => {
      if (window.__LOGGING_OUT__) {
        return { close: () => {} }
      }
      return orig(...args)
    }
  }
})

// ── 全局异常保护网 ──────────────────────────────────────────

/**
 * 1. Vue 组件级全局错误处理器
 * 捕获：组件渲染错误、生命周期钩子错误、侦听器错误等
 */
app.config.errorHandler = (err, instance, info) => {
  console.error('[Vue Global Error]', err)
  console.error('[Vue Error Info]', info)
  // 动态导入避免循环依赖
  import('element-plus').then(({ ElMessage }) => {
    ElMessage.error(`页面出现错误，请刷新重试（${err?.message || '未知错误'}）`)
  })
}

/**
 * 2. 全局未捕获 Promise 拒绝处理器
 * 捕获：组件中忘记 .catch() 的异步调用
 * 注意：request.js 的网络错误已由 Axios 拦截器处理过，不在此重复提示
 */
window.addEventListener('unhandledrejection', (event) => {
  // Axios 请求失败已由拦截器处理并展示了 ElMessage，这里仅做控制台记录
  // 避免重复弹窗：axios 错误对象上带有 isAxiosError 标记
  if (event.reason && event.reason.isAxiosError) {
    return
  }
  console.error('[Unhandled Promise Rejection]', event.reason)
  // 只对非 Axios 的拒绝展示提示
  import('element-plus').then(({ ElMessage }) => {
    const msg = event.reason?.message || String(event.reason) || '未知异步错误'
    ElMessage.error(`发生未处理的异步错误：${msg}`)
  })
})

/**
 * 3. 全局 JS 运行时错误处理器
 * 捕获：未被任何 try-catch 拦截的同步运行时错误
 */
window.addEventListener('error', (event) => {
  // 过滤资源加载错误（图片/脚本/CSS 加载失败）
  if (event.target && event.target !== window) {
    return
  }
  
  // 忽略 ResizeObserver 相关的良性报错（常见于 ECharts / Element Plus）
  const msg = event.message || (event.error && event.error.message) || ''
  if (msg.includes('ResizeObserver loop limit exceeded') || msg.includes('ResizeObserver loop completed with undelivered notifications.')) {
    event.preventDefault() // 阻止控制台飘红
    return
  }

  console.error('[Global JS Error]', event.error || event.message)
})

app.mount('#app')