import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { getMockDataForUrl } from '@/utils/previewMockData'

let refreshingSignal = null
let requestsQueue = []
let sessionController = new AbortController()

const PUBLIC_API_PREFIXES = ['/api/v1/auth/', '/health', '/api/v1/system/']

function isPublicApiUrl(url = '') {
  return PUBLIC_API_PREFIXES.some(prefix => String(url).includes(prefix))
}

/**
 * 退出登录或会话失效时立即中止所有在途请求，并重建 AbortController 供下次登录使用
 */
export function abortPendingRequests() {
  try {
    sessionController.abort()
  } catch (_) {}
  sessionController = new AbortController()
  processQueue(new axios.CanceledError('Session ended'), null)
}

function processQueue(error, token = null) {
  requestsQueue.forEach(prom => {
    if (error) {
      prom.reject(error)
    } else {
      prom.resolve(token)
    }
  })
  requestsQueue = []
}

const baseURL = import.meta.env.VITE_API_BASE_URL !== undefined
  ? import.meta.env.VITE_API_BASE_URL
  : '';

/**
 * 安全构建 API 路径，自动消除末尾斜杠冲突，防止产生协议相对路径 (//)
 * @param {string} path - API 端点路径，如 '/api/v1/auth/refresh'
 * @returns {string} 规范化后的完整或相对 URL
 */
export function buildApiUrl(path) {
  const base = (baseURL || '').replace(/\/+$/, '')
  const cleanPath = path.startsWith('/') ? path : `/${path}`
  return base ? `${base}${cleanPath}` : cleanPath
}

// 创建axios实例
const service = axios.create({
  baseURL: baseURL,
  timeout: 60000 // 给后端足够的数据加载时间（实时数据获取可能较慢）
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    // 预览模式拦截
    const preview = window.__PREVIEW_MODE__ && config.requireLiveData !== true
    if (preview) {
      const mockData = getMockDataForUrl(config.url)
      if (mockData) {
        config.adapter = async function () {
          return {
            data: { code: 200, success: true, data: mockData, errorCode: null, message: 'success' },
            status: 200,
            statusText: 'OK',
            headers: {},
            config,
            request: {}
          }
        }
      } else {
        // 如果没有找到特定的 Mock 数据，也强行返回空成功，避免网络报错
        config.adapter = async function () {
          return {
            data: { code: 200, success: true, data: null, errorCode: null, message: 'success' },
            status: 200,
            statusText: 'OK',
            headers: {},
            config,
            request: {}
          }
        }
      }
    }

    // 从 localStorage 读取 token 并添加到请求头
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    } else if (!preview && !isPublicApiUrl(config.url)) {
      // 无 token 时直接中止非公开接口，防止退出登录后继续向后端发 401 请求
      const err = new axios.CanceledError('Not authenticated')
      err.isAuthCanceled = true
      return Promise.reject(err)
    }

    if (!config.signal) {
      config.signal = sessionController.signal
    }
    return config
  },
  error => {
    // 对请求错误做些什么
    console.error('Request error:', { code: error?.code })
    return Promise.reject(error)
  }
)

// 响应拦截器
export function isRequestCanceled(error) {
  return Boolean(axios.isCancel(error) || error?.code === 'ERR_CANCELED' || error?.isAuthCanceled)
}

