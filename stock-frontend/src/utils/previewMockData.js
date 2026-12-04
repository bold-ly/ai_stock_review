// 预览模式下的前端 Mock 数据（模拟各模块真实后端返回结构，零网络请求、零错误弹框）

const _todayStr = () => new Date().toISOString().split('T')[0]

const _genIntradayPoints = (base) => {
  const pts = []
  let price = base
  const pushPoint = (h, m, idx) => {
    const wave = Math.sin(idx * 0.08) * 0.0018 + Math.cos(idx * 0.03) * 0.0012 + 0.00004
    price = Number((base * (1 + wave + (idx / 240) * 0.008)).toFixed(2))
    pts.push({
      time: `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`,
      close: price,
      avg: Number((base * (1 + (idx / 240) * 0.004)).toFixed(2)),
      volume: Math.floor(2e6 + Math.abs(Math.sin(idx * 0.15)) * 3e6),
    })
  }
  let idx = 0
  for (let h = 9; h <= 11; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 9 && m < 30) continue
      if (h === 11 && m > 30) break
      pushPoint(h, m, idx++)
    }
  }
  for (let h = 13; h <= 15; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 13 && m === 0) continue
      if (h === 15 && m > 0) break
      pushPoint(h, m, idx++)
    }
  }
  return pts
}

const _makeIndexMock = (code, name, base, changePct) => {
  const pts = _genIntradayPoints(base)
  const current = pts[pts.length - 1].close
  const change = Number((current - base).toFixed(2))
  return {
    code,
    name,
    current,
    pre_close: base,
    change,
    change_percent: changePct,
    high: Number((current * 1.006).toFixed(2)),
    low: Number((base * 0.996).toFixed(2)),
    intraday_data: pts,
  }
}

// 1. AI新闻分析 (getAiOverview)
export const mockNewsAnalysis = {
  marketProfile: {
    newsCount: 186,
    newsCountChange: 15,
    newsCountChangePct: 8.8,
    conclusion: '今日市场情绪整体偏暖，政策面与产业催化共振，资金围绕 AI 算力、半导体设备及人形机器人主线积极做多，短线赚钱效应延续。',
    riskNote: '高位连板股分歧有所加大，注意规避无基本面支撑的纯情绪跟风炒作，聚焦前排核心容量标的。',
    summary: '今日市场情绪整体偏暖，政策面利好频出，资金围绕主线板块活跃。AI算力、半导体与低空经济等成长方向重获资金青睐。',
  },
  sentimentIndex: {
    score: 74,
    level: '偏暖',
    trend: '上升',
    positivePct: 58,
    neutralPct: 30,
    negativePct: 12,
  },
  hotFocus: {
    hotIndustries: [{ name: '半导体', heat: 95 }, { name: '通信设备', heat: 90 }, { name: '汽车整车', heat: 86 }],
    conceptThemes: [{ name: 'AI算力', trend: 'up', heat: 94 }, { name: '华为产业链', trend: 'up', heat: 89 }, { name: '机器人', trend: 'up', heat: 84 }],
    styleSectors: [{ name: '科技成长', performance: 2.85 }, { name: '中盘质量', performance: 1.42 }],
    riskTags: [{ name: '高位连板分歧', level: 'high' }]
  },
  eventChain: {
    events: [
      { time: '10:15', title: '算力基建与国产芯片采购招标落地', impact: 'positive', level: 'high' },
      { time: '13:30', title: '多地发布智能网联汽车测试扩围政策', impact: 'positive', level: 'medium' },
    ],
    deduction: {
      macro: { title: '宏观', subtitle: '政策流动性', content: '流动性保持合理充裕，风险偏好回升', indicators: [{ label: 'DR007', value: '1.82%', trend: 'down' }] },
      meso: { title: '中观', subtitle: '产业景气', content: 'AI 算力资本开支加速，国产替代订单饱满' },
      micro: { title: '微观', subtitle: '资金反馈', content: '核心容量票放量突破，游资与机构共振做多' }
    },
    allocation: { title: '潜在配置方向', items: ['AI算力硬件', '半导体设备', '人形机器人'] },
    riskAvoidance: { title: '重点规避领域', items: ['无业绩纯题材高位跟风股'] }
  },
  cycleSentiment: {
    cyclePhase: '主升初期', growthMomentum: 76, inflationExpectation: 38,
    behaviorFeatures: [{ label: '连板接力意愿', value: '较高' }, { label: '炸板率', value: '18%' }],
    radar: [
      { name: '赚钱效应', max: 100, value: 82 },
      { name: '连板高度', max: 100, value: 68 },
      { name: '量能配合', max: 100, value: 78 },
    ]
  },
  industryTrends: [
    { industry: '半导体', trend: 'up', reason: '存储与先进封装景气触底回升，AI 芯片需求外溢' },
    { industry: '光模块/算力', trend: 'up', reason: '海外算力链指引强劲，国内智算中心建设提速' },
  ]
}

// 2. 情绪周期 (SentimentCycle) - 30 个交易日数组结构（匹配 sentimentCycleChartConfig.js 全部字段）
const _genRecentWeekdays = (count) => {
  const dates = []
  const d = new Date()
  while (dates.length < count) {
    const day = d.getDay()
    if (day !== 0 && day !== 6) {
      dates.unshift(d.toISOString().split('T')[0])
    }
    d.setDate(d.getDate() - 1)
  }
  return dates
}

export const mockSentimentCycle = (() => {
  const dates = _genRecentWeekdays(30)
  const raw = dates.map((date, idx) => {
    const phase = Math.sin(idx * 0.42)
    const upCount = Math.round(62 + phase * 24 + (idx % 3) * 3)
    const downCount = Math.max(2, Math.round(9 - phase * 6 + (idx % 2)))
    const streakCount = Math.max(6, Math.round(17 + phase * 8 + (idx % 4)))
    const heightCount = Math.max(3, Math.round(5.5 + phase * 2.4))
    const brokenCount = Math.max(8, Math.round(20 - phase * 6 + (idx % 5)))
    const streakSuccessRate = Number(Math.min(68, Math.max(18, 39 + phase * 15)).toFixed(1))
    const brokenRate = Number(Math.min(42, Math.max(14, 25 - phase * 8)).toFixed(1))
    const marketUpRate = Number(Math.min(78, Math.max(24, 52 + phase * 18)).toFixed(1))
    const marketUpCount = Math.round((5100 * marketUpRate) / 100)
    const marketDownCount = 5100 - marketUpCount
    const volume = Number((13.8 + phase * 2.2 + Math.cos(idx * 0.25) * 0.9).toFixed(2))
    return {
      date,
      upCount,
      downCount,
      streakCount,
      heightCount,
      brokenCount,
      streakSuccessRate,
      brokenRate,
      marketUpRate,
      marketUpCount,
      marketDownCount,
      volume,
    }
  })

  return raw.map((item, idx) => {
    const start = Math.max(0, idx - 4)
    const slice = raw.slice(start, idx + 1)
    const sma5MarketUp = Math.round(slice.reduce((s, r) => s + r.marketUpCount, 0) / slice.length)
    const xma5MarketDown = Math.round(slice.reduce((s, r) => s + r.marketDownCount, 0) / slice.length)
    return { ...item, sma5MarketUp, xma5MarketDown }
  })
})()

