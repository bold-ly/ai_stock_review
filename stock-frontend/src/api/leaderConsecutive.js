import request from '@/utils/request'

/**
 * 模拟延迟
 * @param {number} ms 
 */
const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms))

/**
 * 获取连板龙头图表数据 (Mock)
 * @param {Object} params 
 */
export async function getLeaderConsecutiveChart(params = {}) {
  await delay(500)
  
  // Mock 数据构造
  const dates = ['5月6日', '5月7日', '5月8日', '5月11日', '5月12日', '5月13日', '5月14日', '5月15日', '5月18日', '5月19日', '5月20日', '5月21日', '5月22日', '5月25日', '5月26日', '5月27日', '5月28日', '5月29日', '6月1日', '6月2日', '6月3日']
  
  const series = {
    first: [4, 5, 4, 5, 5, 6, 5, 6, 6, 7, 8, 7, 5, 4, 3, 3, 3, 4, 5, 4, 3],
    second: [3, 3, 3, 4, 4, 4, 4, 5, 4, 5, 6, 3, 2, 3, 2, 2, 3, 3, 2, 2, 2],
    highest300: [1, 2, 1, 1, 2, 2, 2, 1, 1, 2, 1, 2, 3, 1, 1, 1, 1, 1, 2, 2, 2]
  }

  const labels = {
    first: ['4连板(3只)', '金锬股份(5)', '福达合金(4)', '大唐发电(5)', '大唐发电(5)', '大唐发电(6)', '蒙娜丽莎(5)', '利仁科技(6)', '利仁科技(6)', '利仁科技(7)', '利仁科技(8)', '威龙股份(7)', '威龙股份(5)', '四环生物(4)', '3连板(4只)', '3连板(3只)', '中京电子(3)', '4连板(3只)', '5连板(2只)', '4连板(2只)', '3连板(2只)'],
    second: ['3连板(3只)', '3连板(2只)', '3连板(4只)', '大唐发电(4)', '4连板(2只)', '4连板(2只)', '利仁科技(4)', '威龙股份(5)', '4连板(2只)', '威龙股份(5)', '威龙股份(6)', '威龙股份(3)', '金利华电(2)', '恒林股份(3)', '2连板(8只)', '2连板(5只)', '天地在线(3)', '3连板(2只)', '泓淋电力(2)', '节能铁汉(2)', '2连板(6只)'],
    highest300: ['1连板(12只)', '德林海(2)', '1连板(7只)', '1连板(15只)', '汉邦高科(2)', '线上线下(2)', '中船特气(2)', '1连板(8只)', '1连板(9只)', '弘信电子(2)', '1连板(16只)', '1连板(8只)', '金利华电(3)', '1连板(12只)', '1连板(4只)', '百纳千成(1)', '1连板(9只)', '1连板(4只)', '泓淋电力(2)', '节能铁汉(2)', '2连板(6只)']
  }

  const tooltips = {}
  dates.forEach((date, i) => {
    tooltips[date] = {
      first: [
        { name: '金利华电', boards: series.first[i], reason: '航天' },
        { name: '大众交通', boards: series.first[i], reason: '国产芯片' },
        { name: '四环生物', boards: series.first[i], reason: 'ST摘帽' },
        { name: '龙星化工', boards: series.first[i], reason: '机器人' }
      ].slice(0, Math.max(1, i % 3 + 1)),
      second: [
        { name: '恒林股份', boards: series.second[i], reason: '家居' },
        { name: '中京电子', boards: series.second[i], reason: '电子' }
      ].slice(0, Math.max(1, i % 2 + 1)),
      highest300: [
        { name: '德林海', boards: series.highest300[i], reason: '环保' }
      ]
    }
  })

  return {
    code: 200,
    data: { dates, series, labels, tooltips },
    msg: 'success'
  }
}

/**
 * 获取连板龙头表格详细数据 (Mock)
 * @param {Object} params 
 */
export async function getLeaderConsecutiveTable(params = {}) {
  await delay(500)
  
  const mockCard = (name, code, boards, tag, type) => ({
    name,
    code,
    firstLimitTime: '09:25:00',
    reason: '光通信',
    info: '光模块透镜固定用胶+电子胶+半导体',
    desc: '涨停分析公司电子胶板块光模块透镜固定用胶、底填胶等产品已经进入半导体及汽车电子领域小批量供货',
    boards,
    tag,
    type // 'first', 'second', 'highest300'
  })

  const dates = ['2026-06-03', '2026-06-02', '2026-06-01', '2026-05-29', '2026-05-28']
  
  const data = dates.map((date, index) => {
    return {
      date,
      first: [
        mockCard('天洋新材', '603330', 3, '强势连板，关注持续性', 'first'),
        ...(index % 2 === 0 ? [mockCard('金利华电', '300069', 3, '换手连板', 'first')] : [])
      ],
      second: [
        mockCard('天洋新材', '603330', 2, '初步连板，观察后续表现', 'second'),
        ...(index % 2 === 0 ? [mockCard('四环生物', '000518', 2, '首板晋级', 'second'), mockCard('大众交通', '600611', 2, '量价齐升', 'second')] : [])
      ],
      highest300: [
        mockCard('天洋新材', '603330', 3, '强势连板，关注持续性', 'highest300')
      ]
    }
  })

  return {
    code: 200,
    data,
    msg: 'success'
  }
}