service.interceptors.response.use(
  response => {
    // 检查后端是否返回了 errorCode（如 NON_TRADING_TIME / NO_DATA）
    // 这类业务状态码由页面自行处理，不在此弹框
    const data = response.data
    if (data && data.errorCode && !data.success) {
      return data
    }
    return data
  },
  error => {
    if (isRequestCanceled(error)) {
      return Promise.reject(error)
    }

    if (!(error.config?._silent === true && error.response?.status === 401)) {
      console.error('Response error:', { code: error.code, status: error.response?.status })
    }

    const silent = error.config?._silent === true
    let message = '请求失败'
    let level = 'warning'  // 业务错误默认黄色，避免红色惊吓用户

    if (error.code === 'ECONNABORTED' || error.message.includes('timeout')) {
      message = '请求超时，后端正在加载数据，请稍后重试'
      level = 'warning'
    } else if (error.response) {
      const { status, data } = error.response
      const backendMsg = data?.message || data?.detail

      // 非交易时段 / 无数据场景 → 静默，让页面内嵌空状态处理
      if (data && (data.errorCode === 'NON_TRADING_TIME' || data.errorCode === 'NO_DATA')) {
        if (!silent) {
          ElMessage.warning(data.message || '暂无数据')
        }
        return Promise.reject(error)
      }

      switch (status) {
        case 400:
          message = backendMsg || '请求参数错误'
          break
        case 401: {
          const isLoginPage = router.currentRoute.value.path === '/login'
          const isLoginRequest = /\/api\/v1\/auth\/login(?:-sms)?$/.test(error.config?.url || '')
          if (isLoginPage || isLoginRequest) {
            return Promise.reject(error)
          }

          // 如果 refresh 接口本身也返回 401，说明 refresh_token 也失效，直接退出
          const currentUrl = error.config?.url || ''
          if (currentUrl.includes('/api/v1/auth/refresh')) {
            localStorage.removeItem('auth_token')
            localStorage.removeItem('refresh_token')
            localStorage.removeItem('auth_user')
            if (!silent) ElMessage.error('登录已过期，请重新登录')
            router.push('/login')
            return Promise.reject(error)
          }

          const refreshToken = localStorage.getItem('refresh_token')
          if (!refreshToken) {
            localStorage.removeItem('auth_token')
            localStorage.removeItem('refresh_token')
            localStorage.removeItem('auth_user')
            abortPendingRequests()
            router.push('/login')
            if (!silent) ElMessage.error('未授权，请重新登录')
            return Promise.reject(error)
          }

          // ① 无论 isRefreshing 状态如何，先把当前请求挂起进队列
          //    等待 refresh 完成后统一重试，避免原始请求丢失
          const retryPromise = new Promise((resolve, reject) => {
            requestsQueue.push({
              resolve: (newToken) => {
                if (!error.config.headers) {
                  error.config.headers = {}
                }
                if (typeof error.config.headers.set === 'function') {
                  error.config.headers.set('Authorization', `Bearer ${newToken}`)
                } else {
                  error.config.headers.Authorization = `Bearer ${newToken}`
                }
                resolve(service(error.config))
              },
              reject: (err) => {
                reject(err)
              }
            })
          })

          // ② 如果没有正在进行的刷新，发起一次 refresh 请求
          if (refreshingSignal !== sessionController.signal) {
            const refreshSignal = sessionController.signal
            refreshingSignal = refreshSignal
            const refreshUrl = buildApiUrl('/api/v1/auth/refresh')
            axios.post(refreshUrl, { refresh_token: refreshToken }, { signal: refreshSignal, timeout: 5000 })
              .then(res => {
                if (refreshSignal.aborted || localStorage.getItem('refresh_token') !== refreshToken) return
                if (res.data && res.data.success) {
                  const newToken = res.data.data.token.access_token
                  localStorage.setItem('auth_token', newToken)
                  // 同时更新 pinia user store 的响应式 token，避免下次请求还用旧值
                  import('@/stores/user').then(({ useUserStore }) => {
                    if (!refreshSignal.aborted && localStorage.getItem('refresh_token') === refreshToken) {
                      useUserStore().setToken(newToken)
                    }
                  }).catch(() => {})
                  processQueue(null, newToken)
                } else {
                  throw new Error('Refresh failed')
                }
              })
              .catch(err => {
                if (refreshSignal.aborted || localStorage.getItem('refresh_token') !== refreshToken) return
                processQueue(err, null)
                localStorage.removeItem('auth_token')
                localStorage.removeItem('refresh_token')
                localStorage.removeItem('auth_user')
                router.push('/login')
                if (!silent) ElMessage.error('登录已过期，请重新登录')
              })
              .finally(() => {
                if (refreshingSignal === refreshSignal) refreshingSignal = null
              })
          }

          return retryPromise
        }
        case 403:
          if (backendMsg === 'VIP_RESTRICTED') {
            return Promise.resolve({
              success: true,
              data: [],
              message: 'VIP_RESTRICTED'
            })
          }
          message = '拒绝访问'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 429:
          message = backendMsg || '操作过于频繁，请稍后再试'
          break
        case 500:
          message = backendMsg ? '服务繁忙，请稍后重试' : '服务繁忙，请稍后重试'
          break
        case 502:
          message = '网关错误，后端服务可能正在启动'
          break
        case 503:
          message = '服务暂时不可用，后端可能正在处理数据'
          break
        default:
          message = backendMsg || `请求失败 (${status})`
      }
    } else if (error.request) {
      // 请求已发出但没有收到响应 → 真正的网络/连接问题
      if (error.code === 'ECONNREFUSED') {
        message = '无法连接到后端服务，请确认后端已启动'
      } else {
        message = '网络连接失败，后端可能正在加载数据，请稍后重试'
      }
      level = 'error'  // 连接问题保留红色
    } else {
      message = error.message || '请求配置错误'
    }

    if (!silent) {
      error._handled = true
      if (level === 'error') {
        ElMessage.error(message)
      } else {
        ElMessage.warning(message)
      }
    }
    return Promise.reject(error)
  }
)

export default service
