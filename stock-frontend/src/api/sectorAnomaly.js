import request from '@/utils/request'

function unwrap(res) {
  if (res && typeof res === 'object' && 'success' in res && 'data' in res) {
    return res.data
  }
  return res
}

/**
 * 获取全市场板块异动榜
 */
export async function getSectorAnomalies(params = {}, signal, { silent = false } = {}) {
  const res = await request({
    url: '/api/v1/sectors/anomalies',
    method: 'get',
    params,
    signal,
    _silent: silent,
    timeout: 15000
  })
  return unwrap(res)
}

/**
 * 获取指定板块的完整联动详情（行情图表 + 异动分析 + 成分股 + 关联板块 + 历史追踪）
 */
export async function getSectorDetail(sectorCode, params = {}, signal, { silent = false } = {}) {
  const res = await request({
    url: `/api/v1/sectors/${encodeURIComponent(sectorCode)}/detail`,
    method: 'get',
    params,
    signal,
    _silent: silent,
    timeout: 20000
  })
  return unwrap(res)
}

/**
 * 获取顶部二级 Tab 视图（rotation / fund_flow / ranking / events）
 */
export async function getSectorTabView(tab, signal) {
  const res = await request({
    url: '/api/v1/sectors/tab-view',
    method: 'get',
    params: { tab },
    signal,
    timeout: 15000
  })
  return unwrap(res)
}

/**
 * 生成板块 AI 复盘报告
 */
export async function generateSectorAiReview(sectorCode, force = false, signal) {
  const res = await request({
    url: `/api/v1/sectors/${encodeURIComponent(sectorCode)}/review`,
    method: 'post',
    params: { force },
    signal,
    timeout: 25000
  })
  return unwrap(res)
}

/**
 * 加入/取消自选板块
 */
export async function addSectorWatchlist(sectorCode, sectorName = '') {
  const res = await request({
    url: '/api/v1/sectors/watchlist',
    method: 'post',
    data: { sector_code: sectorCode, sector_name: sectorName },
    timeout: 10000
  })
  return unwrap(res)
}

export async function removeSectorWatchlist(sectorCode) {
  const res = await request({
    url: `/api/v1/sectors/watchlist/${encodeURIComponent(sectorCode)}`,
    method: 'delete',
    timeout: 10000
  })
  return unwrap(res)
}
