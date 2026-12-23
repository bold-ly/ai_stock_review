import request from '@/utils/request'

/**
 * 获取用户会员信息
 */
export function getUserMemberInfo() {
  return request({
    url: '/api/v1/auth/member/info',
    method: 'get',
    timeout: 15000
  })
}

/**
 * 获取会员方案列表
 */
export function getMemberPlans() {
  return request({
    url: '/api/v1/auth/member/plans',
    method: 'get',
    timeout: 15000
  })
}

/**
 * 获取当前登录用户的卡密兑换记录（脱敏）
 */
export function getMemberRedemptions() {
  return request({
    url: '/api/v1/auth/member/redemptions',
    method: 'get',
    timeout: 15000
  })
}

/**
 * 创建支付订单 (暂为 Mock，后续对接支付)
 */
export function createPaymentOrder(planId, payMethod) {
  // TODO: 对接真实支付接口
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve({
        success: true,
        data: {
          orderId: 'ORDER_' + Date.now(),
          qrCodeUrl: 'https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=mock_payment_' + Date.now()
        },
        message: 'ok'
      })
    }, 800)
  })
}
