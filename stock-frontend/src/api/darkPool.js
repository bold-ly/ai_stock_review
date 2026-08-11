import request from '@/utils/request'

/**
 * 获取暗盘资金核心 KPI 数据
 * @param {Object} params - { type: 'stock' | 'industry' | 'concept' }
 */
export function getDarkPoolKpi(params = {}) {
  // return request({ url: '/api/v1/dark-pool/kpi', method: 'get', params })
  return new Promise((resolve) => {
    setTimeout(() => {
      let data = {}
      if (params.type === 'stock') {
        data = {
          accumulated: '96.90亿',
          targetCountLabel: '暗盘为正个股',
          targetCount: '1,386',
          top3Concentration: '10.9%',
          hhi: '0.9%',
          scannedCountLabel: '扫描个股总数',
          scannedCount: '5,157',
          abnormalSignal: '50只',
          pageCount: 50,
          pageAccumulated: '154.08亿',
          pageMainNet: '303.26亿'
        }
      } else if (params.type === 'industry') {
        data = {
          accumulated: '288.94亿',
          targetCountLabel: '行业板块数',
          targetCount: '50',
          top3Concentration: '35.1%',
          hhi: '6.7%',
          scannedCountLabel: '涉及个股数',
          scannedCount: '5,335',
          abnormalSignal: '185只',
          pageCount: 50,
          pageAccumulated: '255.24亿',
          pageMainNet: '293.34亿'
        }
      } else if (params.type === 'concept') {
        data = {
          accumulated: '2642.83亿',
          targetCountLabel: '概念板块数',
          targetCount: '292',
          top3Concentration: '10.2%',
          hhi: '1.1%',
          scannedCountLabel: '涉及个股数',
          scannedCount: '5,335',
          abnormalSignal: '185只',
          pageCount: 50,
          pageAccumulated: '1669.36亿',
          pageMainNet: '1797.83亿'
        }
      }
      resolve(data)
    }, 200)
  })
}

/**
 * 获取暗盘资金分时趋势图数据
 */
export function getDarkPoolTimeseries(params = {}) {
  return new Promise((resolve) => {
    setTimeout(() => {
      // 模拟 9:30 到 11:30 的时间节点
      const times = []
      let h = 9, m = 30
      for (let i = 0; i <= 120; i++) {
        times.push(`${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`)
        m++
        if (m >= 60) { h++; m = 0 }
      }

      const generateSeries = (name, base, vol) => {
        let val = 0
        const data = [val]
        for (let i = 1; i <= 120; i++) {
          val += (Math.random() - 0.4) * vol
          data.push(Number(val.toFixed(2)))
        }
        // Force end value to be base
        data[data.length - 1] = base
        return { name, data }
      }

      let series = []
      if (params.type === 'stock') {
        series = [
          generateSeries('风华高科', 11.0, 1),
          generateSeries('露笑科技', 9.7, 1.2),
          generateSeries('强力新材', 6.6, 0.8),
          generateSeries('东山精密', 5.8, 1),
          generateSeries('江波龙', 4.4, 0.5)
        ]
      } else if (params.type === 'industry') {
        series = [
          generateSeries('元件', 43.1, 2),
          generateSeries('电力设备', 27.4, 1.5),
          generateSeries('化学制药', 24.1, 1),
          generateSeries('通信设备', 21.2, 1),
          generateSeries('医疗服务', 16.7, 0.8)
        ]
      } else if (params.type === 'concept') {
        series = [
          generateSeries('通信技术', 96.0, 3),
          generateSeries('半导体概念', 84.9, 3),
          generateSeries('国产芯片', 62.5, 2),
          generateSeries('电池技术', 52.0, 1.5),
          generateSeries('存储芯片', 50.1, 1.5)
        ]
      }

      resolve({ times, series })
    }, 300)
  })
}

/**
 * 获取分布及TOP15排行
 */
