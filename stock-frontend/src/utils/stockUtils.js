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
  // 6打头为沪市，8和4打头为北交所，其余(0和3)为深市
  if (codeStr.startsWith('6')) {
    prefix = 'sh'
  } else if (codeStr.startsWith('8') || codeStr.startsWith('4')) {
    prefix = 'bj'
  } else {
    prefix = 'sz'
  }
  
  return `https://quote.eastmoney.com/${prefix}${codeStr}.html`
}
