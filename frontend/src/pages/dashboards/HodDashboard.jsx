import { useCallback, useState } from 'react'
import { api } from '../../api'
import SemesterFilter from '../../components/SemesterFilter'
import { BarList, Panel, Stat, StatRow } from '../../components/charts'
import { LoadState, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'
import { plural } from '../../text'
import AttendanceByClass from './AttendanceByClass'
import SemesterTable from './SemesterTable'

/** `data` is the whole department. Another year or semester is loaded when chosen. */
export default function HodDashboard({ data }) {
  const [choice, setChoice] = useState('')
  const { data: shown, error } = useLoad(
    useCallback(async () => (choice ? api.dashboard('hod', choice) : data), [choice, data]),
  )

  if (!data.department) {
    return <p className="text-slate-600">Your login is not linked to a department yet. Ask the admin.</p>
  }
  return (
    <>
      <div className="mb-6">
        <SemesterFilter
          allYears
          semesters={data.semesters.map((row) => row.semester_number)}
          value={choice}
          onChange={setChoice}
        />
      </div>
      {shown ? <Numbers data={shown} /> : <LoadState error={error} />}
    </>
  )
}

function Numbers({ data }) {
  const { classes, minimum, low_attendance: low } = data
  const published = classes.filter((item) => item.results_published)

  return (
    <>
      <StatRow>
        <Stat label="Students" value={data.students} />
        <Stat label="Faculty and HOD" value={data.faculty} />
        <Stat
          label="Attendance"
          value={data.attendance === null ? 'No data' : `${data.attendance}%`}
          note={`In ${plural(classes.length, 'class', 'classes')}`}
        />
        <Stat
          label={`Students below ${minimum}%`}
          value={data.low_students}
          note="In at least one subject"
        />
      </StatRow>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Attendance by class">
          <AttendanceByClass classes={classes} minimum={minimum} />
        </Panel>
        <Panel title="Students who passed" note="Classes with published results">
          {published.length > 0 ? (
            <BarList
              max={100}
              items={published.map((item) => ({
                key: item.id,
                name: item.subject.name,
                detail: `${item.course.code} semester ${item.semester_number}, section ${item.section}`,
                value: item.pass_rate,
                text: item.pass_rate === null ? 'No students' : `${item.pass_rate}%`,
              }))}
            />
          ) : (
            <p className="text-slate-600">No results are published yet.</p>
          )}
        </Panel>
      </div>
      <SemesterTable
        rows={data.semesters}
        columns={[
          { label: 'Students', show: (row) => row.students },
          { label: 'Classes', show: (row) => row.classes },
          {
            label: 'Attendance',
            show: (row) => (row.attendance === null ? 'No data' : `${row.attendance}%`),
          },
          { label: `Below ${minimum}%`, show: (row) => row.low_students },
        ]}
      />
      <h2 className="mt-8 mb-3 text-lg font-semibold">Students below {minimum}% attendance</h2>
      {low.length > 0 ? (
        <>
          <Table
            actions={false}
            columns={[
              { label: 'Student' },
              { label: 'Subject' },
              { label: 'Attendance', className: 'text-right' },
            ]}
          >
            {low.map((row) => (
              <tr key={`${row.roll_number} ${row.subject.id}`}>
                <td>
                  <div className="font-medium">{row.full_name}</div>
                  <div className="text-sm text-slate-600">{row.roll_number}</div>
                </td>
                <td>{row.subject.name}</td>
                <td className="text-right tabular-nums">{row.percentage}%</td>
              </tr>
            ))}
          </Table>
          <p className="mt-2 text-sm text-slate-600">Lowest first, at most 20 rows.</p>
        </>
      ) : (
        <p className="text-slate-600">No student is below {minimum}%.</p>
      )}
    </>
  )
}
