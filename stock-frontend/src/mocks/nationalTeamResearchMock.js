/**
 * 国家队资金研究 V4.0 — 前端模拟数据源与规则引擎
 * 说明：所有数值、成交额、IOPV折溢价、机构持仓、事件与历史回测均为固定种子合成演示数据，
 * 仅用于前端界面和交互逻辑验证，绝不替代真实行情或官方披露。
 */

const rnd = (a, b) => {
  const x = Math.sin(a * 78.233 + b * 12.9898) * 43758.5453
  return x - Math.floor(x)
}
const round = (n, d = 4) => Number(n.toFixed(d))
const sum = (a) => a.reduce((s, n) => s + n, 0)
const avg = (a) => (a.length ? sum(a) / a.length : null)
const median = (a) => {
  if (!a.length) return null
  const s = [...a].sort((x, y) => x - y)
  const m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}
const uniq = (a) => [...new Set(a)]
const fmt = (n, d = 2) =>
  n == null || Number.isNaN(n)
    ? '—'
    : Number(n).toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d })
const sign = (n, d = 2) => (n == null || Number.isNaN(n) ? '—' : (n > 0 ? '+' : '') + fmt(n, d))

// 生成确定性交易日序列 (2026-05-04 ~ 2026-12-15 排除周末)
export const NT_DATES = []
for (
  let d = new Date('2026-05-04T00:00:00Z');
  d <= new Date('2026-12-15T00:00:00Z');
  d.setUTCDate(d.getUTCDate() + 1)
) {
  if (d.getUTCDay() % 6 !== 0) NT_DATES.push(d.toISOString().slice(0, 10))
}

export const NT_BENCHMARK = '沪深300'
export const NT_INSTS = ['中央汇金投资', '中央汇金资管', '中国证金']
export const NT_PERIODS = [
  { id: '2025H2', end: '2025-12-31', pub: '2026-03-28', label: '2025 年报' },
  { id: '2026H1', end: '2026-06-30', pub: '2026-08-28', label: '2026 半年报' },
]

export const NT_FUNDS = [
  ['510300', '沪深300ETF 华泰柏瑞', '沪深300', '权重护盘', 860, 4.1, 48],
  ['510330', '沪深300ETF 华夏', '沪深300', '权重护盘', 210, 3.9, 14],
  ['159919', '沪深300ETF 嘉实', '沪深300', '权重护盘', 170, 4.0, 11],
  ['510050', '上证50ETF 华夏', '上证50', '权重护盘', 580, 2.7, 26],
  ['588080', '科创50ETF 易方达', '科创50', '流动性托底', 460, 1.25, 22],
  ['588000', '科创50ETF 华夏', '科创50', '流动性托底', 380, 1.12, 24],
  ['510500', '中证500ETF 南方', '中证500', '流动性托底', 270, 6.0, 19],
  ['512100', '中证1000ETF 南方', '中证1000', '流动性托底', 250, 2.1, 16],
  ['159845', '中证1000ETF 华夏', '中证1000', '流动性托底', 120, 2.0, 9],
  ['159915', '创业板ETF 易方达', '创业板', '流动性托底', 390, 2.2, 28],
].map(([code, name, idx, style, base, nav, baseTurn], i) => ({
  code,
  name,
  idx,
  style,
  base,
  nav,
  baseTurn,
  i,
  series: [],
}))

export const NT_INDICES = uniq(NT_FUNDS.map((f) => f.idx))

export const NT_MARKET = {}
NT_INDICES.forEach((idx, j) => {
  let p = 100
  NT_MARKET[idx] = NT_DATES.map((_, t) => {
    let r = round((rnd(t + 5, j + 43) - 0.48) * 3.1, 3)
    if (t === NT_DATES.length - 1 && idx === '沪深300') r = -0.68
    if (t === NT_DATES.length - 1 && idx === '科创50') r = -0.42
    if (t === NT_DATES.length - 1 && idx === '上证50') r = -0.55
    p *= 1 + r / 100
    return { r, p }
  })
})

NT_FUNDS.forEach((f) => {
  let shares = f.base
  let nav = f.nav
  const rawSeries = NT_DATES.map((d, t) => {
    const prev = shares
    const ret = NT_MARKET[f.idx][t].r
    let rate = (rnd(t + 14, f.i + 1) - 0.47) * 1.45
    let isSpikeDay = false

    if (t % 29 === 17 && f.i % 3 === 0) {
      rate = 3.2 + rnd(t, f.i) * 1.1
      isSpikeDay = true
    }
    if (t >= NT_DATES.length - 3 && ['510300', '588080', '588000', '510050'].includes(f.code)) {
      rate =
        t === NT_DATES.length - 1 && f.code === '588080'
          ? 4.65
          : t === NT_DATES.length - 1 && f.code === '510300'
            ? 2.35
            : 0.42 + f.i * 0.07
      if (t === NT_DATES.length - 1 && ['510300', '588080'].includes(f.code)) isSpikeDay = true
    }
    if (t === NT_DATES.length - 1 && f.code === '588000') rate = 1.28

    shares = round(prev * (1 + rate / 100))
    nav = round(nav * (1 + ret / 100))
    const delta = round(shares - prev)
    const flow = delta * nav

    let turnMult = 0.72 + rnd(t + 91, f.i + 7) * 0.62
    let premium = (rnd(t + 33, f.i + 19) - 0.52) * 0.42
    if (isSpikeDay) {
      turnMult = 2.35 + rnd(t, f.i + 5) * 1.25
      premium = 0.24 + rnd(t + 2, f.i) * 0.38
    } else if (delta > 0 && ret < 0 && Math.abs(rate) > 0.8) {
      turnMult = 1.65 + rnd(t, f.i + 11) * 0.75
      premium = 0.14 + rnd(t + 3, f.i) * 0.22
    }
    const turnover = round(f.baseTurn * turnMult, 2)
    return {
      date: d,
      prev,
      shares,
      delta,
      rate: (delta / prev) * 100,
      nav,
      flow,
      ret,
      turnover,
      premium: round(premium, 3),
    }
  })

  f.series = rawSeries.map((x, t) => {
    const win = rawSeries.slice(Math.max(0, t - 20), t)
    const avgTurn = win.length >= 5 ? avg(win.map((w) => w.turnover)) : f.baseTurn
    return { ...x, volRatio: round(x.turnover / avgTurn, 2) }
  })
})

