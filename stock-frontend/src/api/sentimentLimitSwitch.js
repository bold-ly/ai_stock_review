import request from '@/utils/request'

// Fetch structure from real API, keep others as mock for now
export function getLimitSwitchData(params) {
  return new Promise((resolve, reject) => {
    // 并发请求真实数据
    Promise.all([
      request({ url: '/api/v1/sentiment-limit-switch/structure', method: 'get', params }),
      request({ url: '/api/v1/sentiment-limit-switch/promotion', method: 'get', params })
    ]).then(([structRes, promoRes]) => {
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
          reasonCount: {},
          reasonRatio: {},
          dragonTiger: {},
          switchingNodes: []
        }
      })
    }).catch(reject)
  })
}