// 3. 概念题材 (ThemeConcept) & 板块资金 (CapitalSectorFlow)
export const mockSectorFlowArray = [
  {
    sectorName: 'AI算力', boardName: 'AI算力', conceptCode: 'BK0901', boardCode: 'BK0901',
    avgChange: 4.32, changePct: 4.32, rank: 1, strength: '极强',
    stockCount: 86, upCount: 74, downCount: 10, limitUpCount: 9,
    netMoneyFlow: 3850000000, fiveDayFlow: 9620000000, tenDayFlow: 15400000000,
    leaderStock: '中际旭创', leaderCode: '300308', leaderChange: 12.45,
    laggardStock: '某算力股', laggardCode: '300001', laggardChange: -1.85,
    leaderStocks: [{ name: '中际旭创', code: '300308', changePct: 12.45 }, { name: '新易盛', code: '300502', changePct: 10.12 }],
    laggardStocks: [{ name: '某算力股', code: '300001', changePct: -1.85 }],
  },
  {
    sectorName: '半导体设备', boardName: '半导体设备', conceptCode: 'BK0917', boardCode: 'BK0917',
    avgChange: 3.65, changePct: 3.65, rank: 2, strength: '强势',
    stockCount: 64, upCount: 55, downCount: 8, limitUpCount: 6,
    netMoneyFlow: 2740000000, fiveDayFlow: 6810000000, tenDayFlow: 11200000000,
    leaderStock: '北方华创', leaderCode: '002371', leaderChange: 10.01,
    laggardStock: '某材料股', laggardCode: '688001', laggardChange: -1.2,
    leaderStocks: [{ name: '北方华创', code: '002371', changePct: 10.01 }, { name: '拓荆科技', code: '688072', changePct: 8.64 }],
    laggardStocks: [{ name: '某材料股', code: '688001', changePct: -1.2 }],
  },
  {
    sectorName: '人形机器人', boardName: '人形机器人', conceptCode: 'BK1042', boardCode: 'BK1042',
    avgChange: 2.98, changePct: 2.98, rank: 3, strength: '强势',
    stockCount: 72, upCount: 59, downCount: 11, limitUpCount: 5,
    netMoneyFlow: 1920000000, fiveDayFlow: 4300000000, tenDayFlow: 7900000000,
    leaderStock: '绿的谐波', leaderCode: '688017', leaderChange: 11.2,
    laggardStock: '某减速器', laggardCode: '002001', laggardChange: -0.95,
    leaderStocks: [{ name: '绿的谐波', code: '688017', changePct: 11.2 }, { name: '鸣志电器', code: '603728', changePct: 10.0 }],
    laggardStocks: [{ name: '某减速器', code: '002001', changePct: -0.95 }],
  },
  {
    sectorName: '华为鸿蒙', boardName: '华为鸿蒙', conceptCode: 'BK0985', boardCode: 'BK0985',
    avgChange: 2.41, changePct: 2.41, rank: 4, strength: '活跃',
    stockCount: 58, upCount: 44, downCount: 12, limitUpCount: 4,
    netMoneyFlow: 1460000000, fiveDayFlow: 3150000000, tenDayFlow: 5800000000,
    leaderStock: '润和软件', leaderCode: '300339', leaderChange: 9.85,
    laggardStock: '某软件股', laggardCode: '300002', laggardChange: -1.45,
    leaderStocks: [{ name: '润和软件', code: '300339', changePct: 9.85 }, { name: '常山北明', code: '000158', changePct: 7.5 }],
    laggardStocks: [{ name: '某软件股', code: '300002', changePct: -1.45 }],
  },
  {
    sectorName: '低空经济', boardName: '低空经济', conceptCode: 'BK1120', boardCode: 'BK1120',
    avgChange: 1.88, changePct: 1.88, rank: 5, strength: '活跃',
    stockCount: 52, upCount: 37, downCount: 13, limitUpCount: 3,
    netMoneyFlow: 980000000, fiveDayFlow: 2240000000, tenDayFlow: 4100000000,
    leaderStock: '万丰奥威', leaderCode: '002085', leaderChange: 10.02,
    laggardStock: '某通航股', laggardCode: '002002', laggardChange: -2.1,
    leaderStocks: [{ name: '万丰奥威', code: '002085', changePct: 10.02 }, { name: '宗申动力', code: '001696', changePct: 6.4 }],
    laggardStocks: [{ name: '某通航股', code: '002002', changePct: -2.1 }],
  },
  {
    sectorName: '煤炭开采', boardName: '煤炭开采', conceptCode: 'BK0437', boardCode: 'BK0437',
    avgChange: -1.12, changePct: -1.12, rank: 6, strength: '偏弱',
    stockCount: 38, upCount: 9, downCount: 27, limitUpCount: 0,
    netMoneyFlow: -720000000, fiveDayFlow: -1450000000, tenDayFlow: -2100000000,
    leaderStock: '中国神华', leaderCode: '601088', leaderChange: 0.45,
    laggardStock: '某煤炭股', laggardCode: '600001', laggardChange: -3.2,
    leaderStocks: [{ name: '中国神华', code: '601088', changePct: 0.45 }],
    laggardStocks: [{ name: '某煤炭股', code: '600001', changePct: -3.2 }],
  },
  {
    sectorName: '银行', boardName: '银行', conceptCode: 'BK0475', boardCode: 'BK0475',
    avgChange: -0.68, changePct: -0.68, rank: 7, strength: '分化',
    stockCount: 42, upCount: 12, downCount: 28, limitUpCount: 0,
    netMoneyFlow: -1150000000, fiveDayFlow: -2680000000, tenDayFlow: -3900000000,
    leaderStock: '招商银行', leaderCode: '600036', leaderChange: 0.32,
    laggardStock: '某城商行', laggardCode: '601001', laggardChange: -1.9,
    leaderStocks: [{ name: '招商银行', code: '600036', changePct: 0.32 }],
    laggardStocks: [{ name: '某城商行', code: '601001', changePct: -1.9 }],
  },
]

