import request, { buildApiUrl } from '@/utils/request'

/**
 * 获取当前登录用户的自选股看板数据
 */
export function getWatchlist(params, signal) {
  return request({
    url: '/api/v1/watchlist/list',
    method: 'get',
    params,
    signal,
  })
}

/**
 * 搜索 A 股代码或名称（用于添加自选联想）
 */
export function searchWatchlistStocks(q) {
  return request({
    url: '/api/v1/watchlist/search',
    method: 'get',
    params: { q },
    _silent: true,
  })
}

/**
 * 添加自选股
 */
export function addWatchlist(data) {
  return request({
    url: '/api/v1/watchlist/add',
    method: 'post',
    data,
  })
}

/**
 * 批量添加自选股（hold<=20 / chance<=10）
 */
export function batchAddWatchlist(data) {
  return request({
    url: '/api/v1/watchlist/batch-add',
    method: 'post',
    data,
  })
}

/**
 * 获取个股走势事实（K线+均线+MACD+KDJ+筹码估算）
 */
export function getStockKlineFacts(code, period = 'day', signal) {
  return request({
    url: `/api/v1/stock/${code}/facts`,
    method: 'get',
    params: { period },
    signal,
  })
}

/**
 * 异步懒加载个股主力净流入
 */
export function getStockFundFlow(code, signal) {
  return request({
    url: `/api/v1/stock/${code}/fund-flow`,
    method: 'get',
    _silent: true,
    signal,
  })
}

/**
 * 异步懒加载个股本地涨停历史（纯读 MySQL 近 N 个已归档交易日）
 */
export function getStockLimitUpHistory(code, params = { days: 120 }, signal) {
  return request({
    url: `/api/v1/stock/${code}/limit-up-history`,
    method: 'get',
    params,
    _silent: true,
    signal,
  })
}

/**
 * 获取个股资料四 Tab（events/news/notice/report）
 */
export function getStockMaterials(code, tab = 'events', signal) {
  return request({
    url: `/api/v1/stock/${code}/materials`,
    method: 'get',
    params: { tab },
    signal,
  })
}

/**
 * 生成八维 AI 诊断报告（含二级合规词拦截）
 */
export function runStockAiDiagnosisV2(code, pool = 'hold') {
  return request({
    url: `/api/v1/stock/${code}/ai-diagnosis/v2`,
    method: 'post',
    params: { pool },
    timeout: 120000,
  })
}

/**
 * 通用 SSE 事件流消费器（供流式体检与八维流式诊断复用）
 */
async function _consumeSseEvents(path, { signal, onEvent } = {}) {
  const token = localStorage.getItem('auth_token')
  const resp = await fetch(buildApiUrl(path), {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  })

  if (!resp.ok) {
    let msg = `请求失败 (${resp.status})`
    try {
      const errJson = await resp.json()
      msg = errJson.message || errJson.detail || msg
    } catch {
      // ignore non-json error body
    }
    const err = new Error(msg)
    err.status = resp.status
    throw err
  }

  if (!resp.body) {
    throw new Error('当前浏览器不支持流式响应')
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const handleLine = (rawLine) => {
    const line = rawLine.trim()
    if (!line || !line.startsWith('data:')) return
    const payloadStr = line.slice(5).trim()
    if (!payloadStr) return
    try {
      const evt = JSON.parse(payloadStr)
      onEvent && onEvent(evt)
    } catch {
      // ignore malformed frame
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split(/\r?\n/)
    buffer = lines.pop() || ''
    lines.forEach(handleLine)
  }
  if (buffer.trim()) {
    handleLine(buffer)
  }
}

async function _streamStockAiEndpoint(path, fallbackErr, { onProgress, onDone, onError, signal } = {}) {
  await _consumeSseEvents(path, {
    signal,
    onEvent: (evt) => {
      if (evt.type === 'progress') {
        onProgress && onProgress(evt)
      } else if (evt.type === 'done') {
        onDone && onDone(evt)
      } else if (evt.type === 'error') {
        onError && onError(evt.message || fallbackErr)
      }
    },
  })
}

/**
 * 流式触发八维 AI 诊断（SSE 进度流 + 完整结构化报告）
 */
export async function streamStockAiDiagnosisV2(code, pool = 'hold', handlers = {}) {
  await _streamStockAiEndpoint(
    `/api/v1/stock/${code}/ai-diagnosis/v2/stream?pool=${encodeURIComponent(pool)}`,
    '诊断暂不可用',
    handlers,
  )
}

/**
 * 流式触发自选股轻量 AI 速读（4 步 SSE 流 + 核心看点与风险提示）
 */
export async function streamStockAiBrief(code, pool = 'hold', handlers = {}) {
  await _streamStockAiEndpoint(
    `/api/v1/stock/${code}/ai-brief/stream?pool=${encodeURIComponent(pool)}`,
    'AI 速读暂不可用',
    handlers,
  )
}

/**
 * 移出自选股
 */
export function removeWatchlist(code) {
  return request({
    url: `/api/v1/watchlist/${code}`,
    method: 'delete',
  })
}

/**
 * 修改自选股分组
 */
export function updateWatchlistGroup(code, groupName) {
  return request({
    url: `/api/v1/watchlist/${code}/group`,
    method: 'put',
    data: { group_name: groupName },
  })
}

/**
 * 批量移出自选股
 */
export function batchRemoveWatchlist(codes) {
  return request({
    url: '/api/v1/watchlist/batch-remove',
    method: 'post',
    data: { codes },
  })
}

/**
 * 批量修改自选股分组
 */
export function batchUpdateWatchlistGroup(codes, groupName) {
  return request({
    url: '/api/v1/watchlist/batch-group',
    method: 'put',
    data: { codes, group_name: groupName },
  })
}

/**
 * 获取个股四段式诊断数据
 */
export function getStockDiagnosis(code, signal) {
  return request({
    url: `/api/v1/stock/${code}/diagnosis`,
    method: 'get',
    signal,
  })
}

/**
 * 触发 AI 一键大白话体检
 */
export function runStockAiDiagnosis(code) {
  return request({
    url: `/api/v1/stock/${code}/ai-diagnosis`,
    method: 'post',
  })
}

/**
 * 流式触发 AI 一键大白话体检（SSE）
 */
export async function streamStockAiDiagnosis(code, { onDelta, onDone, onError, signal } = {}) {
  const token = localStorage.getItem('auth_token')
  const resp = await fetch(buildApiUrl(`/api/v1/stock/${code}/ai-diagnosis/stream`), {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  })

  if (!resp.ok) {
    let msg = `请求失败 (${resp.status})`
    try {
      const errJson = await resp.json()
      msg = errJson.detail || errJson.message || msg
    } catch {
      // ignore non-json error body
    }
    const err = new Error(msg)
    err.status = resp.status
    throw err
  }

  if (!resp.body) {
    throw new Error('当前浏览器不支持流式响应')
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const handleLine = (rawLine) => {
    const line = rawLine.trim()
    if (!line || !line.startsWith('data:')) return
    const payloadStr = line.slice(5).trim()
    if (!payloadStr) return
    let evt
    try {
      evt = JSON.parse(payloadStr)
    } catch {
      return
    }
    if (evt.type === 'delta' && evt.content) {
      onDelta && onDelta(evt.content)
    } else if (evt.type === 'done') {
      onDone && onDone(evt)
    } else if (evt.type === 'error') {
      onError && onError(evt.message || 'AI 体检失败')
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split(/\r?\n/)
    buffer = lines.pop() || ''
    lines.forEach(handleLine)
  }
  if (buffer.trim()) {
    handleLine(buffer)
  }
}
