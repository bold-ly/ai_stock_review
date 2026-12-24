import test from 'node:test'
import assert from 'node:assert/strict'
import {
  isNoiseKeyword,
  filterValidKeywords,
  computeSentimentIndex,
  layoutWordCloud,
  buildTrendGeometry,
  highlightParts
} from '../newsCloud.js'

test('isNoiseKeyword filters pure numbers, percentages, generic words and short tokens', () => {
  assert.equal(isNoiseKeyword('12'), true)
  assert.equal(isNoiseKeyword('10%'), true)
  assert.equal(isNoiseKeyword('24小时'), true)
  assert.equal(isNoiseKeyword('发布'), true)
  assert.equal(isNoiseKeyword('市场'), true)
  assert.equal(isNoiseKeyword('A'), true)
  assert.equal(isNoiseKeyword(''), true)
  assert.equal(isNoiseKeyword('AI'), false)
  assert.equal(isNoiseKeyword('机器人'), false)
  assert.equal(isNoiseKeyword('OpenAI'), false)
})

test('filterValidKeywords keeps frequency order and counts hidden noise', () => {
  const raw = [
    { name: '美国', value: 69 },
    { name: '12', value: 54 },
    { name: 'AI', value: 60 },
    { name: '涨超', value: 55 },
    { name: '机器人', value: 45 }
  ]
  const { valid, hiddenCount } = filterValidKeywords(raw)
  assert.deepEqual(valid.map(k => k.name), ['AI', '机器人'])
  assert.equal(hiddenCount, 3)
})

test('computeSentimentIndex derives value from real sentiment percentages', () => {
  assert.equal(computeSentimentIndex(24.5, 63.3, 12.1), 66)
  assert.equal(computeSentimentIndex(0, 0, 0), 50)
  assert.equal(computeSentimentIndex(100, 0, 0), 130)
})

test('layoutWordCloud places 100 keywords without overlap or out-of-bound', () => {
  const words = Array.from({ length: 100 }, (_, i) => ({
    name: `热词${String(i + 1).padStart(3, '0')}`,
    value: 100 - i
  }))
  const { nodes, shownCount } = layoutWordCloud(words, { topN: 100, width: 900, height: 360 })
  assert.ok(shownCount > 0)
  assert.equal(nodes.length, shownCount)
  nodes.forEach(n => {
    assert.ok(n.x >= 6 && n.y >= 6, `out of upper bound: ${n.name}`)
    assert.ok(n.x + n.w <= 894 && n.y + n.h <= 354, `out of lower bound: ${n.name}`)
    assert.ok(n.size >= 14 && n.size <= 38)
  })
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i], b = nodes[j]
      const overlap = !(a.x + a.w + 1 < b.x || a.x > b.x + b.w + 1 || a.y + a.h + 1 < b.y || a.y > b.y + b.h + 1)
      assert.equal(overlap, false, `overlap between ${a.name} and ${b.name}`)
    }
  }
})

test('layoutWordCloud supports search dim/hit and AI sentiment tone', () => {
  const words = [{ name: '机器人', value: 45 }, { name: 'AI', value: 60 }, { name: '减产', value: 12 }]
  const ai = { 机器人: 'positive', 减产: 'negative' }
  const { nodes } = layoutWordCloud(words, { keyword: '机', aiMap: ai, colorMode: 'ai' })
  assert.equal(nodes.find(n => n.name === '机器人').tone, 'positive')
  assert.equal(nodes.find(n => n.name === 'AI').tone, 'neutral')
  assert.equal(nodes.find(n => n.name === '减产').tone, 'negative')
  assert.equal(nodes.find(n => n.name === '机器人').hit, true)
  assert.equal(nodes.find(n => n.name === 'AI').dim, true)
})

test('measured SVG ascent, descent and text width are placed inside the nonoverlapping layout boxes', () => {
  const words = [{ name: '机器人', value: 45 }, { name: 'WideLatin', value: 41 }]
  const boundsByWord = new Map([
    ['机器人', { x: -1, y: -34, width: 108, height: 53 }],
    ['WideLatin', { x: 2, y: -42, width: 172, height: 59 }],
  ])
  const { nodes } = layoutWordCloud(words, { width: 500, height: 130, boundsByWord })
  assert.equal(nodes.length, 2)
  for (const node of nodes) {
    const bounds = boundsByWord.get(node.name)
    assert.ok(node.w >= bounds.width && node.h >= bounds.height)
    assert.equal(node.textX + bounds.x, node.x + 2)
    assert.equal(node.textY + bounds.y, node.y + 2)
  }
  const [a, b] = nodes
  assert.ok(a.x + a.w + 1 < b.x || b.x + b.w + 1 < a.x || a.y + a.h + 1 < b.y || b.y + b.h + 1 < a.y)
})

test('buildTrendGeometry builds grid, bars, lines and low-volume note', () => {
  const trend = [
    { date: '2026-12-18', totalCount: 800, positiveCount: 200, negativeCount: 100 },
    { date: '2026-12-19', totalCount: 10, positiveCount: 2, negativeCount: 1 },
    { date: '2026-12-20', totalCount: 900, positiveCount: 300, negativeCount: 90 }
  ]
  const geo = buildTrendGeometry(trend)
  assert.equal(geo.gridLines.length, 5)
  assert.equal(geo.bars.length, 3)
  assert.equal(geo.lines.length, 2)
  assert.equal(geo.points.length, 6)
  assert.equal(geo.bars[1].low, true)
  assert.match(geo.note, /12-19\(10条\)/)
  assert.ok(geo.lines[0].path.startsWith('M'))
})

test('highlightParts splits text without HTML injection', () => {
  const parts = highlightParts('<script>机器人</script> 机器人概念', '机器人')
  assert.deepEqual(parts, [
    { text: '<script>', hit: false },
    { text: '机器人', hit: true },
    { text: '</script> ', hit: false },
    { text: '机器人', hit: true },
    { text: '概念', hit: false }
  ])
  assert.equal(parts.map(p => p.text).join(''), '<script>机器人</script> 机器人概念')
})
