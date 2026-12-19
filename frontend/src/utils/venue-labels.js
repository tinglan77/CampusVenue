export const venueStatusLabels = {
  OPEN: '开放',
  MAINTENANCE: '维护中',
  DISABLED: '已停用',
}

export const venueStatusTypes = {
  OPEN: 'success',
  MAINTENANCE: 'warning',
  DISABLED: 'info',
}

export const categoryStatusLabels = {
  ACTIVE: '启用',
  DISABLED: '停用',
}

export const reservationStatusLabels = {
  PENDING: '待审核',
  APPROVED: '已通过',
  REJECTED: '已拒绝',
  CANCELLED: '已取消',
  COMPLETED: '已完成',
}

export const reservationStatusTypes = {
  PENDING: 'warning',
  APPROVED: 'success',
  REJECTED: 'danger',
  CANCELLED: 'info',
  COMPLETED: '',
}

export function shortTime(value) {
  return value ? value.slice(0, 5) : ''
}

