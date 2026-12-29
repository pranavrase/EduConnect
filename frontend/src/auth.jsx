import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, onExpiredLogin, tokenStore } from './api'

const AuthContext = createContext(null)

export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  // After a page refresh, wait until the saved token has been checked.
  const [loading, setLoading] = useState(() => Boolean(tokenStore.get()))
  const [error, setError] = useState('')

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  useEffect(() => onExpiredLogin(logout), [logout])

  useEffect(() => {
    if (!tokenStore.get()) return
    api
      .me()
      .then(setUser)
      .catch((err) => {
        if (err.status !== 401) setError(err.message)
      })
      .finally(() => setLoading(false))
  }, [])

  function start(result) {
    tokenStore.set(result.access_token)
    setError('')
    setUser(result.user)
  }

  const login = async (username, password) => start(await api.login(username, password))

  // The API answers with a new token, because the old one no longer works.
  const changePassword = async (current, next) => start(await api.changePassword(current, next))

  return (
    <AuthContext.Provider value={{ user, loading, error, login, logout, changePassword }}>
      {children}
    </AuthContext.Provider>
  )
}