// 公开持仓模拟数据
export const NT_HOLDINGS_ETF = [
  ['510300', 0, 390, 420, 4.0, 4.12, 920],
  ['510300', 1, 100, 108, 4.0, 4.12, 920],
  ['588080', 0, 180, 205, 1.21, 1.27, 500],
  ['588000', 1, 145, 145, 1.1, 1.18, 410],
  ['510050', 1, 320, 307, 2.65, 2.73, 610],
  ['510500', 2, 95, 88, 5.9, 6.03, 300],
  ['512100', 0, 130, 145, 2.08, 2.15, 280],
  ['159845', 2, null, 20, 1.9, 2.02, 140],
  ['159915', 1, 60, null, 2.1, 2.23, 410],
]

export const NT_HOLDINGS_STOCK = [
  ['600036', '招商银行', '银行', 0, 3.1, 3.5, 38, 40, 206.3],
  ['601398', '工商银行', '银行', 0, 10.2, 10.8, 6.0, 6.5, 2696.1],
  ['600030', '中信证券', '非银金融', 2, 2.1, 1.8, 26, 28, 121.5],
  ['600000', '浦发银行', '银行', 1, 1.8, 1.8, 12, 13, 293.5],
  ['601628', '中国人寿', '非银金融', 0, null, 1.2, 37, 39, 208.2],
  ['600519', '贵州茅台', '消费', 2, 0.04, null, 1450, 1490, 12.56],
  ['600036', '招商银行', '银行', 1, 0.8, 0.9, 38, 40, 206.3],
  ['600900', '长江电力', '公用事业', 1, 2.0, 2.2, 26, 27, 244.7],
  ['002594', '比亚迪', '汽车', 2, 0.3, 0.35, 95, 102, 11.6],
]

function streak(f, t) {
  let n = 0
  let cur = t
  while (cur >= 0 && f.series[cur].delta > 0) {
    n += 1
    cur -= 1
  }
  return n
}

function percentile(f, t) {
  const prior = f.series.slice(Math.max(0, t - 60), t).map((x) => Math.abs(x.rate))
  return prior.length >= 20
    ? (100 * prior.filter((x) => x <= Math.abs(f.series[t].rate)).length) / prior.length
    : null
}

function calcFlow(fs, t) {
  return sum(fs.map((f) => f.series[t].flow))
}

function groupFlow(fs, ts) {
  return NT_INDICES.filter((i) => fs.some((f) => f.idx === i))
    .map((i) => ({
      name: i,
      value: round(sum(ts.map((t) => calcFlow(fs.filter((f) => f.idx === i), t))), 2),
    }))
    .sort((a, b) => b.value - a.value)
}

function signalsAt(t) {
  const a = []
  NT_FUNDS.forEach((f) => {
    const x = f.series[t]
    const p = percentile(f, t)
    const n = streak(f, t)
    const add = (type, rule, value) =>
      a.push({ id: `${f.code}-${t}-${type}`, f, t, type, rule, value, p, code: f.code, name: f.name, idx: null })
    if (Math.abs(x.rate) > 2 && p != null && p >= 95) {
      add('份额突变', '绝对份额变化率 > 2%，且近60期绝对变化历史分位 ≥ 95%', sign(x.rate) + '%')
    }
    if (x.volRatio >= 2.0 && x.premium > 0.15) {
      add('放量溢价异动', '成交额 ≥ 近20日均额 2.0 倍，且 IOPV 溢价率 > +0.15%', `${fmt(x.volRatio, 2)}x / ${sign(x.premium, 2)}%`)
    }
    if (x.ret < 0 && x.delta > 0) {
      add('逆市申购', '跟踪指数收益 < 0 且 ETF 份额增加', sign(x.delta) + ' 亿份')
    }
    if (n >= 3) {
      add('持续申购', '连续至少3个模拟交易日份额增加', n + ' 日')
    }
  })

  NT_INDICES.forEach((idx) => {
    const group = NT_FUNDS.filter((f) => f.idx === idx)
    const positive = group.filter((f) => f.series[t].delta > 0)
    if (group.length >= 2 && positive.length === group.length) {
      a.push({
        id: `${idx}-${t}-同指数同步`,
        f: positive[0],
        code: positive[0].code,
        name: idx,
        idx,
        t,
        type: '同指数同步',
        rule: '同指数样本至少2只，且全部份额增加',
        value: `${positive.length}/${group.length} 只`,
        p: null,
      })
    }
  })

  const countByCode = {}
  a.forEach((s) => {
    if (!s.idx) countByCode[s.f.code] = (countByCode[s.f.code] || 0) + 1
  })
  a.forEach((s) => {
    s.resonanceCount = s.idx ? 1 : countByCode[s.f.code] || 1
  })
  return a
}

const SIGNAL_CACHE = NT_DATES.map((_, t) => signalsAt(t))

export function filterFunds(filters = {}) {
  const { idx = '全部', style = '全部', code = '', query = '' } = filters
  const q = String(query || '').trim().toLowerCase()
  return NT_FUNDS.filter(
    (f) =>
      (idx === '全部' || f.idx === idx) &&
      (style === '全部' || f.style === style) &&
      (!code || f.code === code) &&
      (!q || `${f.code}${f.name}`.toLowerCase().includes(q))
  )
}

function matchingSignals(t, filters = {}) {
  const codes = new Set(filterFunds(filters).map((f) => f.code))
  const signalFilter = filters.signal || '全部'
  return SIGNAL_CACHE[t].filter(
    (s) =>
      (codes.has(s.f.code) || (s.idx && filterFunds(filters).some((f) => f.idx === s.idx))) &&
      (signalFilter === '全部' || s.type === signalFilter)
  )
}

