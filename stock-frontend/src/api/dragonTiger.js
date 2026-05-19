import request from '@/utils/request'

export function getDragonTigerStats(date) {
    // 预留真数据接口
    // return request({
    //   url: '/api/dragon-tiger/stats',
    //   method: 'get',
    //   params: { date }
    // })

    return Promise.resolve({
        code: 200,
        data: {
            totalRecords: 57,
            totalNetBuy: '15.51亿元',
            avgNetBuy: '0.26亿元',
            maxNetBuy: '4.24亿元',
            minNetBuy: '-1.91亿元'
        },
        msg: 'success'
    })
}

export function getDragonTigerList(params) {
    // 预留真数据接口
    // return request({
    //   url: '/api/dragon-tiger/list',
    //   method: 'get',
    //   params
    // })

    // 按照屏幕截图生成的假数据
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
