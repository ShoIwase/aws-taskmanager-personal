import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { auth as authApi, setTokens, clearTokens, hasRefreshToken, getAccessToken } from '@/api/client'
import type { UserProfile } from '@/api/types'

export const useAuthStore = defineStore('auth', () => {
  const user    = ref<UserProfile | null>(null)
  const loading = ref(false)
  const error   = ref<string | null>(null)

  const isLoggedIn = computed(() => !!user.value)

  async function login(email: string, password: string): Promise<void> {
    loading.value = true
    error.value   = null
    try {
      const resp = await authApi.login(email, password)
      setTokens(resp.idToken, resp.accessToken, resp.refreshToken)
      user.value = {
        userId:      resp.user.userId,
        email:       resp.user.email,
        displayName: resp.user.displayName,
        timezone:    'Asia/Tokyo',
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Login failed'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function signup(
    email: string,
    password: string,
    displayName: string,
  ): Promise<boolean> {
    loading.value = true
    error.value   = null
    try {
      await authApi.signup({ email, password, displayName })
      return true
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Signup failed'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function restoreSession(): Promise<boolean> {
    if (!hasRefreshToken()) return false
    try {
      await authApi.refresh()
      const profile = await authApi.me()
      user.value    = profile
      return true
    } catch {
      clearTokens()
      return false
    }
  }

  function logout(): void {
    user.value = null
    clearTokens()
  }

  /** 画面遷移時に前の画面のエラーをリセット */
  function clearError(): void {
    error.value = null
  }

  return { user, loading, error, isLoggedIn, login, signup, logout, restoreSession, clearError }
})
