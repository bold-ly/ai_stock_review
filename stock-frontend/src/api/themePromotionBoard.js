import request from '@/utils/request'
import { getMockDataByTheme } from './mockThemePromotion'

const API = '/api/v1/theme-promotion-board'

function unwrap(res) {
  if (res && res.success) return { success: true, data: res.data }
  return { success: false, data: null, message: res?.message || '请求失败' }
}

/** 多题材连板晋级分析看板 (Mocked) */
export function getThemePromotionDashboard(params = {}) {
  // Simulate network delay
  return new Promise(resolve => {
    setTimeout(() => {
      const themeName = params.themeName || '航天'
      resolve({ success: true, data: getMockDataByTheme(themeName) })
    }, 300)
  })
}