function evaluateResonance(ss) {
  const resETFs = uniq(ss.filter((s) => s.resonanceCount >= 2).map((s) => s.f.code))
  const hasVolPrem = ss.some((s) => s.type === '放量溢价异动')
  const hasSync = ss.some((s) => s.type === '同指数同步')
  if (resETFs.length >= 2 || (hasVolPrem && hasSync && ss.length >= 5)) {
    return {
      level: 'L3',
      label: 'L3 全面共振',
      tagType: 'danger',
      desc: `触发 ${ss.length} 条信号，${resETFs.length} 只宽基出现多重信号共振（含放量溢价/逆市申购），呈现显著托底特征。`,
    }
  }
  if (resETFs.length >= 1 || ss.length >= 3 || hasVolPrem) {
    return {
      level: 'L2',
      label: 'L2 局部托底',
      tagType: 'warning',
      desc: `触发 ${ss.length} 条市场信号，局部宽基出现放量或逆市申购特征，建议结合折溢价核查。`,
    }
  }
  return {
    level: 'L1',
    label: 'L1 常规波动',
    tagType: 'primary',
    desc: `触发 ${ss.length} 条常规信号，未形成多维度共振，资金整体处于平稳状态。`,
  }
}

export function buildReviewSummary(filters = {}, full = false) {
  const tIdx = filters.t ?? NT_DATES.length - 1
  const rangeDays = filters.range ?? 20
  const startIdx = Math.max(0, tIdx - rangeDays + 1)
  const ts = Array.from({ length: tIdx - startIdx + 1 }, (_, i) => startIdx + i)
  const fs = filterFunds(filters)
  const ss = matchingSignals(tIdx, filters)
  const todayFlow = round(calcFlow(fs, tIdx), 2)
  const rangeFlow = round(sum(ts.map((t) => calcFlow(fs, t))), 2)
  const rank = groupFlow(fs, ts)
  const curDate = NT_DATES[tIdx]
  const visiblePeriod = NT_PERIODS.filter((x) => x.pub <= curDate).at(-1)
  const res = evaluateResonance(ss)

  return {
    isSimulated: true,
    facts: `${curDate}，当前筛选 ${fs.length} 只 ETF，当日规模估算 ${sign(todayFlow)} 亿元；近 ${ts.length} 个模拟日累计 ${sign(rangeFlow)} 亿元。护盘强度评估：${res.label}。`,
    analysis: `${rank.length ? `区间估算金额首位为 ${rank[0].name}（${sign(rank[0].value)} 亿元）` : '当前范围暂无样本'}；当日触发 ${ss.length} 条市场信号，其中放量溢价异动 ${ss.filter((s) => s.type === '放量溢价异动').length} 条，逆市申购 ${ss.filter((s) => s.type === '逆市申购').length} 条。`,
    disclosure: `最新可见定期报告为 ${visiblePeriod?.label || '暂无'}（模拟披露），仅反映报告期末持仓结构，不代表当前实时仓位。份额变化与折溢价异动无法确认申购账户主体；估算规模不等于国家队实际交易金额。`,
    followUp: full ? '重点核对放量溢价标的的日内分时与后续 5 日份额持续性，交叉比对同类宽基表现。' : '',
    signals: full ? ss : [],
  }
}

export function buildMetaMock() {
  return {
    isSimulated: true,
    dates: [...NT_DATES],
    latestIndex: NT_DATES.length - 1,
    indices: [...NT_INDICES],
    styles: ['权重护盘', '流动性托底'],
    totalFunds: NT_FUNDS.length,
    periods: [...NT_PERIODS],
    insts: [...NT_INSTS],
  }
}

