// 预览模式下的前端 Mock 数据（直接模拟后端返回的真实 data 结构）

// 1. AI新闻分析 (getAiOverview)
export const mockNewsAnalysis = {
  marketProfile: { newsCountChange: 15, summary: '今日市场情绪整体偏暖，政策面利好频出，资金围绕主线板块活跃。AI、半导体等科技成长股重获资金青睐。' },
  hotFocus: {
    hotIndustries: [{ name: '半导体', heat: 95 }, { name: '汽车', heat: 88 }],
    conceptThemes: [{ name: 'AI算力', trend: 'up', heat: 90 }, { name: '自动驾驶', trend: 'up', heat: 85 }],
    styleSectors: [{ name: '科技成长', performance: 2.5 }],
    riskTags: [{ name: '高位连板', level: 'high' }]
  },
  eventChain: {
    events: [{ time: '10:00', title: '重要会议召开', impact: 'positive', level: 'high' }],
    deduction: {
      macro: { title: '宏观', subtitle: '政策', content: '宽松预期', indicators: [{ label: '利率', value: '2.5%', trend: 'down' }] },
      meso: { title: '中观', subtitle: '行业', content: '景气度回升' },
      micro: { title: '微观', subtitle: '企业', content: '盈利改善' }
    },
    allocation: { title: '潜在配置方向', items: ['半导体设备', '算力'] },
    riskAvoidance: { title: '重点规避领域', items: ['高位连板股'] }
  },
  cycleSentiment: {
    cyclePhase: '复苏期', growthMomentum: 70, inflationExpectation: 40,
    behaviorFeatures: [{ label: '追涨意愿', value: '高' }],
    radar: [{ name: '赚钱效应', max: 100, value: 80 }, { name: '连板高度', max: 100, value: 60 }]
  },
  industryTrends: [
    { industry: '半导体', trend: 'up', reason: '周期触底，AI算力需求爆发' }
  ]
}

// 2. 情绪周期 (getSentimentCycle)
export const mockSentimentCycle = {
  cycleState: '主升期', marketTemperature: 85, profitEffect: '极强', riskWarning: '无',
  metrics: { limitUpCount: 68, limitDownCount: 2, upCount: 3800, downCount: 1200, volume: 12000 },
  coreStocks: [{ name: '贵州茅台', change: 2.5, reason: '业绩超预期' }]
}

// 3. 概念题材 (ThemeConcept)
export const mockThemeConcept = [
  { name: '算力租赁', heat: 98, trend: 'up', stocks: ['中贝通信', '真视通', '恒润股份'] }
]

// 4. 涨停复盘 (LeaderLimitUp)
export const mockLeaderLimitUp = [
  { name: '高新发展', limitCount: 5, theme: '算力', amount: 25.5, time: '09:30:00', code: '000628', changePct: 10, limitReason: '收购华鲲振宇', history: [ {date: '2026-07-17', status: 'limitUp'} ] }
]

// 5. 游资动向 (CapitalHotMoney)
export const mockHotMoneyDirection = [
  { broker: '中信证券北京分公司', direction: '买入', amount: 5000, stock: '浪潮信息' }
]

// 6. 龙虎榜 (DragonTigerList)
export const mockDragonTigerList = [
  { stockName: '常山北明', stockCode: '000158', reason: '连续三个交易日内，涨幅偏离值累计达20%', netAmount: 15000, buyAmount: 30000, sellAmount: 15000 }
]

// 7. 人气排行 (PopularityRank)
export const mockPopularityRank = [
  { rank: 1, name: '赛力斯', heat: 10000, trend: 'up', code: '601127' }
]

// 8. 当日热点 - 热点预期 (getHotDayExpectation)
export const mockHotDayExpectation = [
  { summary: '今日市场焦点集中在AI算力及华为产业链，资金介入极深，预期明日将继续分化走强。', eventDate: '2026-07-17', relatedTheme: 'AI算力, 华为产业链' }
]

// 9. 板块资金 (Sector Flow)
export const mockSectorFlowArray = [
  { sectorName: '半导体', netMoneyFlow: 12500, rank: 1, limitUpCount: 5, coreLeaders: [{name: '中芯国际', changePct: 5}] },
  { sectorName: 'AI算力', netMoneyFlow: 9000, rank: 2, limitUpCount: 3, coreLeaders: [{name: '工业富联', changePct: 3}] },
]

// 10. A股平均股价日K线 (800005)
const _genAvgPriceKlineMock = () => {
  const data = []
  let close = 26.0
  for (let i = 60; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i)
    if (d.getDay() === 0 || d.getDay() === 6) continue
    const open = close + (Math.random() - 0.5) * 0.5
    close = open + (Math.random() - 0.5) * 0.8
    const high = Math.max(open, close) + Math.random() * 0.3
    const low = Math.min(open, close) - Math.random() * 0.3
    data.push({
      date: d.toISOString().split('T')[0],
      open: open.toFixed(2), close: close.toFixed(2),
      high: high.toFixed(2), low: low.toFixed(2),
      vol: Math.floor(Math.random() * 2e9 + 5e8),
      amt: Math.floor(Math.random() * 5e12 + 1e12),
    })
  }
  return data
}
export const mockAvgPriceKline = _genAvgPriceKlineMock()

export function getMockDataForUrl(url) {
  let mock = null
  if (url.includes('/api/v1/news/ai-overview')) mock = mockNewsAnalysis
  else if (url.includes('/api/v1/sentiment/cycle')) mock = mockSentimentCycle
  else if (url.includes('/api/v1/hot-sectors/realtime') || url.includes('/theme/search')) mock = { items: mockThemeConcept }
  else if (url.includes('/api/v1/core-leader/history') || url.includes('limit-board')) mock = { items: mockLeaderLimitUp, list: mockLeaderLimitUp }
  else if (url.includes('hot-money')) mock = { items: mockHotMoneyDirection }
  else if (url.includes('/api/v1/lhb/list')) mock = { items: mockDragonTigerList }
  else if (url.includes('/api/v1/popularity/rank')) mock = { items: mockPopularityRank }
  else if (url.includes('/api/v1/news/expected-hotspots') || url.includes('hot-day')) mock = mockHotDayExpectation
  else if (url.includes('/api/v1/hot-sectors/dates')) mock = ['2026-07-17', '2026-07-16']
  else if (url.includes('/api/v1/hot-sectors/trend')) mock = { '2026-07-17': mockSectorFlowArray, '2026-07-16': mockSectorFlowArray }
  else if (url.includes('hot-sectors/analysis') || url.includes('sector-flow')) mock = mockSectorFlowArray
  else if (url.includes('avg-price-kline')) mock = mockAvgPriceKline

  if (mock) {
    return mock
  }

  // 对于系统总览 Dashboard 中的其他请求，也可以根据需要补充，但上述基本覆盖了9个模块
  // 其他常见的 API 可以在这里加入兜底空数据
  return null
}
