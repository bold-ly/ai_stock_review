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
      request({ url: '/api/v1/lhb/bias-trend', method: 'get', params }),
      request({ url: '/api/v1/sentiment-limit-switch/switching-nodes', method: 'get', params })
    ]).then(([structRes, promoRes, reasonCountRes, reasonRatioRes, lhbBiasRes, switchRes]) => {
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

      // 切换节点：真实 API 数据 → 前端期望格式
      const rawNodes = switchRes.data?.nodes || []
      const switchingNodes = rawNodes.map(node => ({
        date: node.date,
        rules: node.signals || [],
        summary: node.summary || '',
        details: node.details || null
      }))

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
          switchingNodes,
        }
      })
    }).catch(reject)
  })
}
