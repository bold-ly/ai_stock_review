/**
 * 宏观指标纯计算工具（基于现有 24 项真实时序，不造假、不做外部请求）
 * 涵盖：异常值清洗、历史分位统计、M1-M2 剪刀差、离岸/在岸汇差、
 *       股债性价比 ERP (1/PE - 10Y国债) 及铜油比派生。
 */

export function normalizeDateKey(d) {
  const s = String(d || '').trim()
  if (/^\d{4}-\d{2}$/.test(s)) return `${s}-01`
  return s.slice(0, 10)
}

export function normalizeMonthKey(d) {
  const s = String(d || '').trim()
  return s.length >= 7 ? s.slice(0, 7) : ''
}

export function toDateMap(chart) {
  const m = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    const k = normalizeDateKey(d)
    if (k) m[k] = chart?.values?.[i]
  })
  return m
}

export function filterSpikeValues(values, maxJumpRatio = 0.35) {
  const out = (values || []).map((v) => {
    if (v == null || v === '') return null
    const num = Number(v)
    return Number.isFinite(num) ? num : null
  })
  for (let i = 1; i < out.length - 1; i += 1) {
    const prev = out[i - 1]
    const cur = out[i]
    const next = out[i + 1]
    if (prev == null || cur == null || next == null || prev === 0) continue
    const jumpUp = Math.abs(cur - prev) / Math.abs(prev)
    const back = Math.abs(next - prev) / Math.abs(prev)
    if (jumpUp > maxJumpRatio && back < maxJumpRatio * 0.5) {
      out[i] = null
    }
  }
  return out
}

export function toMonthlyMap(chart, { rejectSpikes = false } = {}) {
  const rawEntries = []
  ;(chart?.fullDates || []).forEach((d, i) => {
    const v = chart?.values?.[i]
    if (v == null || v === '') return
    const num = Number(v)
    if (!Number.isFinite(num)) return
    const month = normalizeMonthKey(d)
    if (month.length < 7) return
    rawEntries.push({ month, date: normalizeDateKey(d), value: num })
  })

  const grouped = new Map()
  rawEntries.forEach((item) => {
    grouped.set(item.month, item)
  })
  const months = [...grouped.keys()].sort()
  if (!months.length) return {}

  const values = rejectSpikes
    ? filterSpikeValues(months.map((m) => grouped.get(m).value))
    : months.map((m) => grouped.get(m).value)

  const out = {}
  months.forEach((m, idx) => {
    if (values[idx] != null) {
      out[m] = { date: grouped.get(m).date, value: values[idx] }
    }
  })
  return out
}

/** 过滤汇率异常跳水/未换算中间价（单位：元/美元，合理区间 5.5~8.5） */
export function sanitizeFxValue(v) {
  if (v == null || v === '') return null
  let num = Number(v)
  if (!Number.isFinite(num) || num <= 0) return null
  if (num > 50 && num < 2000) num = num / 100
  if (num < 5.5 || num > 8.5) return null
  return +num.toFixed(4)
}

export function filterFxOutliers(values) {
  const cleaned = (values || []).map(sanitizeFxValue)
  const valid = cleaned.filter((v) => v != null)
  if (valid.length < 5) return cleaned
  const sorted = [...valid].sort((a, b) => a - b)
  const median = sorted[Math.floor(sorted.length / 2)]
  return cleaned.map((v) => {
    if (v == null) return null
    if (Math.abs(v - median) / median > 0.12) return null
    return v
  })
}

