import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { api } from '../../api'
import { useAuth } from '../../auth'
import { BackLink, Button, LoadState, inputClass } from '../../components/ui'
import { today } from '../../dates'
import { useLoad } from '../../useLoad'

/** Take attendance for a new class, or correct one when the URL has a session. */
export default function TakeAttendance() {
  const { user } = useAuth()
  const { classId, sessionId } = useParams()
  // Links from the timetable say which period it is.
  const [search] = useSearchParams()
  const period = Number(search.get('period')) || 1
  const { data, error } = useLoad(
    useCallback(async () => {
      if (sessionId) return api.attendance.getSession(sessionId)
      const { students } = await api.classes.get(classId)
      // Everyone starts as present, so the teacher only unticks who is missing.
      return {
        date: today(),
        period,
        students: students.map((student) => ({ ...student, present: true })),
      }
    }, [classId, sessionId, period]),
  )
  const backUrl = `/${user.role}/classes/${classId}/attendance`

  return (
    <>
      <BackLink to={backUrl}>Attendance</BackLink>
      <h1 className="mt-2 mb-6 text-2xl font-semibold">
        {sessionId ? 'Correct attendance' : 'Take attendance'}
      </h1>
      {!data ? (
        <LoadState error={error} />
      ) : data.students.length === 0 ? (
        <p className="text-slate-600">No students are enrolled in this class yet.</p>
      ) : (
        <AttendanceForm
          initial={data}
          isNew={!sessionId}
          classId={classId}
          backUrl={backUrl}
          onSave={(body) =>
            sessionId
              ? api.attendance.correct(sessionId, body)
              : api.attendance.take(classId, body)
          }
        />
      )}
    </>
  )
}

function AttendanceForm({ initial, isNew, classId, backUrl, onSave }) {
  const navigate = useNavigate()
  const [date, setDate] = useState(initial.date)
  const [period, setPeriod] = useState(initial.period)
  const [students, setStudents] = useState(initial.students)
  const [onLeave, setOnLeave] = useState([]) // enrollment ids, for the chosen date
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!date) return
    let current = true
    api.attendance
      .onLeave(classId, date)
      .then((ids) => {
        if (!current) return
        setOnLeave(ids)
        // Nobody on leave is expected. The teacher can still tick somebody who came.
        if (isNew) {
          setStudents((list) =>
            list.map((s) => (ids.includes(s.enrollment_id) ? { ...s, present: false } : s)),
          )
        }
      })
      .catch((err) => current && setError(err.message))
    return () => {
      current = false
    }
  }, [classId, date, isNew])

  function changeDate(value) {
    // Those who were unticked only because of leave on the old date are expected again.
    if (isNew) {
      setStudents(
        students.map((s) => (onLeave.includes(s.enrollment_id) ? { ...s, present: true } : s)),
      )
    }
    setOnLeave([])
    setDate(value)
  }

  const presentCount = students.filter((student) => student.present).length

  const markAll = (present) => setStudents(students.map((s) => ({ ...s, present })))
  const toggle = (id) =>
    setStudents(
      students.map((s) => (s.enrollment_id === id ? { ...s, present: !s.present } : s)),
    )

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await onSave({
        date,
        period: Number(period),
        records: students.map(({ enrollment_id, present }) => ({ enrollment_id, present })),
      })
      navigate(backUrl)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="max-w-xl">
      <div className="flex flex-wrap gap-4">
        <label className="text-sm font-medium">
          Date
          <input
            type="date"
            required
            max={today()}
            value={date}
            onChange={(event) => changeDate(event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="text-sm font-medium">
          Period
          <input
            type="number"
            required
            min={1}
            max={10}
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
            className={inputClass}
          />
        </label>
      </div>

      <fieldset className="mt-6">
        <legend className="font-semibold">Tick the students who are present</legend>
        <div className="mt-3 mb-3 flex flex-wrap items-center gap-3 text-sm">
          <Button variant="secondary" onClick={() => markAll(true)}>
            All present
          </Button>
          <Button variant="secondary" onClick={() => markAll(false)}>
            All absent
          </Button>
          <span role="status">
            {presentCount} of {students.length} present
          </span>
        </div>
        <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
          {students.map((student) => (
            <li key={student.enrollment_id}>
              <label className="flex cursor-pointer items-center gap-4 px-4 py-3 hover:bg-slate-50">
                <input
                  type="checkbox"
                  checked={student.present}
                  onChange={() => toggle(student.enrollment_id)}
                  className="size-5 accent-teal-800"
                />
                <span className="w-24 shrink-0">{student.roll_number}</span>
                <span className="flex-1">{student.full_name}</span>
                {onLeave.includes(student.enrollment_id) ? (
                  <span className="text-sm font-medium text-slate-600">
                    {student.present ? 'Has leave, but came' : 'On leave'}
                  </span>
                ) : (
                  !student.present && (
                    <span className="text-sm font-medium text-red-700">Absent</span>
                  )
                )}
              </label>
            </li>
          ))}
        </ul>
      </fieldset>

      {error && (
        <p role="alert" className="mt-4 text-red-700">
          {error}
        </p>
      )}
      <Button type="submit" disabled={busy} className="mt-6">
        {busy ? 'Saving…' : 'Save attendance'}
      </Button>
    </form>
  )
}