export function getDarkPoolDistribution(params = {}) {
  return new Promise((resolve) => {
    setTimeout(() => {
      let pieData = []
      let barData = []
      if (params.type === 'stock') {
        pieData = [
          { name: '风华高科', value: 4.2 },
          { name: '江波龙', value: 3.3 },
          { name: '圆通快递', value: 3.1 },
          { name: '哈药股份', value: 2.9 },
          { name: '太极实业', value: 2.2 },
          { name: '三环集团', value: 2.2 },
          { name: '有研新材', value: 2.0 },
          { name: '资本控股', value: 1.9 },
          { name: '其他', value: 20 }
        ]
      } else if (params.type === 'industry') {
        pieData = [
          { name: '元件', value: 47.3 },
          { name: '电力设备', value: 28.5 },
          { name: '化学制药', value: 25.8 },
          { name: '通信设备', value: 24.1 },
          { name: '医疗服务', value: 18.2 },
          { name: '电子化学品', value: 12.8 },
          { name: '生物制品', value: 11.1 },
          { name: '光伏设备', value: 10.3 },
          { name: '其他', value: 100 }
        ]
      } else if (params.type === 'concept') {
        pieData = [
          { name: '通信技术', value: 106.5 },
          { name: '半导体概念', value: 95.0 },
          { name: '国产芯片', value: 70.3 },
          { name: '电池技术', value: 52.0 },
          { name: '存储芯片', value: 50.1 },
          { name: 'MLCC', value: 48.7 },
          { name: '新能源车', value: 47.3 },
          { name: '机器人概念', value: 46.5 },
          { name: '其他', value: 200 }
        ]
      }
      
      // Convert pie data to bar data (sorted)
      barData = pieData.filter(d => d.name !== '其他')
        .sort((a, b) => a.value - b.value)
        .map(d => ({ name: d.name, value: d.value }))

      resolve({ pieData, barData })
    }, 250)
  })
}

/**
 * 获取暗盘资金排行表格
 */
