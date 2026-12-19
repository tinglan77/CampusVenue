import axios from 'axios'

import { clearStoredToken, getStoredToken } from '../utils/token-storage'

export class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

function defaultTokenResolver() {
  return getStoredToken()
}

let tokenResolver = defaultTokenResolver
let unauthorizedHandler = () => clearStoredToken()
let forbiddenHandler = () => {}

export function configureApiAuth(handlers = {}) {
  tokenResolver = handlers.tokenResolver || defaultTokenResolver
  unauthorizedHandler = handlers.unauthorizedHandler || (() => clearStoredToken())
  forbiddenHandler = handlers.forbiddenHandler || (() => {})
}

function readErrorMessage(error) {
  const response = error.response
  const data = response?.data
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.errors) && data.errors[0]?.msg) {
    return data.errors[0].msg
  }
  if (response?.status === 403) return '没有权限执行此操作'
  if (response?.status >= 500) return '服务器暂时不可用，请稍后重试'
  if (error.code === 'ECONNABORTED') return '请求超时，请稍后重试'
  if (!response) return '无法连接服务器，请检查网络或后端服务'
  return '请求失败，请稍后重试'
}

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 8000,
  headers: {
    Accept: 'application/json',
  },
})

http.interceptors.request.use((config) => {
  const token = tokenResolver()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const normalizedError = new ApiError(
      readErrorMessage(error),
      error.response?.status || 0,
      error.response?.data || null,
    )

    if (normalizedError.status === 401) {
      clearStoredToken()
      unauthorizedHandler(normalizedError)
    } else if (normalizedError.status === 403) {
      forbiddenHandler(normalizedError)
    }
    return Promise.reject(normalizedError)
  },
)

export function register(registration) {
  return http.post('/auth/register', registration)
}

export function login(credentials) {
  const form = new URLSearchParams({
    username: credentials.username,
    password: credentials.password,
  })
  return http.post('/auth/login', form, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  })
}

export function getCurrentUser() {
  return http.get('/auth/me')
}

export function getAdminDashboard() {
  return http.get('/admin/dashboard')
}

export function getHealth() {
  return http.get('/health')
}

function compactParams(params) {
  return Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) => value !== '' && value !== null && value !== undefined,
    ),
  )
}

export function getPublicCategories() {
  return http.get('/categories')
}

export function getPublicFacilities() {
  return http.get('/facilities')
}

export function getPublicVenues(params = {}) {
  return http.get('/venues', { params: compactParams(params) })
}

export function getPublicVenue(venueId) {
  return http.get(`/venues/${venueId}`)
}

export function getAdminCategories(params = {}) {
  return http.get('/admin/categories', { params: compactParams(params) })
}

export function createCategory(payload) {
  return http.post('/admin/categories', payload)
}

export function updateCategory(categoryId, payload) {
  return http.patch(`/admin/categories/${categoryId}`, payload)
}

export function deleteCategory(categoryId) {
  return http.delete(`/admin/categories/${categoryId}`)
}

export function getAdminFacilities(params = {}) {
  return http.get('/admin/facilities', { params: compactParams(params) })
}

export function getAdminFacility(facilityId) {
  return http.get(`/admin/facilities/${facilityId}`)
}

export function createFacility(payload) {
  return http.post('/admin/facilities', payload)
}

export function updateFacility(facilityId, payload) {
  return http.patch(`/admin/facilities/${facilityId}`, payload)
}

export function deleteFacility(facilityId) {
  return http.delete(`/admin/facilities/${facilityId}`)
}

export function getAdminVenues(params = {}) {
  return http.get('/admin/venues', { params: compactParams(params) })
}

export function getAdminVenue(venueId) {
  return http.get(`/admin/venues/${venueId}`)
}

export function createVenue(payload) {
  return http.post('/admin/venues', payload)
}

export function updateVenue(venueId, payload) {
  return http.patch(`/admin/venues/${venueId}`, payload)
}

export function updateVenueFacilities(venueId, facilityIds) {
  return http.put(`/admin/venues/${venueId}/facilities`, {
    facility_ids: facilityIds,
  })
}

export function disableVenue(venueId) {
  return http.delete(`/admin/venues/${venueId}`)
}

export function getVenueAvailability(venueId, date) {
  return http.get(`/venues/${venueId}/availability`, {
    params: { date },
  })
}

export function createReservation(venueId, payload) {
  return http.post(`/venues/${venueId}/reservations`, payload)
}

