import { createRouter, createWebHistory } from 'vue-router'

import AppLayout from '../layouts/AppLayout.vue'
import { useAuthStore } from '../stores/auth'

const AssistantReservationView = () => import('../views/AssistantReservationView.vue')
const ForbiddenView = () => import('../views/ForbiddenView.vue')
const HomeView = () => import('../views/HomeView.vue')
const LoginView = () => import('../views/LoginView.vue')
const MyReservationsView = () => import('../views/MyReservationsView.vue')
const NoticeDetailView = () => import('../views/NoticeDetailView.vue')
const NoticeListView = () => import('../views/NoticeListView.vue')
const RegisterView = () => import('../views/RegisterView.vue')
const OperationsDashboardView = () => import('../views/OperationsDashboardView.vue')
const ReservationCreateView = () => import('../views/ReservationCreateView.vue')
const VenueBrowseView = () => import('../views/VenueBrowseView.vue')
const CategoryManagementView = () => import('../views/admin/CategoryManagementView.vue')
const FacilityManagementView = () => import('../views/admin/FacilityManagementView.vue')
const NoticeManagementView = () => import('../views/admin/NoticeManagementView.vue')
const ReservationReviewView = () => import('../views/admin/ReservationReviewView.vue')
const UserManagementView = () => import('../views/admin/UserManagementView.vue')
const VenueManagementView = () => import('../views/admin/VenueManagementView.vue')

export const routes = [
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { guestOnly: true },
  },
  {
    path: '/register',
    name: 'register',
    component: RegisterView,
    meta: { guestOnly: true },
  },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'home',
        component: HomeView,
      },
      {
        path: 'admin',
        name: 'admin',
        component: OperationsDashboardView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'venues',
        name: 'venues',
        component: VenueBrowseView,
      },
      {
        path: 'venues/:venueId/reserve',
        name: 'reservationCreate',
        component: ReservationCreateView,
      },
      {
        path: 'my-reservations',
        name: 'myReservations',
        component: MyReservationsView,
      },
      {
        path: 'assistant/reservation',
        name: 'assistantReservation',
        component: AssistantReservationView,
      },
      {
        path: 'notices',
        name: 'notices',
        component: NoticeListView,
      },
      {
        path: 'notices/:id',
        name: 'noticeDetail',
        component: NoticeDetailView,
      },
      {
        path: 'admin/categories',
        name: 'adminCategories',
        component: CategoryManagementView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/facilities',
        name: 'adminFacilities',
        component: FacilityManagementView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/venues',
        name: 'adminVenues',
        component: VenueManagementView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/reservations',
        name: 'adminReservations',
        component: ReservationReviewView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/users',
        name: 'adminUsers',
        component: UserManagementView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/notices',
        name: 'adminNotices',
        component: NoticeManagementView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'forbidden',
        name: 'forbidden',
        component: ForbiddenView,
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: { name: 'home' },
  },
]

function installAuthGuard(router) {
  router.beforeEach(async (to) => {
    const authStore = useAuthStore()
    await authStore.restoreAuthentication()

    if (to.meta.guestOnly && authStore.isAuthenticated) {
      return { name: 'home' }
    }

    if (to.meta.requiresAuth && !authStore.isAuthenticated) {
      return {
        name: 'login',
        query: { redirect: to.fullPath },
      }
    }

    if (to.meta.requiresAdmin && !authStore.isAdmin) {
      return { name: 'forbidden' }
    }

    return true
  })
}

export function createAppRouter(history = createWebHistory()) {
  const router = createRouter({
    history,
    routes,
    scrollBehavior: () => ({ top: 0 }),
  })
  installAuthGuard(router)
  return router
}

const router = createAppRouter()

export default router

