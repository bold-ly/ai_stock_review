import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL !== undefined 
  ? import.meta.env.VITE_API_BASE_URL 
  : '';

const silentRequest = axios.create({
  baseURL: baseURL,
  timeout: 30000,
})

silentRequest.interceptors.request.use(
  config => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => Promise.reject(error)
)

silentRequest.interceptors.response.use(
  response => response.data,
  error => {
    console.debug('[news intel api fallback]', error?.message || error)
    return null
  }
)

function unwrapPayload(response) {
  if (!response) return null
  if (response.data) return response.data
  return response
}

export async function getNewsIntelData(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/news/intel',
    method: 'get',
    params,
  })

  return unwrapPayload(response)
}

export async function getNewsIntelList(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/news/list',
    method: 'get',
    params,
  })

  return unwrapPayload(response)
}

export async function getNewsPotential(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/news/intel/potential',
    method: 'get',
    params,
  })

  return unwrapPayload(response)
}

export async function getNewsLimitStocks(params = {}, signal) {
  const response = await silentRequest({
    url: '/api/v1/news/intel/limit-stocks',
    method: 'get',
    params,
    signal,
  })

  return unwrapPayload(response)
}
