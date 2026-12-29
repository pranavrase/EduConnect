import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api'
import LoginLayout from '../components/LoginLayout'
import { Button, inputClass } from '../components/ui'

const backLink = (
  <Link to="/login" className="mt-6 self-start text-sm font-medium text-teal-800 underline">
    Back to login
  </Link>
)

export default function ForgotPassword() {
  const [username, setUsername] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await api.forgotPassword(username)
      setSent(true)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  if (sent) {
    return (
      <LoginLayout
        title="Check your email"
        text="If this account exists, we have sent a link to its email address. It works for 30 minutes."
      >
        <p className="mt-4 text-sm text-slate-600">
          Nothing there? Look in the spam folder. You can ask for another link after 5 minutes.
        </p>
        {backLink}
      </LoginLayout>
    )
  }

  return (
    <LoginLayout title="Forgot password" text="We will email you a link to choose a new one.">
      <form onSubmit={handleSubmit} className="mt-8 space-y-4">
        <label className="block text-sm font-medium">
          Email, roll number or employee code
          <input
            required
            maxLength={255}
            autoCapitalize="none"
            spellCheck={false}
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            className={inputClass}
          />
        </label>
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? 'Sending…' : 'Send link'}
        </Button>
      </form>
      {backLink}
    </LoginLayout>
  )
}
