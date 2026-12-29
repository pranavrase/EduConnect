import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api'
import LoginLayout from '../components/LoginLayout'
import PasswordInput from '../components/PasswordInput'
import { codeField, mobileField } from '../components/dialogs'
import { Button, LoadState, inputClass } from '../components/ui'
import { ALL_SEMESTERS, semesterName } from '../semesters'
import { useLoad } from '../useLoad'

const EMPTY = {
  department: '',
  course_id: '',
  semester_number: '',
  roll_number: '',
  first_name: '',
  last_name: '',
  mobile: '',
  email: '',
  password: '',
  repeat: '',
  message: '',
  accept_terms: false,
}
const linkClass = 'font-medium text-teal-800 underline'

/**
 * Asks the admin for a student account. New students register for semester 1.
 * With `existing` it is the form for students of a later semester.
 */
export default function Register({ existing = false }) {
  const { data: courses, error: loadError } = useLoad(api.registration.courses)
  const [values, setValues] = useState(EMPTY)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)

  const title = existing ? 'Contact admin' : 'New student registration'
  if (sent) {
    return (
      <LoginLayout
        title="Request sent"
        text="The college office checks your details. You can log in with your email and password after they approve."
      >
        <p className="mt-4 text-sm text-slate-600">
          You do not need to send the form again.
        </p>
        <Link to="/login" className={`mt-6 self-start text-sm ${linkClass}`}>
          Back to login
        </Link>
      </LoginLayout>
    )
  }

  const departments = [
    ...new Map((courses ?? []).map(({ department }) => [department.id, department])).values(),
  ].sort((a, b) => a.name.localeCompare(b.name))
  const choices = (courses ?? []).filter(
    ({ department }) => String(department.id) === values.department,
  )
  const course = choices.find(({ id }) => String(id) === values.course_id)
  const semesters = ALL_SEMESTERS.filter((number) => number > 1 && number <= course?.semester_count)

  const set = (changes) => setValues({ ...values, ...changes })

  function chooseDepartment(department) {
    const inside = courses.filter((item) => String(item.department.id) === department)
    set({
      department,
      // Most departments have one course, so there is nothing to choose.
      course_id: inside.length === 1 ? String(inside[0].id) : '',
      semester_number: '',
    })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (values.password !== values.repeat) {
      setError('The two passwords are not the same')
      return
    }
    setBusy(true)
    const { first_name, last_name, mobile, email, password, accept_terms } = values
    const data = {
      first_name,
      last_name,
      mobile,
      email,
      password,
      accept_terms,
      course_id: Number(values.course_id),
    }
    try {
      if (existing) {
        await api.registration.contactAdmin({
          ...data,
          semester_number: Number(values.semester_number),
          roll_number: values.roll_number,
          message: values.message,
        })
      } else {
        await api.registration.register(data)
      }
      setSent(true)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const input = (name, label, attributes) => (
    <label className="block text-sm font-medium">
      {label}
      <input
        required
        value={values[name]}
        onChange={(event) => set({ [name]: event.target.value })}
        className={inputClass}
        {...attributes}
      />
    </label>
  )
  const select = (value, label, onChange, options, wide = 'sm:col-span-2') => (
    <label className={`block text-sm font-medium ${wide}`}>
      {label}
      <select
        required
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={inputClass}
      >
        <option value="">Choose…</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
  const { pattern, title: patternTitle, minLength, maxLength } = codeField

  return (
    <LoginLayout
      wide
      title={title}
      text={
        existing
          ? 'For students of semester 2 or later. Your request goes to the college office.'
          : 'Only for students joining the 1st year, semester 1.'
      }
    >
      {!courses ? (
        <div className="mt-8">
          <LoadState error={loadError} />
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="mt-8 grid gap-4 sm:grid-cols-2">
          {select(
            values.department,
            'Department',
            chooseDepartment,
            departments.map(({ id, name }) => ({ value: String(id), label: name })),
          )}
          {select(
            values.course_id,
            'Course',
            (course_id) => set({ course_id, semester_number: '' }),
            choices.map(({ id, name }) => ({
              value: String(id),
              label: existing ? name : `${name}, 1st year`,
            })),
          )}
          {existing && (
            <>
              {select(
                values.semester_number,
                'Year and semester',
                (semester_number) => set({ semester_number }),
                semesters.map((number) => ({ value: String(number), label: semesterName(number) })),
                '',
              )}
              {input('roll_number', 'Roll number', {
                pattern,
                title: patternTitle,
                minLength,
                maxLength,
              })}
            </>
          )}
          {input('first_name', 'First name', { maxLength: 59, autoComplete: 'given-name' })}
          {input('last_name', 'Last name', { maxLength: 59, autoComplete: 'family-name' })}
          {input('mobile', mobileField.label, {
            type: mobileField.type,
            pattern: mobileField.pattern,
            title: mobileField.title,
            maxLength: mobileField.maxLength,
            autoComplete: 'tel-national',
          })}
          {input('email', 'Email', { type: 'email', maxLength: 255, autoComplete: 'email' })}
          <PasswordInput
            label="Password (at least 8 characters)"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            value={values.password}
            onChange={(event) => set({ password: event.target.value })}
          />
          <PasswordInput
            label="Password again"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            value={values.repeat}
            onChange={(event) => set({ repeat: event.target.value })}
          />
          {existing && (
            <label className="block text-sm font-medium sm:col-span-2">
              Message (optional)
              <textarea
                rows={3}
                maxLength={500}
                value={values.message}
                onChange={(event) => set({ message: event.target.value })}
                className={inputClass}
              />
            </label>
          )}
          <div className="flex items-start gap-2 text-sm sm:col-span-2">
            <input
              id="accept-terms"
              type="checkbox"
              required
              checked={values.accept_terms}
              onChange={(event) => set({ accept_terms: event.target.checked })}
              className="mt-0.5 size-4 accent-teal-800"
            />
            <span>
              <label htmlFor="accept-terms">I accept the</label>{' '}
              {/* A new tab keeps what is already typed here. */}
              <Link
                to={existing ? '/terms?from=contact-admin' : '/terms'}
                target="_blank"
                className={linkClass}
              >
                terms and conditions
              </Link>
            </span>
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-700 sm:col-span-2">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy} className="w-full sm:col-span-2">
            {busy ? 'Sending…' : existing ? 'Send to admin' : 'Register'}
          </Button>
        </form>
      )}
      <div className="mt-6 space-y-2 text-sm text-slate-600">
        <p>
          {existing ? 'Joining semester 1? ' : 'Already in semester 2 or later? '}
          <Link to={existing ? '/register' : '/contact-admin'} className={linkClass}>
            {existing ? 'Register here' : 'Contact admin'}
          </Link>
        </p>
        <p>
          Already have an account?{' '}
          <Link to="/login" className={linkClass}>
            Log in
          </Link>
        </p>
      </div>
    </LoginLayout>
  )
}
