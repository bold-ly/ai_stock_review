import axios from 'axios'

const silentRequest = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 30000,
})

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
