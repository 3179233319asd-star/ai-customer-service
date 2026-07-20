/**
 * Format an ISO datetime string into a Chinese relative time description.
 * Returns "暂无消息" for null, otherwise relative time like "刚刚", "5 分钟前", etc.
 */
export function formatRelativeTime(isoString: string | null): string {
  if (!isoString) {
    return '暂无消息'
  }

  // 后端返回的 datetime 是 UTC 但无时区标记，补充 Z 避免 JS 按本地时间解析
  const normalized = /[+\-Zz]\d{2}:\d{2}$/.test(isoString) || isoString.endsWith('Z') || isoString.endsWith('z')
    ? isoString
    : isoString + 'Z'

  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) {
    return '暂无消息'
  }

  const now = Date.now()
  const diffMs = now - date.getTime()

  // Future dates — just show the date
  if (diffMs < 0) {
    return formatDate(date)
  }

  const diffSec = Math.floor(diffMs / 1000)
  const diffMin = Math.floor(diffSec / 60)
  const diffHour = Math.floor(diffMin / 60)
  const diffDay = Math.floor(diffHour / 24)

  if (diffMin < 1) {
    return '刚刚'
  }
  if (diffMin < 60) {
    return `${diffMin} 分钟前`
  }
  if (diffHour < 24) {
    return `${diffHour} 小时前`
  }
  if (diffDay === 1) {
    return '昨天'
  }
  if (diffDay < 7) {
    return `${diffDay} 天前`
  }
  return formatDate(date)
}

function formatDate(date: Date): string {
  const month = date.getMonth() + 1
  const day = date.getDate()
  const year = date.getFullYear()
  const currentYear = new Date().getFullYear()
  if (year !== currentYear) {
    return `${year}年${month}月${day}日`
  }
  return `${month}月${day}日`
}