export function buildAlignedFxSeries(fxChart, charts) {
  const finish = (fullDates, cnyRaw, cnhRaw, customDates) => {
    const cny = filterFxOutliers(cnyRaw)
    const cnh = filterFxOutliers(cnhRaw)
    const spreadBp = fullDates.map((_, idx) => {
      const a = cny[idx]
      const b = cnh[idx]
      if (a == null || b == null) return null
      return Math.round((b - a) * 10000)
    })
    const series = []
    if (cny.some((v) => v != null)) {
      series.push({ name: 'USD/CNY', values: cny, color: '#2563eb' })
    }
    if (cnh.some((v) => v != null)) {
      series.push({ name: 'USD/CNH', values: cnh, color: '#d97706' })
    }
    return {
      hasData: series.length > 0,
      dates: customDates || fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d)),
      fullDates,
      series,
      cnyValues: cny,
      cnhValues: cnh,
      spreadBpValues: spreadBp,
    }
  }

  if (fxChart?.series?.length && fxChart?.dates?.length) {
    const hasCny = fxChart.series.some(
      (s) => s.name === 'USD/CNY' && s.values?.some((v) => v != null),
    )
    if (hasCny) {
      const fullDates = (fxChart.fullDates || []).map(normalizeDateKey)
      const cnySeries = fxChart.series.find((s) => s.name === 'USD/CNY')
      const cnhSeries = fxChart.series.find((s) => s.name === 'USD/CNH')
      return finish(
        fullDates,
        cnySeries?.values || [],
        cnhSeries?.values || [],
        fxChart.dates,
      )
    }
  }

  const toPoints = (chart) => {
    const list = []
    ;(chart?.fullDates || []).forEach((d, i) => {
      const key = normalizeDateKey(d)
      const v = sanitizeFxValue(chart?.values?.[i])
      if (key.length >= 10 && v != null) list.push({ date: key, value: v })
    })
    return list
  }

  const cnyPoints = toPoints(charts?.usd_cny)
  const cnhPoints = toPoints(charts?.usd_cnh)
  if (!cnyPoints.length && !cnhPoints.length) {
    return {
      hasData: false,
      dates: [],
      fullDates: [],
      series: [],
      cnyValues: [],
      cnhValues: [],
      spreadBpValues: [],
    }
  }

  let fullDates = []
  let cnyValues = []
  let cnhValues = []
  if (cnyPoints.length >= 30) {
    fullDates = cnyPoints.map((p) => p.date)
    cnyValues = cnyPoints.map((p) => p.value)
    const cnhMap = Object.fromEntries(cnhPoints.map((p) => [p.date, p.value]))
    cnhValues = fullDates.map((d) => cnhMap[d] ?? null)
  } else {
    fullDates = [...new Set([...cnyPoints.map((p) => p.date), ...cnhPoints.map((p) => p.date)])].sort()
    const cnyMap = Object.fromEntries(cnyPoints.map((p) => [p.date, p.value]))
    const cnhMap = Object.fromEntries(cnhPoints.map((p) => [p.date, p.value]))
    cnyValues = fullDates.map((d) => cnyMap[d] ?? null)
    cnhValues = fullDates.map((d) => cnhMap[d] ?? null)
  }
  return finish(fullDates, cnyValues, cnhValues)
}

export function extractValidNumbers(values) {
  return (values || [])
    .map((v) => (v == null || v === '' ? null : Number(v)))
    .filter((v) => v != null && Number.isFinite(v))
}

export function computeSeriesStats(values) {
  const nums = extractValidNumbers(values)
  if (nums.length < 3) return null
  const mean = nums.reduce((acc, n) => acc + n, 0) / nums.length
  const variance = nums.reduce((acc, n) => acc + (n - mean) ** 2, 0) / nums.length
  const std = Math.sqrt(variance)
  return {
    count: nums.length,
    min: Math.min(...nums),
    max: Math.max(...nums),
    mean: +mean.toFixed(2),
    std: +std.toFixed(2),
    upper1Std: +(mean + std).toFixed(2),
    lower1Std: +(mean - std).toFixed(2),
  }
}

export function computePercentileRank(values, latestValue) {
  const nums = extractValidNumbers(values)
  const target = Number(latestValue)
  if (nums.length < 3 || latestValue == null || !Number.isFinite(target)) return null
  let below = 0
  let equal = 0
  nums.forEach((n) => {
    if (n < target) below += 1
    else if (n === target) equal += 1
  })
  const pct = Math.max(0, Math.min(100, Math.round(((below + 0.5 * equal) / nums.length) * 100)))
  const level = pct >= 75 ? 'high' : pct <= 25 ? 'low' : 'mid'
  const label = pct >= 75 ? '历史高分位' : pct <= 25 ? '历史低分位' : '历史中位'
  return { pct, level, label, count: nums.length }
}

