import { useCallback } from 'react'
import { useParams } from 'react-router'
import { api } from '../api'
import { Percentage, lowAdvice } from '../attendance'
import { BackLink, LoadState, Table } from '../components/ui'
import { formatDate } from '../dates'
import { useLoad } from '../useLoad'

export default function MySubjectAttendance() {
  const { classId } = useParams()
  const { data, error } = useLoad(
    useCallback(() => api.attendance.mineForClass(classId), [classId]),
  )

  return (
    <>
      <BackLink to="/student/attendance">My attendance</BackLink>
      {!data ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <h1 className="mt-2 text-2xl font-semibold">{data.assignment.subject.name}</h1>
          <p className="mt-2">
            <Percentage stats={data.stats} minimum={data.minimum} />
            {data.stats.held > 0 && (
              <span className="ml-2 text-slate-600">
                ({data.stats.attended} of {data.stats.held} classes)
              </span>
            )}
          </p>
          {data.stats.is_low && <p className="mt-2">{lowAdvice(data.stats, data.minimum)}</p>}

          {data.sessions.length > 0 && (
            <div className="mt-6">
              <Table
                actions={false}
                columns={[{ label: 'Date' }, { label: 'Period' }, { label: 'Attendance' }]}
              >
                {data.sessions.map((session) => (
                  <tr key={session.id}>
                    <td className="whitespace-nowrap">{formatDate(session.date)}</td>
                    <td>{session.period}</td>
                    <td>
                      {session.present ? (
                        'Present'
                      ) : session.on_leave ? (
                        'On leave, not counted'
                      ) : (
                        <span className="font-medium text-red-700">Absent</span>
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            </div>
          )}
        </>
      )}
    </>
  )
}
