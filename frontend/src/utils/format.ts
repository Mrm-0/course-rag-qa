/** 后端时间为 UTC 且不带时区后缀，需手动按 UTC 解析再转本地时间展示 */
export function parseUtc(dateStr?: string | null): Date | null {
  if (!dateStr) return null
  const normalized = /([zZ]|[+-]\d{2}:?\d{2})$/.test(dateStr) ? dateStr : `${dateStr}Z`
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? null : date
}

const pad = (n: number): string => String(n).padStart(2, '0')

export function formatDateTime(dateStr?: string | null): string {
  const d = parseUtc(dateStr)
  if (!d) return '—'
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatRelativeTime(dateStr?: string | null): string {
  const d = parseUtc(dateStr)
  if (!d) return '—'
  const diff = Date.now() - d.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  if (diff < 2 * 86_400_000) return `昨天 ${pad(d.getHours())}:${pad(d.getMinutes())}`
  return formatDateTime(dateStr)
}

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}
