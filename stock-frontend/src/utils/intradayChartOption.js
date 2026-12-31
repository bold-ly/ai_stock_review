/**
 * 共享个股分时 ECharts 配置构造器
 * 供 Watchlist 与 StockDiagnosisDrawer 共用，纯函数无浏览器依赖，便于 Node 单测。
 */

export function formatIntradayVolume(v) {
  const n = Number(v || 0)
  if (!n) return '--'
  return n >= 10000 ? `${(n / 10000).toFixed(1)}万` : String(Math.round(n))
}

/**
 * 构建个股分时图 ECharts option
 * @param {object} factData - `/api/v1/stock/{code}/facts?period=intraday` 返回的 data 对象
 * @param {object} theme - 主题色配置（支持 tech boolean 与 colors 覆写）
 * @returns {object|null}
 */
export function buildIntradayChartOption(factData, theme = {}) {
  const bars = Array.isArray(factData?.bars) ? factData.bars : []
  if (!bars.length) return null

  const tech = Boolean(theme.tech)
  const axisLineColor = theme.axisLineColor || (tech ? 'rgba(148, 163, 184, 0.16)' : '#e2e8f0')
  const splitLineColor = theme.splitLineColor || (tech ? 'rgba(148, 163, 184, 0.08)' : '#edf2f7')
  const labelColor = theme.labelColor || (tech ? '#94a3b8' : '#64748b')
  const riseColor = theme.riseColor || (tech ? '#ff4d6d' : '#D93025')
  const fallColor = theme.fallColor || (tech ? '#00e676' : '#0F9960')
  const lineColor = theme.lineColor || (tech ? '#38bdf8' : '#2563eb')
  const avgColor = theme.avgColor || (tech ? '#fbbf24' : '#e08a1e')
  const tooltipBg = theme.tooltipBg || (tech ? 'rgba(13, 19, 36, 0.94)' : '#ffffff')
  const tooltipBorder = theme.tooltipBorder || (tech ? 'rgba(56, 189, 248, 0.25)' : '#e2e8f0')
  const tooltipText = theme.tooltipText || (tech ? '#f1f5f9' : '#0f172a')

  const preClose = Number(factData?.preClose || bars[0]?.price || 0)
  const times = bars.map(b => b.time)
  const prices = bars.map(b => b.price)
  const avgs = bars.map(b => b.avgPrice)
  const vols = bars.map((b, idx) => {
    const refPrice = idx === 0 ? preClose : bars[idx - 1].price
    return {
      value: b.volume,
      itemStyle: { color: b.price >= refPrice ? 'rgba(217,48,37,0.58)' : 'rgba(15,153,96,0.58)' },
    }
  })

  let maxDev = preClose > 0 ? preClose * 0.002 : 0.05
  for (const b of bars) {
    maxDev = Math.max(maxDev, Math.abs(b.price - preClose), Math.abs(b.avgPrice - preClose))
  }
  const padDev = maxDev * 1.12
  const yMin = preClose - padDev
  const yMax = preClose + padDev
  const pctBound = preClose > 0 ? (padDev / preClose) * 100 : 1

  return {
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: tooltipText, fontSize: 12 },
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return ''
        const idx = params[0].dataIndex
        const bar = bars[idx]
        if (!bar) return ''
        const sign = bar.changePct > 0 ? '+' : ''
        const clsColor = bar.changePct >= 0 ? riseColor : fallColor
        return [
          `<div style="font-weight:600;margin-bottom:4px">${bar.time}</div>`,
          `<div>最新：<b style="color:${clsColor}">${Number(bar.price).toFixed(2)}</b> (${sign}${Number(bar.changePct).toFixed(2)}%)</div>`,
          `<div>均价：<span style="color:${avgColor}">${Number(bar.avgPrice).toFixed(2)}</span></div>`,
          `<div>量能：${formatIntradayVolume(bar.volume)} 手</div>`,
        ].join('')
      },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 56, right: 62, top: 14, bottom: '32%', containLabel: false },
      { left: 56, right: 62, top: '74%', bottom: 26, containLabel: false },
    ],
    xAxis: [
      {
        type: 'category',
        gridIndex: 0,
        data: times,
        boundaryGap: true,
        axisLine: { lineStyle: { color: axisLineColor } },
        axisTick: { show: false },
        axisLabel: { show: false },
      },
      {
        type: 'category',
        gridIndex: 1,
        data: times,
        boundaryGap: true,
        axisLine: { lineStyle: { color: axisLineColor } },
        axisTick: { show: true },
        axisLabel: {
          fontSize: 12,
          margin: 8,
          hideOverlap: true,
          color: labelColor,
          interval: Math.max(1, Math.floor(times.length / 5)),
        },
      },
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        min: yMin,
        max: yMax,
        splitNumber: 4,
        splitLine: { lineStyle: { type: 'dashed', color: splitLineColor } },
        axisLabel: {
          fontSize: 12,
          margin: 8,
          color: val => (Number(val) > preClose ? riseColor : Number(val) < preClose ? fallColor : labelColor),
          formatter: v => Number(v).toFixed(2),
        },
      },
      {
        type: 'value',
        gridIndex: 0,
        position: 'right',
        min: -pctBound,
        max: pctBound,
        splitNumber: 4,
        splitLine: { show: false },
        axisLabel: {
          fontSize: 12,
          margin: 8,
          color: val => (Number(val) > 0 ? riseColor : Number(val) < 0 ? fallColor : labelColor),
          formatter: v => `${Number(v) > 0 ? '+' : ''}${Number(v).toFixed(2)}%`,
        },
      },
      {
        type: 'value',
        gridIndex: 1,
        splitNumber: 2,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
      },
    ],
    series: [
      {
        name: '分时价格',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: prices,
        showSymbol: false,
        lineStyle: { width: 1.5, color: lineColor },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: tech ? 'rgba(56, 189, 248, 0.22)' : 'rgba(37, 99, 235, 0.16)' },
              { offset: 1, color: tech ? 'rgba(56, 189, 248, 0.01)' : 'rgba(37, 99, 235, 0.01)' },
            ],
          },
        },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { type: 'dashed', width: 1, color: tech ? '#64748b' : '#94a3b8' },
          data: [{ yAxis: preClose }],
        },
      },
      {
        name: '分时均线',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: avgs,
        showSymbol: false,
        lineStyle: { width: 1.2, color: avgColor },
      },
      {
        name: '涨跌幅基准',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 1,
        data: bars.map(b => b.changePct),
        showSymbol: false,
        lineStyle: { width: 0, opacity: 0 },
        tooltip: { show: false },
      },
      {
        name: '分时量能',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 2,
        data: vols,
      },
    ],
  }
}
