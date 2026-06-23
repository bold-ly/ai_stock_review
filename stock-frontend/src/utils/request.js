import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

const baseURL = import.meta.env.VITE_API_BASE_URL !== undefined
  ? import.meta.env.VITE_API_BASE_URL
  : '';

// 创建axios实例
const service = axios.create({
  baseURL: baseURL,
  timeout: 120000 // 增加到120秒，给后端足够的数据加载时间（实时数据获取可能较慢）
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    // 从 localStorage 读取 token 并添加到请求头
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => {
    // 对请求错误做些什么
    console.error('Request error:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  response => {
    // Axios 只在 2xx 时进入此回调，直接返回 data 即可
    return response.data
  },
  error => {
    console.error('Response error:', error)

    const silent = error.config?._silent === true
    let message = '请求失败'

    if (error.code === 'ECONNABORTED' || error.message.includes('timeout')) {
      // 请求超时
      message = '请求超时，后端正在加载数据，请稍后重试'
    } else if (error.response) {
      // 请求已发出，但服务器响应的状态码不在 2xx 范围内
      const { status, data } = error.response
      // 后端异常处理器将 detail 统一转为了 message 字段
      const backendMsg = data.message || data.detail

      switch (status) {
        case 400:
          message = backendMsg || '请求参数错误'
          break
        case 401: {
          const isLoginPage = router.currentRoute.value.path === '/login'
          if (isLoginPage) {
            // 登录页面上的 401 是业务错误（密码错误/账号锁定等），
            // 不显示通用消息，不清除 token，不跳转 —— 交给调用方处理
            return Promise.reject(error)
          }
          message = '未授权，请重新登录'
          // 清除过期 token 并跳转到登录页
          localStorage.removeItem('auth_token')
          localStorage.removeItem('auth_user')
          router.push('/login')
          break
        }
        case 403:
          message = '拒绝访问'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 500:
          message = backendMsg || '服务器内部错误，可能正在加载数据'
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
      // 请求已发出，但没有收到响应
      if (error.code === 'ECONNREFUSED') {
        message = '无法连接到后端服务，请确认后端已启动'
      } else {
        message = '网络连接失败，后端可能正在加载数据，请稍后重试'
      }
    } else {
      // 发送请求时出了点问题
      message = error.message || '请求配置错误'
    }

    if (!silent) {
      ElMessage.error(message)
    }
    return Promise.reject(error)
  }
)

export default service