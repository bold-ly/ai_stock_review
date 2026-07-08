import { ref } from 'vue'
import { ElMessage } from 'element-plus'

/**
 * 数据源处理混入（竞速模式）
 *
 * 主API和DB API同时发起，谁先返回就用谁，不再串行等待。
 * DB API 通常 50-200ms 返回，远快于实时API，因此页面加载速度大幅提升。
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
   * 竞速模式数据获取
   *
   * 主数据源（实时API）和回退数据源（DB API）同时发起，
   * 取最先返回的成功结果。任一失败则自动等待另一个。
   *
   * @param {Function} primaryFetch  - 主数据源（实时数据）
   * @param {Function} fallbackFetch - 回退数据源（DB缓存）
   * @param {Function} processData   - 数据处理函数
   * @param {Object}   options       - 配置选项
   */
  const fetchWithFallback = async (primaryFetch, fallbackFetch, processData, options = {}) => {
    const {
      primaryTimeout = 15000,   // 主数据源超时，延长至15秒避免全量刷新排队超时
      fallbackTimeout = 15000,  // 回退数据源超时
      showLoading = true,
    } = options

    if (showLoading) {
      loading.value = true
    }

    /**
     * 安全获取：成功返回 { data, source }，任何失败返回 null（不抛异常）
     */
    const safeFetch = async (fetchFn, timeoutMs, source) => {
      try {
        const response = await Promise.race([
          fetchFn(),
          new Promise((_, reject) =>
            setTimeout(() => reject(new Error('timeout')), timeoutMs)
          ),
        ])
        if (response?.success && response?.data) {
          return { data: response.data, source }
        }
        return null
      } catch (err) {
        console.debug(`[DataSource] ${source} 获取失败:`, err.message)
        return null
      }
    }

    // 同时启动两个请求
    const pPrimary = safeFetch(primaryFetch, primaryTimeout, '实时')
    const pFallback = safeFetch(fallbackFetch, fallbackTimeout, '数据库')

    // 竞速：取最先成功的；若失败则自动等待另一个
    const result = await Promise.race([
      pPrimary.then(r => r || pFallback),
      pFallback.then(r => r || pPrimary),
    ])

    if (result) {
      const isFromDB = result.source === '数据库'
      dataSourceInfo.value = isFromDB ? '数据库缓存' : '实时数据'

      const processed = processData(result.data, isFromDB)

      if (showLoading) {
        loading.value = false
      }

      return processed
    }

    // 两个数据源全部失败
    if (showLoading) {
      loading.value = false
    }

    dataSourceInfo.value = '数据获取失败'
    ElMessage.warning('当前暂无今日数据，已为您展示最近可用的历史数据')
    throw new Error('所有数据源均无法获取数据')
  }

  return {
    dataSourceInfo,
    loading,
    getDataSourceType,
    fetchWithFallback,
  }
}