const _extraSectorSpecs = [
  ['光模块CPO', '300502', '新易盛', 8.42, 7.3],
  ['算力租赁', '300738', '奥飞数据', 7.15, 6.8],
  ['液冷服务器', '002837', '英维克', 6.84, 6.2],
  ['国产芯片', '688041', '海光信息', 6.12, 5.9],
  ['先进封装', '600584', '长电科技', 5.45, 5.4],
  ['消费电子', '002475', '立讯精密', 4.92, 4.8],
  ['存储芯片', '603986', '兆易创新', 4.68, 4.5],
  ['智能驾驶', '002920', '德赛西威', 4.35, 4.1],
  ['信创', '600588', '用友网络', 3.98, 3.8],
  ['数据要素', '300229', '拓尔思', 3.64, 3.5],
  ['量子科技', '688027', '国盾量子', 5.21, 3.2],
  ['商业航天', '600879', '航天电子', 4.08, 2.9],
  ['固态电池', '300450', '先导智能', 3.42, 2.7],
  ['工业母机', '300161', '华中数控', 3.15, 2.5],
  ['卫星导航', '002465', '海格通信', 2.88, 2.3],
  ['军工电子', '002025', '航天电器', 2.65, 2.1],
  ['云计算', '600845', '宝信软件', 2.42, 1.9],
  ['机器视觉', '688686', '奥普特', 2.18, 1.8],
  ['PCB概念', '002463', '沪电股份', 3.74, 1.7],
  ['新能源汽车', '002594', '比亚迪', 1.95, 1.5],
  ['储能', '300274', '阳光电源', 1.82, 1.4],
  ['光伏设备', '601012', '隆基绿能', 1.54, 1.2],
  ['风电设备', '002202', '金风科技', 1.42, 1.1],
  ['特高压', '600089', '特变电工', 1.28, 0.9],
  ['虚拟电厂', '300682', '朗新集团', 1.15, 0.8],
  ['医疗器械', '300760', '迈瑞医疗', 0.96, 0.7],
  ['创新药', '600276', '恒瑞医药', 0.84, 0.6],
  ['中药', '000538', '云南白药', 0.62, 0.4],
  ['食品饮料', '600519', '贵州茅台', 0.48, 0.3],
  ['家电', '000333', '美的集团', 0.35, 0.2],
  ['电力', '600900', '长江电力', -0.18, -0.8],
  ['高速公路', '600377', '宁沪高速', -0.25, -1.1],
  ['航运港口', '601919', '中远海控', -0.42, -1.5],
  ['有色金属', '601899', '紫金矿业', -0.55, -2.1],
  ['钢铁', '600019', '宝钢股份', -0.68, -2.6],
  ['基础化工', '600309', '万华化学', -0.74, -3.1],
  ['建筑装饰', '601668', '中国建筑', -0.88, -3.5],
  ['房地产', '000002', '万科A', -1.05, -4.0],
  ['保险', '601318', '中国平安', -0.92, -4.4],
  ['证券', '600030', '中信证券', -0.64, -4.9],
  ['农林牧渔', '002714', '牧原股份', -1.18, -5.3],
  ['纺织服饰', '002563', '森马服饰', -1.32, -5.8],
  ['石油石化', '601857', '中国石油', -1.45, -6.4],
]

_extraSectorSpecs.forEach(([name, lCode, lName, lChg, flowYi], idx) => {
  const flowYuan = Math.round(flowYi * 1e8)
  const avgChg = Number((flowYi >= 0 ? 0.3 + Math.min(2.8, flowYi * 0.35) : -0.2 + Math.max(-1.6, flowYi * 0.2)).toFixed(2))
  const totalStk = 35 + (idx % 30)
  const upCnt = flowYi >= 0 ? Math.round(totalStk * 0.68) : Math.round(totalStk * 0.28)
  mockSectorFlowArray.push({
    sectorName: name,
    boardName: name,
    conceptCode: `BK${1200 + idx}`,
    boardCode: `BK${1200 + idx}`,
    avgChange: avgChg,
    changePct: avgChg,
    rank: 8 + idx,
    strength: flowYi >= 3 ? '强势' : flowYi >= 0 ? '活跃' : '偏弱',
    stockCount: totalStk,
    upCount: upCnt,
    downCount: totalStk - upCnt - 2,
    limitUpCount: flowYi >= 2 ? 2 : flowYi > 0 ? 1 : 0,
    netMoneyFlow: flowYuan,
    fiveDayFlow: Math.round(flowYuan * 2.1),
    tenDayFlow: Math.round(flowYuan * 3.6),
    leaderStock: lName,
    leaderCode: lCode,
    leaderChange: lChg,
    laggardStock: `${name}样本股`,
    laggardCode: `60${1010 + idx}`,
    laggardChange: Number((avgChg - 2.1).toFixed(2)),
    leaderStocks: [{ name: lName, code: lCode, changePct: lChg }],
    laggardStocks: [{ name: `${name}样本股`, code: `60${1010 + idx}`, changePct: Number((avgChg - 2.1).toFixed(2)) }],
  })
})

export const mockThemeConceptRealtime = mockSectorFlowArray.map((item, idx) => {
  const base = Number(item.changePct) || 0
  const fiveDay = Number((base * 2.15 + ((idx % 5) - 2) * 0.45).toFixed(2))
  const tenDay = Number((base * 3.45 + ((idx % 7) - 3) * 0.65).toFixed(2))
  return {
    ...item,
    fiveDayChange: fiveDay,
    tenDayChange: tenDay,
    netMoneyFlow: Number(((item.netMoneyFlow || 0) / 1e8).toFixed(2)),
    fiveDayFlow: Number(((item.fiveDayFlow || 0) / 1e8).toFixed(2)),
    tenDayFlow: Number(((item.tenDayFlow || 0) / 1e8).toFixed(2)),
  }
})

export function getMockBoardStocks(url = '') {
  const match = url.match(/\/hot-sectors\/([^/]+)\/stocks/)
  const boardCode = match ? match[1] : ''
  const sector = mockSectorFlowArray.find(
    s => s.sectorCode === boardCode || s.conceptCode === boardCode || s.boardCode === boardCode
  ) || mockSectorFlowArray[0]

  const stocks = []
  const seen = new Set()
  const addStock = (s, idx, fallbackIndustry) => {
    if (!s || !s.name || seen.has(s.name)) return
    seen.add(s.name)
    const chg = Number(s.changePct) || 0
    const capYi = 120 + ((idx * 47) % 380)
    stocks.push({
      name: s.name,
      code: s.code || `300${100 + idx}`,
      industry: sector.sectorName || fallbackIndustry || '概念板块',
      region: ['北京', '上海', '深圳', '杭州', '苏州'][idx % 5],
      latestPrice: Number((18.5 + ((idx * 13.7) % 95)).toFixed(2)),
      changePct: chg,
      turnoverRate: Number((2.4 + ((idx * 1.9) % 14)).toFixed(2)),
      circulatingMarketCap: capYi * 1e8,
      totalMarketCap: Math.round(capYi * 1.25) * 1e8,
    })
  }

  ;(sector.leaderStocks || []).forEach((s, i) => addStock(s, i, sector.sectorName))
  ;(sector.laggardStocks || []).forEach((s, i) => addStock(s, i + 10, sector.sectorName))

  // 补充示例成分股，确保弹窗列表饱满可排序
  const extras = [
    { name: `${sector.sectorName}核心A`, code: '300612', changePct: Number((sector.changePct + 2.4).toFixed(2)) },
    { name: `${sector.sectorName}先锋B`, code: '688318', changePct: Number((sector.changePct + 1.1).toFixed(2)) },
    { name: `${sector.sectorName}智造C`, code: '002745', changePct: Number((sector.changePct - 0.6).toFixed(2)) },
    { name: `${sector.sectorName}科技D`, code: '603290', changePct: 0.0 },
  ]
  extras.forEach((s, i) => addStock(s, i + 20, sector.sectorName))

  return { items: stocks, total: stocks.length }
}