export function buildOverviewMock(params = {}) {
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const rangeDays = params.range ?? 20
  const startIdx = Math.max(0, tIdx - rangeDays + 1)
  const ts = Array.from({ length: tIdx - startIdx + 1 }, (_, i) => startIdx + i)
  const fs = filterFunds(params)

  const todayFlow = fs.length ? round(calcFlow(fs, tIdx), 2) : null
  const priorFlow = tIdx > 0 && fs.length ? round(calcFlow(fs, tIdx - 1), 2) : null
  const rangeCum = fs.length ? round(sum(ts.map((t) => calcFlow(fs, t))), 2) : null
  const ss = matchingSignals(tIdx, params)
  const res = evaluateResonance(ss)
  const volSpikes = fs.filter((f) => f.series[tIdx].volRatio >= 2.0)

  const spTs = ts.slice(-10)
  const spDaily = spTs.map((t) => round(calcFlow(fs, t), 2))
  const spCum = spDaily.map((_, i) => round(sum(spDaily.slice(0, i + 1)), 2))
  const spVol = spTs.map((t) => fs.filter((f) => f.series[t].volRatio >= 2.0).length)
  const spSig = spTs.map((t) => matchingSignals(t, params).length)

  const chartDates = ts.map((t) => NT_DATES[t])
  const dailyFlows = ts.map((t) => round(calcFlow(fs, t), 2))
  const cumFlows = dailyFlows.map((_, i) => round(sum(dailyFlows.slice(0, i + 1)), 2))

  // 风格剪刀差
  const wFunds = NT_FUNDS.filter((f) => f.style === '权重护盘')
  const lFunds = NT_FUNDS.filter((f) => f.style === '流动性托底')
  const wFlow = round(sum(ts.map((t) => calcFlow(wFunds, t))), 2)
  const lFlow = round(sum(ts.map((t) => calcFlow(lFunds, t))), 2)
  const diff = round(wFlow - lFlow, 2)
  const absSum = Math.abs(wFlow) + Math.abs(lFlow) || 1
  const wPct = round((Math.abs(wFlow) / absSum) * 100, 0)
  let styleNote = '资金均衡分布'
  if (wFlow > 0 && lFlow > 0) {
    styleNote = diff > 5 ? '全面托底 · 偏重护指数' : diff < -5 ? '全面托底 · 偏重中小盘流动性' : '大盘与中小盘均衡托底'
  } else if (wFlow > 0 && lFlow <= 0) {
    styleNote = '典型护指数结构（大盘吸金，中小盘流出）'
  } else if (wFlow <= 0 && lFlow > 0) {
    styleNote = '偏重救小盘流动性（中小盘净流入）'
  } else {
    styleNote = '双线净流出 · 防御为主'
  }

  const sortedSig = ss
    .slice()
    .sort((a, b) => b.resonanceCount - a.resonanceCount || Number(b.type === '放量溢价异动') - Number(a.type === '放量溢价异动'))

  const topFunds = fs
    .map((f) => ({
      code: f.code,
      name: f.name,
      idx: f.idx,
      style: f.style,
      ...f.series[tIdx],
      flow: round(f.series[tIdx].flow, 2),
      delta: round(f.series[tIdx].delta, 2),
      rate: round(f.series[tIdx].rate, 2),
      ret: round(f.series[tIdx].ret, 2),
      premium: round(f.series[tIdx].premium, 2),
    }))
    .sort((a, b) => Math.abs(b.flow) - Math.abs(a.flow))
    .slice(0, 5)

  return {
    isSimulated: true,
    asOfDate: NT_DATES[tIdx],
    sampleCount: fs.length,
    totalCount: NT_FUNDS.length,
    resonance: {
      ...res,
      sampleFlow: todayFlow,
    },
    kpis: {
      todayFlow,
      todayDeltaPrior: todayFlow != null && priorFlow != null ? round(todayFlow - priorFlow, 2) : null,
      rangeCum,
      rangeDays,
      volSpikeCount: volSpikes.length,
      signalCount: ss.length,
      resonanceEtfCount: uniq(ss.filter((s) => s.resonanceCount >= 2).map((s) => s.f.code)).length,
      sparkDaily: spDaily,
      sparkCum: spCum,
      sparkVol: spVol,
      sparkSig: spSig,
    },
    trendChart: {
      dates: chartDates,
      dailyFlows,
      cumFlows,
    },
    prioritySignals: sortedSig.slice(0, 4).map((s) => ({
      id: s.id,
      title: `${s.idx || s.f.name} · ${s.type}`,
      desc: `${NT_DATES[tIdx]} ｜ ${s.value}`,
      resonanceCount: s.resonanceCount,
      type: s.type,
    })),
    styleScissors: {
      weightFlow: wFlow,
      liquidityFlow: lFlow,
      diff,
      weightPct: wPct,
      liquidityPct: 100 - wPct,
      note: styleNote,
    },
    indexDistribution: groupFlow(fs, ts),
    topEtfs: topFunds,
    reviewSummary: buildReviewSummary({ ...params, t: tIdx, range: rangeDays }, false),
  }
}

