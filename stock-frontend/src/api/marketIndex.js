import request from '@/utils/request'

/**
 * 获取“上证（个股）指数” K线数据及统计指标
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getShIndexData(params) {
    // 由于目前后端没有真实接口，在此做个拦截返回 mock 数据
    // 实际上可以通过 request 发送请求，后端返回相同格式
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve(generateMockData())
        }, 500)
    })
}

// 辅助生成假数据
function generateMockData() {
    const data = []
    let basePrice = 4000
    let currentDate = new Date('2026-04-30')

    for (let i = 0; i < 500; i++) {
        const isUp = Math.random() > 0.4
        const changePct = (Math.random() * 2).toFixed(2)
        const changeVal = (basePrice * changePct / 100).toFixed(2)

        let open, close, high, low
        if (isUp) {
            open = basePrice
            close = basePrice + Number(changeVal)
            low = open - Math.random() * 20
            high = close + Math.random() * 20
        } else {
            open = basePrice
            close = basePrice - Number(changeVal)
            low = close - Math.random() * 20
            high = open + Math.random() * 20
        }

        basePrice = close

        data.push({
            date: formatDate(currentDate),
            open: Number(open.toFixed(2)),
            close: Number(close.toFixed(2)),
            low: Number(low.toFixed(2)),
            high: Number(high.toFixed(2)),
            changeVal: isUp ? `+${changeVal}` : `-${changeVal}`,
            changePct: isUp ? `+${changePct}%` : `-${changePct}%`,
            volume: (Math.random() * 5 + 3).toFixed(2) + '亿', // 3亿到8亿之间
            ma5: Number((close + Math.random() * 10 - 5).toFixed(2)),
            ma10: Number((close + Math.random() * 20 - 10).toFixed(2)),
            ma20: Number((close + Math.random() * 30 - 15).toFixed(2)),
            volumeVal: Math.floor(Math.random() * 60000 + 20000) // 成交量用于底部柱状图 20000 到 80000
        })

        // 增加一天，跳过周末
        currentDate.setDate(currentDate.getDate() + 1)
        if (currentDate.getDay() === 6) currentDate.setDate(currentDate.getDate() + 2)
    }

    return {
        code: 200,
        data: data,
        summary: {
            latestClose: 4093.7266,
            changeVal: -51.65,
            changePct: -1.25,
            totalDays: 500
        }
    }
}

function formatDate(date) {
    const y = date.getFullYear()
    const m = String(date.getMonth() + 1).padStart(2, '0')
    const d = String(date.getDate()).padStart(2, '0')
    return `${y}-${m}-${d}`
}