const mockSectorFlowPrevDay = mockSectorFlowArray.map((item, idx) => ({
  sectorName: item.sectorName,
  netMoneyFlow: idx < 3 ? -Math.abs(item.netMoneyFlow) * 0.35 : -item.netMoneyFlow * 0.5,
  rank: mockSectorFlowArray.length - idx,
}))

// 4. 涨停复盘 (LeaderLimitUp) - 5 个交易日分列结构（匹配 LeaderLimitUp.vue + LimitUpCard.vue）
export const mockLeaderLimitUp = (() => {
  const dates = _genRecentWeekdays(5).reverse() // 最新交易日在最左列
  const weekNames = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  const dayStocksList = [
    [
      { rank: 1, name: '鸣志电器', tag: '5连板', code: '603728', limitTime: '09:31:20', price: '68.42', change: '+10.00%', sealAmount: '2.15亿', turnover: '9.84%', netAmount: '+3.42亿', gene: '5天5板', sectors: ['人形机器人', '减速器'] },
      { rank: 2, name: '中际旭创', tag: '3连板', code: '300308', limitTime: '09:38:12', price: '142.80', change: '+20.00%', sealAmount: '3.40亿', turnover: '7.62%', netAmount: '+6.18亿', gene: '3天3板', sectors: ['AI算力', 'CPO光模块'] },
      { rank: 3, name: '北方华创', tag: '2连板', code: '002371', limitTime: '09:45:03', price: '386.50', change: '+10.01%', sealAmount: '2.80亿', turnover: '4.35%', netAmount: '+4.95亿', gene: '4天3板', sectors: ['半导体设备', '光刻机'] },
      { rank: 4, name: '万丰奥威', tag: '首板', code: '002085', limitTime: '10:12:45', price: '19.68', change: '+10.02%', sealAmount: '1.24亿', turnover: '11.20%', netAmount: '+1.86亿', gene: '10天4板', sectors: ['低空经济', '通用航空'] },
    ],
    [
      { rank: 1, name: '鸣志电器', tag: '4连板', code: '603728', limitTime: '09:33:05', price: '62.20', change: '+10.00%', sealAmount: '1.90亿', turnover: '8.75%', netAmount: '+2.65亿', gene: '4天4板', sectors: ['人形机器人', '减速器'] },
      { rank: 2, name: '中际旭创', tag: '2连板', code: '300308', limitTime: '09:42:18', price: '119.00', change: '+20.00%', sealAmount: '2.75亿', turnover: '6.90%', netAmount: '+4.80亿', gene: '2天2板', sectors: ['AI算力', 'CPO光模块'] },
      { rank: 3, name: '绿的谐波', tag: '2连板', code: '688017', limitTime: '10:04:11', price: '108.60', change: '+20.00%', sealAmount: '1.52亿', turnover: '7.18%', netAmount: '+2.14亿', gene: '2天2板', sectors: ['人形机器人', '精密传动'] },
      { rank: 4, name: '北方华创', tag: '首板', code: '002371', limitTime: '10:21:30', price: '351.33', change: '+10.00%', sealAmount: '1.85亿', turnover: '3.92%', netAmount: '+3.10亿', gene: '3天2板', sectors: ['半导体设备', '存储芯片'] },
    ],
    [
      { rank: 1, name: '鸣志电器', tag: '3连板', code: '603728', limitTime: '09:35:40', price: '56.55', change: '+10.00%', sealAmount: '1.65亿', turnover: '7.40%', netAmount: '+2.10亿', gene: '3天3板', sectors: ['人形机器人', '减速器'] },
      { rank: 2, name: '润和软件', tag: '2连板', code: '300339', limitTime: '09:51:22', price: '58.32', change: '+20.00%', sealAmount: '2.10亿', turnover: '13.60%', netAmount: '+3.25亿', gene: '5天3板', sectors: ['华为鸿蒙', '信创软件'] },
      { rank: 3, name: '中际旭创', tag: '首板', code: '300308', limitTime: '10:08:47', price: '99.17', change: '+20.00%', sealAmount: '1.95亿', turnover: '5.84%', netAmount: '+3.62亿', gene: '首板', sectors: ['AI算力', 'CPO光模块'] },
      { rank: 4, name: '拓荆科技', tag: '首板', code: '688072', limitTime: '11:02:15', price: '184.20', change: '+20.00%', sealAmount: '1.12亿', turnover: '5.10%', netAmount: '+1.94亿', gene: '首板', sectors: ['半导体设备'] },
    ],
    [
      { rank: 1, name: '鸣志电器', tag: '2连板', code: '603728', limitTime: '09:41:10', price: '51.41', change: '+10.00%', sealAmount: '1.40亿', turnover: '6.85%', netAmount: '+1.75亿', gene: '2天2板', sectors: ['人形机器人'] },
      { rank: 2, name: '润和软件', tag: '首板', code: '300339', limitTime: '09:56:08', price: '48.60', change: '+20.00%', sealAmount: '1.78亿', turnover: '11.45%', netAmount: '+2.48亿', gene: '3天2板', sectors: ['华为鸿蒙', 'AI应用'] },
      { rank: 3, name: '宗申动力', tag: '2连板', code: '001696', limitTime: '10:15:33', price: '26.73', change: '+10.00%', sealAmount: '1.08亿', turnover: '12.30%', netAmount: '+1.56亿', gene: '4天3板', sectors: ['低空经济', '飞行汽车'] },
      { rank: 4, name: '中科曙光', tag: '首板', code: '603019', limitTime: '13:42:19', price: '71.94', change: '+10.00%', sealAmount: '1.62亿', turnover: '6.22%', netAmount: '+2.90亿', gene: '首板', sectors: ['AI算力', '液冷服务器'] },
    ],
    [
      { rank: 1, name: '鸣志电器', tag: '首板', code: '603728', limitTime: '09:49:25', price: '46.74', change: '+10.01%', sealAmount: '1.22亿', turnover: '5.90%', netAmount: '+1.42亿', gene: '首板', sectors: ['人形机器人'] },
      { rank: 2, name: '宗申动力', tag: '首板', code: '001696', limitTime: '10:03:50', price: '24.30', change: '+10.00%', sealAmount: '0.96亿', turnover: '10.15%', netAmount: '+1.18亿', gene: '首板', sectors: ['低空经济'] },
      { rank: 3, name: '新易盛', tag: '首板', code: '300502', limitTime: '10:28:14', price: '114.60', change: '+20.00%', sealAmount: '1.58亿', turnover: '6.48%', netAmount: '+2.74亿', gene: '首板', sectors: ['AI算力', 'CPO光模块'] },
      { rank: 4, name: '长电科技', tag: '首板', code: '600584', limitTime: '14:11:06', price: '42.35', change: '+10.00%', sealAmount: '1.31亿', turnover: '5.72%', netAmount: '+2.05亿', gene: '首板', sectors: ['先进封装', '半导体'] },
    ],
  ]

  return dates.map((date, idx) => {
    const dayOfWeek = weekNames[new Date(`${date}T00:00:00`).getDay()]
    return {
      date,
      dayOfWeek,
      isLatest: idx === 0,
      total: 68 - idx * 5,
      stocks: dayStocksList[idx] || [],
    }
  })
})()

