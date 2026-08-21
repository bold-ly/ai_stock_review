import codecs

with codecs.open('e:/ai_stock/stock-frontend/src/utils/request.js', 'r', 'utf-8') as f:
    content = f.read()

header = """import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { getMockDataForUrl } from '@/utils/previewMockData'

let isRefreshing = false
let requestsQueue = []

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
"""

content = content.replace("""import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { getMockDataForUrl } from '@/utils/previewMockData'

const baseURL = import.meta.env.VITE_API_BASE_URL !== undefined""", header)


case_401_old = """        case 401: {
          const isLoginPage = router.currentRoute.value.path === '/login'
          if (isLoginPage) {
            return Promise.reject(error)
          }
          message = '未授权，请重新登录'
          localStorage.removeItem('auth_token')
          localStorage.removeItem('auth_user')
          router.push('/login')
          break
        }"""

case_401_new = """        case 401: {
          const isLoginPage = router.currentRoute.value.path === '/login'
          if (isLoginPage) {
            return Promise.reject(error)
          }

          if (error.config.url.includes('/api/v1/auth/refresh')) {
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
            localStorage.removeItem('auth_user')
            router.push('/login')
            if (!silent) ElMessage.error('未授权，请重新登录')
            return Promise.reject(error)
          }

          if (!isRefreshing) {
            isRefreshing = true
            axios.post(baseURL + '/api/v1/auth/refresh', { refresh_token: refreshToken }).then(res => {
              if (res.data && res.data.success) {
                const newToken = res.data.data.token.access_token
                localStorage.setItem('auth_token', newToken)
                processQueue(null, newToken)
              } else {
                throw new Error('Refresh failed')
              }
            }).catch(err => {
              processQueue(err, null)
              localStorage.removeItem('auth_token')
              localStorage.removeItem('refresh_token')
              localStorage.removeItem('auth_user')
              router.push('/login')
              if (!silent) ElMessage.error('登录已过期，请重新登录')
            }).finally(() => {
              isRefreshing = false
            })
          }

          return new Promise((resolve, reject) => {
            requestsQueue.push({
              resolve: (newToken) => {
                error.config.headers.Authorization = `Bearer ${newToken}`
                resolve(service(error.config))
              },
              reject: (err) => {
                reject(err)
              }
            })
          })
        }"""

content = content.replace(case_401_old, case_401_new)

with codecs.open('e:/ai_stock/stock-frontend/src/utils/request.js', 'w', 'utf-8') as f:
    f.write(content)

print("Patched request.js successfully")
