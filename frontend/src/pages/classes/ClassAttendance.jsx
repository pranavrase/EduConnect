import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api } from '../../api'
import { Percentage } from '../../attendance'
import { useAuth } from '../../auth'
import { DeleteDialog } from '../../components/dialogs'
import { BackLink, LoadState, Table } from '../../components/ui'
import { formatDate } from '../../dates'
import { useLoad } from '../../useLoad'

export default function ClassAttendance() {
  const { user } = useAuth()
  const { classId } = useParams()
  const { data, error, reload } = useLoad(
    useCallback(() => api.attendance.forClass(classId), [classId]),
  )
  const [deleting, setDeleting] = useState(null)
  const classUrl = `/${user.role}/classes/${classId}`
  const lowCount = data?.students.filter((student) => student.stats.is_low).length

  return (
    <>
      <BackLink to={classUrl}>Class details</BackLink>

      {!data ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
            <h1 className="text-2xl font-semibold">{data.assignment.subject.name}: attendance</h1>
            {data.students.length > 0 && (
              <Link
                to={`${classUrl}/attendance/new`}
                className="rounded-md bg-teal-800 px-4 py-2 font-medium text-white hover:bg-teal-900"
              >
                Take attendance
              </Link>
            )}
          </div>
          <p className="mt-1 text-slate-600">
            {data.assignment.course.code}, semester {data.assignment.semester_number}, section{' '}
            {data.assignment.section}, {data.assignment.academic_year}
          </p>

          <h2 className="mt-8 mb-3 text-lg font-semibold">Students</h2>
          {data.students.length === 0 ? (
            <p className="text-slate-600">No students are enrolled in this class yet.</p>
          ) : (
            <>
              {lowCount > 0 && (
                <p className="mb-3">
                  {lowCount} of {data.students.length} students{' '}
                  {lowCount === 1 ? 'is' : 'are'} below {data.minimum}%.
                </p>
              )}
              <Table
                actions={false}
                columns={[
                  { label: 'Roll number' },
                  { label: 'Name' },
                  { label: 'Attended', className: 'text-right' },
                  { label: 'Percentage', className: 'text-right' },
                ]}
              >
                {data.students.map(({ enrollment_id, roll_number, full_name, stats }) => (
                  <tr key={enrollment_id}>
                    <td>{roll_number}</td>
                    <td>{full_name}</td>
                    <td className="text-right whitespace-nowrap tabular-nums">
                      {stats.attended} of {stats.held}
                    </td>
                    <td className="text-right">
                      <Percentage stats={stats} minimum={data.minimum} />
                    </td>
                  </tr>
                ))}
              </Table>
            </>
          )}

          <h2 className="mt-10 mb-3 text-lg font-semibold">
            Classes held ({data.sessions.length})
          </h2>
          {data.sessions.length === 0 ? (
            <p className="text-slate-600">Attendance has not been taken yet.</p>
          ) : (
            <Table
              columns={[
                { label: 'Date' },
                { label: 'Period' },
                { label: 'Present', className: 'text-right' },
              ]}
            >
              {data.sessions.map((session) => {
                const name = `${formatDate(session.date)}, period ${session.period}`
                return (
                  <tr key={session.id}>
                    <td className="whitespace-nowrap">{formatDate(session.date)}</td>
                    <td>{session.period}</td>
                    <td className="text-right whitespace-nowrap tabular-nums">
                      {session.present} of {session.total}
                      {session.on_leave > 0 && (
                        <span className="text-slate-600">, {session.on_leave} on leave</span>
                      )}
                    </td>
                    <td>
                      <div className="flex justify-end gap-4 text-sm font-medium">
                        <Link
                          to={`${classUrl}/attendance/${session.id}`}
                          aria-label={`Edit ${name}`}
                          className="text-teal-800 hover:underline"
                        >
                          Edit
                        </Link>
                        <button
                          onClick={() => setDeleting({ ...session, name })}
                          aria-label={`Delete ${name}`}
                          className="text-red-700 hover:underline"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </Table>
          )}
        </>
      )}

      {deleting && (
        <DeleteDialog
          name={`attendance for ${deleting.name}`}
          note="Every student's percentage will change."
          onDelete={() => api.attendance.removeSession(deleting.id)}
          onDone={() => {
            setDeleting(null)
            reload()
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
