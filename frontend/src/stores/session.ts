import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Language, Level, User } from '../types'

interface SessionState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  language: Language
  level: Level
  setAuth: (user: User, access: string, refresh: string) => void
  setTokens: (access: string, refresh: string) => void
  setUser: (user: User) => void
  logout: () => void
  setLanguage: (l: Language) => void
  setLevel: (l: Level) => void
}

const browserLang = (): Language => {
  const n = (typeof navigator !== 'undefined' ? navigator.language : 'en').slice(0, 2)
  return n === 'ko' || n === 'vi' ? n : 'en'
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      language: browserLang(),
      level: 'high_school',
      setAuth: (user, accessToken, refreshToken) =>
        set({ user, accessToken, refreshToken, language: user.preferred_language, level: user.educational_level }),
      setTokens: (accessToken, refreshToken) => set({ accessToken, refreshToken }),
      setUser: (user) => set({ user }),
      logout: () => set({ user: null, accessToken: null, refreshToken: null }),
      setLanguage: (language) => set({ language }),
      setLevel: (level) => set({ level }),
    }),
    { name: 'chemvision-session' },
  ),
)