// 5. 游资动向 (CapitalHotMoneyDirection)
export const mockHotMoneyDirectionStats = (() => {
  const dates = _genRecentWeekdays(5)
  return [
    { title: '统计天数', value: '5 天', desc: `${dates[0]} ~ ${dates[dates.length - 1]}` },
    { title: '涉及板块', value: '10 个', desc: '统计周期内活跃板块' },
    { title: '参与游资', value: '42 家', desc: '近5日活跃游资席位' },
    { title: '总净额', value: '+32.68 亿', desc: '游资净买卖合计(亿)' },
  ]
})()

export const mockHotMoneyDirection = [
  { sectorName: 'AI算力', buyCount: 14, sellCount: 4, totalCount: 16, netBuyCount: 10, netFlowRatio: '56.4%', netAmount: 64520 },
  { sectorName: '半导体设备', buyCount: 11, sellCount: 3, totalCount: 13, netBuyCount: 8, netFlowRatio: '48.2%', netAmount: 41280 },
  { sectorName: '人形机器人', buyCount: 10, sellCount: 4, totalCount: 12, netBuyCount: 6, netFlowRatio: '42.6%', netAmount: 28540 },
  { sectorName: '华为鸿蒙', buyCount: 9, sellCount: 3, totalCount: 11, netBuyCount: 6, netFlowRatio: '39.8%', netAmount: 23410 },
  { sectorName: '低空经济', buyCount: 8, sellCount: 4, totalCount: 10, netBuyCount: 4, netFlowRatio: '31.5%', netAmount: 18920 },
  { sectorName: '光模块CPO', buyCount: 7, sellCount: 2, totalCount: 8, netBuyCount: 5, netFlowRatio: '52.1%', netAmount: 16850 },
  { sectorName: '消费电子', buyCount: 6, sellCount: 3, totalCount: 8, netBuyCount: 3, netFlowRatio: '27.4%', netAmount: 11460 },
  { sectorName: '先进封装', buyCount: 6, sellCount: 4, totalCount: 9, netBuyCount: 2, netFlowRatio: '18.9%', netAmount: 8730 },
  { sectorName: '医药生物', buyCount: 3, sellCount: 6, totalCount: 8, netBuyCount: -3, netFlowRatio: '-22.6%', netAmount: -6840 },
  { sectorName: '煤炭开采', buyCount: 2, sellCount: 5, totalCount: 6, netBuyCount: -3, netFlowRatio: '-29.4%', netAmount: -9120 },
]

export const mockHotMoneyDirectionDetail = {
  summary: {
    hotMoneyCount: 16,
    stockCount: 11,
    totalBuy: 89240,
    totalSell: 24720,
    netAmount: 64520,
    buyRatio: '78.3%',
    sellRatio: '21.7%',
  },
  list: [
    { hotMoneyName: '南京太平南路', buyAmount: 24580, sellAmount: 1820, netAmount: 22760, stockCount: 3 },
    { hotMoneyName: '宁波桑田路', buyAmount: 18420, sellAmount: 2150, netAmount: 16270, stockCount: 2 },
    { hotMoneyName: '北京呼家楼', buyAmount: 15640, sellAmount: 3420, netAmount: 12220, stockCount: 2 },
    { hotMoneyName: '方新侠', buyAmount: 12350, sellAmount: 2890, netAmount: 9460, stockCount: 2 },
    { hotMoneyName: '上海溧阳路', buyAmount: 9850, sellAmount: 4120, netAmount: 5730, stockCount: 1 },
    { hotMoneyName: '炒股养家', buyAmount: 8400, sellAmount: 10320, netAmount: -1920, stockCount: 1 },
  ],
}

// 6. 龙虎榜 (DragonTigerList)
export const mockDragonTigerStats = {
  totalRecords: 38,
  totalNetBuy: '+19.36亿元',
  avgNetBuy: '+0.51亿元',
  maxNetBuy: '+4.82亿元',
  minNetBuy: '-1.45亿元',
}

export const mockDragonTigerList = [
  {
    id: 1,
    stockCode: '300308',
    stockName: '中际旭创',
    buy_seats: JSON.stringify(['深股通专用', '机构专用', '国泰君安南京太平南路']),
    sell_seats: JSON.stringify(['机构专用', '东方财富拉萨团结路']),
    buyAmount: '4.82亿',
    max_buy_amount: 325000000,
  },
  {
    id: 2,
    stockCode: '002371',
    stockName: '北方华创',
    buy_seats: JSON.stringify(['机构专用', '中信建投北京呼家楼', '深股通专用']),
    sell_seats: JSON.stringify(['中信证券上海分公司', '机构专用']),
    buyAmount: '3.15亿',
    max_buy_amount: 218000000,
  },
  {
    id: 3,
    stockCode: '603728',
    stockName: '鸣志电器',
    buy_seats: JSON.stringify(['华泰证券上海武定路', '国盛证券宁波桑田路']),
    sell_seats: JSON.stringify(['华鑫证券成都交子大道', '拉萨东环路第二']),
    buyAmount: '1.94亿',
    max_buy_amount: 142000000,
  },
  {
    id: 4,
    stockCode: '300339',
    stockName: '润和软件',
    buy_seats: JSON.stringify(['中信证券西安朱雀大街', '深股通专用']),
    sell_seats: JSON.stringify(['东方财富拉萨团结路', '华泰证券总部']),
    buyAmount: '1.68亿',
    max_buy_amount: 116000000,
  },
  {
    id: 5,
    stockCode: '002085',
    stockName: '万丰奥威',
    buy_seats: JSON.stringify(['广发证券深圳民田路', '机构专用']),
    sell_seats: JSON.stringify(['国泰君安上海江苏路', '拉萨东环路第一']),
    buyAmount: '1.25亿',
    max_buy_amount: 98000000,
  },
  {
    id: 6,
    stockCode: '688017',
    stockName: '绿的谐波',
    buy_seats: JSON.stringify(['沪股通专用', '机构专用']),
    sell_seats: JSON.stringify(['招商证券北京车公庄西路']),
    buyAmount: '0.96亿',
    max_buy_amount: 74000000,
  },
  {
    id: 7,
    stockCode: '300502',
    stockName: '新易盛',
    buy_seats: JSON.stringify(['深股通专用', '兴业证券陕西分公司']),
    sell_seats: JSON.stringify(['机构专用', '中金公司上海分公司']),
    buyAmount: '-0.62亿',
    max_buy_amount: 68000000,
  },
  {
    id: 8,
    stockCode: '600584',
    stockName: '长电科技',
    buy_seats: JSON.stringify(['沪股通专用', '中信证券北京总部']),
    sell_seats: JSON.stringify(['机构专用', '海通证券上海建国西路']),
    buyAmount: '-1.45亿',
    max_buy_amount: 54000000,
  },
]