export function getDrawerDetailMock(type, targetId, params = {}) {
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const rangeDays = params.range ?? 20
  const startIdx = Math.max(0, tIdx - rangeDays + 1)
  const ts = Array.from({ length: tIdx - startIdx + 1 }, (_, i) => startIdx + i)

  if (type === 'etf') {
    const f = NT_FUNDS.find((item) => item.code === targetId)
    if (!f) return null
    const list = filterFunds(params).map((z) => z.code)
    const x = f.series[tIdx]
    const ss = SIGNAL_CACHE[tIdx].filter((s) => s.f.code === f.code || (s.idx && s.idx === f.idx))
    return {
      type: 'etf',
      label: 'ETF 深度详情 · 合成演示',
      title: f.name,
      list,
      index: list.indexOf(f.code),
      data: {
        code: f.code,
        name: f.name,
        idx: f.idx,
        style: f.style,
        date: NT_DATES[tIdx],
        flow: round(x.flow, 2),
        delta: round(x.delta, 2),
        shares: round(x.shares, 2),
        rate: round(x.rate, 2),
        nav: round(x.nav, 4),
        turnover: round(x.turnover, 2),
        volRatio: round(x.volRatio, 2),
        premium: round(x.premium, 2),
        shareDates: ts.map((t) => NT_DATES[t]),
        shareValues: ts.map((t) => round(f.series[t].shares, 2)),
        relatedSignals: ss.map((s) => ({
          id: s.id,
          type: s.type,
          value: s.value,
          resonanceCount: s.resonanceCount,
        })),
      },
    }
  }

  if (type === 'holding') {
    const [kind = 'etf', code = '', inst = ''] = String(targetId || '').split(':')
    const res = buildHoldingsMock(kind, params)
    const rs = res.rows || []
    const r = rs.find((x) => x.code === code && x.inst === inst)
    if (!r) return null
    const list = rs.map((x) => `${kind}:${x.code}:${x.inst}`)
    return {
      type: 'holding',
      label: '报告期快照 · 模拟披露',
      title: `${r.name} / ${r.inst}`,
      list,
      index: list.indexOf(`${kind}:${code}:${inst}`),
      data: {
        ...r,
        kind,
        isETF: kind === 'etf',
      },
    }
  }

  if (type === 'common') {
    const kind = targetId === 'stock' ? 'stock' : 'etf'
    const res = buildHoldingsMock(kind, params)
    return {
      type: 'common',
      label: '共同披露 · 模拟',
      title: '共同持有对象',
      list: [],
      index: -1,
      data: {
        kind,
        items: res.commonHoldings || [],
      },
    }
  }

  if (type === 'event') {
    const eventsData = buildEventsMock({ ...params, eventId: targetId })
    const es = eventsData.events || []
    const e = es.find((x) => x.id === targetId) || eventsData.selectedEvent
    if (!e) return null
    const list = es.map((x) => x.id)
    return {
      type: 'event',
      label: '历史事件 · 合成演示',
      title: e.title,
      list,
      index: list.indexOf(e.id),
      data: {
        event: e,
        impact: eventsData.impact,
        similar: eventsData.similar,
      },
    }
  }

  if (type === 'signal') {
    let sig = null
    for (const arr of SIGNAL_CACHE) {
      const hit = arr.find((item) => item.id === targetId)
      if (hit) {
        sig = hit
        break
      }
    }
    if (!sig) return null
    const tsList = params.signalScope === '区间' ? ts : [tIdx]
    const list = tsList
      .slice()
      .reverse()
      .flatMap((t) => matchingSignals(t, params))
      .map((z) => z.id)
    const f = sig.f
    const x = f.series[sig.t]
    const winTs = Array.from({ length: Math.min(21, sig.t + 1) }, (_, i) => Math.max(0, sig.t - 20) + i)

    // 历史同类样本表现 (严格防止未来函数: matchT < sig.t)
    const matches = []
    for (let mt = 0; mt < sig.t; mt += 1) {
      const a = SIGNAL_CACHE[mt].filter((z) => z.type === sig.type && (sig.idx ? z.idx === sig.idx : z.f.code === f.code))
      if (a.length) matches.push({ t: mt, idx: f.idx, label: NT_DATES[mt] })
    }
    const calcEventReturn = (idxName, mt, h) =>
      mt + h > sig.t ? null : round((NT_MARKET[idxName][mt + h].p / NT_MARKET[idxName][mt].p - 1) * 100, 2)
    const calcMaxDd = (idxName, mt, h) => {
      if (mt + h > sig.t) return null
      let peak = NT_MARKET[idxName][mt].p
      let maxDd = 0
      for (let i = 1; i <= h; i += 1) {
        const p = NT_MARKET[idxName][mt + i].p
        if (p > peak) peak = p
        const dd = (p / peak - 1) * 100
        if (dd < maxDd) maxDd = dd
      }
      return round(maxDd, 2)
    }

    const historyStats = [1, 5, 20].map((h) => {
      const valid = matches
        .filter((m) => m.t + h <= sig.t)
        .map((m) => ({
          a: calcEventReturn(m.idx, m.t, h),
          b: calcEventReturn(NT_BENCHMARK, m.t, h),
          dd: calcMaxDd(m.idx, m.t, h),
        }))
        .filter((item) => item.a != null && item.b != null)
      return {
        window: `T+${h}`,
        samples: valid.length,
        avgReturn: valid.length ? round(avg(valid.map((v) => v.a)), 2) : null,
        medianReturn: valid.length ? round(median(valid.map((v) => v.a)), 2) : null,
        winRate: valid.length ? round((valid.filter((v) => v.a > 0).length / valid.length) * 100, 1) : null,
        avgExcess: valid.length ? round(avg(valid.map((v) => v.a - v.b)), 2) : null,
        avgMaxDd: valid.length ? round(avg(valid.map((v) => v.dd)), 2) : null,
      }
    })

    return {
      type: 'signal',
      label: '市场规则信号 · 合成演示',
      title: `${sig.idx || f.name} · ${sig.type}`,
      list,
      index: list.indexOf(sig.id),
      data: {
        id: sig.id,
        date: NT_DATES[sig.t],
        type: sig.type,
        value: sig.value,
        rule: sig.rule,
        idx: f.idx,
        code: f.code,
        resonanceCount: sig.resonanceCount,
        shares: round(x.shares, 2),
        rate: round(x.rate, 2),
        turnover: round(x.turnover, 2),
        volRatio: round(x.volRatio, 2),
        premium: round(x.premium, 2),
        ret: round(x.ret, 2),
        percentile: sig.p != null ? round(sig.p, 0) : null,
        streakDays: streak(f, sig.t),
        rateDates: winTs.map((t) => NT_DATES[t]),
        rateValues: winTs.map((t) => round(f.series[t].rate, 2)),
        historyMatches: matches.length,
        historyStats,
        sameIndexEtfs: NT_FUNDS.filter((z) => z.idx === f.idx).map((z) => ({ code: z.code, name: z.name })),
      },
    }
  }

  return null
}

export function getDictionaryDrawerMock(kind) {
  if (kind === 'method') {
    return {
      type: 'dict',
      label: '数据字典 V4.0',
      title: '市场数据与核心计算口径',
      list: [],
      index: -1,
      data: {
        rows: [
          ['规模估算', '份额变化（亿份）× 当日单位净值（元/份）'],
          ['量比(20日)', '当日成交额 / 近20个交易日日均成交额'],
          ['IOPV 折溢价率', '(收盘价 − 基金参考净值 IOPV) / IOPV × 100%'],
          ['风格剪刀差', '权重护盘组(300/50)累计估算 − 流动性托底组(500/1000/双创)累计估算'],
          ['护盘强度评级', 'L1 常规波动 / L2 局部托底 / L3 全面共振（综合放量溢价、逆市申购与多信号共振）'],
          ['占总份额/流通比', '报告期披露持有数量 / 标的期末总份额或流通股本'],
        ],
        notice: '本页面当前处于原型验证阶段，使用固定种子合成演示数据验证投研逻辑与交互体验，后续确认后将接入真实数据库与行情接口。',
      },
    }
  }
  if (kind === 'rules') {
    return {
      type: 'dict',
      label: '规则版本 V4.0',
      title: '五大异常信号规则说明',
      list: [],
      index: -1,
      data: {
        rows: [
          ['份额突变', '绝对变化率 > 2% 且 近60日历史分位 ≥ 95%'],
          ['放量溢价异动 (V4.0)', '成交额 ≥ 20日均额 2.0倍 且 IOPV 溢价 > +0.15%'],
          ['逆市申购', '跟踪指数收益 < 0 且 ETF 份额增加'],
          ['持续申购', '连续 3 个模拟交易日及以上份额增加'],
          ['同指数同步', '同指数至少 2 只样本且全部份额增加'],
        ],
        notice: '同日同一标的触发 2 项及以上规则时，系统自动标注为“多重共振”。',
      },
    }
  }
  return {
    type: 'dict',
    label: '披露数据字典',
    title: '公开持仓与防未来函数规则',
    list: [],
    index: -1,
    data: {
      rows: [
        ['新进披露', '本期进入披露名单、上期未披露，不一定代表首次建仓'],
        ['退出名单', '上期披露、本期未披露，不代表完全清仓'],
        ['占总份额/流通比', '反映机构在该标的上的定价权与持仓集中度'],
      ],
      notice: '系统严格按“披露日 ≤ 当前复盘日”过滤可见报告期，确保复盘历史时点时不混入未来披露信息。',
    },
  }
}

