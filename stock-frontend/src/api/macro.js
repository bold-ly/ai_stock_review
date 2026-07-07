import request from '@/utils/request'

const API = '/api/v1/macro'

function unwrap(res) {
  if (res && res.success) return { success: true, data: res.data }
  return { success: false, data: null, message: res?.message || '请求失败' }
}

/** 宏观 P0 看板（含图表时序） */
export function getMacroP0Dashboard() {
  return request({
    url: `${API}/p0-dashboard`,
    method: 'get',
    timeout: 120000
  }).then(unwrap)
}

/** 单指标时序 */
export function getMacroSeries(params = {}) {
  return request({
    url: `${API}/series`,
    method: 'get',
    params: { key: params.key, limit: params.limit || 365 },
    timeout: 60000
  }).then(unwrap)
}

/** 手动触发同步；background=true 时立即返回，不阻塞页面 */
export function syncMacroData(force = true, { background = true } = {}) {
  return request({
    url: `${API}/sync`,
    method: 'post',
    params: { force, background },
    timeout: background ? 30000 : 300000,
    _silent: background,
  }).then((res) => {
    const r = unwrap(res)
    if (!r.success) {
      return Promise.reject(new Error(r.message || '同步失败'))
    }
    return r
  })
}
