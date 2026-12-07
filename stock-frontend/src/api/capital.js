import axios from 'axios'
import { getMockDataForUrl } from '@/utils/previewMockData'

const baseURL = import.meta.env.VITE_API_BASE_URL !== undefined 
  ? import.meta.env.VITE_API_BASE_URL 
  : '';

const silentRequest = axios.create({
  baseURL: baseURL,
  timeout: 30000,
})

silentRequest.interceptors.request.use(
  config => {
    if (window.__PREVIEW_MODE__) {
      const mockData = getMockDataForUrl(config.url || '')
      config.adapter = async () => ({
        data: { code: 200, success: true, data: mockData ?? null },
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      })
      return config
    }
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
    console.debug('[capital api fallback]', error?.message || error)
    return null
  }
)

function unwrapPayload(response) {
  if (!response) return null
  if (response.data) return response.data
  return response
}

export async function getCapitalSectorFlow(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/sector-flow',
    method: 'get',
    params,
  })

  return unwrapPayload(response)
}

export async function getCapitalSealFund(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/seal-fund',
    method: 'get',
    params,
  })

  return unwrapPayload(response)
}

export async function getHotMoneyDirectionStats(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/hot-money-direction-stats',
    method: 'get',
    params,
  })
  return unwrapPayload(response)
}

export async function getHotMoneyDirectionSectors(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/hot-money-direction-sectors',
    method: 'get',
    params,
  })
  return unwrapPayload(response)
}

export async function getHotMoneyDirectionSectorDetail(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/hot-money-direction-sector-detail',
    method: 'get',
    params,
  })
  return unwrapPayload(response)
}

export async function getListedStatCharts(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/listed-stat-charts',
    method: 'get',
    params,
  })
  return unwrapPayload(response)
}

export async function getListedStatList(params = {}) {
  const response = await silentRequest({
    url: '/api/v1/capital/listed-stat-list',
    method: 'get',
    params,
  })
  return unwrapPayload(response)
}