export function getMyReservations(params = {}) {
  return http.get('/reservations', { params: compactParams(params) })
}

export function getMyReservation(reservationId) {
  return http.get(`/reservations/${reservationId}`)
}

export function cancelReservation(reservationId, cancelReason = null) {
  return http.post(`/reservations/${reservationId}/cancel`, {
    cancel_reason: cancelReason || null,
  })
}

export function getAdminReservations(params = {}) {
  return http.get('/admin/reservations', { params: compactParams(params) })
}

export function getAdminReservation(reservationId) {
  return http.get(`/admin/reservations/${reservationId}`)
}

export function approveAdminReservation(reservationId, reviewComment = null) {
  return http.post(`/admin/reservations/${reservationId}/approve`, {
    review_comment: reviewComment || null,
  })
}

export function rejectAdminReservation(reservationId, reviewComment) {
  return http.post(`/admin/reservations/${reservationId}/reject`, {
    review_comment: reviewComment,
  })
}

export function completeAdminReservation(reservationId) {
  return http.post(`/admin/reservations/${reservationId}/complete`)
}

export function getAdminUsers(params = {}) {
  return http.get('/admin/users', { params: compactParams(params) })
}

export function getAdminUser(userId) {
  return http.get(`/admin/users/${userId}`)
}

export function updateAdminUserStatus(userId, status) {
  return http.patch(`/admin/users/${userId}/status`, { status })
}

export function updateAdminUserRole(userId, roleCode) {
  return http.patch(`/admin/users/${userId}/role`, { role_code: roleCode })
}

export function getPublicNotices(params = {}) {
  return http.get('/notices', { params: compactParams(params) })
}

export function getPublicNotice(noticeId) {
  return http.get(`/notices/${noticeId}`)
}

export function getAdminNotices(params = {}) {
  return http.get('/admin/notices', { params: compactParams(params) })
}

export function getAdminNotice(noticeId) {
  return http.get(`/admin/notices/${noticeId}`)
}

export function createNotice(payload) {
  return http.post('/admin/notices', payload)
}

export function updateNotice(noticeId, payload) {
  return http.patch(`/admin/notices/${noticeId}`, payload)
}

export function publishNotice(noticeId) {
  return http.post(`/admin/notices/${noticeId}/publish`)
}

export function unpublishNotice(noticeId) {
  return http.post(`/admin/notices/${noticeId}/unpublish`)
}

export function archiveNotice(noticeId) {
  return http.post(`/admin/notices/${noticeId}/archive`)
}

export function deleteNotice(noticeId) {
  return http.delete(`/admin/notices/${noticeId}`)
}

export function createReservationReview(reservationId, payload) {
  return http.post(`/reservations/${reservationId}/review`, payload)
}

export function updateMyReview(reviewId, payload) {
  return http.patch(`/reviews/${reviewId}`, payload)
}

export function getVenueReviews(venueId, params = {}) {
  return http.get(`/venues/${venueId}/reviews`, { params: compactParams(params) })
}

export function getMyReviews(params = {}) {
  return http.get('/my-reviews', { params: compactParams(params) })
}

export function getAdminStatsOverview() {
  return http.get('/admin/statistics/overview')
}

export function getAdminStatsReservations(months = 12) {
  return http.get('/admin/statistics/reservations', { params: { months } })
}

export function getAdminStatsVenues() {
  return http.get('/admin/statistics/venues')
}

export function getMyStats() {
  return http.get('/statistics/me')
}

export function createAssistantConversation() {
  return http.post('/assistant/conversations')
}

export function getAssistantConversations(params = {}) {
  return http.get('/assistant/conversations', { params: compactParams(params) })
}

export function getAssistantConversation(conversationId) {
  return http.get(`/assistant/conversations/${conversationId}`)
}

export function sendAssistantMessage(conversationId, message) {
  return http.post(`/assistant/conversations/${conversationId}/messages`, {
    message,
  })
}

export function createAssistantDraft(conversationId, venueId) {
  return http.post(`/assistant/conversations/${conversationId}/draft`, {
    venue_id: venueId,
  })
}

export function confirmAssistantDraft(conversationId) {
  return http.post(`/assistant/conversations/${conversationId}/confirm`)
}

export function cancelAssistantDraft(conversationId) {
  return http.post(`/assistant/conversations/${conversationId}/cancel-draft`)
}

