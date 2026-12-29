import { Link } from 'react-router'
import { api } from '../api'
import { Percentage, lowAdvice } from '../attendance'
import SemesterSections from '../components/SemesterSections'
import { LoadState, PageHeader, Table } from '../components/ui'
import { useLoad } from '../useLoad'

export default function MyAttendance() {
  const { data, error } = useLoad(api.attendance.mine)
  const low = data?.subjects.filter(({ stats }) => stats.is_low) ?? []

  return (
    <>
      <PageHeader title="My attendance">
        <Link to="/student/leave" className="font-medium text-teal-800 underline">
          Apply for leave
        </Link>
      </PageHeader>
      {!data ? (
        <LoadState error={error} />
      ) : data.subjects.length === 0 ? (
        <p className="text-slate-600">You are not enrolled in any subjects yet.</p>
      ) : (
        <>
          {low.length > 0 && (
            <div role="alert" className="mb-6 rounded-md bg-red-100 px-4 py-3 text-red-900">
              <p className="font-semibold">
                Your attendance is below {data.minimum}% in {low.length}{' '}
                {low.length === 1 ? 'subject' : 'subjects'}
              </p>
              <ul className="mt-1 space-y-1">
                {low.map(({ assignment, stats }) => (
                  <li key={assignment.id}>
                    {assignment.subject.name}: {lowAdvice(stats, data.minimum)}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <SemesterSections items={data.subjects} semesterOf={({ assignment }) => assignment.semester_number}>
            {(rows) => (
              <Table
                actions={false}
                columns={[
                  { label: 'Subject' },
                  { label: 'Year' },
                  { label: 'Attended', className: 'text-right' },
                  { label: 'Percentage', className: 'text-right' },
                ]}
              >
                {rows.map(({ assignment, stats }) => (
                  <tr key={assignment.id}>
                    <td>
                      <Link
                        to={`/student/attendance/${assignment.id}`}
                        className="font-medium text-teal-800 hover:underline"
                      >
                        {assignment.subject.name}
                      </Link>
                      <div className="text-sm text-slate-600">{assignment.teacher.full_name}</div>
                    </td>
                    <td className="whitespace-nowrap">{assignment.academic_year}</td>
                    <td className="text-right whitespace-nowrap tabular-nums">
                      {stats.attended} of {stats.held}
                    </td>
                    <td className="text-right">
                      <Percentage stats={stats} minimum={data.minimum} />
                    </td>
                  </tr>
                ))}
              </Table>
            )}
          </SemesterSections>
        </>
      )}
    </>
  )
}
