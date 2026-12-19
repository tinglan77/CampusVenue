import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory } from 'vue-router'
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

import { getCurrentUser } from '../api'
import { clearStoredToken, setStoredToken } from '../utils/token-storage'
import { createAppRouter } from './index'

const ordinaryUser = {
  id: 8,
  username: 'ordinary',
  status: 'ACTIVE',
  role: { id: 1, code: 'USER', name: '普通用户' },
}

const adminUser = {
  id: 9,
  username: 'administrator',
  status: 'ACTIVE',
  role: { id: 2, code: 'ADMIN', name: '管理员' },
}

function newRouter() {
  setActivePinia(createPinia())
  return createAppRouter(createMemoryHistory())
}

describe('authentication route guard', () => {
  beforeEach(() => {
    clearStoredToken()
    vi.clearAllMocks()
  })

  it('redirects anonymous protected-page requests to login with a target', async () => {
    const router = newRouter()

    await router.push('/admin')

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/admin')
  })

  it('protects reservation creation when anonymous', async () => {
    const router = newRouter()

    await router.push('/venues/12/reserve')

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/venues/12/reserve')
  })

  it('redirects a logged-in user away from guest-only pages', async () => {
    setStoredToken('ordinary-token')
    getCurrentUser.mockResolvedValue(ordinaryUser)
    const router = newRouter()
    await router.push('/')

    await router.push('/login')

    expect(router.currentRoute.value.name).toBe('home')
  })

  it('allows an ordinary user into the protected home but not admin page', async () => {
    setStoredToken('ordinary-token')
    getCurrentUser.mockResolvedValue(ordinaryUser)
    const router = newRouter()

    await router.push('/')
    expect(router.currentRoute.value.name).toBe('home')

    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('forbidden')

    await router.push('/venues/12/reserve')
    expect(router.currentRoute.value.name).toBe('reservationCreate')

    await router.push('/my-reservations')
    expect(router.currentRoute.value.name).toBe('myReservations')

    await router.push('/notices')
    expect(router.currentRoute.value.name).toBe('notices')

    await router.push('/assistant/reservation')
    expect(router.currentRoute.value.name).toBe('assistantReservation')
  })

  it('allows a database-confirmed admin into the admin page', async () => {
    setStoredToken('admin-token')
    getCurrentUser.mockResolvedValue(adminUser)
    const router = newRouter()

    await router.push('/admin')

    expect(router.currentRoute.value.name).toBe('admin')
  })

  it('protects every venue resource management route for ordinary users', async () => {
    setStoredToken('ordinary-token')
    getCurrentUser.mockResolvedValue(ordinaryUser)
    const router = newRouter()

    for (const path of [
      '/admin/categories',
      '/admin/facilities',
      '/admin/venues',
      '/admin/reservations',
      '/admin/users',
      '/admin/notices',
    ]) {
      await router.push(path)
      expect(router.currentRoute.value.name).toBe('forbidden')
    }
  })

  it('allows an admin to enter resource management routes', async () => {
    setStoredToken('admin-token')
    getCurrentUser.mockResolvedValue(adminUser)
    const router = newRouter()

    await router.push('/admin/venues')

    expect(router.currentRoute.value.name).toBe('adminVenues')

    await router.push('/admin/reservations')
    expect(router.currentRoute.value.name).toBe('adminReservations')

    await router.push('/admin/users')
    expect(router.currentRoute.value.name).toBe('adminUsers')

    await router.push('/admin/notices')
    expect(router.currentRoute.value.name).toBe('adminNotices')
  })

  it('clears a stale token before redirecting to login', async () => {
    setStoredToken('stale-token')
    getCurrentUser.mockRejectedValue(new Error('401'))
    const router = newRouter()

    await router.push('/')

    expect(router.currentRoute.value.name).toBe('login')
    expect(localStorage.getItem('campus_venue_access_token')).toBeNull()
  })
})

