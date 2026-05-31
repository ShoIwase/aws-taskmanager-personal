import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '../auth'

// Mock the API client module
vi.mock('@/api/client', () => ({
  auth: {
    login: vi.fn(),
    signup: vi.fn(),
    refresh: vi.fn(),
    me: vi.fn(),
  },
  setTokens:      vi.fn(),
  clearTokens:    vi.fn(),
  hasRefreshToken: vi.fn(() => false),
  getAccessToken: vi.fn(() => ''),
}))

import * as client from '@/api/client'

describe('useAuthStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('initialises as logged out', () => {
    const store = useAuthStore()
    expect(store.isLoggedIn).toBe(false)
    expect(store.user).toBeNull()
  })

  it('login sets user on success', async () => {
    const mockLoginResp = {
      idToken:      'id-token',
      accessToken:  'access-token',
      refreshToken: 'refresh-token',
      expiresIn:    3600,
      user: { userId: 'u1', email: 'a@b.com', displayName: 'Alice' },
    }
    const mockProfile = { userId: 'u1', email: 'a@b.com', displayName: 'Alice', timezone: 'Asia/Tokyo' }
    vi.mocked(client.auth.login).mockResolvedValueOnce(mockLoginResp)
    vi.mocked(client.auth.me).mockResolvedValueOnce(mockProfile)

    const store = useAuthStore()
    await store.login('a@b.com', 'password123')

    expect(store.isLoggedIn).toBe(true)
    expect(store.user?.email).toBe('a@b.com')
    expect(client.setTokens).toHaveBeenCalledWith('id-token', 'access-token', 'refresh-token')
  })

  it('login sets error on failure', async () => {
    vi.mocked(client.auth.login).mockRejectedValueOnce(new Error('Invalid email or password'))

    const store = useAuthStore()
    await expect(store.login('bad@bad.com', 'wrong')).rejects.toThrow('Invalid email or password')
    expect(store.error).toBe('Invalid email or password')
    expect(store.isLoggedIn).toBe(false)
  })

  it('logout clears user and tokens', () => {
    const store  = useAuthStore()
    store.user   = { userId: 'u1', email: 'a@b.com', displayName: 'Alice', timezone: 'UTC' }
    store.logout()
    expect(store.isLoggedIn).toBe(false)
    expect(client.clearTokens).toHaveBeenCalled()
  })

  it('restoreSession returns false when no refresh token', async () => {
    vi.mocked(client.hasRefreshToken).mockReturnValueOnce(false)
    const store  = useAuthStore()
    const result = await store.restoreSession()
    expect(result).toBe(false)
  })
})
