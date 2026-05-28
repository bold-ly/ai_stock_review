import request from '@/utils/request'

// 获取游资营业部列表（按日期范围聚合）
export function getDepartmentList(params) {
    return request({
        url: '/api/v1/lhb/hot-money-stat/list',
        method: 'get',
        params: {
            date: params.date,
            days: params.days
        }
    })
}

// 获取营业部核心统计数据（总买入/总卖出/净额/操作股票数）
export function getDepartmentStats(params) {
    return request({
        url: '/api/v1/lhb/hot-money-stat/stats',
        method: 'get',
        params: {
            date: params.date,
            days: params.days,
            yybCode: params.yybCode
        }
    })
}

// 获取营业部操作明细（按板块聚合，买卖两边）
export function getDepartmentDetails(params) {
    return request({
        url: '/api/v1/lhb/hot-money-stat/detail',
        method: 'get',
        params: {
            date: params.date,
            days: params.days,
            yybCode: params.yybCode
        }
    })
}
