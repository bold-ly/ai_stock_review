/**
 * 新闻词云与舆情速览 · 纯计算工具
 * 无 DOM / 框架依赖，供 Vue 页面与 Node 单测共用。
 */

/** 通用泛词：不具题材指向性，不进词云 */
export const GENERIC_WORDS = new Set([
  '发布', '表示', '要求', '发展', '近日', '开盘', '连续', '持续', '显示', '现报',
  '亿元', '股份', '合约', '成立', '投资', '主力', '板块', '涨超', '同比', '环比',
  '以来', '一个', '没有', '已经', '目前', '今年', '当日', '其中', '之后', '之前',
  '同时', '情况', '方面', '问题', '工作', '市场', '公司', '中国', '美国', '国家',
  '发生', '预期', '继续', '本周', '上周', '下周',
  '周一', '周二', '周三', '周四', '周五', '周六', '周日',
  '不会', '超过', '关注', '引发', '采取', '造成', '年内', '明年', '去年',
  '前值', '累计', '多地', '我国', '预计', '有望', '迎来', '事件',
  '24小时', '2026', '2027'
])

/** 纯数字 / 百分比 / 符号 */
export const NOISE_RE = /^[\d.%％+\-]+$/

export function isNoiseKeyword(name) {
  return !name || name.length < 2 || NOISE_RE.test(name) || GENERIC_WORDS.has(name)
}

/** 过滤噪声词并统计隐藏数量 */
export function filterValidKeywords(keywords = []) {
  const list = Array.isArray(keywords) ? keywords : []
  const valid = list.filter(k => k && !isNoiseKeyword(k.name))
  return { valid, hiddenCount: list.length - valid.length }
}

/**
 * 舆情情绪结构参考值（0~100，仅按当日真实积极/消极/中性占比换算）
 * 口径：50 + (积极占比 - 消极占比) × 0.8 + 中性占比 × 0.1
 */
export function computeSentimentIndex(positivePct = 0, neutralPct = 0, negativePct = 0) {
  return Math.round(50 + (positivePct - negativePct) * 0.8 + neutralPct * 0.1)
}

/**
 * 统计每个热词在真实新闻列表中的情绪分布（严禁伪造/随机）
 * 返回以热词为键的普通对象：{ [name]: { positive, neutral, negative, total, posPct, neuPct, negPct, dominantTone } }
 */
export function computeKeywordSentimentStats(keywords = [], newsList = []) {
  const kwList = Array.isArray(keywords) ? keywords : []
  const articles = Array.isArray(newsList) ? newsList : []
  const stats = {}

  const prepared = articles.map(n => ({
    text: `${n?.title || ''} ${n?.content || ''}`,
    sentiment: n?.sentiment === 'positive' || n?.sentiment === 'negative' ? n.sentiment : 'neutral'
  }))

  for (const item of kwList) {
    const name = item?.name
    if (!name) continue
    let positive = 0
    let neutral = 0
    let negative = 0
    for (let i = 0; i < prepared.length; i++) {
      if (prepared[i].text.includes(name)) {
        if (prepared[i].sentiment === 'positive') positive++
        else if (prepared[i].sentiment === 'negative') negative++
        else neutral++
      }
    }
    const total = positive + neutral + negative
    const posPct = total > 0 ? (positive / total) * 100 : 0
    const neuPct = total > 0 ? (neutral / total) * 100 : 0
    const negPct = total > 0 ? (negative / total) * 100 : 0
    let dominantTone = 'neutral'
    if (total > 0) {
      if (positive > negative && positive / total >= 0.35) dominantTone = 'positive'
      else if (negative > positive && negative / total >= 0.35) dominantTone = 'negative'
    }
    stats[name] = { positive, neutral, negative, total, posPct, neuPct, negPct, dominantTone }
  }
  return stats
}

export function getWordCloudTerms(keywords = [], topN = 100) {
  const list = keywords.slice(0, topN)
  const vals = list.map(k => k.value)
  const max = Math.max(1, ...vals)
  const min = Math.min(...vals, max)
  return list.map((item, rank) => {
    const norm = max === min ? 0.5 : Math.sqrt((item.value - min) / (max - min))
    const fontWeight = rank < 8 ? 700 : rank < 25 ? 600 : 500
    return { ...item, size: Math.round(13 + norm * 33), fontWeight }
  })
}

/**
 * 中心优先摆放词频字框。浏览器传入与实际 SVG 一致的字框和基线偏移。
 */
