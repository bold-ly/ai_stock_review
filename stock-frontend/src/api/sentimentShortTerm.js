import request from '@/utils/request'

/**
 * 获取短线交易情绪分析数据
 * 在实际对接时，替换为真实的 API 请求
 */
export function getShortTermSentimentData(params) {
  return new Promise((resolve) => {
    setTimeout(() => {
      // Mock data based on the screenshot
      const dates = [
        '05月07日', '05月08日', '05月11日', '05月12日', '05月13日',
        '05月14日', '05月15日', '05月18日', '05月19日', '05月20日',
        '05月21日', '05月22日', '05月25日', '05月26日', '05月27日',
        '05月28日', '05月29日', '06月01日', '06月02日', '06月03日'
      ]
      
      const earnEffect = [5, 4, 3, 5, 6, 5, 5, 5, 8, 8, 5, 3.4, 3.1, 4, 3, 4, 5, 3, 1, 2] // 挣钱效应 黄线
      const dumpFactor = [3, 2.9, 3.6, 1.7, 3.3, 1.4, 3.3, 2.4, 2.7, 1.9, 1.0, 0, 1.0, 0.5, 0.9, 1.5, 0, 3.5, 1.0, 0] // 砸盘系数 红线
      const supportLine = [1.5, 1.5, 1.5, 1.0, 2.0, 1.0, 1.6, 0, 1.5, 1.5, 0, 2.5, 1.0, 0, 1.5, 0, 0, 2.0, 0.5, 1.0] // 辅助线 蓝线
      const sealAmount = [10, 0, 6, 14, 5, 3, 0, 10, 6.3, 4, 10, 0, 5, 4, 9, 3, 2.7, 7, 23, 2.1] // 封板金额 柱状

      const data = dates.map((date, index) => ({
        date,
        earnEffect: earnEffect[index],
        dumpFactor: dumpFactor[index],
        supportLine: supportLine[index],
        sealAmount: sealAmount[index]
      }))

      resolve({
        code: 200,
        success: true,
        data
      })
    }, 500)
  })
}

/**
 * 获取板数晋级率分析数据
 */
export function getPromotionRateData(params) {
  return new Promise((resolve) => {
    setTimeout(() => {
      // Mock data based on the screenshot
      const dates = [
        '05-07', '05-08', '05-11', '05-12', '05-13',
        '05-14', '05-15', '05-18', '05-19', '05-20',
        '05-21', '05-22', '05-25', '05-26', '05-27',
        '05-28', '05-29', '06-01', '06-02', '06-03'
      ]
      
      const rate1to2 = [20, 10, 15, 20, 25, 20, 15, 10, 20, 4.23, 10, 15, 20, 10, 20, 15, 10, 15, 20, 15]
      const rate2to3 = [15, 20, 35, 40, 35, 20, 10, 50, 40, 26.67, 30, 20, 15, 30, 40, 30, 20, 30, 15, 35]
      const rate3to4 = [10, 15, 40, 45, 50, 40, 100, 100, 40, 100, 0, 0, 0, 0, 0, 0, 100, 100, 0, 0]
      const rate4to5 = [0, 0, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 60, 0, 0, 0]
      const rate5to6 = [0, 0, 0, 0, 100, 0, 100, 0, 0, 100, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
      const rate6to7 = [0, 0, 0, 0, 0, 100, 0, 0, 100, 10, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
      const avgRate = [35, 22, 44, 42, 41.5, 33, 44, 51, 41, 40.15, 20, 33, 14, 25, 17, 12, 28, 35, 12, 18]

      // Detailed counts for the tooltip
      const generateDetails = (index, date) => ({
        '1板': Math.floor(Math.random() * 60) + 20,
        '2板': Math.floor(Math.random() * 15) + 3,
        '3板': Math.floor(Math.random() * 8) + 1,
        '4板': Math.floor(Math.random() * 5),
        '5板': Math.floor(Math.random() * 3),
        '6板': Math.floor(Math.random() * 2),
        '7板及以上': Math.floor(Math.random() * 2),
        // Force specific values for 05-20 to match screenshot tooltip
        ...(date === '05-20' ? {
          '1板': 52,
          '2板': 3,
          '3板': 4,
          '4板': 1,
          '5板': 1,
          '6板': 1,
          '7板及以上': 1
        } : {})
      })

      const data = dates.map((date, index) => ({
        date,
        rates: {
          rate1to2: rate1to2[index],
          rate2to3: rate2to3[index],
          rate3to4: rate3to4[index],
          rate4to5: rate4to5[index],
          rate5to6: rate5to6[index],
          rate6to7: rate6to7[index],
          avgRate: avgRate[index]
        },
        details: generateDetails(index, date)
      }))

      resolve({
        code: 200,
        success: true,
        data
      })
    }, 500)
  })
}
