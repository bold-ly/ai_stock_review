/**
 * 获取东方财富个股详情链接
 * @param {string|number} code - 股票代码 (例如 "000001")
 * @returns {string} 东方财富的网页链接
 */
export function getEastMoneyUrl(code) {
  if (!code) return '#'
  const codeStr = String(code).trim()
  
  // 已经是带有字母前缀的情况，或者非6位数
  if (codeStr.length !== 6 || /[a-zA-Z]/.test(codeStr)) {
    return `https://quote.eastmoney.com/${codeStr}.html`
  }
  
  let prefix = ''
  // 6打头为沪市，8、4和92打头为北交所，其余(0和3)为深市
  if (codeStr.startsWith('6')) {
    prefix = 'sh'
  } else if (codeStr.startsWith('8') || codeStr.startsWith('4') || codeStr.startsWith('92')) {
    prefix = 'bj'
  } else {
    prefix = 'sz'
  }
  
  return `https://quote.eastmoney.com/${prefix}${codeStr}.html`
}

/**
 * 清洗并提取标准 6 位股票代码（兼容 sh/sz/bj 前缀及 .SH/.SZ/.BJ 后缀）
 * @param {string|number} code - 原始股票代码
 * @returns {string} 标准 6 位代码，无效时返回空字符串
 */
export function normalizeStockCode(code) {
  if (code === null || code === undefined) return ''
  const raw = String(code).trim()
  if (!raw) return ''
  const match = raw.match(/^(?:(?:sh|sz|bj)(\d{6})|(\d{6})(?:\.(?:sh|sz|bj))?)$/i)
  return match ? (match[1] || match[2]) : ''
}
