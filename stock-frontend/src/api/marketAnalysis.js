import request from '@/utils/request'

/**
 * 市场分析 · 情绪连板与资金8态 API
 * 第一部分阶段提供结构对齐的样例数据，第二部分直接切换为后端 /api/v1/market-analysis/overview 接口
 */

export const ATTACK_STATES = [
  { key: 'addPos', label: '加仓', desc: '连续两日净买入且加码', color: '#f43f5e' },
  { key: 'newIn', label: '新进', desc: '前日无席位今日新进买入', color: '#fb7185' },
  { key: 'turnBuy', label: '转买', desc: '前日净卖出今日反手做多', color: '#f97316' },
  { key: 'cover', label: '回补', desc: '前期卖出后重新低吸回补', color: '#f59e0b' }
]

export const RETREAT_STATES = [
  { key: 'reducePos', label: '减仓', desc: '连续持仓但净买入缩减/小幅减持', color: '#10b981' },
  { key: 'turnSell', label: '转卖', desc: '前日净买入今日反手兑现', color: '#14b8a6' },
  { key: 'contSell', label: '续卖', desc: '连续两日净卖出持续派发', color: '#06b6d4' },
  { key: 'exit', label: '离场', desc: '昨日在榜今日大额清仓离场', color: '#64748b' }
]

/**
 * 计算单日资金 8 态汇总指标
 */
export function calcFund8Summary(row) {
  if (!row) {
    return { attackCount: 0, attackAmt: 0, retreatCount: 0, retreatAmt: 0, netAmt: 0, attackRatio: 50 }
  }
  const attackCount = ATTACK_STATES.reduce((s, st) => s + (row[st.key]?.c || 0), 0)
  const attackAmt = ATTACK_STATES.reduce((s, st) => s + (row[st.key]?.a || 0), 0)
  const retreatCount = RETREAT_STATES.reduce((s, st) => s + (row[st.key]?.c || 0), 0)
  const retreatAmt = RETREAT_STATES.reduce((s, st) => s + (row[st.key]?.a || 0), 0)
  const totalCount = attackCount + retreatCount
  const attackRatio = totalCount > 0 ? Math.round((attackCount / totalCount) * 1000) / 10 : 50
  return {
    attackCount,
    attackAmt: Number(attackAmt.toFixed(1)),
    retreatCount,
    retreatAmt: Number(retreatAmt.toFixed(1)),
    netAmt: Number((attackAmt + retreatAmt).toFixed(1)),
    attackRatio
  }
}

/**
 * 获取市场分析全景概览（真实后端接口）
 * @param {{ days?: number, forceRefresh?: boolean }} params
 */
export function getMarketAnalysisOverview(params = {}) {
  const { days = 30, forceRefresh = false } = params
  return request({
    url: '/api/v1/market-analysis/overview',
    method: 'get',
    params: { days, force_refresh: forceRefresh },
    timeout: 30000
  })
}

// 预留 request 引用以便第二部分直接启用
export { request }
