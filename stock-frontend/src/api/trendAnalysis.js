import request from '@/utils/request'

// 注意：以下接口为前端 Mock 数据，等后端接口完成后，取消注释 request 调用并删除 Promise.resolve 的 Mock 即可

/**
 * 获取涨停原因统计表格数据
 */
export function getTrendReasonStats(date, days) {
  // return request({
  //   url: '/api/v1/trend/reason-stats',
  //   method: 'get',
  //   params: { date, days }
  // })

  return Promise.resolve({
    code: 200,
    data: [
      {
        id: 1,
        reason: 'PCB板',
        stockCount: 8,
        sectorReason: '电子树脂等PCB材料持续涨价；行业振幅将受伟达下一代Vera Rubin机架PCB价值量大增',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/8 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 2,
        reason: '国产芯片',
        stockCount: 8,
        sectorReason: '长鑫存储过会；华为发布半导体新定律',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/8 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 3,
        reason: '机器人',
        stockCount: 6,
        sectorReason: '宇树科技科创板IPO过会；OpenAI官宣进军机器人赛道',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/6 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 4,
        reason: '云计算数据中心',
        stockCount: 5,
        sectorReason: '暂无',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/5 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 5,
        reason: '光通信',
        stockCount: 4,
        sectorReason: '英伟达Spectrum-X硅光交换机全面量产',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/4 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 6,
        reason: '其他',
        stockCount: 4,
        sectorReason: '暂无',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/4 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 7,
        reason: '人工智能大模型',
        stockCount: 3,
        sectorReason: '英伟达推出全球首款完全开放的全模态物理AI模型',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/3 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 8,
        reason: '智能电网',
        stockCount: 3,
        sectorReason: '南方电网用电负荷连续创新高',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/3 (0.0%)',
        totalVolume: '0.0亿'
      },
      {
        id: 9,
        reason: '航天',
        stockCount: 2,
        sectorReason: '航天巨头Space X即将上市',
        avgIncrease: '0.00%',
        maxIncrease: '+0.00%',
        minIncrease: '0.00%',
        winRate: '0/2 (0.0%)',
        totalVolume: '0.0亿'
      }
    ]
  })
}

/**
 * 获取某个涨停原因的个股详情弹窗数据
 */
export function getTrendReasonStockDetails(reason) {
  // return request({
  //   url: '/api/v1/trend/reason-stock-details',
  //   method: 'get',
  //   params: { reason }
  // })

  return Promise.resolve({
    code: 200,
    data: [
      { code: '000509', name: '华塑控股', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '002636', name: '金安国纪', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '002669', name: '康达新材', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '301630', name: '同宇新材', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '600110', name: '诺德股份', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '600500', name: '中化国际', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '603002', name: '宏昌电子', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' },
      { code: '605589', name: '圣泉集团', sector: 'PCB板', increase: '0.00%', maxIncrease: '+0.00%', minIncrease: '0.00%', volume: '0.0亿' }
    ]
  })
}

/**
 * 获取题材曲线图数据
 */
export function getTrendThemeCurve(date, days, keyword) {
  // return request({
  //   url: '/api/v1/trend/theme-curve',
  //   method: 'get',
  //   params: { date, days, keyword }
  // })

  const keywordName = keyword || '新能源'
  return Promise.resolve({
    code: 200,
    data: {
      dates: ['05/11', '05/12', '05/13', '05/14', '05/15', '05/18', '05/19', '05/20', '05/21', '05/22', '05/25', '05/26', '05/27', '05/28', '05/29', '06/01', '06/02', '06/03', '06/04', '06/05', '06/08', '06/09'],
      series: [
        {
          name: '第一名题材',
          data: [
            { value: 11, label: '智能电网' },
            { value: 23, label: '智能电网' },
            { value: 6, label: '机器人' },
            { value: 11, label: '国产芯片' },
            { value: 17, label: '机器人' },
            { value: 24, label: '国产芯片' },
            { value: 6, label: '机器人' },
            { value: 20, label: 'PCB板' },
            { value: 15, label: '国产芯片' },
            { value: 8, label: '机器人' },
            { value: 13, label: '智能电网' },
            { value: 12, label: '房地' },
            { value: 11, label: '人工智能大模型' },
            { value: 13, label: '光通信' },
            { value: 14, label: '机器人' },
            { value: 18, label: '国产芯片' },
            { value: 10, label: '机器人' },
            { value: 25, label: 'PCB板' },
            { value: 15, label: '国产芯片' },
            { value: 10, label: '机器人' },
            { value: 13, label: '智能电网' },
            { value: 18, label: 'PCB板' }
          ]
        },
        {
          name: '第二名题材',
          data: [
            { value: 9, label: '光通信' },
            { value: 20, label: '云计算数据中心' },
            { value: 6, label: '光通信' },
            { value: 10, label: '云计算数据中心' },
            { value: 13, label: '云计算数据中心' },
            { value: 8, label: '机器人' },
            { value: 5, label: '玻璃基板封装' },
            { value: 11, label: '被动元件' },
            { value: 14, label: '机器人' },
            { value: 5, label: 'PCB板' },
            { value: 9, label: '智能电网' },
            { value: 11, label: '大浦' },
            { value: 11, label: '云计算数据中心' },
            { value: 8, label: '机器人' },
            { value: 9, label: '国产芯片' },
            { value: 8, label: '机器人' },
            { value: 8, label: '人工智能大模型' },
            { value: 17, label: 'PCB板' },
            { value: 9, label: '光通信' },
            { value: 7, label: '机器人' },
            { value: 10, label: '云计算数据中心' },
            { value: 14, label: '机器人' }
          ]
        },
        {
          name: keywordName,
          data: [
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 3, label: '新能源汽车' },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName },
            { value: 0, label: keywordName }
          ]
        }
      ]
    }
  })
}
