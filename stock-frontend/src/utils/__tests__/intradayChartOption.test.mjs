import test from 'node:test'
import assert from 'node:assert/strict'
import { buildIntradayChartOption, formatIntradayVolume } from '../intradayChartOption.js'

test('buildIntradayChartOption returns null on empty or missing bars', () => {
  assert.equal(buildIntradayChartOption(null), null)
  assert.equal(buildIntradayChartOption({ preClose: 10, bars: [] }), null)
})

test('buildIntradayChartOption aligns top/bottom grids, hides sub volume labels, and keeps symmetric axes', () => {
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
  assert.equal(opt.grid[0].containLabel, false)
  assert.equal(opt.grid[1].containLabel, false)
  assert.equal(opt.grid[0].left, opt.grid[1].left)
  assert.equal(opt.grid[0].right, opt.grid[1].right)
  assert.ok(Number(opt.grid[0].left) >= 52)
  assert.ok(Number(opt.grid[0].right) >= 58)

  // 上下图 X 轴均留边界空白，防止首根柱子向左溢压纵坐标且确保分时点位垂直对齐
  assert.equal(opt.xAxis[0].boundaryGap, true)
  assert.equal(opt.xAxis[1].boundaryGap, true)
  assert.equal(opt.xAxis[1].axisLabel.hideOverlap, true)

  // 底部成交量副图隐藏纵坐标刻度，避免与价格低点或量柱重合
  assert.equal(opt.yAxis[2].axisLabel.show, false)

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
