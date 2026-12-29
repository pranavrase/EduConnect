import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { useAuth } from '../auth'
import LoginLayout from '../components/LoginLayout'
import PasswordInput from '../components/PasswordInput'
import { Button, inputClass } from '../components/ui'

export default function Login() {
  const { user, loading, error: sessionError, login } = useAuth()
  const notice = useLocation().state?.notice
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (loading) return <p className="p-8 text-slate-600">Loading…</p>
  if (user) return <Navigate to={`/${user.role}`} replace />

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(username, password)
    } catch (err) {
      setError(err.message)
      setSubmitting(false)
    }
  }

  const shownError = error || sessionError

  return (
    <LoginLayout title="Log in" text="Use your college account.">
      {notice && (
        <p role="status" className="mt-6 text-sm font-medium text-teal-800">
          {notice}
        </p>
      )}
      <form onSubmit={handleSubmit} className="mt-8 space-y-4">
        <label className="block text-sm font-medium">
          Email, roll number or employee code
          <input
            required
            autoCapitalize="none"
            spellCheck={false}
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className={inputClass}
          />
        </label>
        <PasswordInput
          label="Password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {shownError && (
          <p role="alert" className="text-sm text-red-700">
            {shownError}
          </p>
        )}
        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? 'Logging in…' : 'Log in'}
        </Button>
      </form>

      <Link
        to="/forgot-password"
        className="mt-6 self-start text-sm font-medium text-teal-800 underline"
      >
        Forgot password?
      </Link>
      <div className="mt-6 space-y-2 border-t border-slate-200 pt-6 text-sm text-slate-600">
        <p>
          New 1st year student?{' '}
          <Link to="/register" className="font-medium text-teal-800 underline">
            Register
          </Link>
        </p>
        <p>
          Semester 2 or later without an account?{' '}
          <Link to="/contact-admin" className="font-medium text-teal-800 underline">
            Contact admin
          </Link>
        </p>
      </div>
    </LoginLayout>
  )
}
