import { Navigate } from 'react-router'
import { useAuth } from '../auth'
import Message from './Message'

// This only decides what to show. The real protection is in the API,
// which checks the role on every request.
export default function ProtectedRoute({ role, children }) {
  const { user, loading } = useAuth()

  if (loading) return <p className="p-8 text-slate-600">Loading…</p>
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== role) {
    return <Message title="No access" text="Your account cannot open this page." />
  }
  return children
}
