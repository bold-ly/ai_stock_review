import request from '@/utils/request'

/**
 * 题材搜索相关 API
 */

// KPL题材库详情查询 (用于弹窗)
export function getKplThemeDetail(keyword) {
  // TODO: 替换为真实的 API 请求
  // return request({
  //   url: '/api/theme/kpl-detail',
  //   method: 'get',
  //   params: { keyword }
  // })

  return new Promise((resolve) => {
    setTimeout(() => {
      resolve({
        code: 200,
        success: true,
        data: {
          title: 'AI硬件',
          createTime: '23-11-12创建',
          updateTime: '26-06-03更新',
          news: [
            { date: '2026年5月13日至15日', content: '应中国国家主席习近平邀请，美国总统特朗普将对中国进行国事访问，市场预期北美AI数据中心缺电持续，或有相关合作' },
            { date: '2026年5月6日', content: '盘后讯，英伟达宣布与意宁建立长期合作伙伴关系，以加深美国AI基础设施建设。意宁将新建三家美国工厂，把美国先进产能提升10倍，光纤产量提升超过50%。' },
            { date: '2026年4月19日', content: '央视周末聚焦:光纤光缆价格暴涨650%|产销量暴增500% 2026年3月29日，据中信建投研究，今年2月，我国出口光纤3779.9吨，金额7.9亿元，同比增长63.6%，128.8%，海外正在抢购中国生产的光纤。' }
          ],
          introduction: `1、AI算力简介
算力是指人工智能领域的计算能力，主要基于计算机硬件和软件的不断发展。随着人工智能技术的不断进步和应用场景的不断拓展，AI算力的需求也在不断增长。
AI算力的应用场景广泛，包括自然语言处理、计算机视觉、语音识别、机器学习等领域，目前AI算力的提供者众多，包括传统芯片制造商、云计算服务提供商、人工智能算法提供商等。
在AI算力领域，国内外的竞争异常激烈，国内的芯片制造商和云计算服务提供商都在积极布局和竞争。

2、AI需要强大算力支撑
以ChatGPT为代表的人工智能应用在运行背后需要强大的算力支撑。OpenAI 在 2018年推出的GPT参数量为1.17亿，预训练数据量约5GB，而GPT-3参数量达1750亿，预训练数据量达45TB。
在模型训练阶段，ChatGPT的算力消耗约为3640PF-days，总训练成本为1200万美元，在服务访问阶段则会有更大消耗。
在全球算力资源紧缺背景下，AI芯片“军火商龙头”英伟达加快了产品迭代速度，最新推出了高端人工智能GPU芯片H200，预计将在2024年第二季度开始供货，并预计将拉动明年高端内存市场。`,
          stockGroups: [
            {
              groupName: '液冷相关',
              count: 6,
              stocks: [
                { stockCode: '601138', stockName: '工业富联', reason: '公司已完成G8系列AI服务器开发、液冷CDU/UQD (冷液分配装置/快换接头) 组件开发、800G高速交换机量产出货以及AI智...', heat: 9762, isHot: '普通' },
                { stockCode: '002837', stockName: '英维克', reason: '英维克作为英特尔中国数据中心液冷创新加速计划的首位合作伙伴，其BHS-AP 平台冷板、UQD04 快接头、分水器和机架式...', heat: 1969, isHot: '普通' },
                { stockCode: '300843', stockName: '胜蓝股份', reason: '2023年8月28日互动易：公司的UQD、液冷板等产品可应用在服务器上，目前已有小批量交货', heat: 606, isHot: '普通' },
                { stockCode: '688800', stockName: '瑞可达', reason: '公司数据中心液冷服务器UQD连接器项目研发进展：进行中', heat: 542, isHot: '普通' },
                { stockCode: '300547', stockName: '川环科技', reason: '公司研发的UQD接头产品样件，目前已经研发完成初样，正处于客户验证和问题征集改善阶段，后续将按客户流程推进。', heat: 489, isHot: '普通' },
                { stockCode: '301397', stockName: '溯联股份', reason: '公司亦按照OCP(开放计算项目)技术规范和标准开发了应用于数据中心的类似产品系列。其中UQD（应用于数据中心液冷的通...', heat: 360, isHot: '普通' }
              ]
            },
            {
              groupName: '液态金属',
              count: 7,
              stocks: [
                { stockCode: '603663', stockName: '三祥新材', reason: '公司通过参与三祥锆镁产业基金投资了锆基液态金属项目', heat: 3420, isHot: '普通' },
                { stockCode: '300249', stockName: '依米康', reason: '公司有开展液态金属制冷技术应用研究。', heat: 889, isHot: '普通' },
                { stockCode: '300602', stockName: '飞荣达', reason: '全资子公司品岱可提供液态金属散热器等', heat: 673, isHot: '普通' }
              ]
            }
          ]
        }
      })
    }, 500)
  })
}