// 7. 当日热点 (HotDayExpectation)
export const mockHotDayExpectation = [
  {
    summary: '北美云厂商上调明年 AI 资本开支指引，800G/1.6T 光模块及高速铜连接订单能见度延伸至明年下半年。',
    fullContent: '北美云厂商上调明年 AI 资本开支指引，800G/1.6T 光模块及高速铜连接订单能见度延伸至明年下半年，算力硬件核心容量股放量突破，重点关注前排一进二及趋势回踩承接。',
    eventDate: _todayStr(),
    relatedTheme: 'AI算力、CPO光模块',
  },
  {
    summary: '国内晶圆厂扩产招标提速，刻蚀、薄膜沉积及先进封装设备国产化率持续突破新高。',
    fullContent: '国内晶圆厂扩产招标提速，刻蚀、薄膜沉积及先进封装设备国产化率持续突破新高，板块成交额温和放大，关注设备龙头与零部件补涨机会。',
    eventDate: _todayStr(),
    relatedTheme: '半导体设备、先进封装',
  },
  {
    summary: '头部厂商人形机器人量产节奏临近，空心杯电机、行星滚柱丝杠等核心执行器环节迎来定点催化。',
    fullContent: '头部厂商人形机器人量产节奏临近，空心杯电机、行星滚柱丝杠等核心执行器环节迎来定点催化，高标连板空间打开，留意低位核心零部件扩散。',
    eventDate: _todayStr(),
    relatedTheme: '人形机器人、减速器',
  },
  {
    summary: '多地发布低空经济基础设施建设三年行动方案，eVTOL 适航审定与低空智联网招标密集落地。',
    fullContent: '多地发布低空经济基础设施建设三年行动方案，eVTOL 适航审定与低空智联网招标密集落地，板块回踩均线后具备二次脉冲预期。',
    eventDate: _todayStr(),
    relatedTheme: '低空经济、通用航空',
  },
  {
    summary: '原生鸿蒙生态应用加速上架，政企信创及行业终端适配需求带动基础软件景气度回升。',
    fullContent: '原生鸿蒙生态应用加速上架，政企信创及行业终端适配需求带动基础软件景气度回升，关注具备渠道与行业卡位的核心软件标的。',
    eventDate: _todayStr(),
    relatedTheme: '华为鸿蒙、信创软件',
  },
]

export const mockNewsLimitStocks = {
  list: [
    { code: '300308', name: '中际旭创', boardCount: 3, theme: 'AI算力', changePct: 20.0, reason: '800G/1.6T 光模块出货超预期' },
    { code: '002371', name: '北方华创', boardCount: 2, theme: '半导体设备', changePct: 10.01, reason: '刻蚀机与薄膜沉积设备放量' },
    { code: '603728', name: '鸣志电器', boardCount: 4, theme: '人形机器人', changePct: 10.0, reason: '空心杯电机获头部客户验证' },
  ],
  groups: [
    {
      id: 'limit-ai',
      name: 'AI算力',
      netMoneyFlow: 3850000000,
      turnover: 18600000000,
      stocks: [
        { date: _todayStr(), code: '300308', name: '中际旭创', latestPrice: 142.8, changePct: 20.0, turnover: '7.62%', amount: 6420000000, boardCount: 3, firstTime: '09:38:12' },
        { date: _todayStr(), code: '300502', name: '新易盛', latestPrice: 114.6, changePct: 12.45, turnover: '6.48%', amount: 4180000000, boardCount: 1, firstTime: '10:05:40' },
        { date: _todayStr(), code: '603019', name: '中科曙光', latestPrice: 71.94, changePct: 10.0, turnover: '6.22%', amount: 3560000000, boardCount: 1, firstTime: '13:42:19' },
      ],
    },
    {
      id: 'limit-semi',
      name: '半导体设备',
      netMoneyFlow: 2740000000,
      turnover: 12400000000,
      stocks: [
        { date: _todayStr(), code: '002371', name: '北方华创', latestPrice: 386.5, changePct: 10.01, turnover: '4.35%', amount: 4850000000, boardCount: 2, firstTime: '09:45:03' },
        { date: _todayStr(), code: '688072', name: '拓荆科技', latestPrice: 184.2, changePct: 8.64, turnover: '5.10%', amount: 2140000000, boardCount: 1, firstTime: '11:02:15' },
      ],
    },
    {
      id: 'limit-robot',
      name: '人形机器人',
      netMoneyFlow: 1920000000,
      turnover: 9800000000,
      stocks: [
        { date: _todayStr(), code: '603728', name: '鸣志电器', latestPrice: 68.42, changePct: 10.0, turnover: '9.84%', amount: 2890000000, boardCount: 5, firstTime: '09:31:20' },
        { date: _todayStr(), code: '688017', name: '绿的谐波', latestPrice: 108.6, changePct: 11.2, turnover: '7.18%', amount: 1960000000, boardCount: 2, firstTime: '10:04:11' },
      ],
    },
    {
      id: 'limit-lowalt',
      name: '低空经济',
      netMoneyFlow: 980000000,
      turnover: 6400000000,
      stocks: [
        { date: _todayStr(), code: '002085', name: '万丰奥威', latestPrice: 19.68, changePct: 10.02, turnover: '11.20%', amount: 3120000000, boardCount: 1, firstTime: '10:12:45' },
      ],
    },
  ],
  total: 8,
}