const COMPARE_COLORS = ['#2563d9', '#7c3aed', '#d97706', '#13866b']

export function buildEtfMock(params = {}) {
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const rangeDays = params.range ?? 20
  const startIdx = Math.max(0, tIdx - rangeDays + 1)
  const ts = Array.from({ length: tIdx - startIdx + 1 }, (_, i) => startIdx + i)
  const dir = params.dir || '全部'
  const sortKey = params.sort || 'flow'
  const asc = Boolean(params.asc)
  const compareCodes = Array.isArray(params.compareCodes) ? params.compareCodes : []

  const fs = filterFunds(params)
  const fundRowsAll = fs
    .map((f) => {
      const x = f.series[tIdx]
      const p = percentile(f, tIdx)
      return {
        code: f.code,
        name: f.name,
        idx: f.idx,
        style: f.style,
        shares: round(x.shares, 2),
        delta: round(x.delta, 2),
        rate: round(x.rate, 2),
        flow: round(x.flow, 2),
        turnover: round(x.turnover, 2),
        volRatio: round(x.volRatio, 2),
        premium: round(x.premium, 2),
        ret: round(x.ret, 2),
        cumulative: round(sum(ts.map((t) => f.series[t].flow)), 2),
        streak: streak(f, tIdx),
        pct: p != null ? round(p, 0) : null,
      }
    })
    .filter((f) => dir === '全部' || (dir === '增加' ? f.delta > 0 : f.delta < 0))

  fundRowsAll.sort((a, b) => {
    const x = a[sortKey]
    const y = b[sortKey]
    if (typeof x === 'string' && typeof y === 'string') {
      return x.localeCompare(y, 'zh-CN') * (asc ? 1 : -1)
    }
    const nx = x == null ? -Infinity : Number(x)
    const ny = y == null ? -Infinity : Number(y)
    return (nx - ny) * (asc ? 1 : -1)
  })

  const active = fundRowsAll.map((r) => NT_FUNDS.find((f) => f.code === r.code)).filter(Boolean)
  const groups = groupFlow(active, ts)
  const heatTs = ts.slice(-Math.min(20, ts.length))
  const targetIdx =
    params.idx && params.idx !== '全部'
      ? params.idx
      : params.code
        ? NT_FUNDS.find((f) => f.code === params.code)?.idx || NT_BENCHMARK
        : NT_BENCHMARK

  const heatVals = []
  const heatRows = groups.map((g) => {
    const cells = heatTs.map((t) => {
      const v = round(calcFlow(active.filter((f) => f.idx === g.name), t), 2)
      heatVals.push(Math.abs(v))
      return { t, date: NT_DATES[t], value: v }
    })
    return { idx: g.name, cells }
  })
  const maxHeat = Math.max(1, ...heatVals)

  const chartDates = ts.map((t) => NT_DATES[t])
  const dailyFlows = ts.map((t) => round(calcFlow(active, t), 2))
  const cumFlows = dailyFlows.map((_, i) => round(sum(dailyFlows.slice(0, i + 1)), 2))

  const basePrice = NT_MARKET[targetIdx]?.[ts[0]]?.p || 100
  const indexReturns = ts.map((t) => round(((NT_MARKET[targetIdx]?.[t]?.p || basePrice) / basePrice - 1) * 100, 2))

  const cmpFunds = active.filter((f) => compareCodes.includes(f.code)).slice(0, 4)
  const compareSeries = cmpFunds.map((f, i) => {
    const baseShares = f.series[ts[0]].shares || 1
    return {
      name: `${f.code} ${f.idx}`,
      color: COMPARE_COLORS[i % COMPARE_COLORS.length],
      values: ts.map((t) => round((f.series[t].shares / baseShares) * 100, 2)),
    }
  })

  return {
    isSimulated: true,
    asOfDate: NT_DATES[tIdx],
    kpis: {
      sampleCount: fundRowsAll.length,
      todayFlow: active.length ? round(calcFlow(active, tIdx), 2) : null,
      rangeCum: active.length ? round(sum(ts.map((t) => calcFlow(active, t))), 2) : null,
      volPremiumCount: fundRowsAll.filter((f) => f.volRatio >= 2.0 && f.premium > 0.15).length,
    },
    trendChart: {
      dates: chartDates,
      dailyFlows,
      cumFlows,
    },
    indexChart: {
      targetIdx,
      dates: chartDates,
      returns: indexReturns,
    },
    indexDistribution: groups,
    heatmap: {
      days: heatTs.map((t) => ({ t, date: NT_DATES[t], short: NT_DATES[t].slice(8) })),
      rows: heatRows,
      maxAbs: maxHeat,
    },
    compareChart: {
      dates: chartDates,
      series: compareSeries,
    },
    rows: fundRowsAll,
  }
}

