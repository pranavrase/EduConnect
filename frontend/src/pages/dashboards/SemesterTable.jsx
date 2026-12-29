import { Link } from 'react-router'
import { Table } from '../../components/ui'
import { yearName, yearOf } from '../../semesters'

/**
 * Key numbers for each semester. `columns` are { label, show, className };
 * `linkTo`, if given, makes a link of the semester.
 */
export default function SemesterTable({ rows, columns, linkTo }) {
  return (
    <section className="mt-6">
      <h2 className="mb-3 text-lg font-semibold">By year and semester</h2>
      {rows.length === 0 ? (
        <p className="text-slate-600">No students or classes yet.</p>
      ) : (
        <Table
          actions={false}
          columns={[
            { label: 'Year' },
            { label: 'Semester' },
            ...columns.map(({ label }) => ({ label, className: 'text-right' })),
          ]}
        >
          {rows.map((row) => (
            <tr key={row.semester_number}>
              <td className="whitespace-nowrap">{yearName(yearOf(row.semester_number))}</td>
              <td className="whitespace-nowrap">
                {linkTo ? (
                  <Link
                    to={linkTo(row.semester_number)}
                    className="font-medium text-teal-800 hover:underline"
                  >
                    Semester {row.semester_number}
                  </Link>
                ) : (
                  `Semester ${row.semester_number}`
                )}
              </td>
              {columns.map(({ label, show }) => (
                <td key={label} className="text-right tabular-nums">
                  {show(row)}
                </td>
              ))}
            </tr>
          ))}
        </Table>
      )}
    </section>
  )
}
