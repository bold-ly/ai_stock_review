import request from '@/utils/request'

// 预留的真实接口调用方式
// export function getThemeEchelonStats(date) {
//   return request({
//     url: '/api/theme/echelon/stats',
//     method: 'get',
//     params: { date }
//   })
// }

// export function getThemeEchelonList(date) {
//   return request({
//     url: '/api/theme/echelon/list',
//     method: 'get',
//     params: { date }
//   })
// }

// MOCK 数据
export function getThemeEchelonStats(date) {
    return Promise.resolve({
        code: 200,
        data: {
            limitUpCount: 43,
            upSectorCount: 41,
            activeThemeCount: 41
        }
    })
}

function generateMockStocks(baseTime) {
    let todayStocks = []
    let yesterdayStocks = []
    let timeStr = new Date('2026-05-27T' + baseTime).getTime()

    // 生成今日股票
    let todayCount = Math.floor(Math.random() * 8) + 2; // 2到9个
    for (let i = 0; i < todayCount; i++) {
        let pTime = new Date(timeStr + i * 1000 * 60).toTimeString().split(' ')[0].substring(0, 8);
        todayStocks.push({
            code: '600' + (100 + i),
            name: '今日股' + i,
            time: pTime,
            desc: '1天1板',
            type: 'new'
        });
    }

    // 今日按照时间早晚排序（从左到右）
    todayStocks.sort((a, b) => a.time.localeCompare(b.time))

    // 将第一支设置为首封红
    if (todayStocks.length > 0) {
        todayStocks[0].type = 'lianban';
        todayStocks[0].desc = '今日首封';
    }

    // 生成昨日股票（不需要与今日按时间对齐，仅按照数组位次对齐）
    let yesterdayCount = Math.floor(Math.random() * 6) + 1; // 1到6个
    for (let i = 0; i < yesterdayCount; i++) {
        let pTime = new Date(timeStr - 1000 * 60 * 60 * 24 + i * 1000 * 60).toTimeString().split(' ')[0].substring(0, 8);
        yesterdayStocks.push({
            code: '002' + (200 + i),
            name: '昨日股' + i,
            time: pTime,
            desc: '昨日涨停',
            type: 'yesterday'
        });
    }

    // 拼接为 pairs 供前端以相同位次（列序）显示，无论昨天和今天的时间是否相关
    let stockPairs = [];
    let maxLen = Math.max(todayStocks.length, yesterdayStocks.length);
    for (let i = 0; i < maxLen; i++) {
        stockPairs.push({
            today: todayStocks[i] || null,
            yesterday: yesterdayStocks[i] || null
        });
    }

    return stockPairs
}

export function getThemeEchelonList(date) {
    return Promise.resolve({
        code: 200,
        data: [
            {
                id: 1,
                name: '房地产',
                todayCount: 11,
                yesterdayCount: 4,
                stockPairs: generateMockStocks('09:30:00')
            },
            {
                id: 2,
                name: '电力物联网',
                todayCount: 8,
                yesterdayCount: 2,
                stockPairs: generateMockStocks('10:00:00')
            },
            {
                id: 3,
                name: '人工智能',
                todayCount: 5,
                yesterdayCount: 5,
                stockPairs: generateMockStocks('10:30:00')
            },
            {
                id: 4,
                name: '新能源车',
                todayCount: 10,
                yesterdayCount: 8,
                stockPairs: generateMockStocks('13:30:00')
            },
            {
                id: 5,
                name: '低空经济',
                todayCount: 6,
                yesterdayCount: 1,
                stockPairs: generateMockStocks('14:00:00')
            }
        ]
    })
}
