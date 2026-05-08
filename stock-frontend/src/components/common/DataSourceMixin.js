import { ref } from 'vue'

/**
 * 数据源处理混入
 * 提供统一的数据获取和回退逻辑：实时数据 -> 数据库历史数据
 */
export function useDataSource() {
  const dataSourceInfo = ref('')
  const loading = ref(false)

  /**
   * 获取数据来源类型（用于标签颜色）
   */
  const getDataSourceType = () => {
    if (dataSourceInfo.value.includes('实时')) return 'success'
    if (dataSourceInfo.value.includes('数据库')) return 'warning'
    if (dataSourceInfo.value.includes('历史')) return 'info'
    return 'info'
  }

  /**
   * 带回退机制的数据获取
   * @param {Function} primaryFetch - 主要数据源获取函数（实时数据）
   * @param {Function} fallbackFetch - 回退数据源获取函数（数据库数据）
   * @param {Function} processData - 数据处理函数
   * @param {Object} options - 配置选项
   * @returns {Promise} 处理后的数据
   */
  const fetchWithFallback = async (primaryFetch, fallbackFetch, processData, options = {}) => {
    const {
      primaryTimeout = 120000,  // 主要数据源超时时间（120秒）
      fallbackTimeout = 30000,  // 回退数据源超时时间（30秒）
      showLoading = true,       // 是否显示加载状态
      retryCount = 1            // 重试次数
    } = options

    if (showLoading) {
      loading.value = true
    }

    let lastError = null

    // 尝试获取实时数据（带重试）
    for (let attempt = 1; attempt <= retryCount; attempt++) {
      try {
        console.log(`尝试获取实时数据 (第${attempt}次)...`)
        
        const primaryPromise = primaryFetch()
        const timeoutPromise = new Promise((_, reject) => 
          setTimeout(() => reject(new Error('请求超时')), primaryTimeout)
        )
        
        const response = await Promise.race([primaryPromise, timeoutPromise])
        
        console.log('实时API返回:', response)
        
        if (response && response.success && response.data) {
          const isFromDatabase = response.data.fromDatabase || response.data.from_database || false
          const isHistorical = response.data.isHistorical || response.data.is_historical || false
          
          if (isFromDatabase) {
            dataSourceInfo.value = isHistorical ? '数据库历史数据' : '数据库今日数据'
          } else {
            dataSourceInfo.value = '实时数据'
          }
          
          console.log('数据来源:', dataSourceInfo.value)
          
          const result = processData(response.data, isFromDatabase)
          
          if (showLoading) {
            loading.value = false
          }
          
          return result
        }
      } catch (error) {
        lastError = error
        console.error(`实时API调用失败 (第${attempt}次):`, error.message)
        
        // 如果不是最后一次尝试，等待一下再重试
        if (attempt < retryCount) {
          console.log(`等待2秒后重试...`)
          await new Promise(resolve => setTimeout(resolve, 2000))
        }
      }
    }

    // 实时数据获取失败，尝试从数据库获取
    console.log('实时数据获取失败，尝试从数据库获取历史数据...')
    
    try {
      const fallbackPromise = fallbackFetch()
      const timeoutPromise = new Promise((_, reject) => 
        setTimeout(() => reject(new Error('数据库请求超时')), fallbackTimeout)
      )
      
      const response = await Promise.race([fallbackPromise, timeoutPromise])
      
      console.log('数据库API返回:', response)
      
      if (response && response.success && response.data) {
        const isHistorical = response.data.isHistorical || response.data.is_historical || true
        dataSourceInfo.value = isHistorical ? '数据库历史数据' : '数据库今日数据'
        
        console.log('数据来源:', dataSourceInfo.value)
        
        const result = processData(response.data, true)
        
        if (showLoading) {
          loading.value = false
        }
        
        return result
      }
    } catch (fallbackError) {
      console.error('数据库API调用失败:', fallbackError.message)
      lastError = fallbackError
    }

    // 所有数据源都失败
    if (showLoading) {
      loading.value = false
    }
    
    dataSourceInfo.value = '数据获取失败'
    
    // 抛出最后一个错误
    throw lastError || new Error('无法获取数据')
  }

  return {
    dataSourceInfo,
    loading,
    getDataSourceType,
    fetchWithFallback
  }
}
