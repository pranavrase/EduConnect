import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api'
import SemesterFilter from '../components/SemesterFilter'
import { LoadState, PageHeader, Table } from '../components/ui'
import { formatDate } from '../dates'
import { FeeStatus, formatMoney } from '../money'
import { isChosen, semesterName } from '../semesters'
import { useLoad } from '../useLoad'

export default function MyFees() {
  const { data: fees, error } = useLoad(api.fees.mine)
  const [choice, setChoice] = useState('')
  const rows = (fees ?? []).filter((fee) => isChosen(choice, fee.semester_number))

  return (
    <>
      <PageHeader title="My fees" />
      {!fees ? (
        <LoadState error={error} />
      ) : fees.length === 0 ? (
        <p className="text-slate-600">You have no fees yet.</p>
      ) : (
        <>
          <div className="mb-4">
            <SemesterFilter
              semesters={fees.map((fee) => fee.semester_number)}
              value={choice}
              onChange={setChoice}
            />
          </div>
          <Table
            actions={false}
            columns={[
              { label: 'Semester' },
              { label: 'Due date' },
              { label: 'Paid', className: 'text-right' },
              { label: 'Balance', className: 'text-right' },
              { label: 'Status' },
            ]}
          >
            {rows.map((fee) => (
              <tr key={fee.id}>
                <td>
                  <Link
                    to={`/student/fees/${fee.id}`}
                    className="font-medium text-teal-800 hover:underline"
                  >
                    {semesterName(fee.semester_number)}
                  </Link>
                  <div className="text-sm text-slate-600">{fee.academic_year}</div>
                </td>
                <td className="whitespace-nowrap">{formatDate(fee.due_date)}</td>
                <td className="text-right tabular-nums">{formatMoney(fee.paid)}</td>
                <td className="text-right tabular-nums">{formatMoney(fee.balance)}</td>
                <td>
                  <FeeStatus status={fee.status} />
                </td>
              </tr>
            ))}
          </Table>
        </>
      )}
    </>
  )
}
