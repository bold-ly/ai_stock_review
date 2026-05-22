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

// 真实请求：获取左侧题材列表
export function getNewsCycleList(params) {
    return request({
        url: '/api/v1/news-cycle/list',
        method: 'get',
        params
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

// 模拟数据：获取关联新闻列表
export function getTopicNewsList(topicId) {
    return Promise.resolve({
        code: 200,
        data: Array.from({ length: 18 }).map((_, index) => ({
            id: `news_${index + 1}`,
            index: index + 1,
            content: '一季报业绩预增披露',
            firstTime: '2026-04-14',
            lastTime: '2026-04-16'
        }))
    });
}

// 获取板块对应的股票列表
export function getBoardStocks(boardName) {
    return request({
        url: '/api/v1/news-cycle/stocks',
        method: 'get',
        params: { board_name: boardName }
    })
}

// 模拟数据：获取新闻相关个股
export function getNewsRelatedStocks(newsId) {
    return Promise.resolve({
        code: 200,
        data: Array.from({ length: 3 }).map((_, index) => ({
            id: `stock_${index + 1}`,
            name: '圣阳股份',
            code: '002580',
            reason: '业绩增加+数据中心',
            date: '2026-04-15',
            price: '¥25.27',
            consecutive: '5板',
            firstTime: '09:30:21',
            turnoverRate: '23.86%'
        }))
    });
}
