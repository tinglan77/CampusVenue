export const TOKEN_STORAGE_KEY = 'campus_venue_access_token'

function storageAvailable() {
  return typeof window !== 'undefined' && typeof window.localStorage !== 'undefined'
}

export function getStoredToken() {
  if (!storageAvailable()) return null
  return window.localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function setStoredToken(token) {
  if (!storageAvailable()) return
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token)
}

export function clearStoredToken() {
  if (!storageAvailable()) return
  window.localStorage.removeItem(TOKEN_STORAGE_KEY)
}

