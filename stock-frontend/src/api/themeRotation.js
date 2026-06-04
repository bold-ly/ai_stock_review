import request from '@/utils/request'

// Mock Data Generators

function generateTimeArray() {
  const times = []
  let hour = 9
  let minute = 25
  while (hour < 15 || (hour === 15 && minute === 0)) {
    if ((hour === 11 && minute > 30) || (hour === 12)) {
      hour = 13
      minute = 0
    }
    const hh = hour.toString().padStart(2, '0')
    const mm = minute.toString().padStart(2, '0')
    times.push(`${hh}:${mm}`)
    
    minute += 1
    if (minute >= 60) {
      hour++
      minute -= 60
    }
  }
  return times
}

const SECTORS = ['芯片', '机器人概念', '地产链', '元器件', '电力', '通信', '核电', '并购重组', '光伏', '股权转让', 'ST板块', 'AI应用', '算力']
const DATES = ['2026-06-02', '2026-06-01', '2026-05-29', '2026-05-28', '2026-05-27', '2026-05-26', '2026-05-25', '2026-05-22', '2026-05-21', '2026-05-20']

export function getSectorFundGame(params) {
  const times = generateTimeArray()
  const seriesData = {}
  
  SECTORS.slice(0, 10).forEach(sector => {
    let currentVal = Math.random() * 1000 + 500
    const values = []
    for (let i = 0; i < times.length; i++) {
      currentVal += (Math.random() - 0.45) * 100
      values.push(parseFloat(currentVal.toFixed(2)))
    }
    seriesData[sector] = values
  })

  return Promise.resolve({
    code: 200,
    data: {
      times,
      seriesData,
      sectors: SECTORS.slice(0, 10)
    }
  })
}

export function getSectorRotationRanking(params) {
  const { dateRange } = params
  
  if (dateRange === '最新日期') {
    const data = []
    for (let i = 1; i <= 10; i++) {
      data.push({
        rank: i,
        date: '2026-06-02',
        name: i <= 5 ? 'ST板块' : SECTORS[i-1] || `板块${i}`,
        code: '4,122',
        mainNetInflow: '+1.88亿',
        turnover: '135.83亿',
        largeOrderNetInflow: '+0.24亿',
        increase: '+0.57%'
      })
    }
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: true, list: data }
    })
  } else {
    // Multi-day
    const numDays = parseInt(dateRange) || 10
    const dates = DATES.slice(0, numDays)
    const rows = []
    for (let i = 1; i <= 10; i++) {
      const row = { rank: i }
      dates.forEach(date => {
        row[date] = {
          name: date === '2026-06-02' ? 'ST板块' : 'AI应用',
          code: date === '2026-06-02' ? '4,122' : '14,122'
        }
      })
      rows.push(row)
    }
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: false, dates, rows }
    })
  }
}

export function getSectorLeadingStocks(params) {
  const { dateRange, sectorName } = params
  
  if (dateRange === '最新日期') {
    const data = []
    for (let i = 1; i <= 5; i++) {
      data.push({
        rank: `龙${['一', '二', '三', '四', '五'][i-1]}`,
        date: '2026-06-02',
        name: sectorName === 'ST板块' ? '*ST景谷' : '太极实业',
        increase: '4.99%'
      })
    }
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: true, list: data }
    })
  } else {
    const numDays = parseInt(dateRange) || 10
    const dates = DATES.slice(0, numDays)
    const rows = []
    for (let i = 1; i <= 5; i++) {
      const row = { rank: `龙${['一', '二', '三', '四', '五'][i-1]}` }
      dates.forEach(date => {
        row[date] = {
          name: sectorName === 'ST板块' ? '*ST闻泰' : '*ST联翔',
          increase: date === '2026-06-02' ? '5.02%' : '5.00%'
        }
      })
      rows.push(row)
    }
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: false, dates, rows }
    })
  }
}

export function getSectorStrengthVolume(params) {
  const { dateRange, sectorName } = params
  let dates = []
  let strengthData = []
  let volumeData = []

  if (dateRange === '最新日期') {
    dates = ['06-04']
    strengthData = [1497]
    volumeData = [312.23]
  } else {
    const numDays = parseInt(dateRange) || 10
    dates = DATES.slice(0, numDays).map(d => d.substring(5)).reverse()
    for (let i = 0; i < dates.length; i++) {
      strengthData.push(parseFloat((Math.random() * 8000 + 3000).toFixed(0)))
      volumeData.push(parseFloat((Math.random() * 200 + 100).toFixed(2)))
    }
  }
  
  return Promise.resolve({
    code: 200,
    data: {
      dates,
      strengthData,
      volumeData,
      sectorName: sectorName || '地产链'
    }
  })
}

export function getSectorAppearanceCount(params) {
  const { dateRange } = params
  
  if (dateRange === '最新日期') {
    const data = [
      { name: '芯片', count: 1, rank: 1, date: '06-04' },
      { name: '机器人概念', count: 1, rank: 2, date: '06-04' },
      { name: '元器件', count: 1, rank: 3, date: '06-04' },
      { name: '通信', count: 1, rank: 4, date: '06-04' },
      { name: '地产链', count: 1, rank: 5, date: '06-04' }
    ]
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: true, list: data }
    })
  } else {
    const numDays = parseInt(dateRange) || 10
    const dates = DATES.slice(0, numDays).map(d => d.substring(5)).reverse()
    
    const sectors = ['ST板块', '芯片', '算力', '通信', '机器人概念']
    const counts = [8, 8, 7, 6, 6]
    
    const series = sectors.map((name, index) => {
      const data = []
      for (let i = 0; i < dates.length; i++) {
        // Randomly assign rank 1-7 or 0 (none)
        const rank = Math.random() > 0.3 ? Math.floor(Math.random() * 7) + 1 : 0
        data.push(rank)
      }
      return { name, count: counts[index], data }
    })
    
    return Promise.resolve({
      code: 200,
      data: { isSingleDay: false, dates, series }
    })
  }
}

export function getSectorAllStocks(params) {
  const data = [
    { code: '600667', name: '太极实业', price: '16.36', increase: '10.02', turnover: '27.71亿', realTurnoverRate: '12.61', realCirculation: '227.49亿', mainBuy: '15.99亿', desc: '2025年12月19日互动...' },
    { code: '688146', name: '中船特气', price: '219.19', increase: '20', turnover: '31.09亿', realTurnoverRate: '10.29', realCirculation: '317.76亿', mainBuy: '20.19亿', desc: '公司主营产品广泛应用于...' },
    { code: '300726', name: '宏达电子', price: '79.14', increase: '18.83', turnover: '15.22亿', realTurnoverRate: '15.78', realCirculation: '101.19亿', mainBuy: '6.24亿', desc: '公司是国内军用电子...' },
  ]
  return Promise.resolve({
    code: 200,
    data
  })
}
