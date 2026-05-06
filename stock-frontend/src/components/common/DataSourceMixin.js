/**
 * 数据源处理混入
 * 为所有图表组件提供统一的数据源处理逻辑
 */
import { ref } from 'vue'

export function useDataSource() {
  const dataSourceInfo = ref('')
  const loading = ref(false)

  // 获取数据来源类型样式
  const getDataSourceType = () => {
    if (dataSourceInfo.value.includes('实时')) return 'success'
    if (dataSourceInfo.value.includes('数据库')) return 'info'
    if (dataSourceInfo.value.includes('历史')) return 'warning'
    if (dataSourceInfo.value.includes('模拟') || dataSourceInfo.value.includes('测试')) return 'danger'
    return 'info'
  }

  // 设置数据来源信息
  const setDataSourceInfo = (response) => {
    let sourceInfo = '实时数据'
    
    if (response.data) {
      if (response.data.fromDatabase) {
        sourceInfo = '数据库数据'
      }
      if (response.data.isHistorical) {
        sourceInfo = `历史数据 (${response.data.historicalDate || ''})`
      }
      if (response.data.isMock) {
        sourceInfo = '模拟数据'
      }
      if (response.data.dataSource && response.data.dataSource.includes('测试')) {
        sourceInfo = '测试接口数据'
      }
    }
    
    dataSourceInfo.value = sourceInfo
    return sourceInfo
  }

  // 通用的双重数据源获取逻辑
  const fetchWithFallback = async (primaryApi, fallbackApi, dataProcessor) => {
    try {
      loading.value = true
      console.log('开始获取数据...')
      
      // 尝试主要API
      try {
        const response = await primaryApi()
        
        if (response.success && response.data) {
          console.log('主要API返回数据:', response.data)
          const sourceInfo = setDataSourceInfo(response)
          console.log('数据来源:', sourceInfo)
          
          return dataProcessor(response.data, false)
        } else {
          console.error('主要API返回失败:', response.message)
          throw new Error(response.message || '主要API调用失败')
        }
      } catch (primaryError) {
        console.error('主要API调用失败:', primaryError)
        
        // 如果主要API失败，尝试回退API
        if (fallbackApi) {
          try {
            console.log('尝试使用回退接口获取数据...')
            const fallbackResponse = await fallbackApi()
            
            if (fallbackResponse.success && fallbackResponse.data) {
              console.log('回退接口返回数据:', fallbackResponse.data)
              
              // 处理测试接口的数据格式
              let processedData
              if (fallbackResponse.data.frontend_format) {
                processedData = fallbackResponse.data.frontend_format
              } else {
                processedData = fallbackResponse.data
              }
              
              dataSourceInfo.value = '测试接口数据'
              console.log('使用回退数据:', processedData)
              
              return dataProcessor(processedData, true)
            }
          } catch (fallbackError) {
            console.error('回退接口也失败:', fallbackError)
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