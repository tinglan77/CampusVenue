export const CAMPUS_TIME_ZONE = 'Asia/Shanghai'
export const CAMPUS_UTC_OFFSET = '+08:00'

export function campusToday(reference = new Date()) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: CAMPUS_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(reference)
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${values.year}-${values.month}-${values.day}`
}

export function toCampusIso(date, clock) {
  const normalizedClock = clock.length === 5 ? `${clock}:00` : clock
  return `${date}T${normalizedClock}${CAMPUS_UTC_OFFSET}`
}

export function formatCampusDateTime(value) {
  if (!value) return ''
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: CAMPUS_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value))
}

export function clockFromIso(value) {
  if (!value) return ''
  return value.slice(11, 16)
}

