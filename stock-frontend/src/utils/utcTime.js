export function parseUtcTimestamp(value) {
  if (typeof value !== 'string' || !value.trim()) return NaN
  const timestamp = value.trim().replace(' ', 'T')
  const legacyUtc = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(timestamp)
  return Date.parse(legacyUtc ? `${timestamp}Z` : timestamp)
}
