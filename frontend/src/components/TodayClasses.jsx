import { Link } from 'react-router'
import { formatDate, today } from '../dates'
import { isNow, slotDetail } from '../timetable'

function Attendance({ slot, role }) {
  if (role === 'student') {
    if (slot.present === null) return null
    if (slot.on_leave) return <span className="font-medium text-slate-600">On leave</span>
    return slot.present ? (
      <span className="font-medium text-teal-800">Present</span>
    ) : (
      <span className="font-medium text-red-700">Absent</span>
    )
  }
  const url = `/${role}/classes/${slot.assignment.id}/attendance`
  const name = `${slot.assignment.subject.name}, period ${slot.period}`
  return slot.session_id ? (
    <Link
      to={`${url}/${slot.session_id}`}
      aria-label={`Attendance taken for ${name}`}
      className="font-medium text-teal-800 hover:underline"
    >
      Attendance taken
    </Link>
  ) : (
    <Link
      to={`${url}/new?period=${slot.period}`}
      aria-label={`Take attendance for ${name}`}
      className="rounded-md bg-teal-800 px-3 py-1.5 font-medium whitespace-nowrap text-white hover:bg-teal-900"
    >
      Take attendance
    </Link>
  )
}

/** The user's classes today, in order, for a dashboard. `holiday` is today's, if any. */
export default function TodayClasses({ slots, role, holiday }) {
  return (
    <section className="mb-6 rounded-md border border-slate-200 bg-white p-5">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-semibold">
          Today's classes{' '}
          <span className="text-sm font-normal text-slate-600">{formatDate(today())}</span>
        </h2>
        <Link
          to={`/${role}/timetable`}
          className="shrink-0 text-sm font-medium text-teal-800 hover:underline"
        >
          Full week
        </Link>
      </div>
      {holiday ? (
        <p className="mt-3">
          Holiday today: <strong className="font-medium">{holiday.title}</strong>. No classes.
        </p>
      ) : slots.length === 0 ? (
        <p className="mt-3 text-slate-600">No classes today.</p>
      ) : (
        <ol className="mt-2 divide-y divide-slate-200">
          {slots.map((slot) => (
            <li key={slot.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 last:pb-0">
              <div className="w-28 shrink-0 text-sm">
                <div className="font-medium">Period {slot.period}</div>
                {slot.starts && (
                  <div className="text-slate-600 tabular-nums">
                    {slot.starts} to {slot.ends}
                  </div>
                )}
              </div>
              <div className="min-w-0 flex-1">
                <span className="font-medium">{slot.assignment.subject.name}</span>
                {isNow(slot) && (
                  <span className="ml-2 rounded bg-amber-200 px-2 py-0.5 text-sm font-medium text-amber-950">
                    Now
                  </span>
                )}
                <div className="text-sm text-slate-600">
                  {slotDetail(slot, role)}
                  {slot.room && `, room ${slot.room}`}
                </div>
              </div>
              {/* Below the subject on phones, beside it on wider screens */}
              <div className="w-full pl-32 text-sm empty:hidden sm:w-auto sm:pl-0">
                <Attendance slot={slot} role={role} />
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
