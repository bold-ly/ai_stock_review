import request from '@/utils/request'

/**
 * 模拟延迟
 * @param {number} ms 
 */
const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms))

/**
 * 获取涨停龙头数据 (Mock)
 * @param {Object} params 
 * @param {string} params.date - 基准日期
 * @param {string} params.type - 股票类型
 */
export async function getLeaderLimitUpData(params = {}) {
  await delay(500)
  
  const mockCard = (rank, name, code, limitTime, price, change, sealAmount, turnover, netAmount, gene, sectors, tag) => ({
    rank,
    name,
    code,
    limitTime,
    price,
    change,
    sealAmount,
    turnover,
    netAmount,
    gene,
    sectors, // 数组
    tag
  })

  // 生成8天的列
  const columns = [
    { date: '06/04', dayOfWeek: '周四', isLatest: true, total: 66 },
    { date: '06/03', dayOfWeek: '周三', isLatest: false, total: 67 },
    { date: '06/02', dayOfWeek: '周二', isLatest: false, total: 119 },
    { date: '06/01', dayOfWeek: '周一', isLatest: false, total: 66 },
    { date: '05/29', dayOfWeek: '周五', isLatest: false, total: 66 },
    { date: '05/28', dayOfWeek: '周四', isLatest: false, total: 66 },
    { date: '05/27', dayOfWeek: '周三', isLatest: false, total: 66 },
    { date: '05/26', dayOfWeek: '周二', isLatest: false, total: 66 }
  ]

  const data = columns.map(col => {
    return {
      ...col,
      stocks: [
        mockCard(1, '华锋股份', '002806', '09:31:20', '18.49', '+9.99%', '2亿', '4.0%', '1亿', '78', ['高压快充', '被动元件'], '7天5板'),
        mockCard(2, '红星发展', '600367', '09:31:20', '18.49', '+9.99%', '2亿', '4.0%', '-1亿', '78', ['高压快充', '被动元件'], '7天5板'),
        mockCard(3, '红星发展', '600367', '09:31:20', '18.49', '+9.99%', '2亿', '4.0%', '-1亿', '78', ['高压快充', '被动元件'], '7天5板'),
        mockCard(4, '红星发展', '600367', '09:31:20', '18.49', '+9.99%', '2亿', '4.0%', '-1亿', '78', ['高压快充', '被动元件'], '7天5板'),
        mockCard(5, '特一药业', '002728', '09:35:00', '15.20', '+10.01%', '1.5亿', '5.2%', '5000万', '80', ['中药', '医药商业'], '3天2板')
      ]
    }
  })

  return {
    code: 200,
    data,
    msg: 'success'
  }
}
