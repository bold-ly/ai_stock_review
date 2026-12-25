import request from '@/utils/request'

/**
 * 格式化成交额：将元转为亿/万，保留两位小数
 */
function formatAmount(val) {
  if (val == null || val === '--' || val === '') return '--'
  const num = Number(val)
  if (isNaN(num) || num === 0) return '--'
  if (num >= 1e8) return (num / 1e8).toFixed(2) + '亿'
  if (num >= 1e4) return (num / 1e4).toFixed(2) + '万'
  return num.toFixed(2)
}

function formatLimitTime(timeStr) {
  if (!timeStr || timeStr === '--') return '--'
  const s = String(timeStr).trim()
  if (/^\d{6}$/.test(s)) return `${s.slice(0, 2)}:${s.slice(2, 4)}:${s.slice(4, 6)}`
  return s
}

function formatPrice(val) {
  const num = Number(val)
  return Number.isFinite(num) && num > 0 ? num.toFixed(2) : '--'
}

function formatBoard(stock = {}) {
  if (stock.record && stock.record !== '--') return stock.record
  const count = Number(stock.boardCount)
  return Number.isFinite(count) && count > 0 ? `${count}板` : '--'
}

function toYi(val) {
  const num = Number(val)
  if (!Number.isFinite(num) || num === 0) return 0
  if (Math.abs(num) >= 1e6) return num / 1e8
  return num
}

function formatThemeFlow(val) {
  const yi = toYi(val)
  if (!yi) return '--'
  return `${yi > 0 ? '+' : ''}${yi.toFixed(2)}亿`
}

function mapStock(stock = {}, index = 0) {
  const boardCount = Number(stock.boardCount ?? stock.board_count ?? 0) || 0
  return {
    date: stock.date || '',
    code: stock.code || '',
    name: stock.name || '',
    changePct: stock.changePct ?? 0,
    turnover: stock.turnover || '--',
    amountText: formatAmount(stock.amount),
    latestPrice: formatPrice(stock.latestPrice ?? stock.latest_price),
    firstTime: formatLimitTime(stock.firstTime || stock.first_limit_time || '--'),
    boardCount,
    boardText: formatBoard({ ...stock, boardCount }),
    rank: index + 1,
  }
}

/**
 * 获取预期热点事件列表（从当日新闻中提取含未来日期的事件）
 * @param {Object} params
 * @param {string} params.date - 查询日期 YYYY-MM-DD
 * @returns {Promise}
 */
export function getExpectedHotSpots(params = {}, signal) {
  return request({
    url: '/api/v1/news/expected-hotspots',
    method: 'get',
    params: {
      trade_date: params.date || undefined,
      days_ahead: params.daysAhead || undefined,
    },
    signal,
    timeout: 60000,
  })
}

/**
 * 获取每日新闻热点个股（调用 /intel/limit-stocks，展开分组后分页返回）
 * @param {Object} params
 * @param {string} params.date     - 查询日期 YYYY-MM-DD
 * @param {number} params.page     - 当前页（从1开始）
 * @param {number} params.pageSize - 每页条数
 * @returns {Promise<{success, data: {list, total}}>}
 */
export async function getDailyNewsHotStocks(params = {}) {
  const page = params.page || 1
  const pageSize = params.pageSize || 10

  const res = await request({
    url: '/api/v1/news/intel/limit-stocks',
    method: 'get',
    params: {
      trade_date: params.date || undefined,
      group_limit: 20,   // 后端限制最大 20 个板块
      stock_limit: 100,  // 后端限制最大 100 只
    },
    timeout: 60000,
  })

  if (!res || !res.success) {
    return { success: false, data: { list: [], total: 0, groups: [] } }
  }

  // 展开分组：groups[] -> 扁平列表，每行注入板块名和组内排名
  const groups = res.data?.groups || []
  const flatList = []

  groups.forEach((group) => {
    const stocks = group.stocks || []
    stocks.forEach((stock, index) => {
      const mapped = mapStock(stock, index)
      flatList.push({
        date:        mapped.date,
        sectorName:  group.name || '',
        stockCode:   mapped.code,
        stockName:   mapped.name,
        increasePct: mapped.changePct,
        turnover:    mapped.turnover,
        volume:      mapped.amountText,
        latestPrice: mapped.latestPrice,
        firstTime:   mapped.firstTime,
        boardCount:  mapped.boardCount,
        boardText:   mapped.boardText,
        rank:        mapped.rank,
      })
    })
  })

  // 前端分页（兼容旧调用）；页面优先使用 groups 做题材分组展示
  const total = flatList.length
  const start = (page - 1) * pageSize
  const list  = flatList.slice(start, start + pageSize)

  return {
    success: true,
    data: {
      list,
      total,
      groups: groups.map((group) => {
        const flowYi = toYi(group.netMoneyFlow)
        return {
          name: group.name || '',
          netMoneyFlow: flowYi,
          flowText: formatThemeFlow(group.netMoneyFlow),
          turnover: group.turnover,
          stocks: (group.stocks || []).map((stock, index) => mapStock(stock, index)),
        }
      }),
    },
  }
}
