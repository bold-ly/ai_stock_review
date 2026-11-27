import request from '@/utils/request'

export function getHotIndustryChains() {
  return request({
    url: '/api/v1/industry-chain/hot-chains',
    method: 'get'
  })
}

export function getIndustryChainBoard(keyword) {
  return request({
    url: '/api/v1/industry-chain/board',
    method: 'get',
    params: { keyword }
  })
}

export function getIndustryChainAiBriefing(keyword) {
  return request({
    url: '/api/v1/industry-chain/ai-briefing',
    method: 'get',
    params: { keyword }
  })
}

export function getIndustryChainStockInsight(params) {
  return request({
    url: '/api/v1/industry-chain/stock-insight',
    method: 'get',
    params
  })
}

export function getIndustryChainGraph(keyword, depth = 2) {
  return request({
    url: '/api/v1/industry-chain/graph',
    method: 'get',
    params: { keyword, depth }
  })
}

export function getIndustryChainCompanies(product) {
  return request({
    url: '/api/v1/industry-chain/companies',
    method: 'get',
    params: { product }
  })
}

export function getIndustryChainResearchReport(keyword) {
  return request({
    url: '/api/v1/industry-chain/research-report',
    method: 'get',
    params: { keyword }
  })
}

export function getChainPrices(codes) {
  return request({
    url: '/api/v1/industry-chain/prices',
    method: 'get',
    params: { codes }
  })
}
