/**
 * AI新闻分析工作台纯逻辑工具函数
 * 职责：客观资讯与盘面资金交叉对照、自选/关键词新闻检索、关联标的映射（不做任何选股或投资建议）
 */

const META_BOARD_RE = /^昨日/
const SECTOR_SUFFIX_RE = /(?:概念|板块|行业|指数)$/
const GENERIC_SECTOR_TERMS = new Set(['回购', '股份回购', '回购护盘', '高股息', '高股息红利', '高股息防御', '红利', '题材成长', '蓝筹权重', '顺周期'])

/** 受控的产业与板块对应关系，仅用于同名或规范名无法匹配时。 */
const THEME_SECTOR_ALIASES = {
  智能建造: ['装配建筑', '工程建设'],
  机器人: ['人形机器人'],
  商业航天: ['航天航空', '卫星互联网', '航天概念'],
  低空经济: ['飞行汽车', '通用航空', '无人机'],
  国产替代: ['信创', '国产芯片', '国产软件', '半导体'],
  AI算力: ['算力概念', '东数西算', 'CPO概念', '液冷概念'],
  算力: ['算力概念', '东数西算', 'CPO概念', '液冷概念'],
  AI应用: ['AI智能体', 'AIGC概念', '人工智能'],
  新质生产力: ['人形机器人', '工业母机', '人工智能'],
}

/** 风格标签检索关键词扩展（仅用于过滤当日公开新闻原文，不做推荐） */
const STYLE_KEYWORD_ALIASES = {
  回购护盘: ['回购护盘', '回购', '股份回购', '增持', '注销'],
  题材成长: ['题材成长', '成长股', '科技题材', '概念股', '新质生产力'],
  高股息红利: ['高股息', '红利', '分红', '派息'],
  高股息防御: ['高股息', '红利', '分红', '防御'],
  蓝筹权重: ['蓝筹', '权重', '大盘股', '白马股'],
  顺周期: ['顺周期', '周期股', '有色', '化工', '钢铁'],
}

