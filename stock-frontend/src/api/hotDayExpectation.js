export function getExpectedHotSpots(params) {
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve({
        code: 200,
        success: true,
        data: [
          {
            summary: '6月12日，2026财新夏季峰会将在香港举行。',
            eventDate: '2026-06-12',
            relatedTheme: '券商 (-0.88%)'
          },
          {
            summary: '6月16日至20日，2026年中国-廊坊国际经济贸易洽谈会将在河北省廊坊市举行',
            eventDate: '2026-06-16',
            relatedTheme: '智能物流 (-1.34%)'
          },
          {
            summary: '6月23日至25日，世界经济论坛第十七届新领军者年会（夏季达沃斯论坛）将在辽宁大连举办。',
            eventDate: '2026-06-23',
            relatedTheme: '人工智能 (-0.68%)'
          },
          {
            summary: '6月23日至24日，中信证券-中信证券国际2026年东北亚投资论坛将在首尔举行。',
            eventDate: '2026-06-23',
            relatedTheme: '半导体 (2.45%)'
          },
          {
            summary: '6月24日至25日，人工智能时代的全球治理与金融监管会议将在北京举行。',
            eventDate: '2026-06-24',
            relatedTheme: '人工智能 (-0.68%)'
          },
          {
            summary: '6月25日，CIAS 2026第九届中国新能源汽车产业智峰会将在广东举行。',
            eventDate: '2026-06-25',
            relatedTheme: '汽车整车 (-0.86%)'
          },
          {
            summary: '6月28日，第三届中国公司金融夏季论坛将在武汉举办。',
            eventDate: '2026-06-28',
            relatedTheme: '券商 (-0.88%)'
          }
        ]
      })
    }, 400)
  })
}

export function getDailyNewsHotStocks(params) {
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve({
        code: 200,
        success: true,
        data: {
          total: 72,
          list: [
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '000725',
              stockName: '京东方 A',
              increasePct: 3.29,
              turnover: '8.2%',
              volume: '170.67亿',
              rank: 1
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '002156',
              stockName: '通富微电',
              increasePct: 9.99,
              turnover: '5.45%',
              volume: '57.23亿',
              rank: 2
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '300433',
              stockName: '蓝思科技',
              increasePct: 8.1,
              turnover: '4.7%',
              volume: '102.39亿',
              rank: 3
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '002475',
              stockName: '立讯精密',
              increasePct: 1.58,
              turnover: '2.9%',
              volume: '181.15亿',
              rank: 4
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '300136',
              stockName: '信维通信',
              increasePct: 4.75,
              turnover: '8.9%',
              volume: '70.77亿',
              rank: 5
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '000063',
              stockName: '中兴通讯',
              increasePct: 1.4,
              turnover: '5.08%',
              volume: '76.42亿',
              rank: 6
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '600330',
              stockName: '天通股份',
              increasePct: 0.53,
              turnover: '11.99%',
              volume: '48.40亿',
              rank: 7
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '002241',
              stockName: '歌尔股份',
              increasePct: 1.31,
              turnover: '4.68%',
              volume: '39.87亿',
              rank: 8
            },
            {
              date: '2026-06-03',
              sectorName: '智能穿戴',
              stockCode: '002938',
              stockName: '鹏鼎控股',
              increasePct: -3.11,
              turnover: '2.09%',
              volume: '53.43亿',
              rank: 9
            },
            {
              date: '2026-06-03',
              sectorName: 'AI智能体',
              stockCode: '000988',
              stockName: '华工科技',
              increasePct: 4.84,
              turnover: '7.38%',
              volume: '116.74亿',
              rank: 1
            },
            {
              date: '2026-06-03',
              sectorName: 'AI智能体',
              stockCode: '000063',
              stockName: '中兴通讯',
              increasePct: 1.4,
              turnover: '5.08%',
              volume: '76.42亿',
              rank: 2
            }
          ]
        }
      })
    }, 400)
  })
}