export function getLatestPairFromValues(fullDates, values) {
  const list = []
  ;(fullDates || []).forEach((d, i) => {
    const raw = values?.[i]
    if (raw == null || raw === '') return
    const num = Number(raw)
    if (Number.isFinite(num)) {
      list.push({ date: normalizeDateKey(d), value: num })
    }
  })
  if (!list.length) return { latest: null, prev: null, delta: null }
  const latest = list[list.length - 1]
  const prev = list.length >= 2 ? list[list.length - 2] : null
  const delta = prev ? +(latest.value - prev.value).toFixed(4) : null
  return { latest, prev, delta }
}

export function deriveMoneySpreadChart(charts) {
  const m1Map = toMonthlyMap(charts?.m1_yoy)
  const m2Map = toMonthlyMap(charts?.m2_yoy)
  const months = [...new Set([...Object.keys(m1Map), ...Object.keys(m2Map)])].sort()
  if (!months.length) {
    return { hasData: false, dates: [], fullDates: [], m1Values: [], m2Values: [], spreadValues: [] }
  }
  const fullDates = months.map((m) => m1Map[m]?.date || m2Map[m]?.date || `${m}-01`)
  const m1Values = months.map((m) => m1Map[m]?.value ?? null)
  const m2Values = months.map((m) => m2Map[m]?.value ?? null)
  const spreadValues = months.map((m) => {
    const a = m1Map[m]?.value
    const b = m2Map[m]?.value
    if (a == null || b == null) return null
    return +(a - b).toFixed(2)
  })
  const dates = months
  return {
    hasData: [...m1Values, ...m2Values, ...spreadValues].some((v) => v != null),
    dates,
    fullDates,
    m1Values,
    m2Values,
    spreadValues,
  }
}

/**
 * 派生 A 股股债性价比风险溢价 ERP = (1 / pe_sh) * 100 - bond_10y
 * 同月月末配对 10Y 国债收益率（若当月无对应月均/月末则向前回溯最近一期）
 */
export function deriveErpChart(charts) {
  const peMap = toMonthlyMap(charts?.pe_sh, { rejectSpikes: true })
  const bondMap = toMonthlyMap(charts?.bond_10y)
  const peMonths = Object.keys(peMap).sort()
  const bondMonths = Object.keys(bondMap).sort()
  if (!peMonths.length || !bondMonths.length) {
    return { hasData: false, dates: [], fullDates: [], values: [], stats: null }
  }

  const fullDates = []
  const dates = []
  const values = []

  peMonths.forEach((m) => {
    const pe = peMap[m]?.value
    if (!(pe > 0)) return
    let bondVal = bondMap[m]?.value
    if (bondVal == null) {
      for (let i = bondMonths.length - 1; i >= 0; i -= 1) {
        if (bondMonths[i] <= m) {
          bondVal = bondMap[bondMonths[i]].value
          break
        }
      }
    }
    if (bondVal == null) return
    const erp = +(100 / pe - bondVal).toFixed(2)
    fullDates.push(peMap[m].date)
    dates.push(m)
    values.push(erp)
  })

  return {
    hasData: values.length > 0,
    dates,
    fullDates,
    values,
    stats: computeSeriesStats(values),
  }
}

function formatSigned(val, digits = 2, suffix = '') {
  if (val == null || !Number.isFinite(val)) return '--'
  const sign = val > 0 ? '+' : ''
  return `${sign}${val.toFixed(digits)}${suffix}`
}

/**
 * 基于全量历史数据（不受当前缩放区间截断）构建首屏 4 张客观宏观锚 KPI 卡
 */