function finiteNumberOrNull(value) {
  if (typeof value !== 'number' && (typeof value !== 'string' || !value.trim())) return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

export function getStreamSourceTexts(data) {
  const deduction = data?.eventChain?.deduction
  return {
    conclusion: String(data?.marketProfile?.conclusion ?? ''),
    macro: String(deduction?.macro?.content ?? ''),
    meso: String(deduction?.meso?.content ?? ''),
    micro: String(deduction?.micro?.content ?? ''),
    riskNote: String(data?.marketProfile?.riskNote ?? ''),
  }
}

export function createLatestNewsRequest() {
  let current = null
  function cancel() {
    const previous = current
    current = null
    previous?.abort()
    return previous !== null
  }
  return {
    begin() {
      cancel()
      current = new AbortController()
      return current.signal
    },
    isCurrent(signal) {
      return current?.signal === signal
    },
    finish(signal) {
      if (current?.signal !== signal) return false
      current = null
      return true
    },
    cancel,
  }
}

export async function loadMissingStockMaterials(cached, loadTab) {
  const materials = { ...cached }
  const missingTabs = ['notice', 'news'].filter(tab => !Array.isArray(materials[tab]))
  const results = await Promise.allSettled(missingTabs.map(loadTab))
  const failedTabs = missingTabs.filter((tab, index) => {
    const result = results[index]
    if (result.status !== 'fulfilled' || result.value?.success === false || !Array.isArray(result.value?.data?.items)) {
      return true
    }
    materials[tab] = result.value.data.items
    return false
  })
  return { materials, failedTabs }
}

/** 将 industry-panorama/overview 的 aSectors 规范化为对照表统一结构 */
export function normalizeIndustrySectors(aSectors = []) {
  if (!Array.isArray(aSectors)) return []
  return aSectors
    .filter(s => s?.name)
    .map(s => {
      const flowYi = finiteNumberOrNull(s.flow)
      return {
        sectorCode: String(s.id || s.name),
        sectorName: String(s.name).trim(),
        sectorType: 'industry',
        avgChange: finiteNumberOrNull(s.pct),
        netMoneyFlow: flowYi === null ? null : flowYi * 1e8,
        limitUpCount: null,
        leaderStock: String(s.leader || '').trim(),
        leaderCode: '',
        leaderChange: finiteNumberOrNull(s.leaderPct),
      }
    })
}

/** 提取 AI 总结的风格标签并匹配今日原文命中（独立于板块对照表之外展示） */
export function buildStyleTagChips(aiOverview, newsList = []) {
  const styles = Array.isArray(aiOverview?.hotFocus?.styleSectors)
    ? aiOverview.hotFocus.styleSectors
    : []
  return styles
    .map(item => {
      const name = String(item?.name || '').trim()
      if (!name) return null
      const aliases = STYLE_KEYWORD_ALIASES[name] || []
      const splitTokens = name.split(/[与及和、/\s]+/).filter(t => t.length >= 2)
      const searchTerms = Array.from(new Set([name, ...aliases, ...splitTokens]))
      const hits = countNewsMentions(newsList, searchTerms)
      return { name, searchTerms, hits }
    })
    .filter(Boolean)
}

/** 格式化以元为单位的金额（亿 / 万 / 元），缺失值返回 '--' */
export function formatNewsMoneyYuan(val, signed = false) {
  const num = finiteNumberOrNull(val)
  if (num === null) return '--'
  const abs = Math.abs(num)
  const prefix = num < 0 ? '-' : signed && num > 0 ? '+' : ''
  if (abs >= 1e8) return `${prefix}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${prefix}${Math.round(abs / 1e4)}万`
  return `${prefix}${abs.toFixed(0)}元`
}

/** 情绪标签客观展示映射 */
export function getSentimentTagMeta(sentiment) {
  if (sentiment === 'positive' || sentiment === 'pos') return { label: '偏积极', cls: 'rise' }
  if (sentiment === 'negative' || sentiment === 'neg') return { label: '偏消极', cls: 'fall' }
  return { label: '中性', cls: 'neutral' }
}

/** 从去重后的新闻列表中统计命中关键词组的真实新闻 */
export function countNewsMentions(newsList, terms = []) {
  const cleanTerms = (terms || [])
    .map(t => String(t || '').trim().toLowerCase())
    .filter(t => t.length >= 2)
  if (!cleanTerms.length || !Array.isArray(newsList)) return []

  return newsList.filter(item => {
    const title = String(item?.title || '')
    const content = String(item?.content || '')
    const hay = `${title} ${content}`.toLowerCase()
    return cleanTerms.some(term => hay.includes(term))
  })
}

/**
 * 将 AI 提炼的产业/行业/概念主线与当日真实概念板块、一级行业行情及涨停池做客观交叉对照
 */
export function buildResonanceRows(
  aiOverview,
  hotSectors = [],
  limitGroups = [],
  newsList = [],
  industrySectors = []
) {
  const ov = aiOverview || {}
  const hf = ov.hotFocus || {}
  const trends = Array.isArray(ov.industryTrends) ? ov.industryTrends : []
  const conceptSectors = Array.isArray(hotSectors) ? hotSectors : []
  const safeLimitGroups = Array.isArray(limitGroups) ? limitGroups : []
  const limitMap = new Map(safeLimitGroups.map(g => [g?.name, g]))

  const sectorKey = value => String(value || '').normalize('NFKC').replace(/\s+/g, '').toLowerCase()
  const bySectorName = new Map()
  const byCanonicalName = new Map()
  for (const sector of [...conceptSectors, ...normalizeIndustrySectors(industrySectors)]) {
    const name = sectorKey(sector?.sectorName)
    const canonical = name.replace(SECTOR_SUFFIX_RE, '')
    if (!canonical || META_BOARD_RE.test(name) || GENERIC_SECTOR_TERMS.has(canonical)) continue
    if (!bySectorName.has(name)) bySectorName.set(name, sector)
    if (!byCanonicalName.has(canonical)) byCanonicalName.set(canonical, sector)
  }
  const findCanonicalSector = name => bySectorName.get(name) || byCanonicalName.get(name.replace(SECTOR_SUFFIX_RE, ''))

  const findStockCodeInLimits = (stockName) => {
    if (!stockName) return ''
    for (const g of safeLimitGroups) {
      for (const st of g?.stocks || []) {
        if (st?.name === stockName && st?.code) {
          return String(st.code).padStart(6, '0')
        }
      }
    }
    return ''
  }

  const itemsMap = new Map()
  const addTheme = (rawName, category, extra = {}) => {
    const key = String(rawName || '').trim()
    if (!key) return
    if (!itemsMap.has(key)) {
      itemsMap.set(key, {
        name: key,
        category,
        lifecycle: extra.lifecycle || '',
        lifecycleLabel: extra.lifecycleLabel || '',
        phaseFeature: extra.phaseFeature || '',
        insight: extra.insight || extra.reason || '',
        tags: Array.isArray(extra.tags) ? [...extra.tags] : [],
      })
    } else {
      const cur = itemsMap.get(key)
      if (extra.lifecycle && !cur.lifecycle) cur.lifecycle = extra.lifecycle
      if (extra.lifecycleLabel && !cur.lifecycleLabel) cur.lifecycleLabel = extra.lifecycleLabel
      if (extra.phaseFeature && !cur.phaseFeature) cur.phaseFeature = extra.phaseFeature
      if ((extra.insight || extra.reason) && !cur.insight) cur.insight = extra.insight || extra.reason
      if (Array.isArray(extra.tags)) {
        for (const t of extra.tags) {
          if (t && !cur.tags.includes(t)) cur.tags.push(t)
        }
      }
    }
  }

  for (const t of trends) addTheme(t?.name || t?.industry, '产业主线', t)
  for (const x of hf.hotIndustries || []) addTheme(x?.name, '行业热度')
  for (const x of hf.conceptThemes || []) addTheme(x?.name, '概念主题')

  const rows = []
  itemsMap.forEach(item => {
    const splitTokens = item.name.split(/[与及和、/\s]+/).filter(x => x.length >= 2)
    const searchTerms = Array.from(new Set([item.name, ...splitTokens, ...item.tags])).filter(Boolean)
    const primary = sectorKey(item.name)
    let matchedSector = findCanonicalSector(primary)
    for (const token of splitTokens) {
      if (matchedSector) break
      matchedSector = findCanonicalSector(sectorKey(token))
    }
    let matchedVia = matchedSector ? matchedSector.sectorType === 'industry' ? 'industry' : 'concept' : ''
    if (!matchedSector) {
      const aliases = [item.name, ...splitTokens].flatMap(name => THEME_SECTOR_ALIASES[name] || [])
      for (const alias of aliases) {
        matchedSector = findCanonicalSector(sectorKey(alias))
        if (matchedSector) {
          matchedVia = 'alias'
          break
        }
      }
    }

    if (matchedSector) {
      matchedSector = {
        ...matchedSector,
        avgChange: finiteNumberOrNull(matchedSector.avgChange),
        netMoneyFlow: finiteNumberOrNull(matchedSector.netMoneyFlow),
        limitUpCount: finiteNumberOrNull(matchedSector.limitUpCount),
        leaderChange: finiteNumberOrNull(matchedSector.leaderChange),
      }
      if (!matchedSector.leaderCode && matchedSector.leaderStock) {
        const resolvedCode = findStockCodeInLimits(matchedSector.leaderStock)
        if (resolvedCode) matchedSector.leaderCode = resolvedCode
      }
    }

    const newsHits = countNewsMentions(newsList, searchTerms)
    const limitGroup = matchedSector
      ? (limitMap.get(matchedSector.sectorName) || limitMap.get(item.name))
      : limitMap.get(item.name)
    const groupLimitCount = Array.isArray(limitGroup?.stocks) ? limitGroup.stocks.length : null
    const limitCount = matchedSector?.limitUpCount ?? groupLimitCount

    let status = { key: 'unmatched', label: '未匹配', cls: 'neutral' }
    if (matchedSector) {
      const { avgChange: chg, netMoneyFlow: flow } = matchedSector
      if ((chg !== null && flow !== null && chg >= 1 && flow > 1e8) || (limitCount !== null && limitCount >= 2)) {
        status = { key: 'resonant', label: '同向偏强', cls: 'rise' }
      } else if ((chg !== null && chg > 0) || (flow !== null && flow > 0)) {
        status = { key: 'following', label: '温和跟进', cls: 'accent' }
      } else if (chg !== null && flow !== null && limitCount !== null) {
        status = { key: 'weak', label: '消息偏弱', cls: 'fall' }
      } else {
        status = { key: 'insufficient', label: '数据不足', cls: 'neutral' }
      }
    }

    rows.push({
      ...item,
      searchTerms,
      newsHits,
      matchedSector: matchedSector ?? null,
      matchedVia,
      limitCount,
      status,
    })
  })

  const priority = { rise: 3, accent: 2, fall: 1, neutral: 0 }
  return rows.sort(
    (a, b) => (priority[b.status.cls] - priority[a.status.cls]) || (b.newsHits.length - a.newsHits.length)
  )
}

export function filterResonanceRows(rows, filter) {
  if (filter === 'all') return rows
  return rows.filter(row => row.status.key === filter)
}

/**
 * 个人自选股与自定义关键词新闻检索（仅检索客观提及，不作推荐）
 */
export function matchWatchlistNews(watchItems = [], newsList = []) {
  const safeNews = Array.isArray(newsList) ? newsList : []
  return (Array.isArray(watchItems) ? watchItems : [])
    .map(item => {
      const name = String(item?.name || '').trim()
      const code = String(item?.code || '').trim()
      if (!name && !code) return null
      const hits = safeNews.filter(n => {
        const hay = `${n?.title || ''} ${n?.content || ''}`
        return (name && hay.includes(name)) || (code && hay.includes(code))
      })
      return { name: name || code, code, isCustom: Boolean(item?.isCustom), hits }
    })
    .filter(Boolean)
}

/**
 * 从当日热点板块龙头与涨停股池中查找新闻文中提及标的的客观行情（无匹配则返回 null，绝不编造）
 */
export function resolveAssetQuote(assetName, hotSectors = [], limitGroups = []) {
  const target = String(assetName || '').trim()
  if (!target) return null

  for (const g of limitGroups || []) {
    for (const st of g?.stocks || []) {
      if (st?.name === target && st?.code) {
        return {
          code: String(st.code).padStart(6, '0'),
          name: st.name,
          changePct: st.changePct ?? null,
          netMoneyFlow: st.mainNetInflow ?? null,
        }
      }
    }
  }

  for (const sec of hotSectors || []) {
    if (sec?.leaderStock === target && sec?.leaderCode) {
      return {
        code: String(sec.leaderCode).padStart(6, '0'),
        name: sec.leaderStock,
        changePct: sec.leaderChange ?? null,
        netMoneyFlow: null,
      }
    }
  }

  return null
}
