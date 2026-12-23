export const DASHBOARD_AI_BRIEF_KEY = 'dashboardAiBrief'

export const AI_BRIEF_PENDING_TEXT = '待 AI 研判更新（交易日盘前 09:05、盘中每 30 分钟及盘后 15:20 自动生成）'

/**
 * 读取顶部「今日 30 秒 AI 盘面总结」共享响应中的单张卡片 AI 研判文本。
 * 未生成时返回空字符串，严禁使用本地规则模板冒充大模型输出。
 */
export function pickCardAiBrief(briefRef, cardKey) {
  const val = briefRef?.value?.summary?.cards?.[cardKey]
  return typeof val === 'string' && val.trim() ? val.trim() : ''
}