// 题材搜索查询 (底部表格)
export function searchThemeStocks(params) {
  // TODO: 替换为真实的 API 请求
  // return request({
  //   url: '/api/theme/search',
  //   method: 'get',
  //   params
  // })

  return new Promise((resolve) => {
    setTimeout(() => {
      const mockItems = [
        {
          lastLimitTime: '2025-09-18', stockCode: '301042', stockName: '安联锐视',
          mainBusiness: '安防视频监控产品软硬件的研发、生产与...',
          theme: '计算机,计算机设备,安防设备,广东板块,202...',
          limitInfo: '实际控投+AI...',
          limitReason: '华为产业链',
          limitExplanation: '公司作为华为智慧视觉联合研发制造...',
          sectorReason: '[华为公布未来三年算脸芯片...]',
          limitAnalysis: '公司作为华为智慧视觉联合研发制造...'
        },
        {
          lastLimitTime: '近一年未涨停', stockCode: '002415', stockName: '海康威视',
          mainBusiness: '安防视频监控产品研发、生产和销售产品...',
          theme: '计算机,计算机设备,安防设备,浙江板块,百...',
          limitInfo: '-', limitReason: '-', limitExplanation: '-', sectorReason: '-', limitAnalysis: '-'
        },
        {
          lastLimitTime: '2026-04-27', stockCode: '603579', stockName: '荣泰健康',
          mainBusiness: '按摩器具的设计、研发、生产、销售,以及...',
          theme: '家用电器,其他家电II,其他家电III,上海板...',
          limitInfo: '理疗机器人...',
          limitReason: '业绩增长',
          limitExplanation: '1、国内主要的按摩器具产品与技术...',
          sectorReason: '["年报及一季报密集披露"]',
          limitAnalysis: '1、国内主要的按摩器具产品与技术...'
        },
        {
          lastLimitTime: '2026-03-04', stockCode: '600525', stockName: '佰维存储',
          mainBusiness: '半导体存储器的研发设计、封装测试、生...\n\n半导体及工业自动化设备的研发、生产、销售及相关技术服务',
          theme: '电子,半导体,数字芯片设计,广东板块,2025...',
          limitInfo: '业绩增长+...',
          limitReason: '业绩增长,闪存',
          limitExplanation: '公司主要从事半导体存储器的存储介...',
          sectorReason: '["无","龙头一季度业绩大增"]',
          limitAnalysis: '公司主要从事半导体存储器的存储介...'
        },
        {
          lastLimitTime: '2026-01-15', stockCode: '301348', stockName: '蓝箭电子',
          mainBusiness: '半导体及工业自动化设备的研发、生...',
          theme: '电子,半导体,集成电路封测,广东板块,创业...',
          limitInfo: '封测领先企...',
          limitReason: '国产芯片',
          limitExplanation: '公司主营半导体封装测试业务，产品...',
          sectorReason: '["台积电25年第四季度业绩..."]',
          limitAnalysis: '公司主营半导体封装测试业务，产品...'
        },
        {
          lastLimitTime: '2026-05-22', stockCode: '301312', stockName: '智立方',
          mainBusiness: '半导体及工业自动化设备的研发、生产...',
          theme: '机械设备,自动化设备,其他自动化设备,广...',
          limitInfo: '光通讯设备...',
          limitReason: '光通讯',
          limitExplanation: '1、公司在光通讯设备领域已形成核...',
          sectorReason: '["光纤价格暴涨交货期限延长..."]',
          limitAnalysis: '1、公司在光通讯设备领域已形成核...'
        }
      ]

      // Fill with dummy data to reach a total of 449
      for (let i = 6; i < params.pageSize; i++) {
        mockItems.push({
          lastLimitTime: '近一年未涨停',
          stockCode: '000000' + i,
          stockName: '测试股票' + i,
          mainBusiness: '测试主营业务描述文本...',
          theme: '测试题材1,测试题材2...',
          limitInfo: '-', limitReason: '-', limitExplanation: '-', sectorReason: '-', limitAnalysis: '-'
        })
      }

      resolve({
        code: 200,
        success: true,
        data: {
          total: 449,
          items: mockItems
        }
      })
    }, 500)
  })
}