export function getDarkPoolRankList(params = {}) {
  return new Promise((resolve) => {
    setTimeout(() => {
      let list = []
      if (params.type === 'stock') {
        list = [
          { rank: 1, code: '000636', name: '风华高科', tags: ['元件', '央企国企改革', 'MLCC'], price: 67.16, change: '+8.85%', darkFund: '10.98亿', brightFund: '14.26亿', mainNet: '25.24亿', activity: '+8.79%', signal: '异动' },
          { rank: 2, code: '300285', name: '国瓷材料', tags: ['电子化学品II', '节能环保', 'MLCC'], price: 81.30, change: '+6.82%', darkFund: '9.69亿', brightFund: '-8999.41万', mainNet: '8.79亿', activity: '+9.98%', signal: '异动' },
          { rank: 3, code: '300408', name: '三环集团', tags: ['元件', 'MLCC', '电池技术'], price: 134.80, change: '+6.22%', darkFund: '6.59亿', brightFund: '8.33亿', mainNet: '14.92亿', activity: '+7.42%', signal: '' },
          { rank: 4, code: '600667', name: '太极实业', tags: ['建筑装饰', '存储芯片', '先进封装'], price: 21.20, change: '+10.02%', darkFund: '6.30亿', brightFund: '10.59亿', mainNet: '16.89亿', activity: '+10.62%', signal: '异动' },
          { rank: 5, code: '002384', name: '东山精密', tags: ['元件', '通信技术', '光通信模块'], price: 195.87, change: '+5.34%', darkFund: '5.82亿', brightFund: '12.15亿', mainNet: '17.97亿', activity: '+4.80%', signal: '' },
          { rank: 6, code: '301308', name: '江波龙', tags: ['计算机设备', '存储芯片', '国产芯片'], price: 432.86, change: '+4.93%', darkFund: '4.81亿', brightFund: '1.74亿', mainNet: '6.55亿', activity: '+5.64%', signal: '' }
        ]
      } else if (params.type === 'industry') {
        list = [
          { rank: 1, name: '元件', darkFund: '47.30亿', darkRatio: '18.1%', index: 5607.78, change: '+1.06%', leaderName: '达利凯普', leaderCode: '301566', count: 1, leaderRatio: '3.0%', avgActivity: '10.75%', signal: '1只' },
          { rank: 2, name: '电力设备', darkFund: '28.49亿', darkRatio: '10.9%', index: 611.19, change: '-0.11%', leaderName: '泰弘股份', leaderCode: '300093', count: 5, leaderRatio: '-0.0%', avgActivity: '2.30%', signal: '-' },
          { rank: 3, name: '化学制药', darkFund: '25.84亿', darkRatio: '9.9%', index: 3732.30, change: '+1.63%', leaderName: '哈药股份', leaderCode: '600664', count: 6, leaderRatio: '16.9%', avgActivity: '5.68%', signal: '2只' },
          { rank: 4, name: '通信设备', darkFund: '24.07亿', darkRatio: '9.2%', index: 2261.20, change: '+0.46%', leaderName: '武汉凡谷', leaderCode: '002194', count: 1, leaderRatio: '3.3%', avgActivity: '10.95%', signal: '1只' },
          { rank: 5, name: '医疗服务', darkFund: '18.16亿', darkRatio: '7.0%', index: 151.29, change: '+1.95%', leaderName: '百花医药', leaderCode: '600721', count: 4, leaderRatio: '1.7%', avgActivity: '3.61%', signal: '-' },
          { rank: 6, name: '电子化学品II', darkFund: '12.77亿', darkRatio: '4.9%', index: 331.81, change: '-0.29%', leaderName: '国瓷材料', leaderCode: '300285', count: 2, leaderRatio: '75.9%', avgActivity: '8.53%', signal: '1只' },
          { rank: 7, name: '生物制品', darkFund: '11.06亿', darkRatio: '4.2%', index: 104.61, change: '+2.66%', leaderName: '甘李药业', leaderCode: '603087', count: 3, leaderRatio: '2.3%', avgActivity: '1.49%', signal: '-' }
        ]
      } else if (params.type === 'concept') {
        list = [
          { rank: 1, name: '通信技术', darkFund: '106.55亿', darkRatio: '4.1%', index: 102.49, change: '+0.35%', leaderName: '激智科技', leaderCode: '600353', count: 264, leaderRatio: '10.3%', avgActivity: '2.59%', signal: '10只' },
          { rank: 2, name: '半导体概念', darkFund: '95.03亿', darkRatio: '3.7%', index: 284.38, change: '+0.25%', leaderName: '华东事机', leaderCode: '002085', count: 500, leaderRatio: '6.6%', avgActivity: '2.45%', signal: '17只' },
          { rank: 3, name: '国产芯片', darkFund: '70.32亿', darkRatio: '2.7%', index: 479.98, change: '+0.18%', leaderName: '华东事机', leaderCode: '002085', count: 120, leaderRatio: '2.4%', avgActivity: '2.15%', signal: '4只' },
          { rank: 4, name: '电池技术', darkFund: '51.99亿', darkRatio: '2.0%', index: 91.49, change: '-0.05%', leaderName: '双星新材', leaderCode: '002585', count: 171, leaderRatio: '2.8%', avgActivity: '1.94%', signal: '1只' },
          { rank: 5, name: '存储芯片', darkFund: '50.06亿', darkRatio: '1.9%', index: 295.90, change: '+0.39%', leaderName: '太极实业', leaderCode: '600667', count: 10, leaderRatio: '0.4%', avgActivity: '2.42%', signal: '-' },
          { rank: 6, name: 'MLCC', darkFund: '48.70亿', darkRatio: '1.9%', index: 541.39, change: '+4.72%', leaderName: '双星新材', leaderCode: '002585', count: 10, leaderRatio: '19.9%', avgActivity: '7.23%', signal: '5只' }
        ]
      }
      resolve(list)
    }, 400)
  })
}
