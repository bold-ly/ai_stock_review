/**
 * 数据源处理混入
 * 为所有图表组件提供统一的数据源处理逻辑
 * 数据获取优先级：实时数据 -> 数据库历史数据
 */
import { ref } from 'vue'

export function useDataSource() {
  const dataSourceInfo = ref('')
  const loading = ref(false)

  // 获取数据来源类型样式
  const getDataSourceType = () => {
    if (dataSourceInfo.value.includes('实时')) return 'success'
    if (dataSourceInfo.value.includes('数据库') || dataSourceInfo.value.includes('历史')) return 'warning'
    return 'info'
  }

  // 设置数据来源信息
  const setDataSourceInfo = (response) => {
    let sourceInfo = '实时数据'
    
    if (response.data) {
      if (response.data.fromDatabase || response.data.from_database) {
        sourceInfo = '数据库数据'
      }
      if (response.data.isHistorical || response.data.is_historical) {
        const date = response.data.historicalDate || response.data.historical_date || ''
        sourceInfo = `历史数据${date ? ' (' + date + ')' : ''}`
      }
    }
    
    dataSourceInfo.value = sourceInfo
    return sourceInfo
  }

  // 通用的双重数据源获取逻辑：实时数据 -> 数据库历史数据
  const fetchWithFallback = async (primaryApi, fallbackApi, dataProcessor) => {
    try {
      loading.value = true
      console.log('开始获取实时数据...')
      
      // 尝试主要API（实时数据）
      try {
        const response = await primaryApi()
        
        if (response.success && response.data) {
          console.log('实时API返回数据:', response.data)
          const sourceInfo = setDataSourceInfo(response)
          console.log('数据来源:', sourceInfo)
          
          return dataProcessor(response.data, false)
        } else {
          console.error('实时API返回失败:', response.message)
          throw new Error(response.message || '实时API调用失败')
        }
      } catch (primaryError) {
        console.error('实时API调用失败:', primaryError)
        
        // 如果实时API失败，尝试从数据库获取历史数据
        if (fallbackApi) {
          try {
            console.log('尝试从数据库获取历史数据...')
            const fallbackResponse = await fallbackApi()
            
            if (fallbackResponse.success && fallbackResponse.data) {
              console.log('数据库接口返回数据:', fallbackResponse.data)
              
              dataSourceInfo.value = '数据库历史数据'
              console.log('使用数据库历史数据')
              
              return dataProcessor(fallbackResponse.data, true)
            } else {
              console.error('数据库接口返回失败:', fallbackResponse.message)
              throw new Error('数据库中也没有可用数据')
            }
          } catch (fallbackError) {
            console.error('数据库接口也失败:', fallbackError)
            throw new Error('无法获取实时数据和历史数据')
          }
        }
        
        // 如果都失败了，抛出错误
        throw primaryError
      }
    } finally {
      loading.value = false
    }
  }

  return {
    dataSourceInfo,
    loading,
    getDataSourceType,
    setDataSourceInfo,
    fetchWithFallback
  }
}

// 数据验证工具
export function validateNumericField(value, defaultValue = 0) {
  if (value === null || value === undefined || isNaN(value)) {
    return defaultValue
  }
  return Number(value)
}

// 数据格式化工具
export function formatDataFields(data, fieldMapping) {
  const result = {}
  
  for (const [sourceField, targetField] of Object.entries(fieldMapping)) {
    if (typeof targetField === 'object') {
      // 处理嵌套字段映射
      result[sourceField] = formatDataFields(data[sourceField] || {}, targetField)
    } else {
      // 处理简单字段映射
      result[targetField] = validateNumericField(data[sourceField])
    }
  }
  
  return result
}
