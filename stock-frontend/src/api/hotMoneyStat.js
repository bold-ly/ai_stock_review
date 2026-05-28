import request from '@/utils/request'

// Mock 假数据接口：获取营业部列表
export function getDepartmentList(params) {
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                success: true,
                data: Array.from({ length: 20 }, (_, i) => ({
                    id: i + 1,
                    name: i === 0 ? '开源西安大华路' : `测试游资营业部${i}`,
                    netAmount: '+8.74',
                    buyAmount: '43.66',
                    sellAmount: '34.92'
                }))
            })
        }, 300)
    })
}

// Mock 假数据接口：获取营业部核心统计数据
export function getDepartmentStats(params) {
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                success: true,
                data: [
                    { title: '总买入', value: '1.54亿', color: 'var(--el-color-danger)' },
                    { title: '总卖出', value: '1.40亿', color: 'var(--el-color-success)' },
                    { title: '净额', value: '+0.13亿', color: 'var(--el-color-danger)' },
                    { title: '操作股票数', value: '5', color: 'var(--el-text-color-primary)' }
                ]
            })
        }, 300)
    })
}

// Mock 假数据接口：获取营业部操作明细（按板块聚合并分为买卖两边）
export function getDepartmentDetails(params) {
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                success: true,
                data: [
                    {
                        id: '1',
                        sector: '机械设备',
                        netAmount: '+6.44亿',
                        buys: [
                            { code: '605168', name: '三人行', amount: '+0.242' },
                            { code: '605168', name: '三人行', amount: '+0.242' },
                            { code: '605168', name: '三人行', amount: '+0.242' },
                            { code: '605168', name: '三人行', amount: '+0.242' }
                        ],
                        sells: [
                            { code: '605168', name: '三人行', amount: '-0.655' },
                            { code: '605168', name: '三人行', amount: '-0.655' },
                            { code: '605168', name: '三人行', amount: '-0.655' }
                        ]
                    },
                    {
                        id: '2',
                        sector: '人工智能',
                        netAmount: '+2.10亿',
                        buys: [
                            { code: '002229', name: '鸿博股份', amount: '+1.100' },
                            { code: '002229', name: '鸿博股份', amount: '+1.100' }
                        ],
                        sells: []
                    },
                    {
                        id: '3',
                        sector: '半导体',
                        netAmount: '-1.50亿',
                        buys: [],
                        sells: [
                            { code: '300059', name: '东方财富', amount: '-1.500' }
                        ]
                    }
                ]
            })
        }, 300)
    })
}