// 8. 人气榜 Top 100 (PopularityRank - 同花顺 & 东方财富)
export const mockPopularityAll = (() => {
  const seeds = [
    { code: '603728', name: '鸣志电器', price: 68.42, changePct: 10.0, status: '5连板', concept: '人形机器人,减速器,电机' },
    { code: '300308', name: '中际旭创', price: 142.8, changePct: 20.0, status: '3连板', concept: 'AI算力,CPO光模块,英伟达概念' },
    { code: '002371', name: '北方华创', price: 386.5, changePct: 10.01, status: '2连板', concept: '半导体设备,光刻机,芯片概念' },
    { code: '300339', name: '润和软件', price: 58.32, changePct: 12.45, status: '', concept: '华为鸿蒙,信创软件,AI应用' },
    { code: '002085', name: '万丰奥威', price: 19.68, changePct: 10.02, status: '涨停', concept: '低空经济,通用航空,飞行汽车' },
    { code: '688017', name: '绿的谐波', price: 108.6, changePct: 11.2, status: '', concept: '人形机器人,精密传动' },
    { code: '300502', name: '新易盛', price: 114.6, changePct: 9.48, status: '', concept: 'AI算力,CPO光模块' },
    { code: '603019', name: '中科曙光', price: 71.94, changePct: 10.0, status: '涨停', concept: 'AI算力,液冷服务器,东数西算' },
    { code: '688072', name: '拓荆科技', price: 184.2, changePct: 8.64, status: '', concept: '半导体设备,先进封装' },
    { code: '001696', name: '宗申动力', price: 26.73, changePct: 7.35, status: '', concept: '低空经济,无人机' },
    { code: '600584', name: '长电科技', price: 42.35, changePct: 6.18, status: '', concept: '先进封装,半导体' },
    { code: '300418', name: '昆仑万维', price: 46.9, changePct: -2.14, status: '', concept: 'AIGC,AI应用,大模型' },
    { code: '002230', name: '科大讯飞', price: 52.4, changePct: 3.85, status: '', concept: '人工智能,大模型,教育信息化' },
    { code: '601138', name: '工业富联', price: 25.86, changePct: 4.92, status: '', concept: 'AI服务器,算力硬件' },
    { code: '300059', name: '东方财富', price: 24.15, changePct: -1.25, status: '', concept: '互联网金融,券商概念' },
    { code: '600036', name: '招商银行', price: 37.82, changePct: -0.68, status: '', concept: '银行,高股息' },
  ]
  const themes = ['AI算力,算力租赁', '半导体设备,国产芯片', '人形机器人,工业母机', '低空经济,通航装备', '华为鸿蒙,数据要素', '消费电子,AI手机', '新能源车,固态电池']

  const buildTop100 = (offset) =>
    Array.from({ length: 100 }, (_, idx) => {
      const seed = seeds[(idx + offset) % seeds.length]
      if (idx < seeds.length) {
        return {
          rank: idx + 1,
          code: seed.code,
          name: seed.name,
          price: seed.price,
          changePct: seed.changePct,
          changeAmount: Number(((seed.price * seed.changePct) / 100).toFixed(2)),
          status: idx < 8 ? seed.status : '',
          concept: seed.concept,
        }
      }
      const codeNum = 600100 + idx * 7 + offset * 3
      const pct = Number((Math.sin((idx + offset) * 0.65) * 7.8 + 1.2).toFixed(2))
      const price = Number((12.5 + ((idx * 17 + offset * 11) % 68) + (idx % 9) * 0.13).toFixed(2))
      return {
        rank: idx + 1,
        code: String(codeNum).padStart(6, '0'),
        name: `${seed.name.slice(0, 2)}${['科技', '智能', '电子', '精密', '股份', '新材'][idx % 6]}`,
        price,
        changePct: pct,
        changeAmount: Number(((price * pct) / 100).toFixed(2)),
        status: pct >= 9.9 ? '涨停' : '',
        concept: themes[(idx + offset) % themes.length],
      }
    })

  const tonghuashun = buildTop100(0)
  const eastmoney = buildTop100(2)
  const all = [...tonghuashun, ...eastmoney]
  return {
    tonghuashun,
    eastmoney,
    totalUp: all.filter((s) => s.changePct > 0).length,
    totalDown: all.filter((s) => s.changePct < 0).length,
    updateTime: '示例行情 15:00:00',
  }
})()

// 9. Dashboard 系统总览各卡片 Mock
const _genRecentDates = (count) => {
  const out = []
  const d = new Date()
  while (out.length < count) {
    const day = d.getDay()
    if (day !== 0 && day !== 6) {
      out.unshift(d.toISOString().split('T')[0])
    }
    d.setDate(d.getDate() - 1)
  }
  return out
}

const mockVolumeData = {
  volumeData: { totalVolume: 14820, volumeChange: 1240, volumeChangePct: 9.13 },
  fundsData: { northNet: 48.6, mainNet: 126.4 },
  trendData: _genRecentDates(20).map((date, idx) => ({
    date,
    totalVolume: Math.round(12100 + idx * 135 + Math.sin(idx * 0.7) * 420),
    northNet: Number((12 + Math.sin(idx * 0.8) * 32).toFixed(1)),
  })),
}

const mockDistributionData = {
  limitDown: 6,
  down5ToLimit: 32,
  down1To5: 420,
  down0To1: 710,
  flat: 142,
  up0To1: 1680,
  up1To5: 1540,
  up5ToLimit: 495,
  limitUp: 78,
  totalUp: 3793,
  totalDown: 1168,
  totalFlat: 142,
  upRatio: 74.3,
  downRatio: 22.9,
}

const mockSentimentMarket = {
  sentimentScore: 74,
  yesterdayAvgChange: 2.35,
  maxContinuousBoard: 5,
  limitUpCount: 78,
  limitDownCount: 6,
  continuousBoardRate: 36.4,
  bombRate: 18.2,
  yesterdayUpCount: 62,
  yesterdayDownCount: 11,
}

const mockLimitBoardData = {
  bombRate: 18.2,
  sealAmount: 142.6,
  maxBoardStock: '鸣志电器',
  maxBoardCount: 5,
  oneBoard: 52,
  twoBoard: 15,
  threeBoard: 7,
  highBoard: 4,
  oneBoardRate: 34.0,
  twoBoardRate: 46.7,
  threeBoardRate: 57.1,
}

const mockLimitBoardEffect = {
  successRate: 81.8,
  profitRate: 3.42,
  comprehensiveScore: 82,
  nonYiziCount: 64,
  distDown10: 2,
  distDown8: 3,
  distDown6: 4,
  distDown4: 6,
  distDown2: 9,
  distFlat: 5,
  distUp2: 11,
  distUp4: 13,
  distUp6: 12,
  distUp8: 10,
  distUp10: 15,
}

const mockCoreLeaderAnalysis = {
  leaders: [
    { rank: 1, code: '603728', name: '鸣志电器', boardCount: 5, changePct: 10.0, turnover: 34.8, theme: '人形机器人', label: '空间总龙头', leaderType: 'space', titleStats: '5天5板', isNewHigh: true },
    { rank: 2, code: '300308', name: '中际旭创', boardCount: 3, changePct: 20.0, turnover: 98.5, theme: 'AI算力', label: '容量中军', leaderType: 'capacity', titleStats: '3天3板', isNewHigh: true },
    { rank: 3, code: '002371', name: '北方华创', boardCount: 2, changePct: 10.01, turnover: 56.2, theme: '半导体设备', label: '产业先锋', leaderType: 'sector', titleStats: '2天2板', isNewHigh: false },
    { rank: 4, code: '002085', name: '万丰奥威', boardCount: 2, changePct: 10.02, turnover: 41.6, theme: '低空经济', label: '题材核心', leaderType: 'sector', titleStats: '4天3板', isNewHigh: false },
    { rank: 5, code: '300339', name: '润和软件', boardCount: 1, changePct: 20.0, turnover: 67.4, theme: '华为鸿蒙', label: '情绪标杆', leaderType: 'sentiment', titleStats: '首板反包', isNewHigh: false },
  ],
  review: '市场主线清晰，科技成长与算力硬件形成正反馈。',
  updateTime: '15:00:00',
}

