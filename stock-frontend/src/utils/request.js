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
    const res = response.data

    // 如果返回的状态码为200，说明接口请求成功，可以正常拿到数据
    if (response.status === 200) {
      return res
    } else {
      // 否则的话抛出错误
      ElMessage.error(res.message || '请求失败')
      return Promise.reject(new Error(res.message || '请求失败'))
    }
  },
  error => {
    console.error('Response error:', error)
    
    let message = '请求失败'
    
    if (error.code === 'ECONNABORTED' || error.message.includes('timeout')) {
      // 请求超时
      message = '请求超时，后端正在加载数据，请稍后重试'
    } else if (error.response) {
      // 请求已发出，但服务器响应的状态码不在 2xx 范围内
      const { status, data } = error.response
      
      switch (status) {
        case 400:
          message = data.detail || '请求参数错误'
          break
        case 401:
          message = '未授权，请重新登录'
          // 清除过期 token 并跳转到登录页
          localStorage.removeItem('auth_token')
          localStorage.removeItem('auth_user')
          if (router.currentRoute.value.path !== '/login') {
            router.push('/login')
          }
          break
        case 403:
          message = '拒绝访问'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 500:
          message = data.detail || '服务器内部错误，可能正在加载数据'
          break
        case 502:
          message = '网关错误，后端服务可能正在启动'
          break
        case 503:
          message = '服务暂时不可用，后端可能正在处理数据'
          break
        default:
          message = data.detail || `请求失败 (${status})`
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
    
    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default service