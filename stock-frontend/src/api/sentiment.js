import request from '@/utils/request'

/**
 * 获取市场情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentData(params = {}) {
  return request({
    url: '/api/v1/sentiment/market',
    method: 'get',
    params,
    _silent: true,
    timeout: 900000 // 情绪数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史市场情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentDataFromDB(params = {}) {
  return request({
    url: '/api/v1/sentiment/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取市场情绪摘要
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentSummary(params = {}) {
  return request({
    url: '/api/v1/sentiment/summary',
    method: 'get',
    params
  })
}

/**
 * 获取涨停板数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitUpData(params = {}) {
  return request({
    url: '/api/v1/sentiment/limit-up',
    method: 'get',
    params
  })
}

/**
 * 获取跌停板数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitDownData(params = {}) {
  return request({
    url: '/api/v1/sentiment/limit-down',
    method: 'get',
    params
  })
}

/**
 * 测试市场情绪数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testSentimentDataMapping() {
  return request({
    url: '/api/v1/sentiment/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}

/**
 * 从数据库获取历史情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentFromDB(params = {}) {
  return request({
    url: '/api/v1/sentiment/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取涨跌停分时数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */

/**
 * 获取情绪周期图表数据 (预留Mock接口)
 * @param {Object} params - 查询参数
 * @param {string} params.startDate - 开始日期
 * @param {string} params.endDate - 结束日期
 * @returns {Promise}
 */
export function getSentimentCycleData(params = {}) {
  // TODO: 后续替换为真实后端接口
  return new Promise((resolve) => {
    setTimeout(() => {
      // 模拟生成 61 个交易日的数据
      const data = []
      let currentDate = new Date(params.startDate || '2026-03-04')
      
      for (let i = 0; i < 61; i++) {
        const month = String(currentDate.getMonth() + 1).padStart(2, '0')
        const day = String(currentDate.getDate()).padStart(2, '0')
        const dateStr = `${month}-${day}`
        
        data.push({
          date: dateStr,
          upCount: Math.floor(Math.random() * 80) + 20, // 涨停数
          downCount: Math.floor(Math.random() * 20),    // 跌停数
          streakCount: Math.floor(Math.random() * 25) + 5, // 连板数
          heightCount: Math.floor(Math.random() * 7) + 2,  // 高度板高度
          brokenCount: Math.floor(Math.random() * 40) + 10, // 炸板数
          marketUpCount: Math.floor(Math.random() * 4000) + 1000, // 市场上涨数
          marketDownCount: Math.floor(Math.random() * 3000) + 500, // 市场下跌数
          sma5MarketUp: (Math.random() * 40 + 20).toFixed(1), // SMA(5) 市场上涨数
          xma5MarketDown: (Math.random() * 30 + 10).toFixed(1), // XMA(5) 市场下跌数
          streakSuccessRate: Math.floor(Math.random() * 60) + 10, // 连板晋级率
          brokenRate: Math.floor(Math.random() * 50) + 10, // 炸板率
          marketUpRate: Math.floor(Math.random() * 10) - 5, // 市场涨幅(%)
          volume: Math.floor(Math.random() * 50) + 10 // 成交量(千亿)
        })
        
        // 增加一天
        currentDate.setDate(currentDate.getDate() + 1)
      }
      
      resolve({
        code: 200,
        success: true,
        data: data
      })
    }, 500)
  })
}
export function getTimeseries(params = {}) {
  return request({
    url: '/api/v1/sentiment/timeseries',
    method: 'get',
    params
  })
}