export function buildHoldingsMock(kind = 'etf', params = {}) {
  const isETF = kind === 'etf'
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const curDate = NT_DATES[tIdx]
  const visiblePeriods = NT_PERIODS.filter((p) => p.pub <= curDate)
  const effectivePeriod =
    visiblePeriods.find((p) => p.id === params.period) || visiblePeriods[visiblePeriods.length - 1] || null

  const industries = uniq(NT_HOLDINGS_STOCK.map((s) => s[2]))
  if (!effectivePeriod) {
    return {
      isSimulated: true,
      kind,
      visiblePeriods,
      period: null,
      industries,
      kpis: { totalValue: 0, incCount: 0, decCount: 0, commonCount: 0 },
      structureDistribution: [],
      instDistribution: [],
      crossPeriodChart: { labels: ['上期数量估值', '本期数量估值'], series: [] },
      commonHoldings: [],
      rows: [],
    }
  }

  const pi = NT_PERIODS.indexOf(effectivePeriod)
  const raw = isETF ? NT_HOLDINGS_ETF : NT_HOLDINGS_STOCK
  const instFilter = params.inst || '全部'
  const changeFilter = params.change || '全部'
  const idxFilter = params.idx || '全部'
  const industryFilter = params.industry || '全部'
  const codeFilter = params.code || ''
  const q = String(params.query || '').trim().toLowerCase()

  const rows = raw
    .map((a) => {
      const f = isETF ? NT_FUNDS.find((x) => x.code === a[0]) : null
      const [code, name, industry, instIdx, oldShares, nowShares, price0, price1, total] = isETF
        ? [a[0], f?.name || a[0], f?.idx || '', a[1], a[2], a[3], a[4], a[5], a[6]]
        : a
      const shares = pi === 0 ? oldShares : nowShares
      const prev = pi === 0 ? null : oldShares
      const change =
        pi === 0
          ? '无可比上期'
          : shares == null
            ? prev == null
              ? '未披露'
              : '退出名单'
            : prev == null
              ? '新进披露'
              : shares > prev
                ? '增持'
                : shares < prev
                  ? '减持'
                  : '持平'
      const price = pi === 0 ? price0 : price1
      const ratio = shares != null && total ? round((shares / total) * 100, 1) : null
      const delta = shares == null || prev == null ? null : round(shares - prev, 2)
      const value = shares == null ? null : round(shares * price, 1)
      return {
        code,
        name,
        industry,
        inst: NT_INSTS[instIdx],
        shares: shares != null ? round(shares, 2) : null,
        prev: prev != null ? round(prev, 2) : null,
        change,
        delta,
        price,
        value,
        ratio,
        periodId: effectivePeriod.id,
        periodLabel: effectivePeriod.label,
        periodEnd: effectivePeriod.end,
        periodPub: effectivePeriod.pub,
      }
    })
    .filter(
      (r) =>
        (r.shares != null || r.change === '退出名单') &&
        (instFilter === '全部' || r.inst === instFilter) &&
        (changeFilter === '全部' || r.change === changeFilter) &&
        (isETF
          ? (idxFilter === '全部' || r.industry === idxFilter) && (!codeFilter || r.code === codeFilter)
          : industryFilter === '全部' || r.industry === industryFilter) &&
        (!q || `${r.code}${r.name}`.toLowerCase().includes(q))
    )

  const totalValue = round(sum(rows.filter((r) => r.value != null).map((r) => r.value)), 1)
  const structureDistribution = uniq(rows.map((r) => r.industry))
    .map((name) => {
      const val = round(sum(rows.filter((r) => r.industry === name && r.value != null).map((r) => r.value)), 1)
      return {
        name,
        value: val,
        pct: totalValue > 0 ? round((val / totalValue) * 100, 1) : null,
      }
    })
    .sort((a, b) => b.value - a.value)

  const instDistribution = NT_INSTS.map((name) => ({
    name,
    value: round(sum(rows.filter((r) => r.inst === name && r.value != null).map((r) => r.value)), 1),
  }))

  const valid = rows.filter((r) => r.delta != null)
  const INST_COLORS = ['#2563d9', '#7c3aed', '#13866b']
  const crossSeries = valid.length
    ? NT_INSTS.map((instName, idx) => {
        const rr = valid.filter((r) => r.inst === instName)
        return {
          name: instName,
          color: INST_COLORS[idx % INST_COLORS.length],
          values: [
            round(sum(rr.map((r) => r.prev * r.price)), 1),
            round(sum(rr.map((r) => r.shares * r.price)), 1),
          ],
        }
      })
    : []

  const commonCodes = uniq(rows.map((r) => r.code)).filter(
    (c) => uniq(rows.filter((r) => r.code === c && r.shares != null).map((r) => r.inst)).length > 1
  )
  const commonHoldings = commonCodes.map((c) => {
    const first = rows.find((r) => r.code === c && r.shares != null) || rows.find((r) => r.code === c)
    const instNames = uniq(rows.filter((r) => r.code === c && r.shares != null).map((r) => r.inst))
    return {
      code: c,
      name: first?.name || c,
      instsText: instNames.join(' / '),
      firstInst: instNames[0] || '',
    }
  })

  return {
    isSimulated: true,
    kind,
    visiblePeriods,
    period: effectivePeriod,
    industries,
    kpis: {
      totalValue,
      incCount: rows.filter((r) => r.change === '增持').length,
      decCount: rows.filter((r) => r.change === '减持').length,
      commonCount: commonHoldings.length,
    },
    structureDistribution,
    instDistribution,
    crossPeriodChart: {
      labels: ['上期数量估值', '本期数量估值'],
      series: crossSeries,
    },
    commonHoldings,
    rows,
  }
}

const SIGNAL_RULE_DEFS = [
  { type: '份额突变', desc: '绝对份额变化率 > 2% 且历史分位 ≥ 95%' },
  { type: '放量溢价异动', desc: '成交额 ≥ 20日均额 2.0倍 且 IOPV溢价 > +0.15%' },
  { type: '逆市申购', desc: '跟踪指数下跌同时 ETF 份额增加' },
  { type: '持续申购', desc: '连续至少 3 个模拟交易日份额增加' },
  { type: '同指数同步', desc: '同指数至少 2 只样本全部份额增加' },
]

export function buildSignalsMock(params = {}) {
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const rangeDays = params.range ?? 20
  const startIdx = Math.max(0, tIdx - rangeDays + 1)
  const rangeTs = Array.from({ length: tIdx - startIdx + 1 }, (_, i) => startIdx + i)
  const signalScope = params.signalScope || '当日'
  const ts = signalScope === '当日' ? [tIdx] : rangeTs

  const ss = ts
    .slice()
    .reverse()
    .flatMap((t) => matchingSignals(t, params))

  return {
    isSimulated: true,
    signalScope,
    ruleDefs: SIGNAL_RULE_DEFS,
    kpis: SIGNAL_RULE_DEFS.slice(0, 4).map((def) => ({
      type: def.type,
      count: ss.filter((s) => s.type === def.type).length,
      scopeLabel: signalScope === '当日' ? '当前复盘日' : '当前区间',
    })),
    freqChart: {
      dates: rangeTs.map((t) => NT_DATES[t]),
      counts: rangeTs.map((t) => matchingSignals(t, params).length),
    },
    rows: ss.map((s) => ({
      id: s.id,
      date: NT_DATES[s.t],
      t: s.t,
      targetName: s.idx || s.f.name,
      code: s.f.code,
      type: s.type,
      resonanceCount: s.resonanceCount,
      value: s.value,
      percentile: s.p != null ? round(s.p, 0) : null,
    })),
  }
}

