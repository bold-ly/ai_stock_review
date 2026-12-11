import request from '@/utils/request'

export async function readLeaderAnalysis(path, params, signal) {
  const result = await request({
    url: `/api/v1/leader-analysis/${path}`,
    method: 'get',
    params,
    signal,
    timeout: 6500
  })
  if (!result?.success) throw new Error(result?.message || '领涨股分析暂不可用')
  return result.data
}
