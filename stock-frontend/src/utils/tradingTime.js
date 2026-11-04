/**
 * A股交易时段与数据保鲜工具函数
 * 提供北京时间精准换算、交易时段判定与缓存有效性计算
 */

/**
 * 获取当前北京时间 (UTC+8) 的 Date 对象
 * 解决用户本地机器处于其他时区或夏令时的问题
 * @param {Date} [baseDate=new Date()]
 * @returns {Date} 北京时区时间的等价 Date 对象
 */
export function getBeijingDate(baseDate = new Date()) {
  const utc = baseDate.getTime() + baseDate.getTimezoneOffset() * 60000
  return new Date(utc + 3600000 * 8)
}

/**
 * 判断指定时间是否处于 A 股正常交易窗口内
 * 规则：
 * 1. 周一至周五（周六=6、周日=0 为休市）
 * 2. 早盘集合竞价与连续竞价：09:15:00 ~ 11:30:00
 * 3. 午盘连续竞价：13:00:00 ~ 15:00:00
 *
 * @param {Date} [date] 待判定的时间（默认当前时间）
 * @returns {boolean} 是否处于交易时段
 */
export function isAsharesTradingTime(date = new Date()) {
  const bj = getBeijingDate(date)
  const day = bj.getDay()

  // 周末非交易日
  if (day === 0 || day === 6) {
    return false
  }

  const hours = bj.getHours()
  const minutes = bj.getMinutes()
  const seconds = bj.getSeconds()
  const currentSec = hours * 3600 + minutes * 60 + seconds

  // 09:15:00 = 9 * 3600 + 15 * 60 = 33300
  // 11:30:00 = 11 * 3600 + 30 * 60 = 41400
  const morningStart = 9 * 3600 + 15 * 60
  const morningEnd = 11 * 3600 + 30 * 60

  // 13:00:00 = 13 * 3600 = 46800
  // 15:00:00 = 15 * 3600 = 54000
  const afternoonStart = 13 * 3600
  const afternoonEnd = 15 * 3600

  const inMorning = currentSec >= morningStart && currentSec <= morningEnd
  const inAfternoon = currentSec >= afternoonStart && currentSec <= afternoonEnd

  return inMorning || inAfternoon
}

/**
 * 获取友好的时段状态描述文字
 * @param {Date} [date]
 * @param {boolean} [forceTrading=false] 是否强制忽略休市
 * @returns {{ isTrading: boolean, text: string, statusType: 'success' | 'info' | 'warning' }}
 */
export function getTradingStatusInfo(date = new Date(), forceTrading = false) {
  if (forceTrading) {
    return {
      isTrading: true,
      text: '强制全天同步模式',
      statusType: 'warning'
    }
  }

  const trading = isAsharesTradingTime(date)
  if (trading) {
    return {
      isTrading: true,
      text: '盘中同步中 (9:15-11:30, 13:00-15:00)',
      statusType: 'success'
    }
  }

  return {
    isTrading: false,
    text: '已休市 (自动暂停节能)',
    statusType: 'info'
  }
}

/**
 * 校验本地缓存记录是否已过期
 * @param {number} lastTimestamp 上次拉取的时间戳 (毫秒)
 * @param {number} ttlSeconds 保鲜期（秒）
 * @param {number} [now=Date.now()] 当前时间戳
 * @returns {boolean} true 表示已过期（需要重新拉取），false 表示仍在保鲜期内
 */
export function isCacheExpired(lastTimestamp, ttlSeconds, now = Date.now()) {
  if (!lastTimestamp || lastTimestamp <= 0) return true
  return now - lastTimestamp >= ttlSeconds * 1000
}
