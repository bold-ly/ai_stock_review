import request from '@/utils/request'

export function getSevereMonitor(params, signal) {
    return request({
        url: '/api/v1/anomaly/severe-monitor',
        method: 'get',
        params,
        signal,
    })
}

export function getSevereHistory(params, signal) {
    return request({
        url: '/api/v1/anomaly/severe-history',
        method: 'get',
        params,
        signal,
    })
}

export function getMonitorPool(signal) {
    return request({
        url: '/api/v1/anomaly/monitor-pool',
        method: 'get',
        signal,
    })
}

export function getRadarRank(signal) {
    return request({
        url: '/api/v1/anomaly/radar-rank',
        method: 'get',
        signal,
    })
}
