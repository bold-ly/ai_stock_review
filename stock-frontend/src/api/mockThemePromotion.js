export const MOCK_DATA = {
  // ... existing mock data structure as base
  marketSentiment: {
    value: 31.25,
    text: '偏冷',
    limitUpCount: 88,
    limitDownCount: 0,
    brokenRate: '60%',
    height: '2板'
  },
  todayHot: [
    { title: '人形机器人', desc: '特斯拉二代Optimus初步定型，马斯克给供应链定下量产红线' },
    { title: '商业航天', desc: '长征十号乙火箭有望7月10日首飞 将验证全球首创海上回收技术' },
    { title: '碳中和', desc: '国家发展改革委：《“十五五”碳达峰行动方案》部署5方面重点任务' }
  ],
  themeRanking: [
    { rank: 1, name: '航天', score: 59, details: '涨停22家，龙头2板，热度4天。长征十号乙运载火箭成功实现一子级可控回收，无' },
    { rank: 2, name: '医药', score: 46, details: '涨停11家，龙头2板，热度3天。“医保+商保”双目录谈判进入实质性阶段；药监局就优化细胞与基因治疗药品审评审批征求意见' },
    { rank: 3, name: '大消费', score: 41.545, details: '涨停3家，龙头2板，热度30天。行业估值处于历史低位' },
    { rank: 4, name: '机器人', score: 40.636, details: '涨停9家，龙头2板，热度30天。证监会同意宇树科技IPO注册；马斯克发布Optimus机器人生产线参观照，英伟达Rubin成全球首个100%液冷AI计算平台' },
    { rank: 5, name: '业绩增长', score: 30.818, details: '涨停10家，龙头2板，热度9天。无' },
    { rank: 6, name: '国产芯片', score: 29.636, details: '涨停9家，龙头2板，热度30天。长鑫科技7月16日启动申购；华为制定体V2版出炉' },
    { rank: 7, name: '云计算数据中心', score: 27.291, details: '涨停6家，龙头1板，热度29天。龙头业绩超预期；扎克伯格否认Meta算力过剩' }
  ],
  currentTheme: {
    name: '航天',
    limitUpCount: 22,
    leaderHeight: '2板',
    leaderSeal: '-',
    sectorChange: '+3.3%',
    leaderInfo: { name: '星网宇达', role: '龙头', height: '2板', time: '09:53:18', seal: '—', turnover: '10.2%', bigOrder: '+3357万' },
    mainInfo: { name: '中航机载', role: '中军', change: '+2.8%', flow: '+3907万', turnover: '1.6%' },
    coreInfo: { name: '海兰信', role: '核心', d5: '+28.8%', d10: '+34.0%', d20: '+58.9%', limitUpStr: '1/1/1 (5/10/20日)', turnover: '18.6%' }
  },
  distribution: [
    { name: '航天', x: 22, y: 2, score: 59, isCurrent: true },
    { name: '医药', x: 11, y: 2, score: 46, isCurrent: false },
    { name: '大消费', x: 3, y: 2, score: 41.545, isCurrent: false },
    { name: '机器人', x: 9, y: 2, score: 40.636, isCurrent: false },
    { name: '业绩增长', x: 10, y: 2, score: 30.818, isCurrent: false },
    { name: '国产芯片', x: 9, y: 2, score: 29.636, isCurrent: false },
    { name: '人工智能', x: 6, y: 1, score: 25, isCurrent: false },
    { name: '无人驾驶', x: 5, y: 1, score: 20, isCurrent: false }
  ],
  timeline: [
    { name: '星网宇达', time: '09:53:18', color: '#ff7f50' },
    { name: '贵绳股份', time: '10:03:27', color: '#ffb90f' },
    { name: '巨力索具', time: '10:34:24', color: '#90a4ae' },
    { name: '华菱线缆', time: '13:00:00', color: '#1e90ff' },
    { name: '神剑股份', time: '13:00:00', color: '#1e90ff' },
    { name: '航天工程', time: '13:00:02', color: '#1e90ff' },
    { name: '佳缘科技', time: '13:00:18', color: '#1e90ff' },
    { name: '海兰信', time: '13:00:21', color: '#1e90ff' },
    { name: '航天动力', time: '13:00:26', color: '#1e90ff' },
    { name: '中国卫星', time: '13:00:29', color: '#1e90ff' },
    { name: '九丰能源', time: '13:00:36', color: '#1e90ff' }
  ],
  echelon: [
    { code: '600992', name: '贵绳股份', height: '2板', time: '10:03:27', breakCount: '—', role: '前排', seal: '—', turnover: '7.0%', bigOrder: '+2094万', auc: '13.0' },
    { code: '002829', name: '星网宇达', height: '2板', time: '09:53:18', breakCount: '—', role: '龙头', seal: '—', turnover: '10.2%', bigOrder: '+3357万', auc: '11.2' },
    { code: '300065', name: '海兰信', height: '1板', time: '13:00:21', breakCount: '—', role: '核心,补涨', seal: '—', turnover: '18.6%', bigOrder: '+116908万', auc: '0.4' },
    { code: '600343', name: '航天动力', height: '1板', time: '13:00:26', breakCount: '—', role: '补涨', seal: '—', turnover: '6.5%', bigOrder: '+21143万', auc: '0.3' },
    { code: '000547', name: '航天发展', height: '1板', time: '13:01:06', breakCount: '8次', role: '补涨', seal: '—', turnover: '8.3%', bigOrder: '+62177万', auc: '0.4' },
    { code: '603698', name: '航天工程', height: '1板', time: '13:00:02', breakCount: '—', role: '补涨', seal: '—', turnover: '6.4%', bigOrder: '+36647万', auc: '0.7' },
    { code: '688523', name: '航天环宇', height: '1板', time: '13:12:12', breakCount: '22次', role: '补涨', seal: '—', turnover: '0.0%', bigOrder: '+9640万', auc: '0.4' },
    { code: '000901', name: '航天科技', height: '1板', time: '13:01:18', breakCount: '18次', role: '补涨', seal: '—', turnover: '7.7%', bigOrder: '+17435万', auc: '0.4' }
  ],
  radar: {
    indicator: [
      { name: '情绪环境', max: 100 },
      { name: '题材强度', max: 100 },
      { name: '个股强度', max: 100 },
      { name: '技术位置', max: 100 },
      { name: '竞价质量', max: 100 },
      { name: '封单健康度', max: 100 }
    ],
    data: [31.25, 59, 83.3, 15, 100, 66.6] // 星网宇达
  },
  metrics: [
    { label: '集合竞价量比', value: '11.8%', type: 'normal' },
    { label: '封单/流通市值', value: '2.13%', type: 'normal' },
    { label: '实际换手率', value: '10.2%', type: 'normal' },
    { label: '特大单净流入', value: '+3357万', type: 'danger' },
    { label: '封单留存', value: '+5.6%', type: 'success' },
    { label: '均线排列', value: '震荡', type: 'warning' },
    { label: '突破压力位', value: '否', type: 'error' },
    { label: '成交量阶梯放大', value: '否', type: 'error' }
  ],
  score: {
    stockName: '星网宇达',
    role: '龙头 · 2板',
    total: 50.563,
    environment: { value: 7.813, max: 25 },
    theme: { value: 14.75, max: 25 },
    stock: { value: 25, max: 30 },
    technical: { value: 3, max: 20 },
    auction: { value: 15, max: 15 },
    seal: { value: 10, max: 15 },
    conclusion: '综合评分偏低 (50.563 分) · 承接偏弱 · 未突破关键压力'
  },
  comparison: [
    { name: '星网宇达', score: 50.563 },
    { name: '贵绳股份', score: 47.563 },
    { name: '巨力索具', score: 43.063 },
    { name: '华菱线缆', score: 36.063 },
    { name: '神剑股份', score: 28.063 },
    { name: '航天工...', score: 35.063 }
  ],
  suggestion: {
    title: '综合评分偏低 · 承接偏弱',
    lines: [
      '· 题材地位: 「航天」龙头，2连板，首封 09:53:18',
      '  - 封单数据暂无',
      '  - 换手 10.2%，处于理想区间',
      '  - 封单/流通市值 2.13%',
      '  - 集合竞价量比 11.8%，竞价偏强',
      '  - 特大单净流入 +3357 万',
      '  - 均线状态: 震荡',
      '⚠️ 市场背景: 全市场偏冷 (情绪指数 31)',
      '⚠️ 风险提示：量价或位置结构偏弱，留意后排跟风波动风险 (未突破关键压力)'
    ]
  }
}

