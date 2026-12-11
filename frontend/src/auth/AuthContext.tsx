import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, type SessionInfo } from '../api/client'

type AuthContextValue = {
  session: SessionInfo | undefined
  isLoading: boolean
  isAuthenticated: boolean
  refetch: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const { data, isLoading, refetch } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: api.getSession,
    retry: false,
  })

  const value = useMemo(
    () => ({
      session: data,
      isLoading,
      isAuthenticated: Boolean(data?.authenticated),
      refetch,
    }),
    [data, isLoading, refetch],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return ctx
}