const mockEchelonMatrix = {
  rows: [
    { level: '5板及以上', count: 4, stocks: [{ code: '603728', name: '鸣志电器' }] },
    { level: '3-4板', count: 7, stocks: [{ code: '300308', name: '中际旭创' }] },
    { level: '2板', count: 15, stocks: [{ code: '002371', name: '北方华创' }] },
    { level: '首板', count: 52, stocks: [{ code: '002085', name: '万丰奥威' }] },
  ],
}

// 9.1 概念板块资金分时流向 (SectorIntradayFlow) - 10 条完整趋势曲线
const _genSectorIntradayFlowMock = () => {
  const times = []
  for (let i = 0; i <= 24; i++) {
    const m = 9 * 60 + 30 + i * 5
    times.push(`${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`)
  }
  for (let i = 1; i <= 24; i++) {
    const m = 13 * 60 + i * 5
    times.push(`${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`)
  }

  const specs = [
    { name: 'AI算力', end: 38.5, phase: 0.2 },
    { name: '半导体设备', end: 27.4, phase: 0.7 },
    { name: '人形机器人', end: 19.2, phase: 1.1 },
    { name: '华为鸿蒙', end: 14.6, phase: 1.6 },
    { name: '低空经济', end: 9.8, phase: 2.0 },
    { name: '光模块CPO', end: 7.3, phase: 2.4 },
    { name: '消费电子', end: 4.5, phase: 2.9 },
    { name: '医药生物', end: -3.6, phase: 0.5 },
    { name: '煤炭开采', end: -7.2, phase: 1.3 },
    { name: '银行', end: -11.5, phase: 1.9 },
  ]

  const n = times.length - 1
  const series = specs.map((sp, sIdx) => ({
    name: sp.name,
    data: times.map((_, idx) => {
      const progress = idx / n
      const wave = Math.sin(idx * 0.32 + sp.phase) * (Math.abs(sp.end) * 0.14) * Math.sin(progress * Math.PI)
      const val = sp.end * Math.pow(progress, 0.85) + wave + (sIdx % 2 === 0 ? 0.3 : -0.2) * progress
      return Number(val.toFixed(2))
    }),
  }))

  const latest_ranking = [...mockSectorFlowArray]
    .sort((a, b) => b.netMoneyFlow - a.netMoneyFlow)
    .slice(0, 50)
    .map(item => ({
      sector_name: item.sectorName,
      sector_code: item.conceptCode,
      change_pct: item.avgChange,
      net_amount: Number((item.netMoneyFlow / 1e8).toFixed(2)),
      leader_stock: item.leaderStock || '--',
    }))

  return { times, series, latest_ranking }
}
export const mockSectorIntradayFlow = _genSectorIntradayFlowMock()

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

export function getMockDataForUrl(url = '') {
  if (url.includes('/api/v1/news/ai-overview')) return mockNewsAnalysis
  if (url.includes('/api/v1/sentiment/cycle')) return mockSentimentCycle
  if (url.includes('/api/v1/sentiment/timeseries')) return mockSentimentCycle
  if (url.includes('/api/v1/sentiment/')) return mockSentimentMarket
  if (url.includes('/api/v1/distribution/')) return mockDistributionData
  if (url.includes('/api/v1/volume/')) return mockVolumeData
  if (url.includes('/api/v1/intraday/000001')) return _makeIndexMock('000001', '上证指数', 3645.6, 0.92)
  if (url.includes('/api/v1/intraday/399001')) return _makeIndexMock('399001', '深证成指', 10950.1, 1.38)
  if (url.includes('/api/v1/intraday/399006')) return _makeIndexMock('399006', '创业板指', 2440.7, 1.85)
  if (url.includes('/api/v1/intraday/000688') || url.includes('/api/v1/intraday/')) return _makeIndexMock('000688', '科创综指', 1383.6, 1.62)
  if (url.includes('/api/v1/limit-board/echelon') || url.includes('/api/v1/leader-echelon/')) return mockEchelonMatrix
  if (url.includes('/api/v1/limit-board/effect')) return mockLimitBoardEffect
  if (url.includes('/api/v1/limit-board/')) return mockLimitBoardData
  if (url.includes('/api/v1/core-leader/analysis')) return mockCoreLeaderAnalysis
  if (url.includes('/api/v1/core-leader/history') || url.includes('/api/v1/leader-limit-up')) return mockLeaderLimitUp
  if (url.includes('/api/v1/hot-sectors/realtime')) return { items: mockThemeConceptRealtime, total: mockThemeConceptRealtime.length }
  if (url.includes('/api/v1/hot-sectors/dates')) return [_todayStr(), '2026-12-03']
  if (url.includes('/api/v1/hot-sectors/trend')) return { [_todayStr()]: mockSectorFlowArray, '2026-12-03': mockSectorFlowPrevDay }
  if (url.includes('/api/v1/hot-sectors/') && url.includes('/stocks')) return getMockBoardStocks(url)
  if (url.includes('/api/v1/hot-sectors/')) return mockSectorFlowArray
  if (url.includes('/api/v1/capital/sector-intraday-flow')) return mockSectorIntradayFlow
  if (url.includes('/api/v1/capital/hot-money-direction-stats')) return mockHotMoneyDirectionStats
  if (url.includes('/api/v1/capital/hot-money-direction-sectors')) return mockHotMoneyDirection
  if (url.includes('/api/v1/capital/hot-money-direction-sector-detail')) return mockHotMoneyDirectionDetail
  if (url.includes('hot-money')) return { items: mockHotMoneyDirection, list: mockHotMoneyDirection }
  if (url.includes('/api/v1/lhb/stats')) return mockDragonTigerStats
  if (url.includes('/api/v1/lhb/list')) return { items: mockDragonTigerList, list: mockDragonTigerList, total: mockDragonTigerList.length }
  if (url.includes('/api/v1/news/expected-hotspots')) return mockHotDayExpectation
  if (url.includes('/api/v1/news/intel/limit-stocks')) return mockNewsLimitStocks
  if (url.includes('/api/v1/popularity/all')) return mockPopularityAll
  if (url.includes('avg-price-kline') || url.includes('/api/v1/sh-index/kline/')) return mockAvgPriceKline
  return null
}
