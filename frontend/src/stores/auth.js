import { defineStore } from 'pinia'

import { getCurrentUser, login as loginRequest } from '../api'
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
} from '../utils/token-storage'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: getStoredToken(),
    user: null,
    initialized: false,
    restoring: false,
  }),

  getters: {
    isAuthenticated: (state) =>
      Boolean(state.token && state.user && state.user.status === 'ACTIVE'),
    isAdmin: (state) => state.user?.role?.code === 'ADMIN',
    displayName: (state) => state.user?.real_name || state.user?.username || '',
  },

  actions: {
    async login(credentials) {
      const tokenResponse = await loginRequest(credentials)
      this.token = tokenResponse.access_token
      setStoredToken(this.token)

      try {
        await this.fetchCurrentUser()
        this.initialized = true
        return this.user
      } catch (error) {
        this.clearAuth()
        throw error
      }
    },

    async fetchCurrentUser() {
      if (!this.token) {
        this.user = null
        return null
      }
      const user = await getCurrentUser()
      this.user = user
      return user
    },

    async restoreAuthentication() {
      if (this.initialized) return this.user
      if (!this.token) {
        this.initialized = true
        return null
      }

      this.restoring = true
      try {
        return await this.fetchCurrentUser()
      } catch {
        this.clearAuth()
        return null
      } finally {
        this.restoring = false
        this.initialized = true
      }
    },

    clearAuth() {
      clearStoredToken()
      this.token = null
      this.user = null
      this.initialized = true
    },

    logout() {
      this.clearAuth()
    },
  },
})

