import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { auth as authApi, setTokens, clearTokens, hasRefreshToken, getAccessToken } from '@/api/client'
import type { ChangePasswordRequest } from '@/api/types'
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
      // Fetch full profile (includes timezone and other fields not in login response)
      user.value = await authApi.me()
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

  let _restoring: Promise<boolean> | null = null
  async function restoreSession(): Promise<boolean> {
    if (!hasRefreshToken()) return false
    if (_restoring) return _restoring
    _restoring = (async () => {
      try {
        await authApi.refresh()
        user.value = await authApi.me()
        return true
      } catch {
        clearTokens()
        return false
      }
    })().finally(() => { _restoring = null })
    return _restoring
  }

  function logout(): void {
    user.value = null
    clearTokens()
  }

  async function updateProfile(displayName: string, timezone: string): Promise<void> {
    loading.value = true
    error.value   = null
    try {
      await authApi.updateProfile({ displayName, timezone })
      if (user.value) {
        user.value = { ...user.value, displayName, timezone }
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '更新に失敗しました'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function changePassword(req: ChangePasswordRequest): Promise<void> {
    loading.value = true
    error.value   = null
    try {
      await authApi.changePassword(req)
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'パスワード変更に失敗しました'
      throw e
    } finally {
      loading.value = false
    }
  }

  /** 画面遷移時に前の画面のエラーをリセット */
  function clearError(): void {
    error.value = null
  }

  return { user, loading, error, isLoggedIn, login, signup, logout, restoreSession, clearError, updateProfile, changePassword }
})
