import request from '@/utils/request'

function unwrap(res) {
  if (res && typeof res === 'object' && 'success' in res && 'data' in res) {
    return res.data
  }
  return res
}

/**
 * 获取个股主力净流入与主力净流出双榜 Top N
 */
export async function getStockFlowOverview(params = {}, signal, { silent = false } = {}) {
  const res = await request({
    requireLiveData: true,
    url: '/api/v1/capital/stock-flow/overview',
    method: 'get',
    params,
    signal,
    _silent: silent,
    timeout: 15000,
  })
  return unwrap(res)
}

/**
 * 获取个股资金流向全字段分页排行 / 关键词检索
 */
export async function getStockFlowRanking(params = {}, signal, { silent = false } = {}) {
  const res = await request({
    requireLiveData: true,
    url: '/api/v1/capital/stock-flow/ranking',
    method: 'get',
    params,
    signal,
    _silent: silent,
    timeout: 15000,
  })
  return unwrap(res)
}