export function buildMacroKpiCards(rawDashboard) {
  const charts = rawDashboard?.charts || {}
  const money = deriveMoneySpreadChart(charts)
  const moneySpread = getLatestPairFromValues(money.fullDates, money.spreadValues)
  const m1Pair = getLatestPairFromValues(money.fullDates, money.m1Values)
  const m2Pair = getLatestPairFromValues(money.fullDates, money.m2Values)
  const bondPair = getLatestPairFromValues(charts.bond_10y?.fullDates, charts.bond_10y?.values)
  const bondRank = computePercentileRank(charts.bond_10y?.values, bondPair.latest?.value)

  const pmiManPair = getLatestPairFromValues(charts.pmi_man?.fullDates, charts.pmi_man?.values)
  const pmiNmanPair = getLatestPairFromValues(charts.pmi_nman?.fullDates, charts.pmi_nman?.values)
  const exportPair = getLatestPairFromValues(charts.export_yoy?.fullDates, charts.export_yoy?.values)
  const pmiDiff = pmiManPair.latest ? +(pmiManPair.latest.value - 50).toFixed(2) : null

  const fxAligned = buildAlignedFxSeries(rawDashboard?.fxChart, charts)
  const cnhPair = getLatestPairFromValues(fxAligned.fullDates, fxAligned.cnhValues)
  const cnyPair = getLatestPairFromValues(fxAligned.fullDates, fxAligned.cnyValues)
  const fxMainPair = cnhPair.latest ? cnhPair : cnyPair
  const fxSpreadPair = getLatestPairFromValues(fxAligned.fullDates, fxAligned.spreadBpValues)
  const dxyPair = getLatestPairFromValues(charts.dxy?.fullDates, charts.dxy?.values)
  const dxyRank = computePercentileRank(charts.dxy?.values, dxyPair.latest?.value)

  const erp = deriveErpChart(charts)
  const erpPair = getLatestPairFromValues(erp.fullDates, erp.values)
  const erpRank = computePercentileRank(erp.values, erpPair.latest?.value)
  const peShMonthly = toMonthlyMap(charts.pe_sh, { rejectSpikes: true })
  const peMonths = Object.keys(peShMonthly).sort()
  const peVals = peMonths.map((m) => peShMonthly[m].value)
  const peLatest = peVals.length ? peVals[peVals.length - 1] : null
  const peRank = computePercentileRank(peVals, peLatest)
  const posStockPair = getLatestPairFromValues(charts.fund_pos_stock?.fullDates, charts.fund_pos_stock?.values)

  const liqStatus = moneySpread.delta == null
    ? null
    : moneySpread.delta > 0.2
      ? { text: '剪刀差走阔 · 资金趋活', tone: 'rise' }
      : moneySpread.delta < -0.2
        ? { text: '剪刀差收敛 · 定期化偏强', tone: 'fall' }
        : { text: '剪刀差平稳', tone: 'neutral' }

  const pmiStatus = pmiManPair.latest == null
    ? null
    : pmiManPair.latest.value >= 50
      ? { text: '制造业扩张区间 (≥50)', tone: 'rise' }
      : { text: '制造业收缩区间 (<50)', tone: 'fall' }

  const fxStatus = fxSpreadPair.latest == null
    ? null
    : fxSpreadPair.latest.value >= 200
      ? { text: `离岸溢价走高 (${fxSpreadPair.latest.value}bp)`, tone: 'warn' }
      : fxSpreadPair.latest.value <= -150
        ? { text: `离岸偏强 (${fxSpreadPair.latest.value}bp)`, tone: 'rise' }
        : { text: `汇差平稳 (${formatSigned(fxSpreadPair.latest.value, 0, 'bp')})`, tone: 'neutral' }

  const erpStatus = erpRank == null
    ? null
    : erpRank.pct >= 75
      ? { text: `权益高性价比 (${erpRank.pct}%分位)`, tone: 'rise' }
      : erpRank.pct <= 25
        ? { text: `权益性价比偏低 (${erpRank.pct}%分位)`, tone: 'fall' }
        : { text: `估值中性区间 (${erpRank.pct}%分位)`, tone: 'neutral' }

  return [
    {
      key: 'liquidity',
      group: 'liquidity',
      title: '流动性 · 资金活化',
      period: moneySpread.latest?.date?.slice(0, 7) || bondPair.latest?.date || '--',
      mainLabel: 'M1-M2 剪刀差',
      mainValue: moneySpread.latest ? `${moneySpread.latest.value.toFixed(2)}%` : '--',
      deltaText: moneySpread.delta != null ? `较上月 ${formatSigned(moneySpread.delta, 2, 'pct')}` : '暂无环比',
      deltaTone: moneySpread.delta > 0 ? 'rise' : moneySpread.delta < 0 ? 'fall' : 'neutral',
      status: liqStatus,
      metrics: [
        { label: 'M1 / M2', value: m1Pair.latest && m2Pair.latest ? `${m1Pair.latest.value.toFixed(1)}% / ${m2Pair.latest.value.toFixed(1)}%` : '--' },
        { label: '10Y 国债', value: bondPair.latest ? `${bondPair.latest.value.toFixed(2)}%` : '--', sub: bondRank ? `${bondRank.pct}%分位` : '' },
      ],
    },
    {
      key: 'growth',
      group: 'growth',
      title: '经济景气 · 实体需求',
      period: pmiManPair.latest?.date?.slice(0, 7) || '--',
      mainLabel: '制造业 PMI',
      mainValue: pmiManPair.latest ? pmiManPair.latest.value.toFixed(1) : '--',
      deltaText: pmiDiff != null ? `较荣枯线 50 ${formatSigned(pmiDiff, 1)}` : '待同步',
      deltaTone: pmiDiff > 0 ? 'rise' : pmiDiff < 0 ? 'fall' : 'neutral',
      status: pmiStatus,
      metrics: [
        { label: '非制造业 PMI', value: pmiNmanPair.latest ? pmiNmanPair.latest.value.toFixed(1) : '--' },
        { label: '出口同比', value: exportPair.latest ? `${formatSigned(exportPair.latest.value, 1, '%')}` : '--' },
      ],
    },
    {
      key: 'external',
      group: 'external',
      title: '外部约束 · 汇率锚',
      period: fxMainPair.latest?.date || dxyPair.latest?.date || '--',
      mainLabel: cnhPair.latest ? 'USD/CNH 离岸' : 'USD/CNY 在岸',
      mainValue: fxMainPair.latest ? fxMainPair.latest.value.toFixed(4) : '--',
      deltaText: fxMainPair.delta != null ? `较上日 ${formatSigned(fxMainPair.delta, 4)}` : '暂无日变动',
      deltaTone: fxMainPair.delta > 0 ? 'warn' : fxMainPair.delta < 0 ? 'rise' : 'neutral',
      status: fxStatus,
      metrics: [
        { label: 'CNH-CNY 汇差', value: fxSpreadPair.latest ? `${formatSigned(fxSpreadPair.latest.value, 0, 'bp')}` : '--' },
        { label: '美元指数 DXY', value: dxyPair.latest ? dxyPair.latest.value.toFixed(2) : '--', sub: dxyRank ? `${dxyRank.pct}%分位` : '' },
      ],
    },
    {
      key: 'valuation',
      group: 'valuation',
      title: '股债性价比 · 仓位',
      period: erpPair.latest?.date?.slice(0, 7) || posStockPair.latest?.date || '--',
      mainLabel: 'A 股风险溢价 ERP',
      mainValue: erpPair.latest ? `${erpPair.latest.value.toFixed(2)}%` : '--',
      deltaText: erpPair.delta != null ? `较上月 ${formatSigned(erpPair.delta, 2, 'pct')}` : '1/PE - 国债10Y',
      deltaTone: erpPair.delta > 0 ? 'rise' : erpPair.delta < 0 ? 'fall' : 'neutral',
      status: erpStatus,
      metrics: [
        { label: '上证 PE', value: peLatest != null ? `${peLatest.toFixed(2)}x` : '--', sub: peRank ? `${peRank.pct}%分位` : '' },
        { label: '公募股票仓位', value: posStockPair.latest ? `${posStockPair.latest.value.toFixed(1)}%` : '--' },
      ],
    },
  ]
}
