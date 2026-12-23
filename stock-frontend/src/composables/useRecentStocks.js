import { computed } from 'vue'
import { usePreferencesStore } from '@/stores/preferences'

export function useRecentStocks() {
  const preferencesStore = usePreferencesStore()
  const recentStocks = computed(() => preferencesStore.recentStocks)

  function recordStock(code, name = '') {
    preferencesStore.recordRecentStock(code, name)
  }

  return {
    recentStocks,
    recordStock,
  }
}
