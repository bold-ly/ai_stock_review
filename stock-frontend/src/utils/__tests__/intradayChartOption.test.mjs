import test from 'node:test'
import assert from 'node:assert/strict'
import { buildIntradayChartOption, formatIntradayVolume } from '../intradayChartOption.js'

test('buildIntradayChartOption returns null on empty or missing bars', () => {
  assert.equal(buildIntradayChartOption(null), null)
  assert.equal(buildIntradayChartOption({ preClose: 10, bars: [] }), null)
})

test('buildIntradayChartOption builds symmetric price/% dual axes with containLabel and VWAP', () => {
  const factData = {
    period: 'intraday',
    preClose: 10.0,
    bars: [
      { time: '09:30', price: 10.2, avgPrice: 10.1, changePct: 2.0, volume: 1200 },
      { time: '09:31', price: 9.9, avgPrice: 10.05, changePct: -1.0, volume: 800 },
    ],
  }
  const opt = buildIntradayChartOption(factData, { tech: false })
  assert.ok(opt)
  assert.equal(opt.grid.length, 2)
  assert.equal(opt.grid[0].containLabel, true)
  assert.equal(opt.grid[1].containLabel, true)

  // 左轴（价格）与右轴（涨跌幅%）严格围绕 preClose=10.0 对称
  const priceY = opt.yAxis[0]
  const pctY = opt.yAxis[1]
  assert.equal(priceY.position, undefined)
  assert.equal(pctY.position, 'right')
  assert.ok(Math.abs((priceY.max - 10.0) - (10.0 - priceY.min)) < 1e-9)
  assert.ok(Math.abs(pctY.max + pctY.min) < 1e-9)
  assert.equal(pctY.axisLabel.formatter(2.5), '+2.50%')
  assert.equal(pctY.axisLabel.formatter(-1.25), '-1.25%')

  // 系列：分时价格、分时均线、涨跌幅基准、分时量能
  assert.deepEqual(opt.series.map(s => s.name), ['分时价格', '分时均线', '涨跌幅基准', '分时量能'])
  assert.equal(opt.series[0].markLine.data[0].yAxis, 10.0)
  assert.equal(opt.series[3].data[0].value, 1200)
  assert.equal(opt.series[3].data[1].value, 800)

  const tipHtml = opt.tooltip.formatter([{ dataIndex: 0 }])
  assert.match(tipHtml, /09:30/)
  assert.match(tipHtml, /10\.20/)
  assert.match(tipHtml, /10\.10/)
  assert.match(tipHtml, /1200 手/)
})

test('formatIntradayVolume formats hands and wan-hands cleanly', () => {
  assert.equal(formatIntradayVolume(0), '--')
  assert.equal(formatIntradayVolume(850), '850')
  assert.equal(formatIntradayVolume(15000), '1.5万')
})
