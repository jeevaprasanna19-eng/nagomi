import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authApi, setAuthToken } from '@/services/api'
import type { User } from '@/types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  refreshUser: () => Promise<void>
  login: (email: string, password: string, rememberMe: boolean) => Promise<User>
  register: (payload: {
    full_name: string
    email: string
    password: string
    confirm_password: string
    accept_terms: boolean
  }) => Promise<User>
  logout: () => Promise<void>
  setUser: React.Dispatch<React.SetStateAction<User | null>>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refreshUser = useCallback(async () => {
    try {
      const current = await authApi.me()
      setUser(current)
    } catch {
      setUser(null)
      setAuthToken(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refreshUser()
  }, [refreshUser])

  const login = useCallback(async (email: string, password: string, rememberMe: boolean) => {
    const res = await authApi.login({ email, password, remember_me: rememberMe })
    setAuthToken(res.access_token)
    setUser(res.user)
    return res.user
  }, [])

  const register = useCallback(
    async (payload: {
      full_name: string
      email: string
      password: string
      confirm_password: string
      accept_terms: boolean
    }) => {
      const res = await authApi.register(payload)
      setAuthToken(res.access_token)
      setUser(res.user)
      return res.user
    },
    []
  )

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setAuthToken(null)
      setUser(null)
    }
  }, [])

  return (
    <AuthContext.Provider
      value={{ user, loading, refreshUser, login, register, logout, setUser }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider')
  }
  return ctx
}
