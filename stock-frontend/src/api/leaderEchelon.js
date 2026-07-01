import request from '@/utils/request'

// 获取涨停梯队分布矩阵
export function getEchelonMatrix(params) {
  return request({
    url: '/api/v1/limit-board/echelon/matrix',
    method: 'get',
    params: {
      date: params.date,
      days: params.days
    }
  })
}

// 获取每日涨停梯队明细
export function getDailyEchelon(params) {
  return request({
    url: '/api/v1/limit-board/echelon/daily',
    method: 'get',
    params: {
      date: params.date,
      sort: params.sort
    }
  })
}
