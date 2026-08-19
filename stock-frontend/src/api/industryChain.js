import request from '@/utils/request'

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
