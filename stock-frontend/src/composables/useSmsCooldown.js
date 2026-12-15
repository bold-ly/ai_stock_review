import { onScopeDispose, ref } from 'vue'

const storageKey = 'sms_cooldown_by_phone'

export function useSmsCooldown() {
  const deadlines = ref({})
  const now = ref(Date.now())
  let timer

  function update() {
    now.value = Date.now()
    let stored
    try {
      stored = JSON.parse(sessionStorage.getItem(storageKey) || '{}')
    } catch {
      stored = deadlines.value
    }
    deadlines.value = Object.fromEntries(Object.entries(stored || {}).filter(
      ([phone, end]) => /^1[3-9]\d{9}$/.test(phone) && Number.isFinite(end) && end > now.value
    ))
    if (!Object.keys(deadlines.value).length && timer) {
      clearInterval(timer)
      timer = undefined
    }
  }

  function refresh() {
    update()
    if (!timer && Object.keys(deadlines.value).length) timer = setInterval(update, 1000)
  }

  function start(phone) {
    update()
    deadlines.value = { ...deadlines.value, [phone]: now.value + 60_000 }
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(deadlines.value))
    } catch {
      // In-memory countdown covers browsers that disable storage.
    }
    if (!timer) timer = setInterval(update, 1000)
  }

  refresh()
  onScopeDispose(() => clearInterval(timer))
  return { remaining: phone => Math.max(0, Math.ceil(((deadlines.value[phone] || 0) - now.value) / 1000)), start, refresh }
}
