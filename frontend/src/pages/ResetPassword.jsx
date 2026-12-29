import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import LoginLayout from '../components/LoginLayout'
import PasswordInput from '../components/PasswordInput'
import { Button } from '../components/ui'

/** Opened from the link in the password reset email. The token is after the #. */
export default function ResetPassword() {
  const token = useLocation().hash.slice(1)
  const navigate = useNavigate()
  const { logout } = useAuth()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (password !== repeat) {
      setError('The two passwords are not the same')
      return
    }
    setBusy(true)
    try {
      await api.resetPassword(token, password)
      logout()
      navigate('/login', {
        replace: true,
        state: { notice: 'Password changed. Log in with your new password.' },
      })
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const newPassword = { autoComplete: 'new-password', minLength: 8, maxLength: 128 }

  return (
    <LoginLayout title="Choose a new password" text="This logs you out on all your devices.">
      <form onSubmit={handleSubmit} className="mt-8 space-y-4">
        <PasswordInput
          label="New password (at least 8 characters)"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          {...newPassword}
        />
        <PasswordInput
          label="New password again"
          value={repeat}
          onChange={(event) => setRepeat(event.target.value)}
          {...newPassword}
        />
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? 'Saving…' : 'Save password'}
        </Button>
      </form>
      <Link
        to="/forgot-password"
        className="mt-6 self-start text-sm font-medium text-teal-800 underline"
      >
        Ask for a new link
      </Link>
    </LoginLayout>
  )
}
