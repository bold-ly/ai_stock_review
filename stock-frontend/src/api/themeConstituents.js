import request from '@/utils/request'

/**
 * 获取指定概念板块成分股（按所属行业分组，含真实涨停标记与熔断降级状态）
 * @param {Object} params
 * @param {string} params.board_code - 板块代码，如 BK1184
 * @param {string} [params.trade_date] - 涨停池关联交易日 YYYY-MM-DD
 * @param {Object} [options]
 */
export function getThemeConstituents(params = {}, options = {}) {
  return request({
    url: '/api/v1/theme/constituents',
    method: 'get',
    params,
    signal: options.signal,
    _silent: Boolean(options.silent),
    timeout: 20000,
  })
}

/**
 * 纯读本地日线批量获取近 N 日迷你 K 线（用于成分股列表）
 * @param {Object} payload
 * @param {string[]} payload.codes - 6 位股票代码数组（上限 100）
 * @param {number} [payload.days=15] - 天数 5~30
 * @param {Object} [options]
 */
export function getThemeMiniKlines(payload = {}, options = {}) {
  return request({
    url: '/api/v1/theme/mini-klines',
    method: 'post',
    data: payload,
    signal: options.signal,
    _silent: Boolean(options.silent),
    timeout: 20000,
  })
}

/**
 * 纯读本地 unified_news_item 检索题材与核心成分股近 14 日相关新闻
 * @param {Object} params
 * @param {string} params.board_code - 板块代码，如 BK0655
 * @param {string} [params.board_name] - 题材名称（可选）
 * @param {string} [params.trade_date] - 交易日 YYYY-MM-DD
 * @param {number} [params.days=14] - 近 N 日
 * @param {number} [params.limit=20] - 每路（题材匹配 / 成分股关联）最多返回条数
 * @param {Object} [options]
 */
export function getThemeNews(params = {}, options = {}) {
  return request({
    url: '/api/v1/theme/news',
    method: 'get',
    params,
    signal: options.signal,
    _silent: Boolean(options.silent),
    timeout: 15000,
  })
}
