import request from '@/utils/request'

// Mock Data Generators

function generateMockScatterData() {
  const data = []
  for (let i = 0; i < 100; i++) {
    const isPositive = Math.random() > 0.4
    const x = isPositive ? Math.random() * 40 : -Math.random() * 40
    const y = Math.random() * 80
    data.push({
      id: i,
      name: `板块${i}`,
      x: parseFloat(x.toFixed(2)),
      y: parseFloat(y.toFixed(2)),
      isPositive: isPositive
    })
  }
  // Add some specific ones like the image
  data.push({ id: 101, name: '黄金', x: -25.2, y: 22.4, isPositive: false })
  data.push({ id: 102, name: '白银', x: -18.5, y: 28.1, isPositive: false })
  return data
}

function generateMockLineData() {
  const dates = []
  let baseDate = new Date('2025-11-05')
  for (let i = 0; i < 150; i++) {
    dates.push(baseDate.toISOString().split('T')[0])
    baseDate.setDate(baseDate.getDate() + 1)
  }

  const seriesData = {}
  const sectors = ['养鸡', '制冷剂', '煤炭', '甲醇', '水电', '风电', '光伏', '储能', '特高压', '绿电']
  
  sectors.forEach(sector => {
    let currentVal = 100
    const values = []
    for (let i = 0; i < dates.length; i++) {
      currentVal += (Math.random() - 0.48) * 5
      values.push(parseFloat(currentVal.toFixed(2)))
    }
    seriesData[sector] = values
  })

  return { dates, seriesData, sectors }
}

function generateMockTableData() {
  const data = []
  for (let i = 0; i < 165; i++) {
    const sectorName = `板块${i}`
    data.push({
      id: i,
      name: i === 0 ? '水电' : sectorName,
      coreIncrease: '+' + (Math.random() * 2).toFixed(2),
      twentyDayIncrease: parseFloat((Math.random() * 20 - 5).toFixed(14)),
      annualVolatility: parseFloat((Math.random() * 40 + 10).toFixed(14)),
      rangeIncrease: '+' + (Math.random() * 60).toFixed(2),
      rangeVolatility: (Math.random() * 30 + 10).toFixed(2),
      rangeDays: 400,
      stocks: generateMockStocks()
    })
  }
  return data
}

function generateMockStocks() {
  const stocks = []
  for (let i = 0; i < 10; i++) {
    stocks.push({
      code: '920125',
      name: '鸿仕达',
      price: '￥5.07',
      turnoverRate: 1.66,
      floatMarketCap: '245.52亿',
      totalMarketCap: '264.52亿',
      twentyDayIncrease: '+35.38',
      annualVolatility: 48.91,
      dailyChange: '+4.36',
      desc: '公司具有年生产大、中型水轮发电机组总容达3000MW的能力，全资子公司...'
    })
  }
  return stocks
}

// API functions
export function getThemeTrendScatter(date) {
  return Promise.resolve({
    code: 200,
    data: generateMockScatterData()
  })
}

export function getThemeTrendLine(sectors) {
  return Promise.resolve({
    code: 200,
    data: generateMockLineData()
  })
}

export function getThemeTrendTable(date) {
  return Promise.resolve({
    code: 200,
    data: generateMockTableData()
  })
}
