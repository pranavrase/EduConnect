import { useCallback } from 'react'
import { Link } from 'react-router'
import { api } from '../api'
import { isToday } from '../calendar'
import Avatar from '../components/Avatar'
import Notice from '../components/Notice'
import TodayClasses from '../components/TodayClasses'
import UpcomingEvents from '../components/UpcomingEvents'
import { LoadState } from '../components/ui'
import { today } from '../dates'
import { ROLE_LABELS } from '../roles'
import { semesterName } from '../semesters'
import { useLoad } from '../useLoad'
import AdminDashboard from './dashboards/AdminDashboard'
import FacultyDashboard from './dashboards/FacultyDashboard'
import HodDashboard from './dashboards/HodDashboard'
import ReceptionistDashboard from './dashboards/ReceptionistDashboard'
import StudentDashboard from './dashboards/StudentDashboard'

const DASHBOARDS = {
  admin: AdminDashboard,
  hod: HodDashboard,
  faculty: FacultyDashboard,
  student: StudentDashboard,
  receptionist: ReceptionistDashboard,
}
const NOTICES_SHOWN = 3

function describe({ user, student, faculty }) {
  if (student) {
    return `${student.roll_number}, ${student.course.name}, ${semesterName(student.semester_number)}, section ${student.section}`
  }
  if (faculty) return `${ROLE_LABELS[user.role]}, ${faculty.department.name}`
  return ROLE_LABELS[user.role]
}

export default function Dashboard({ role }) {
  const { data, error } = useLoad(
    useCallback(
      () =>
        Promise.all([
          api.dashboard(role),
          api.profile(),
          api.notices.list(1),
          ['admin', 'receptionist'].includes(role) ? null : api.timetable.day(today()),
          api.calendar.upcoming(),
        ]),
      [role],
    ),
  )
  if (!data) return <LoadState error={error} />

  const [numbers, profile, notices, todaySlots, events] = data
  const holiday = events.find((event) => event.kind === 'holiday' && isToday(event))
  const Content = DASHBOARDS[role]
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center gap-4 rounded-md bg-teal-900 p-5 text-white">
        <Avatar name={profile.user.full_name} large />
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-semibold break-words">{profile.user.full_name}</h1>
          <p className="text-teal-100">{describe(profile)}</p>
        </div>
        <p className="w-full text-sm text-teal-100 sm:w-auto">Academic year {numbers.academic_year}</p>
      </div>

      {todaySlots && <TodayClasses slots={todaySlots} role={role} holiday={holiday} />}
      <Content data={numbers} />
      <UpcomingEvents events={events} role={role} />

      <section className="mt-6 rounded-md border border-slate-200 bg-white p-5">
        <div className="flex items-baseline justify-between gap-4">
          <h2 className="font-semibold">Latest notices</h2>
          <Link to={`/${role}/notices`} className="text-sm font-medium text-teal-800 hover:underline">
            All notices
          </Link>
        </div>
        {notices.total === 0 ? (
          <p className="mt-4 text-slate-600">No notices yet.</p>
        ) : (
          <ul className="mt-4 divide-y divide-slate-200">
            {notices.items.slice(0, NOTICES_SHOWN).map((notice) => (
              <li key={notice.id} className="py-4 first:pt-0 last:pb-0">
                <Notice notice={notice} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}
