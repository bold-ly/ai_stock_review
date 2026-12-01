import request, { buildApiUrl } from '@/utils/request'

/**
 * 获取当前登录用户的自选股看板数据
 */
export function getWatchlist() {
  return request({
    url: '/api/v1/watchlist/list',
    method: 'get',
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
 * 获取个股四段式诊断数据
 */
export function getStockDiagnosis(code) {
  return request({
    url: `/api/v1/stock/${code}/diagnosis`,
    method: 'get',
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
    throw new Error(msg)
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
