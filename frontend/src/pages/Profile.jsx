import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import Avatar from '../components/Avatar'
import PasswordInput from '../components/PasswordInput'
import { Button, LoadState, PageHeader } from '../components/ui'
import { ROLE_LABELS } from '../roles'
import { useLoad } from '../useLoad'

function details({ user, mobile, student, faculty }) {
  return [
    ['Email', user.email],
    ['Mobile number', mobile ?? 'Not added'],
    ...(student
      ? [
          ['Roll number', student.roll_number],
          ['Course', `${student.course.name} (${student.course.code})`],
          ['Semester', student.semester_number],
          ['Section', student.section],
        ]
      : []),
    ...(faculty
      ? [
          ['Employee code', faculty.employee_code],
          ['Department', faculty.department.name],
        ]
      : []),
  ]
}

const EMPTY = { current: '', next: '', repeat: '' }

function PasswordForm() {
  const { changePassword } = useAuth()
  const [values, setValues] = useState(EMPTY)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setSaved(false)
    setError('')
    if (values.next !== values.repeat) {
      setError('The two new passwords are not the same')
      return
    }
    setBusy(true)
    try {
      await changePassword(values.current, values.next)
      setValues(EMPTY)
      setSaved(true)
    } catch (err) {
      setError(err.message)
    }
    setBusy(false)
  }

  const field = (name, label, props) => (
    <PasswordInput
      label={label}
      value={values[name]}
      onChange={(event) => setValues({ ...values, [name]: event.target.value })}
      {...props}
    />
  )
  const newPassword = { autoComplete: 'new-password', minLength: 8, maxLength: 128 }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {field('current', 'Current password', { autoComplete: 'current-password' })}
      {field('next', 'New password (at least 8 characters)', newPassword)}
      {field('repeat', 'New password again', newPassword)}
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <p role="status" className="text-sm font-medium text-teal-800">
        {saved && 'Password changed. Your other devices are logged out.'}
      </p>
      <Button type="submit" disabled={busy}>
        {busy ? 'Saving…' : 'Change password'}
      </Button>
    </form>
  )
}

export default function Profile() {
  const { data, error } = useLoad(api.profile)

  return (
    <>
      <PageHeader title="My profile" />
      {!data ? (
        <LoadState error={error} />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <section className="rounded-md border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-4">
              <Avatar name={data.user.full_name} large />
              <div className="min-w-0">
                <h2 className="text-lg font-semibold break-words">{data.user.full_name}</h2>
                <p className="text-slate-600">{ROLE_LABELS[data.user.role]}</p>
              </div>
            </div>
            <dl className="mt-5 divide-y divide-slate-200 border-t border-slate-200">
              {details(data).map(([label, value]) => (
                <div key={label} className="flex justify-between gap-4 py-2.5">
                  <dt className="shrink-0 text-slate-600">{label}</dt>
                  <dd className="min-w-0 text-right break-words">{value}</dd>
                </div>
              ))}
            </dl>
            {data.user.role !== 'admin' && (
              <p className="mt-3 text-sm text-slate-600">
                Something wrong here? The college office can correct it.
              </p>
            )}
          </section>
          <section className="rounded-md border border-slate-200 bg-white p-5">
            <h2 className="mb-4 text-lg font-semibold">Change password</h2>
            <PasswordForm />
          </section>
        </div>
      )}
    </>
  )
}
