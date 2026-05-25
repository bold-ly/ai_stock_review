import request from '@/utils/request'

// Mock Data
const MOCK_HOT_MONEY_LIST = [
    { id: 1, name: '开源西安大华路', netBuy: '+8.74', buyAmount: '43.66', sellAmount: '34.92' },
    { id: 2, name: '中信上海牡丹江路', netBuy: '+5.32', buyAmount: '20.11', sellAmount: '14.79' },
    { id: 3, name: '华泰湖南分公司', netBuy: '-2.15', buyAmount: '10.50', sellAmount: '12.65' },
    { id: 4, name: '国泰君安江苏路', netBuy: '+12.45', buyAmount: '45.00', sellAmount: '32.55' },
    { id: 5, name: '招商证券交易单元', netBuy: '-4.80', buyAmount: '15.20', sellAmount: '20.00' },
    { id: 6, name: '东方财富深圳路', netBuy: '+1.05', buyAmount: '8.35', sellAmount: '7.30' },
    { id: 7, name: '平安证券北京分公司', netBuy: '+6.25', buyAmount: '22.00', sellAmount: '15.75' },
    { id: 8, name: '银河证券绍兴路', netBuy: '-1.42', buyAmount: '9.08', sellAmount: '10.50' }
]

const MOCK_HOT_MONEY_DETAIL = {
    summary: {
        buy: '43.66千万',
        sell: '34.92千万',
        net: '+8.74千万'
    },
    list: [
        { id: 1, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 2, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 3, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 4, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 5, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 6, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 7, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' },
        { id: 8, type: '买入', stockCode: '000988', stockName: '华工科技', limitInfo: 'CPO光模块+先进封装+AI算力+武汉国资', department: '开源西安大华路', price: '147.38', change: '10.00%', amount: '101.46' }
    ],
    total: 12
}

/**
 * 获取游资列表
 * @param {Object} params - 查询参数 (date, keyword)
 * @returns {Promise}
 */
export function getHotMoneyList(params) {
    // 模拟请求延迟
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                code: 200,
                msg: 'success',
                data: MOCK_HOT_MONEY_LIST
            })
        }, 300)
    })

    // 真实接口预留
    // return request({
    //   url: '/api/v1/lhb/hot-money/list',
    //   method: 'get',
    //   params
    // })
}

/**
 * 获取单游资详细操作记录
 * @param {Object} params - 查询参数 (date, name, page, pageSize)
 * @returns {Promise}
 */
export function getHotMoneyDetail(params) {
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                code: 200,
                msg: 'success',
                data: MOCK_HOT_MONEY_DETAIL
            })
        }, 300)
    })

    // 真实接口预留
    // return request({
    //   url: '/api/v1/lhb/hot-money/detail',
    //   method: 'get',
    //   params
    // })
}