export function getMockDataByTheme(themeName) {
  const data = JSON.parse(JSON.stringify(MOCK_DATA))
  
  if (themeName && themeName !== '航天') {
    // Generate dynamic mock based on themeName
    const themeRankInfo = data.themeRanking.find(t => t.name === themeName) || { score: 30, details: '涨停5家' }
    const isMedicine = themeName === '医药'
    
    // update currentTheme
    data.currentTheme.name = themeName
    data.currentTheme.limitUpCount = isMedicine ? 11 : 5
    data.currentTheme.leaderInfo.name = isMedicine ? '普洛药业' : '三峡新材'
    data.currentTheme.leaderInfo.height = isMedicine ? '2板' : '1板'
    data.currentTheme.sectorChange = isMedicine ? '+2.1%' : '+1.5%'
    
    // update distribution highlights
    data.distribution.forEach(d => {
      d.isCurrent = d.name === themeName
    })
    
    // update timeline
    data.timeline = [
      { name: data.currentTheme.leaderInfo.name, time: '09:30:41', color: '#ff7f50' },
      { name: isMedicine ? '誉衡药业' : '亚玛顿', time: '09:45:12', color: '#ffb90f' },
      { name: isMedicine ? '恒瑞医药' : '三星新材', time: '10:15:30', color: '#1e90ff' }
    ]
    
    // update echelon
    data.echelon = [
      { code: '000001', name: data.currentTheme.leaderInfo.name, height: data.currentTheme.leaderInfo.height, time: '09:30:41', breakCount: '2次', role: '龙头', seal: '—', turnover: '3.9%', bigOrder: '+3782万', auc: '5.7' },
      { code: '000002', name: isMedicine ? '誉衡药业' : '亚玛顿', height: '1板', time: '09:45:12', breakCount: '—', role: '跟风', seal: '—', turnover: '5.1%', bigOrder: '+1200万', auc: '2.1' },
      { code: '000003', name: isMedicine ? '恒瑞医药' : '三星新材', height: '1板', time: '10:15:30', breakCount: '1次', role: '后排', seal: '—', turnover: '8.2%', bigOrder: '+800万', auc: '1.5' }
    ]
    
    // update score & comparison
    const baseScore = isMedicine ? 42.125 : 37.249
    data.score.stockName = data.currentTheme.leaderInfo.name
    data.score.role = '龙头 · ' + data.currentTheme.leaderInfo.height
    data.score.total = baseScore
    data.score.theme.value = 1.936
    data.score.stock.value = 19.5
    data.score.conclusion = `综合评分偏低 (${baseScore} 分) · 承接偏弱 · 开板2次、未突破关键压力`
    
    data.comparison = [
      { name: data.currentTheme.leaderInfo.name, score: baseScore },
      { name: isMedicine ? '誉衡药业' : '亚玛顿', score: baseScore - 17 },
      { name: isMedicine ? '恒瑞医药' : '三星新材', score: baseScore - 16 },
      { name: isMedicine ? '某某药业' : '华天科技', score: baseScore - 5 }
    ]
    
    // update suggestion
    data.suggestion.lines = [
      `· 题材地位: 「${themeName}」龙头，${data.currentTheme.leaderInfo.height}，首封 09:30:41`,
      '  - 封单数据暂无',
      '  - 换手 3.9% 偏低，筹码交换不足',
      '  - 当日开板2次，烂板风险需重点评估',
      '  - 集合竞价量比 5.7%，竞价偏强',
      '  - 特大单净流入 +3782 万',
      '  - 均线状态: 震荡',
      '⚠️ 风险观察: 次日竞价承接、题材整体强度偏弱、全市场偏冷 (情绪指数31)',
      '⚠️ 风险提示：量价或位置结构偏弱，留意后排跟风波动风险 (开板2次、未突破关键压力)'
    ]
  }
  
  return data
}
