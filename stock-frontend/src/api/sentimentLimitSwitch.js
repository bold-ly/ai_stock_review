import request from '@/utils/request'

// Fetch structure from real API, keep others as mock for now
export function getLimitSwitchData(params) {
  return new Promise((resolve, reject) => {
    // 并发请求真实数据
    Promise.all([
      request({ url: '/api/v1/sentiment-limit-switch/structure', method: 'get', params }),
      request({ url: '/api/v1/sentiment-limit-switch/promotion', method: 'get', params }),
      request({ url: '/api/v1/sentiment-limit-switch/reason-count', method: 'get', params }),
      request({ url: '/api/v1/sentiment-limit-switch/reason-ratio', method: 'get', params }),
      request({ url: '/api/v1/lhb/bias-trend', method: 'get', params })
    ]).then(([structRes, promoRes, reasonCountRes, reasonRatioRes, lhbBiasRes]) => {
      const realStructure = structRes.data?.structure || {
        dates: [],
        limitUpCounts: [],
        limitDownCounts: [],
        boomRates: [],
        maxBoards: []
      }

      const realPromoData = promoRes.data?.promotion || {
        dates: [],
        yesterdayLimitUpAvgs: [],
        rate1To2s: [],
        rate2To3s: []
      }

      const realPromotion = {
        dates: realPromoData.dates,
        avgYields: realPromoData.yesterdayLimitUpAvgs,
        oneToTwoRates: realPromoData.rate1To2s,
        twoToThreeRates: realPromoData.rate2To3s
      }

      resolve({
        code: 200,
        data: {
          structure: realStructure,
          promotion: realPromotion,
          reasonCount: reasonCountRes.data?.reasonCount || { dates: [], series: [] },
          reasonRatio: reasonRatioRes.data?.reasonRatio || { dates: [], series: [] },
          dragonTiger: {
            dates: lhbBiasRes.data?.dates || [],
            series: lhbBiasRes.data?.series || [],
            institutionBias: lhbBiasRes.data?.biasRate || []
          },
          switchingNodes: [
            {
              date: '2026-06-01',
              rules: ['新题材放量 + 老主线降温', '炸板率偏高且空间板高度回落', '老主线连续两日换手且新线启动', '题材龙头高度断层'],
              summary: '【放量】 光通信 0 -> 13 | 【降温】 其他 17 -> 4 (-76.5%); 人工智能大模型 11 -> 0 (-100%); AI PC 10 -> 2 (-80%); 大消费 9 -> 2 (-77.8%) 【情绪】炸板51.6% 空间板4->3板...',
              details: {
                boomRate: {
                  current: '51.6%',
                  spaceBoard: '4 -> 3板',
                  limitUpCount: '64',
                  boomPoolCount: '21'
                },
                mainLine: {
                  declining: '房地产: T-2 11家 -> T-1 5家 -> 当日 3家',
                  new: '光通信: 前日 0家 -> 当日 13家'
                },
                leaderFault: [
                  '智能电网: 昨龙头 粤电力A (4板) -> 今该原因最高 1板',
                  'PCB板: 昨龙头 合微智能 (4板) -> 今该原因最高 1板',
                  '人工智能大模型: 昨龙头 大地在线 (3板) -> 今该原因最高 0板'
                ]
              }
            },
            {
              date: '2026-05-29',
              rules: ['新题材放量 + 老主线降温', '炸板率偏高且空间板高度回落', '老主线连续两日换手且新线启动', '题材龙头高度断层'],
              summary: '【放量】 光通信 0 -> 13 | 【降温】 其他 17 -> 4 (-76.5%); 人工智能大模型 11 -> 0 (-100%); AI PC 10 -> 2 (-80%); 大消费 9 -> 2 (-77.8%) 【情绪】炸板51.6% 空间板4->3板...',
              details: null
            }
          ]
        }
      })
    }).catch(reject)
  })
}
