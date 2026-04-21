import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface AuthState {
  token: string | null
  userId: string | null
  username: string | null
  role: string | null
  desk: string | null
  setAuth: (data: { token: string; userId: string; username: string; role: string; desk?: string | null }) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      userId: null,
      username: null,
      role: null,
      desk: null,
      setAuth: (data) => set({
        token: data.token,
        userId: data.userId,
        username: data.username,
        role: data.role,
        desk: data.desk ?? null,
      }),
      logout: () => set({ token: null, userId: null, username: null, role: null, desk: null }),
    }),
    { name: 'fincomply-auth' }
  )
)
