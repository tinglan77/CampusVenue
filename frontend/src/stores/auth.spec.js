import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../api', () => ({
  approveAdminReservation: vi.fn(),
  archiveNotice: vi.fn(),
  cancelAssistantDraft: vi.fn(),
  configureApiAuth: vi.fn(),
  completeAdminReservation: vi.fn(),
  confirmAssistantDraft: vi.fn(),
  createAssistantConversation: vi.fn(),
  createAssistantDraft: vi.fn(),
  createNotice: vi.fn(),
  cancelReservation: vi.fn(),
  createCategory: vi.fn(),
  createFacility: vi.fn(),
  createReservation: vi.fn(),
  createReservationReview: vi.fn(),
  createVenue: vi.fn(),
  deleteCategory: vi.fn(),
  deleteFacility: vi.fn(),
  deleteNotice: vi.fn(),
  disableVenue: vi.fn(),
  getAdminDashboard: vi.fn(),
  getAdminCategories: vi.fn(),
  getAdminFacilities: vi.fn(),
  getAdminFacility: vi.fn(),
  getAdminNotice: vi.fn(),
  getAdminNotices: vi.fn(),
  getAdminReservation: vi.fn(),
  getAdminReservations: vi.fn(),
  getAdminStatsOverview: vi.fn(),
  getAdminStatsReservations: vi.fn(),
  getAdminStatsVenues: vi.fn(),
  getAdminUser: vi.fn(),
  getAdminUsers: vi.fn(),
  getAssistantConversation: vi.fn(),
  getAssistantConversations: vi.fn(),
  getAdminVenue: vi.fn(),
  getAdminVenues: vi.fn(),
  getCurrentUser: vi.fn(),
  getHealth: vi.fn(),
  getPublicCategories: vi.fn(),
  getPublicFacilities: vi.fn(),
  getPublicVenue: vi.fn(),
  getPublicVenues: vi.fn(),
  getMyReservation: vi.fn(),
  getMyReservations: vi.fn(),
  getMyReviews: vi.fn(),
  getMyStats: vi.fn(),
  getPublicNotice: vi.fn(),
  getPublicNotices: vi.fn(),
  getVenueAvailability: vi.fn(),
  getVenueReviews: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  publishNotice: vi.fn(),
  sendAssistantMessage: vi.fn(),
  rejectAdminReservation: vi.fn(),
  updateCategory: vi.fn(),
  updateFacility: vi.fn(),
  updateAdminUserRole: vi.fn(),
  updateAdminUserStatus: vi.fn(),
  updateMyReview: vi.fn(),
  updateNotice: vi.fn(),
  updateVenue: vi.fn(),
  updateVenueFacilities: vi.fn(),
  unpublishNotice: vi.fn(),
}))

import { getCurrentUser, login } from '../api'
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
} from '../utils/token-storage'
import { useAuthStore } from './auth'

const user = {
  id: 7,
  username: 'student07',
  real_name: '测试学生',
  status: 'ACTIVE',
  role: { id: 1, code: 'USER', name: '普通用户' },
}

describe('auth store', () => {
  beforeEach(() => {
    clearStoredToken()
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('logs in, stores only the token, and loads the current user', async () => {
    login.mockResolvedValue({
      access_token: 'test-token',
      token_type: 'bearer',
      expires_in: 3600,
    })
    getCurrentUser.mockResolvedValue(user)
    const store = useAuthStore()

    await store.login({ username: 'student07', password: 'test-password' })

    expect(login).toHaveBeenCalledWith({
      username: 'student07',
      password: 'test-password',
    })
    expect(store.token).toBe('test-token')
    expect(store.user).toEqual(user)
    expect(store.isAuthenticated).toBe(true)
    expect(getStoredToken()).toBe('test-token')
    expect(localStorage.getItem('campus_venue_user')).toBeNull()
  })

  it('clears a newly issued token when loading the current user fails', async () => {
    login.mockResolvedValue({ access_token: 'temporary-token' })
    getCurrentUser.mockRejectedValue(new Error('profile request failed'))
    const store = useAuthStore()

    await expect(
      store.login({ username: 'student07', password: 'test-password' }),
    ).rejects.toThrow('profile request failed')

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(getStoredToken()).toBeNull()
  })

  it('restores a stored session through /auth/me exactly once', async () => {
    setStoredToken('persisted-token')
    getCurrentUser.mockResolvedValue(user)
    const store = useAuthStore()

    await store.restoreAuthentication()
    await store.restoreAuthentication()

    expect(getCurrentUser).toHaveBeenCalledTimes(1)
    expect(store.user).toEqual(user)
    expect(store.isAuthenticated).toBe(true)
  })

  it('clears an expired or invalid persisted session', async () => {
    setStoredToken('expired-token')
    getCurrentUser.mockRejectedValue(new Error('unauthorized'))
    const store = useAuthStore()

    await store.restoreAuthentication()

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.initialized).toBe(true)
    expect(getStoredToken()).toBeNull()
  })

  it('logs out without calling a non-existent server logout endpoint', () => {
    setStoredToken('token')
    const store = useAuthStore()
    store.user = user

    store.logout()

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(getStoredToken()).toBeNull()
  })
})

