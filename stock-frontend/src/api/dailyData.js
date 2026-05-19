export function getDailySectorTags(date, type) {
    // type can be used for 涨停板块, 炸板板块, 跌停板块
    return Promise.resolve({
        code: 200,
        data: [
            { id: '1', name: '航天', count: 12 },
            { id: '2', name: 'AI算力', count: 8 },
            { id: '3', name: '大消费', count: 15 },
            { id: '4', name: '医药生物', count: 7 },
            { id: '5', name: '半导体', count: 10 },
            { id: '6', name: '新能源车', count: 5 },
            { id: '7', name: '低空经济', count: 9 },
            { id: '8', name: '人形机器人', count: 6 }
        ],
        msg: 'success'
    })
}

export function getDailySectorStocks(sectorId, date) {
    // Return different stocks based on sectorId
    const stockSets = {
        '1': Array.from({ length: 6 }).map((_, i) => ({
            id: `HT_${i}`, code: '001266', name: '宏英智能', time: '13:13:12', price: '35.93', value: '20.87'
        })),
        '2': Array.from({ length: 4 }).map((_, i) => ({
            id: `AI_${i}`, code: '300394', name: '天孚通信', time: '10:05:30', price: '125.80', value: '450.21'
        })),
        // default
        'default': Array.from({ length: 5 }).map((_, i) => ({
            id: `DEF_${i}`, code: '600519', name: '贵州茅台', time: '14:20:00', price: '1700.00', value: '21000'
        }))
    }

    return Promise.resolve({
        code: 200,
        data: stockSets[sectorId] || stockSets['default'],
        msg: 'success'
    })
}

export function getDailyTableList(params) {
    // 按照屏幕截图生成的假数据，复用之前龙虎榜数据的结构
    const mockData = Array.from({ length: 10 }).map((_, index) => ({
        id: index + 1,
        stockName: '宝丽迪',
        stockCode: '300905',
        logicTag: '业绩增长',
        logicDesc: '公司200吨COFs项目已完成立项审批，一季度净利润同比增长30.75%',
        price: '6.14',
        changePercent: '+19.92%',
        buyAmount: '0.45',
        continuousBoards: index === 1 ? '4板' : '1板',
        openBoards: index === 1 ? '0次' : (index === 2 ? '1次' : '2次'),
        boardTime: '09:30:00 - 09:30:00',
        turnoverRate: '11.91%',
        circulatingValue: '39.4亿'
    }))

    return Promise.resolve({
        code: 200,
        data: {
            total: 6234,
            items: mockData
        },
        msg: 'success'
    })
}
