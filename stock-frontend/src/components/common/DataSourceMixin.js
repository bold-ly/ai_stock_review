import { ref } from 'vue'
import { ElMessage } from 'element-plus'

/**
 * 数据源处理混入（先 DB 后实时策略）
 *
 * 优先从 DB 缓存加载（快速首屏），后台静默触发实时 API 刷新缓存。
 * 仅在 DB 无数据时才等待实时 API 返回。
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
   * DB 优先模式数据获取
   *
   * 1. 先尝试 DB 缓存（fallbackFetch），通常 50-200ms 返回
   * 2. DB 有数据 → 立即渲染，同时后台静默调用实时 API 预热缓存
   * 3. DB 无数据 → 等待实时 API（primaryFetch）返回
   *
   * @param {Function} primaryFetch  - 主数据源（实时数据，用于后台预热）
   * @param {Function} fallbackFetch - 回退数据源（DB缓存，优先使用）
   * @param {Function} processData   - 数据处理函数
   * @param {Object}   options       - 配置选项
   */
  const fetchWithFallback = async (primaryFetch, fallbackFetch, processData, options = {}) => {
    const {
      primaryTimeout = 15000,   // 主数据源超时
      fallbackTimeout = 10000,  // 回退数据源超时（DB 应该很快，10s 足够）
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
        // 已退出登录 / 请求被中止 / 401 未鉴权时直接向外抛出，不再回退实时接口或弹「暂无今日数据」
        if (
          err?.code === 'ERR_CANCELED' ||
          err?.isAuthCanceled ||
          err?.response?.status === 401 ||
          !localStorage.getItem('auth_token')
        ) {
          throw err
        }
        console.debug(`[DataSource] ${source} 获取失败:`, err.message)
        return null
      }
    }

    // Step 1: 优先从 DB 缓存获取
    const dbResult = await safeFetch(fallbackFetch, fallbackTimeout, '数据库')

    if (dbResult) {
      // DB 命中 → 立即返回，同时后台静默触发实时 API 刷新
      dataSourceInfo.value = '数据库缓存'

      // 后台预热：不阻塞返回，静默调用实时 API 保持 DB 新鲜
      safeFetch(primaryFetch, primaryTimeout, '实时').then(realtimeResult => {
        if (realtimeResult) {
          console.debug('[DataSource] 后台实时数据刷新成功')
        }
      }).catch(() => {})

      if (showLoading) {
        loading.value = false
      }

      return processData(dbResult.data, true)
    }

    // Step 2: DB 无数据（冷启动），等待实时 API
    const realtimeResult = await safeFetch(primaryFetch, primaryTimeout, '实时')

    if (realtimeResult) {
      dataSourceInfo.value = '实时数据'

      if (showLoading) {
        loading.value = false
      }

      return processData(realtimeResult.data, false)
    }

    // Step 3: 两个数据源全部失败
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
