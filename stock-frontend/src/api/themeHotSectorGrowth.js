import request from '@/utils/request'

/**
 * 获取热点板块涨幅数据
 * 预留接口，当前使用 Mock 数据
 * @param {Object} params - 查询参数
 * @param {string} params.date - 日期 YYYY-MM-DD
 * @param {number} params.page - 当前页码
 * @param {number} params.pageSize - 每页条数
 */
export function getHotSectorGrowth(params) {
  // TODO: 替换为真实的 API 请求
  // return request({
  //   url: '/api/theme/hot-sector-growth',
  //   method: 'get',
  //   params
  // })

  return new Promise((resolve) => {
    setTimeout(() => {
      const mockData = {
        total: 6234,
        items: [
          {
            stockCode: '601138',
            stockName: '工业富联',
            sector: '云计算数据中心,光通信',
            explanation: '消息称鸿海集团“全光CPO交换机机柜”已提前向大客户英伟达交货，且出货目标从原先预估的2026年超过1万台，大幅上修至2026至2027年合计超过5万台',
            limitPrice: 20.01,
            changePct: 9.40,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 15877.26,
            firstSealTime: '--',
            turnoverRate: 1.89
          },
          {
            stockCode: '300308',
            stockName: '中际旭创',
            sector: '光通信',
            explanation: '公司为谷歌光模块主供应商，硅光、1.6T产品均已量产，公司预计2024年400G和800G出货量将有显著增长',
            limitPrice: 165.00,
            changePct: 12.45,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 13224.40,
            firstSealTime: '--',
            turnoverRate: 2.58
          },
          {
            stockCode: '300502',
            stockName: '新易盛',
            sector: '光通信',
            explanation: '公司1.6T光模块订单相对于去年增幅很大',
            limitPrice: 110.00,
            changePct: 8.88,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 6619.64,
            firstSealTime: '--',
            turnoverRate: 4.32
          },
          {
            stockCode: '300394',
            stockName: '天孚通信',
            sector: '光通信',
            explanation: '公司基于EML的单波200G光发射器件已经小批量供应，开始研发高密度多通道阵列FA及连接器',
            limitPrice: 157.00,
            changePct: 6.56,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 3553.62,
            firstSealTime: '--',
            turnoverRate: 6.04
          },
          {
            stockCode: '603993',
            stockName: '洛阳钼业',
            sector: '有色金属',
            explanation: '全球前十大铜生产商、第一大钴生产商；公司收购 Lumina Gold 拥有的厄瓜多尔凯歌豪...',
            limitPrice: 19.74,
            changePct: 7.17,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 3446.77,
            firstSealTime: '--',
            turnoverRate: 2.00
          },
          {
            stockCode: '002938',
            stockName: '鹏鼎控股',
            sector: 'PCB板',
            explanation: '1、公司是全球第一大PCB公司，苹果的核心供应商，拟投资80亿元建设淮安产业园，深...',
            limitPrice: 111.82,
            changePct: 8.21,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 2582.41,
            firstSealTime: '10:59:51',
            turnoverRate: 3.11
          },
          {
            stockCode: '002463',
            stockName: '沪电股份',
            sector: 'PCB板',
            explanation: '国内规模最大、技术实力最强的PCB制造商之一',
            limitPrice: 130.92,
            changePct: 6.86,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 2517.34,
            firstSealTime: '--',
            turnoverRate: 4.36
          },
          {
            stockCode: '300408',
            stockName: '三环集团',
            sector: '被动元件',
            explanation: '1、国内电子陶瓷元件龙头；公司核心产品为多层片式陶瓷电容器（MLCC）；2、公司与...',
            limitPrice: 134.40,
            changePct: 6.98,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 2513.02,
            firstSealTime: '--',
            turnoverRate: 4.66
          },
          {
            stockCode: '601066',
            stockName: '中信建投',
            sector: '大金融',
            explanation: '投行业务是公司的核心和优势业务，与中信证券完成高管互换',
            limitPrice: 25.81,
            changePct: 6.21,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 1676.53,
            firstSealTime: '--',
            turnoverRate: 1.42
          },
          {
            stockCode: '688498',
            stockName: '源杰科技',
            sector: '光通信',
            explanation: '公司主营业务为光芯片，CW 70mW激光器等产品实现批量交付，适用于数据中心高速场...',
            limitPrice: 206.91,
            changePct: 12.43,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 1483.20,
            firstSealTime: '--',
            turnoverRate: 6.42
          },
          {
            stockCode: '600522',
            stockName: '中天科技',
            sector: '光通信',
            explanation: '公司多项AI算力光纤光缆产品取得突破性进展',
            limitPrice: 42.89,
            changePct: 8.89,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 1463.81,
            firstSealTime: '13:36:15',
            turnoverRate: 11.77
          },
          {
            stockCode: '600160',
            stockName: '巨化股份',
            sector: '其他',
            explanation: '国内氟化工龙头，产品可以用于液冷服务器制冷',
            limitPrice: 38.23,
            changePct: 5.26,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 1032.11,
            firstSealTime: '--',
            turnoverRate: 4.64
          },
          {
            stockCode: '300620',
            stockName: '光库科技',
            sector: '光通信',
            explanation: '1、公司在光博会上展示了其与Calient合作的MEMS方案OCS交换机整机产品。2、公司...',
            limitPrice: 320.01,
            changePct: 14.84,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 790.75,
            firstSealTime: '--',
            turnoverRate: 11.49
          },
          {
            stockCode: '603296',
            stockName: '华勤技术',
            sector: 'AI PC',
            explanation: '公司是专业从事智能硬件产品，涵盖笔记本电脑、平板电脑等智能硬件产品',
            limitPrice: 124.57,
            changePct: 6.43,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 710.66,
            firstSealTime: '--',
            turnoverRate: 9.48
          },
          {
            stockCode: '688519',
            stockName: '南亚新材',
            sector: 'PCB板',
            explanation: '1、公司积极开展光模块产品项目开发，研究适用于200G、400G光电通信网络芯片的光...',
            limitPrice: 38.00,
            changePct: 9.91,
            daysBoards: '--',
            consecutiveBoards: '--',
            circulatingMarketCap: 558.75,
            firstSealTime: '--',
            turnoverRate: 3.31
          }
        ]
      }
      
      // 根据分页参数截取数据
      const start = (params.page - 1) * params.pageSize
      const end = start + params.pageSize
      const pagedItems = mockData.items.slice(0, params.pageSize) // 模拟分页返回
      
      resolve({
        code: 200,
        success: true,
        data: {
          total: mockData.total,
          items: pagedItems
        }
      })
    }, 500)
  })
}