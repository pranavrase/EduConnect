import { Link } from 'react-router'
import { api } from '../../api'
import SemesterSections from '../../components/SemesterSections'
import { LoadState, PageHeader, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

export default function MyClasses() {
  const { data: classes, error } = useLoad(api.myClasses)

  return (
    <>
      <PageHeader title="My classes" />
      {!classes ? (
        <LoadState error={error} />
      ) : classes.length === 0 ? (
        <p className="text-slate-600">You have no classes yet. The admin assigns them.</p>
      ) : (
        <SemesterSections items={classes} allYears>
          {(rows) => (
            <Table
              actions={false}
              columns={[
                { label: 'Subject' },
                { label: 'Section' },
                { label: 'Year' },
                { label: 'Students', className: 'text-right' },
              ]}
            >
              {rows.map((item) => (
                <tr key={item.id}>
                  <td>
                    {/* Relative link: works under both /hod and /faculty. */}
                    <Link to={String(item.id)} className="font-medium text-teal-800 hover:underline">
                      {item.subject.name}
                    </Link>
                    <div className="text-sm text-slate-600">
                      {item.course.code}
                    </div>
                  </td>
                  <td>{item.section}</td>
                  <td className="whitespace-nowrap">{item.academic_year}</td>
                  <td className="text-right tabular-nums">{item.student_count}</td>
                </tr>
              ))}
            </Table>
          )}
        </SemesterSections>
      )}
    </>
  )
}
