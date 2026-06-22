import request from '@/utils/request'

// 获取涨停梯队分布矩阵 (假数据)
export function getEchelonMatrix(params) {
  // 预留真实接口
  // return request({ url: '/api/v1/leader-echelon/matrix', method: 'get', params })
  
  return Promise.resolve({
    success: true,
    data: {
      dates: ['06/05', '06/04', '06/03', '06/02', '06/01', '05/29', '05/28', '05/27', '05/26', '05/25', '05/22', '05/21', '05/20', '05/19', '05/18', '05/15', '05/14', '05/13', '05/12', '05/11', '05/08', '05/07', '05/06'],
      rows: [
        {
          level: '1板',
          cells: [
            { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(67)' }, { text: '1板(62)' },
            { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }, { text: '1板(67)' }, { text: '1板(62)' },
            { text: '1板(67)' }, { text: '1板(62)' }, { text: '1板(67)' }
          ]
        },
        {
          level: '2板',
          cells: [
            { text: '2板(2)' }, { text: '2板(4)' }, { text: '2板(5)' }, { text: '2板(6)' }, { text: '2板(4)' }, { text: '2板(6)' }, { text: '2板(4)' }, { text: '2板(3)' }, { text: '2板(2)' }, { text: '2板(2)' },
            { text: '2板(3)' }, { text: '2板(1)' }, { text: '2板(5)' }, { text: '2板(3)' }, { text: '2板(4)' }, { text: '2板(5)' }, { text: '2板(4)' }, { text: '2板(4)' }, { text: '2板(5)' }, { text: '2板(5)' },
            { text: '2板(5)' }, { text: '2板(6)' }, { text: '2板(8)' }
          ]
        },
        {
          level: '3板',
          cells: [
            { text: '3板(2)', type: 3 }, { text: '3板(4)', type: 3 }, { text: '3板(5)', type: 3 }, { text: '3板(6)', type: 3 }, { text: '3板(4)', type: 3 }, { text: '3板(6)', type: 3 }, { text: '3板(10)', type: 3 }, { text: '3板(3)', type: 3 }, { text: '3板(2)', type: 3 }, { text: '恒林股份(培育钻石)' },
            { text: '3板(3)' }, { text: '3板(1)', type: 3 }, { text: '3板(5)', type: 3 }, { text: '3板(3)', type: 3 }, { text: '3板(4)', type: 3 }, { text: '3板(5)' }, { text: '3板(4)', type: 3 }, { text: '3板(4)', type: 3 }, { text: '3板(5)', type: 3 }, { text: '3板(5)', type: 3 },
            { text: '3板(5)', type: 3 }, { text: '3板(6)', type: 3 }, { text: '3板(8)', type: 3 }
          ]
        },
        {
          level: '4板',
          cells: [
            null, null, null, null, null, { text: '4板(6)' }, { text: '步步高(大消费)', type: 3 }, { text: '4板(3)' }, null, null,
            null, { text: '4板(2)', type: 2 }, null, null, null, { text: '北自科技(机器人)' }, { text: '4板(4)' }, null, null, null,
            { text: '4板(5)' }, null, { text: '4板(2)' }
          ]
        },
        {
          level: '5板',
          cells: [
            null, { text: '大有能源(其他)', type: 1 }, null, null, null, { text: '中京电子(PCB板)' }, null, { text: '5板(3)' }, null, null,
            null, { text: '合肥城建(国产芯片)', type: 2 }, null, null, null, { text: '蒙娜丽莎(其他)' }, null, { text: '5板(4)' }, null, null,
            { text: '5板(5)' }, null, { text: '5板(2)' }
          ]
        },
        {
          level: '6板',
          cells: [
            null, { text: '利仁科技(股权转让)', type: 1 }, null, { text: '中京电子(PCB板)', type: 2 }, null, null, null, { text: '威龙股份(股权转让)' }, null, null,
            null, { text: '合肥城建(国产芯片)', type: 2 }, null, null, null, { text: '蒙娜丽莎(其他)' }, null, { text: '6板(4)' }, null, null,
            { text: '6板(5)' }, null, { text: '6板(2)' }
          ]
        },
        {
          level: '7板',
          cells: [
            null, { text: '利仁科技(股权转让)', type: 1 }, null, { text: '中京电子(PCB板)', type: 2 }, null, null, null, { text: '威龙股份(股权转让)' }, null, null,
            null, { text: '合肥城建(国产芯片)', type: 2 }, null, null, null, { text: '蒙娜丽莎(其他)' }, null, { text: '6板(4)' }, null, null,
            { text: '6板(5)' }, null, { text: '6板(2)' }
          ]
        },
        {
          level: '8板',
          cells: [
            null, { text: '利仁科技(股权转让)', type: 1 }, null, { text: '中京电子(PCB板)', type: 2 }, null, null, null, { text: '威龙股份(股权转让)' }, null, null,
            null, { text: '合肥城建(国产芯片)', type: 2 }, null, null, null, { text: '蒙娜丽莎(其他)' }, null, { text: '6板(4)' }, null, null,
            { text: '6板(5)' }, null, { text: '6板(2)' }
          ]
        },
        {
          level: '9板',
          cells: Array(23).fill(null)
        },
        {
          level: '10板',
          cells: Array(23).fill(null)
        }
      ]
    }
  })
}

// 获取每日涨停梯队明细 (假数据)
export function getDailyEchelon(params) {
  // 预留真实接口
  // return request({ url: '/api/v1/leader-echelon/daily', method: 'get', params })
  
  return Promise.resolve({
    success: true,
    data: {
      columns: [
        { date: '20260609(周二)', total: 52, rate: '13.0%' },
        { date: '20260608(周一)', total: 71, rate: '7.8%' },
        { date: '20260605(周五)', total: 71, rate: '7.8%' },
        { date: '20260604(周四)', total: 71, rate: '7.8%' },
        { date: '20260603(周三)', total: 71, rate: '7.8%' }
      ],
      rows: [
        {
          level: '6板',
          cells: [
            { 
              total: 1, rate: '0%', 
              stocks: [
                { name: '大有能源', code: '600403', time: '09:32:34', days: '6天6板', seal: '5882.66万', flow: '213.98亿', reason: '煤炭', desc: '煤炭+探矿开采+...', type: 1 }
              ] 
            },
            { total: 1, rate: '100%', stocks: [] },
            { total: 0, rate: '0%', stocks: [] },
            { total: 0, rate: '0%', stocks: [] },
            { total: 0, rate: '0%', stocks: [] }
          ]
        },
        {
          level: '5板',
          cells: [
            { total: 0, rate: '0%', stocks: [] },
            { total: 0, rate: '0%', stocks: [] },
            { 
              total: 1, rate: '33%', 
              stocks: [
                { name: '大有能源', code: '600403', time: '09:36:43', days: '5天5板', seal: '1698.16万', flow: '194.61亿', reason: '其他', desc: '系统规模大涨+煤...', type: 1 }
              ] 
            },
            { total: 0, rate: '0%', stocks: [] },
            { total: 0, rate: '0%', stocks: [] }
          ]
        },
        {
          level: '4板',
          cells: [
            { total: 0, rate: '0%', stocks: [] },
            { 
              total: 1, rate: '100%', 
              stocks: [
                { name: '中重科技', code: '603135', time: '09:48:32', days: '4天4板', seal: '4203.64万', flow: '97.14亿', reason: '机器人', desc: '机器人+商业航天+...' }
              ] 
            },
            { total: 0, rate: '0%', stocks: [] },
            { 
              total: 3, rate: '60%', 
              stocks: [
                { name: '大有能源', code: '600403', time: '09:25:00', days: '4天4板', seal: '1.10亿', flow: '176.92亿', reason: '煤炭', desc: '煤炭+河南质量...', type: 1 },
                { name: '天泽新材', code: '603330', time: '09:40:43', days: '4天4板', seal: '5625.86万', flow: '40.71亿', reason: '光通信', desc: '光模块透镜网应用...' },
                { name: 'XD红星...', code: '600367', time: '09:31:23', days: '8天6板', seal: '3511.29万', flow: '151.26亿', reason: '玻璃基板封装', desc: '碳酸锂涨价+玻璃...' }
              ] 
            },
            { total: 0, rate: '0%', stocks: [] }
          ]
        },
        {
          level: '3板',
          cells: [
            { 
              total: 1, rate: '10%', 
              stocks: [
                { name: '天玑数科', code: '002354', time: '09:33:48', days: '3天3板', seal: '3.45亿', flow: '131.03亿', reason: '机器人', desc: '物理AI+自身智能数据...' }
              ] 
            },
            { total: 2, rate: '25%', stocks: [] },
            { total: 3, rate: '17%', stocks: [] },
            { total: 2, rate: '17%', stocks: [] },
            { total: 6, rate: '0%', stocks: [] }
          ]
        }
      ]
    }
  })
}
