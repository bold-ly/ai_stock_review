import request from '@/utils/request'

/**
 * 模拟延迟
 * @param {number} ms 
 */
const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms))

/**
 * 获取用户会员信息 (Mock)
 */
export async function getUserMemberInfo() {
  await delay(500)
  return {
    code: 200,
    data: {
      phone: '132****9999',
      vipLevel: 0,
      vipName: 'VIP0',
      statusText: '您还不是会员',
      userLevel: '普通用户',
      validity: '无',
      email: '123456@qq.com',
      registerTime: '2026-06-01',
      currentRights: {
        pages: '首页、新闻、数据看板',
        market: '延迟15分钟'
      }
    },
    msg: 'success'
  }
}

/**
 * 获取会员方案列表 (Mock)
 */
export async function getMemberPlans() {
  await delay(500)
  return {
    code: 200,
    data: [
      {
        id: 'vip1',
        title: 'VIP 1',
        price: '30',
        unit: '/月',
        subtitle: '月度会员·基础版',
        features: [
          '可查看页面新增: 首页、新闻、数据看板、涨停复盘、',
          '实时行情推送: 延迟10分钟',
          '在线客服支持: 及时处理问题'
        ],
        cardFeatures: [
          '可查看页面：首页、新闻、数据看板、涨停复盘、',
          '实时行情推送',
          '在线客服支持'
        ],
        isRecommend: false,
        isSuperValue: false
      },
      {
        id: 'vip2',
        title: 'VIP 2',
        price: '78',
        unit: '/季',
        subtitle: '季度会员·进阶版',
        features: [
          '可查看页面新增: 首页、新闻、题材、情绪、热点、数据看板、涨停复盘、',
          '实时行情推送: 延迟5分钟',
          '在线客服支持: 优先处理'
        ],
        cardFeatures: [
          '可查看页面：首页、新闻、题材、情绪、热点、数据看板、涨停复盘、',
          '实时行情推送',
          '在线客服支持'
        ],
        isRecommend: false,
        isSuperValue: false
      },
      {
        id: 'vip3',
        title: 'VIP 3',
        price: '288',
        unit: '/年',
        subtitle: '年度会员·专业版',
        features: [
          '可查看页面新增: 首页、新闻、题材、情绪、热点、数据看板、涨停复盘、',
          '实时行情推送: 实时无延迟',
          '在线客服支持: 专属客服1对1'
        ],
        cardFeatures: [
          '可查看页面：首页、新闻、题材、情绪、热点、数据看板、涨停复盘、',
          '实时行情推送',
          '在线客服支持'
        ],
        isRecommend: true,
        isSuperValue: false
      },
      {
        id: 'svip',
        title: 'SVIP',
        price: '1188',
        unit: '/月',
        subtitle: '永久会员·终身权益',
        features: [
          '可查看所有页面无限制',
          '实时行情推送: 极速版无延迟',
          '在线客服支持: 专家级专属服务'
        ],
        cardFeatures: [
          '可查看页面：首页、新闻、题材、情绪、热点、数据看板、涨停复盘、',
          '实时行情推送',
          '在线客服支持'
        ],
        isRecommend: false,
        isSuperValue: true
      }
    ],
    msg: 'success'
  }
}

/**
 * 模拟创建支付订单
 * @param {string} planId 
 * @param {string} payMethod 
 */
export async function createPaymentOrder(planId, payMethod) {
  await delay(800)
  return {
    code: 200,
    data: {
      orderId: 'ORDER_' + Date.now(),
      qrCodeUrl: 'https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=mock_payment_' + Date.now()
    },
    msg: 'success'
  }
}
