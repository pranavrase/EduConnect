import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api } from '../../api'
import { BackLink, Button, LoadState, Table } from '../../components/ui'
import { formatDate } from '../../dates'
import { FeeStatus, formatMoney } from '../../money'
import { useLoad } from '../../useLoad'

/** One semester fee: who was charged, and who still owes money. */
export default function FeeDetail() {
  const { feeId } = useParams()
  const { data, error, reload } = useLoad(useCallback(() => api.fees.get(feeId), [feeId]))
  const [onlyPending, setOnlyPending] = useState(false)
  const [message, setMessage] = useState('')

  async function charge() {
    try {
      const { added } = await api.fees.charge(feeId)
      setMessage(
        added === 0
          ? 'All active students of this semester are already charged.'
          : `Charged ${added} ${added === 1 ? 'student' : 'students'}.`,
      )
      reload()
    } catch (err) {
      setMessage(err.message)
    }
  }

  if (!data) {
    return (
      <>
        <BackLink to="/admin/fees">All fees</BackLink>
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      </>
    )
  }

  const { fee, students } = data
  const shown = onlyPending ? students.filter((s) => s.status !== 'paid') : students

  return (
    <>
      <BackLink to="/admin/fees">All fees</BackLink>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">
          {fee.course.code}, semester {fee.semester_number}: fees
        </h1>
        <Button onClick={charge}>Charge students</Button>
      </div>
      <p className="mt-1 text-slate-600">
        {fee.academic_year}. {formatMoney(fee.amount)} per student, due {formatDate(fee.due_date)}.
      </p>
      <p className="mt-4">
        Collected <strong>{formatMoney(fee.collected)}</strong>, pending{' '}
        <strong>{formatMoney(fee.pending)}</strong>
      </p>
      <p role="status" className={message ? 'mt-3' : ''}>
        {message}
      </p>

      {students.length === 0 ? (
        <p className="mt-6 text-slate-600">
          Nobody is charged yet. &ldquo;Charge students&rdquo; adds this fee to every active student
          of the semester. You can use it again later for students who join late.
        </p>
      ) : (
        <>
          <label className="mt-6 mb-3 flex w-fit cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={onlyPending}
              onChange={(event) => setOnlyPending(event.target.checked)}
              className="size-4 accent-teal-800"
            />
            Only students with pending dues
          </label>
          {shown.length === 0 ? (
            <p className="text-slate-600">Everyone has paid in full.</p>
          ) : (
            <Table
              actions={false}
              columns={[
                { label: 'Student' },
                { label: 'Paid', className: 'text-right' },
                { label: 'Balance', className: 'text-right' },
                { label: 'Status' },
              ]}
            >
              {shown.map((student) => (
                <tr key={student.id}>
                  <td>
                    <Link
                      to={`/admin/fees/student/${student.id}`}
                      className="font-medium text-teal-800 hover:underline"
                    >
                      {student.full_name}
                    </Link>
                    <div className="text-sm text-slate-600">{student.roll_number}</div>
                  </td>
                  <td className="text-right tabular-nums">{formatMoney(student.paid)}</td>
                  <td className="text-right tabular-nums">{formatMoney(student.balance)}</td>
                  <td>
                    <FeeStatus status={student.status} />
                  </td>
                </tr>
              ))}
            </Table>
          )}
        </>
      )}
    </>
  )
}
