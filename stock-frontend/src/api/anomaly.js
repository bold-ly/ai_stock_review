import request from '@/utils/request'

export function getSevereMonitor() {
    return request({
        url: '/api/v1/anomaly/severe-monitor',
        method: 'get',
    })
}

export function getMonitorPool() {
    return request({
        url: '/api/v1/anomaly/monitor-pool',
        method: 'get',
    })
}

export function getRadarRank() {
    return request({
        url: '/api/v1/anomaly/radar-rank',
        method: 'get',
    })
}
