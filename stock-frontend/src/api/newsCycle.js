import request from '@/utils/request'

// 模拟数据：获取上方汇总信息
export function getNewsCycleSummary() {
    return Promise.resolve({
        code: 200,
        data: {
            totalMonitored: 25,
            totalDesc: '覆盖全市场热点',
            newIn5Days: 8,
            newDesc: '较前期活跃',
            newTrend: 'up', // up/down
            avgDuration: '3.1',
            durationDesc: '平均持续天数'
        }
    })
}

// 模拟数据：获取左侧题材列表
export function getNewsCycleList(params) {
    return Promise.resolve({
        code: 200,
        data: [
            {
                id: '1',
                title: 'AI PC',
                tags: [
                    { label: '近5日新增', type: 'danger' },
                    { label: '持续热点', type: 'warning' }
                ],
                reason: '无板块原因'
            },
            {
                id: '2',
                title: 'PCB板',
                tags: [
                    { label: '持续热点', type: 'warning' }
                ],
                reason: '无板块原因'
            },
            {
                id: '3',
                title: 'CPO概念',
                tags: [],
                reason: 'AI算力需求驱动'
            },
            {
                id: '4',
                title: '低空经济',
                tags: [],
                reason: '政策利好+产业催化'
            },
            {
                id: '5',
                title: '量子科技',
                tags: [
                    { label: '近5日新增', type: 'danger' },
                    { label: '持续热点', type: 'warning' }
                ],
                reason: '技术突破预期'
            }
        ]
    })
}

// 模拟数据：获取右侧题材详情
export function getNewsCycleDetail(id) {
    return Promise.resolve({
        code: 200,
        data: {
            name: 'AI PC',
            duration: '5天',
            yearlyStats: '出现8次|共320天',
            yearlyNew: '18条新闻',
            yearlyFirst: '2020-04-27',
            heatLevel: '高频题材',
            heatDesc: 'AI PC概念近期热度攀升，年内新闻密集，产业链配套机会值得关注，可持续跟踪。'
        }
    })
}