function calcEventReturn(idxName, mt, h, cutoff) {
  if (mt + h > cutoff) return null
  return round((NT_MARKET[idxName][mt + h].p / NT_MARKET[idxName][mt].p - 1) * 100, 2)
}

function calcEventMaxDrawdown(idxName, mt, h, cutoff) {
  if (mt + h > cutoff) return null
  let peak = NT_MARKET[idxName][mt].p
  let maxDd = 0
  for (let i = 1; i <= h; i += 1) {
    const p = NT_MARKET[idxName][mt + i].p
    if (p > peak) peak = p
    const dd = (p / peak - 1) * 100
    if (dd < maxDd) maxDd = dd
  }
  return round(maxDd, 2)
}

function buildAllEventsList(tIdx, params = {}) {
  const arr = []
  for (let t = 0; t <= tIdx; t += 1) {
    for (const s of SIGNAL_CACHE[t]) {
      if (s.type === '份额突变' || s.type === '放量溢价异动' || (s.type === '同指数同步' && t % 5 === 0)) {
        arr.push({
          id: s.id,
          t,
          date: NT_DATES[t],
          idx: s.f.idx,
          code: s.f.code,
          type: '市场信号',
          signalType: s.type,
          signalId: s.id,
          title: `${s.f.idx} · ${s.type}`,
        })
      }
    }
  }
  const rep = NT_PERIODS[1]
  const repIdx = NT_DATES.indexOf(rep.pub)
  if (repIdx >= 0 && repIdx <= tIdx) {
    arr.push({
      id: 'report-1',
      t: repIdx,
      date: NT_DATES[repIdx],
      idx: '沪深300',
      code: '510300',
      type: '模拟披露',
      signalType: null,
      signalId: null,
      title: '模拟半年报持有人披露',
    })
  }
  const idxFilter = params.idx || '全部'
  const codeFilter = params.code || ''
  const eventFilter = params.event || '全部'
  return arr
    .filter(
      (e) =>
        (idxFilter === '全部' || e.idx === idxFilter) &&
        (!codeFilter || e.code === codeFilter) &&
        (eventFilter === '全部' || e.type === eventFilter)
    )
    .sort((a, b) => b.t - a.t)
}

export function buildEventsMock(params = {}) {
  const tIdx = Math.min(Math.max(0, params.t ?? NT_DATES.length - 1), NT_DATES.length - 1)
  const events = buildAllEventsList(tIdx, params)
  const sel = events.find((e) => e.id === params.eventId) || events[0] || null

  let impact = null
  let similar = null

  if (sel) {
    const n = Math.min(20, tIdx - sel.t)
    const steps = Array.from({ length: n + 1 }, (_, i) => i)
    impact = {
      chartLabels: steps.map((i) => (i ? `T+${i}` : 'T')),
      targetIdx: sel.idx,
      benchmark: NT_BENCHMARK,
      targetValues: steps.map((i) => calcEventReturn(sel.idx, sel.t, i, tIdx)),
      benchmarkValues: steps.map((i) => calcEventReturn(NT_BENCHMARK, sel.t, i, tIdx)),
      windows: [1, 5, 20].map((h) => {
        const a = calcEventReturn(sel.idx, sel.t, h, tIdx)
        const b = calcEventReturn(NT_BENCHMARK, sel.t, h, tIdx)
        const dd = calcEventMaxDrawdown(sel.idx, sel.t, h, tIdx)
        return {
          window: `T+${h}`,
          targetReturn: a,
          benchmarkReturn: b,
          excessReturn: a != null && b != null ? round(a - b, 2) : null,
          maxDrawdown: dd,
        }
      }),
    }

    const matches = events.filter(
      (x) =>
        x.t < sel.t &&
        x.idx === sel.idx &&
        x.type === sel.type &&
        (!sel.signalType || x.signalType === sel.signalType)
    )

    const stats = [1, 5, 20].map((h) => {
      const valid = matches
        .filter((m) => m.t + h <= sel.t)
        .map((m) => ({
          a: calcEventReturn(m.idx, m.t, h, sel.t),
          b: calcEventReturn(NT_BENCHMARK, m.t, h, sel.t),
          dd: calcEventMaxDrawdown(m.idx, m.t, h, sel.t),
        }))
        .filter((x) => x.a != null && x.b != null)
      return {
        window: `T+${h}`,
        samples: valid.length,
        avgReturn: valid.length ? round(avg(valid.map((x) => x.a)), 2) : null,
        medianReturn: valid.length ? round(median(valid.map((x) => x.a)), 2) : null,
        winRate: valid.length ? round((valid.filter((x) => x.a > 0).length / valid.length) * 100, 1) : null,
        avgExcess: valid.length ? round(avg(valid.map((x) => x.a - x.b)), 2) : null,
        avgMaxDd: valid.length ? round(avg(valid.map((x) => x.dd)), 2) : null,
      }
    })

    const PATH_COLORS = ['#2563d9', '#7c3aed', '#13866b', '#d97706']
    const paths = matches.filter((m) => m.t + 20 <= sel.t).slice(-4)
    similar = {
      matchCount: matches.length,
      stats,
      pathLabels: Array.from({ length: 21 }, (_, i) => (i ? `T+${i}` : 'T')),
      pathSeries: paths.map((m, i) => ({
        name: m.date,
        color: PATH_COLORS[i % PATH_COLORS.length],
        values: Array.from({ length: 21 }, (_, h) => calcEventReturn(m.idx, m.t, h, sel.t)),
      })),
    }
  }

  return {
    isSimulated: true,
    asOfDate: NT_DATES[tIdx],
    events,
    selectedEvent: sel,
    impact,
    similar,
    review: buildReviewSummary({ ...params, t: tIdx }, Boolean(params.fullReport)),
  }
}