export function layoutWordCloud(keywords = [], options = {}) {
  const {
    topN = 100,
    keyword = '',
    width = 900,
    height = 420,
    boundsByWord = null,
    aiMap = null,
    realSentimentMap = null,
    colorMode = 'freq'
  } = options

  const list = getWordCloudTerms(keywords, topN)
  const kw = String(keyword || '').trim()
  const placed = []
  const nodes = []

  // 预生成按中心距离排序的椭圆候选点，使词云更贴合宽屏画布减少左右留白
  const points = []
  const stepX = 5
  const stepY = 4
  for (let py = 8; py < height - 8; py += stepY) {
    for (let px = 8; px < width - 8; px += stepX) {
      const dx = (px - width / 2) / (width * 0.56)
      const dy = (py - height / 2) / (height * 0.48)
      points.push({ x: px, y: py, d: dx * dx + dy * dy })
    }
  }
  points.sort((a, b) => a.d - b.d)

  list.forEach((item, rank) => {
    const { size, fontWeight } = item
    const measured = boundsByWord?.get(item.name)
    const bounds = measured || {
      x: 0,
      y: -size,
      width: [...item.name].length * size * 0.96,
      height: size * 1.28,
    }
    const padX = 5
    const padY = 3
    const w = bounds.width + padX * 2
    const h = bounds.height + padY * 2
    let best = null
    for (let i = 0; i < points.length; i++) {
      const pt = points[i]
      const x = pt.x - w / 2
      const y = pt.y - h / 2
      if (x < 6 || y < 6 || x + w > width - 6 || y + h > height - 6) continue
      const collide = placed.some(p =>
        !(x + w + 2 < p.x || x > p.x + p.w + 2 || y + h + 2 < p.y || y > p.y + p.h + 2)
      )
      if (!collide) {
        best = { x, y, w, h }
        break
      }
    }
    if (!best) return
    placed.push(best)

    const ratio = rank / Math.max(1, Math.min(topN, list.length) - 1)
    let tone
    if (colorMode === 'ai') {
      const aiSentiment = aiMap && aiMap[item.name]
      tone = aiSentiment === 'positive' ? 'positive' : aiSentiment === 'negative' ? 'negative' : 'neutral'
    } else if (colorMode === 'real') {
      const stat = realSentimentMap && realSentimentMap[item.name]
      tone = stat?.dominantTone || 'neutral'
    } else {
      tone = ratio < 0.14 ? 'tier-1' : ratio < 0.36 ? 'tier-2' : ratio < 0.68 ? 'tier-3' : 'tier-4'
    }

    const matched = kw ? item.name.includes(kw) : false
    nodes.push({
      name: item.name,
      value: item.value,
      x: best.x,
      y: best.y,
      w: best.w,
      h: best.h,
      textX: best.x + padX - bounds.x,
      textY: best.y + padY - bounds.y,
      size,
      fontWeight,
      tone,
      dim: kw ? !matched : false,
      hit: kw ? matched : false
    })
  })

  return { nodes, shownCount: nodes.length, total: list.length }
}

/**
 * 近 7 日情绪结构趋势 SVG 几何计算
 * 灰柱 = 当日新闻量；红线 = 积极率；绿线 = 消极率
 */
export function buildTrendGeometry(trend = [], options = {}) {
  const {
    width = 900,
    height = 250,
    left = 42,
    right = 22,
    top = 18,
    bottom = 34
  } = options
  const list = Array.isArray(trend) ? trend : []
  const iw = width - left - right
  const ih = height - top - bottom
  const maxTotal = Math.max(1, ...list.map(t => t.totalCount || 0))
  const avgTotal = list.reduce((s, t) => s + (t.totalCount || 0), 0) / Math.max(1, list.length)
  const x = i => left + (list.length > 1 ? i * iw / (list.length - 1) : iw / 2)
  const y = pct => top + ih * (1 - Math.min(100, Math.max(0, pct)) / 100)

  const gridLines = [0, 25, 50, 75, 100].map(pct => ({
    pct,
    y1: y(pct),
    y2: y(pct),
    labelX: left - 8,
    labelY: y(pct) + 4
  }))

  const bars = list.map((t, i) => {
    const bw = Math.min(46, iw / Math.max(1, list.length) * 0.45)
    const bh = (t.totalCount || 0) / maxTotal * ih
    const low = (t.totalCount || 0) < avgTotal * 0.2
    return {
      date: t.date || '',
      x: Number((x(i) - bw / 2).toFixed(1)),
      y: Number((top + ih - bh).toFixed(1)),
      width: Number(bw.toFixed(1)),
      height: Number(bh.toFixed(1)),
      labelX: Number(x(i).toFixed(1)),
      labelY: height - 12,
      label: `${(t.date || '').slice(5)}${low ? ' · 少' : ''}`,
      low,
      totalCount: t.totalCount || 0
    }
  })

  const line = (key) => list.map((t, i) => {
    const pct = t.totalCount ? (t[key] || 0) / t.totalCount * 100 : 0
    return `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(pct).toFixed(1)}`
  }).join(' ')

  const lines = [
    { key: 'positiveCount', cls: 'pos', path: line('positiveCount') },
    { key: 'negativeCount', cls: 'neg', path: line('negativeCount') }
  ]

  const points = []
  list.forEach((t, i) => {
    const posPct = t.totalCount ? (t.positiveCount || 0) / t.totalCount * 100 : 0
    const negPct = t.totalCount ? (t.negativeCount || 0) / t.totalCount * 100 : 0
    points.push({ cls: 'pos', cx: Number(x(i).toFixed(1)), cy: Number(y(posPct).toFixed(1)) })
    points.push({ cls: 'neg', cx: Number(x(i).toFixed(1)), cy: Number(y(negPct).toFixed(1)) })
  })

  const lowDays = list
    .filter(t => (t.totalCount || 0) < avgTotal * 0.2)
    .map(t => `${(t.date || '').slice(5)}(${t.totalCount || 0}条)`)

  const note = '红=积极率，绿=消极率，灰柱=当日新闻量。' +
    (lowDays.length
      ? ` 标注「少」为非交易日/采集量少（${lowDays.join('、')}），占比仍可比，绝对条数不可直接比较。`
      : '')

  return { gridLines, bars, lines, points, note, avgTotal, lowDays }
}

/**
 * 将命中词拆成高亮片段，避免 v-html 带来的 XSS 风险
 */
export function highlightParts(text, word) {
  const s = String(text == null ? '' : text)
  const w = String(word || '')
  if (!w) return [{ text: s, hit: false }]
  const parts = []
  let from = 0
  let idx = s.indexOf(w, from)
  while (idx !== -1) {
    if (idx > from) parts.push({ text: s.slice(from, idx), hit: false })
    parts.push({ text: w, hit: true })
    from = idx + w.length
    idx = s.indexOf(w, from)
  }
  if (from < s.length) parts.push({ text: s.slice(from), hit: false })
  return parts.length ? parts : [{ text: s, hit: false }]
}
