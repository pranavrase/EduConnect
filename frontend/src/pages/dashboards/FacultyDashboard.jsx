import { Link } from 'react-router'
import { Panel, Stat, StatRow } from '../../components/charts'
import { Table } from '../../components/ui'
import { formatDate } from '../../dates'
import AttendanceByClass from './AttendanceByClass'

function marksStatus(item) {
  if (item.results_published) return 'Published'
  if (item.students === 0) return 'No students'
  return item.marks_complete ? 'Ready to publish' : 'Marks missing'
}

export default function FacultyDashboard({ data }) {
  const { classes, minimum } = data
  const toPublish = classes.filter((item) => !item.results_published).length

  return (
    <>
      <StatRow>
        <Stat label="My classes" value={classes.length} />
        <Stat label="My students" value={data.students} />
        <Stat
          label={`Students below ${minimum}%`}
          value={data.low_students}
          note="In at least one of my classes"
        />
        <Stat label="Results to publish" value={toPublish} />
      </StatRow>
      <Panel title="Attendance by class">
        <AttendanceByClass
          classes={classes}
          minimum={minimum}
          linkTo={(item) => `/faculty/classes/${item.id}/attendance`}
        />
      </Panel>
      {classes.length > 0 && (
        <>
          <h2 className="mt-8 mb-3 text-lg font-semibold">My classes</h2>
          <Table
            actions={false}
            columns={[
              { label: 'Class' },
              { label: 'Students', className: 'text-right' },
              { label: `Below ${minimum}%`, className: 'text-right' },
              { label: 'Last attendance' },
              { label: 'Results' },
            ]}
          >
            {classes.map((item) => (
              <tr key={item.id}>
                <td>
                  <Link
                    to={`/faculty/classes/${item.id}`}
                    className="font-medium text-teal-800 hover:underline"
                  >
                    {item.subject.name}
                  </Link>
                  <div className="text-sm text-slate-600">
                    {item.course.code}, section {item.section}
                  </div>
                </td>
                <td className="text-right tabular-nums">{item.students}</td>
                <td className="text-right tabular-nums">{item.low_students}</td>
                <td className="whitespace-nowrap">
                  {item.last_session ? formatDate(item.last_session) : 'Not taken yet'}
                </td>
                <td className="whitespace-nowrap">
                  <Link
                    to={`/faculty/classes/${item.id}/marks`}
                    className="font-medium text-teal-800 hover:underline"
                  >
                    {marksStatus(item)}
                  </Link>
                </td>
              </tr>
            ))}
          </Table>
        </>
      )}
    </>
  )
}
