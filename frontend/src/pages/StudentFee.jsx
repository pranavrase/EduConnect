import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { api } from '../api'
import { useAuth } from '../auth'
import { ConfirmDialog, FormDialog } from '../components/dialogs'
import { BackLink, Button, LoadState, Table } from '../components/ui'
import { formatDate, today } from '../dates'
import { FeeStatus, METHODS, amountField, formatMoney } from '../money'
import { useLoad } from '../useLoad'

/** One student's semester fee with its payments. Only the admin can change it. */
export default function StudentFee() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const { studentFeeId } = useParams()
  const { data: fee, error, reload } = useLoad(
    useCallback(() => api.studentFees.get(studentFeeId), [studentFeeId]),
  )
  const [dialog, setDialog] = useState(null) // 'pay', 'concession', 'remove' or a payment
  const [receiptError, setReceiptError] = useState('')
  const isAdmin = user.role === 'admin'
  const listUrl = `/${user.role}/fees`

  const close = () => setDialog(null)
  function finish() {
    close()
    reload()
  }

  async function downloadReceipt(payment) {
    setReceiptError('')
    try {
      await api.payments.downloadReceipt(payment)
    } catch (err) {
      setReceiptError(err.message)
    }
  }

  if (!fee) {
    return (
      <>
        <BackLink to={listUrl}>{isAdmin ? 'All fees' : 'My fees'}</BackLink>
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      </>
    )
  }

  const amounts = [
    ['Semester fee', fee.amount],
    ...(Number(fee.concession) > 0 ? [['Concession', -fee.concession]] : []),
    ['Paid', -fee.paid],
  ]

  return (
    <>
      <BackLink to={listUrl}>{isAdmin ? 'All fees' : 'My fees'}</BackLink>
      <h1 className="mt-2 text-2xl font-semibold">
        {isAdmin ? `${fee.full_name}: semester` : 'Semester'} {fee.semester_number} fee
      </h1>
      <p className="mt-1 text-slate-600">
        {fee.roll_number}, {fee.course.code}, {fee.academic_year}. Due {formatDate(fee.due_date)}.
      </p>

      <dl className="mt-6 max-w-sm tabular-nums">
        {amounts.map(([label, amount]) => (
          <div key={label} className="flex justify-between py-1">
            <dt>{label}</dt>
            <dd>{formatMoney(amount)}</dd>
          </div>
        ))}
        <div className="mt-1 flex justify-between border-t border-slate-400 pt-2 text-lg font-semibold">
          <dt className="flex items-center gap-3">
            Balance <FeeStatus status={fee.status} />
          </dt>
          <dd>{formatMoney(fee.balance)}</dd>
        </div>
      </dl>

      {isAdmin && (
        <div className="mt-6 flex flex-wrap gap-3">
          {fee.status !== 'paid' && (
            <Button onClick={() => setDialog('pay')}>Record payment</Button>
          )}
          <Button variant="secondary" onClick={() => setDialog('concession')}>
            Set concession
          </Button>
          {fee.payments.length === 0 && (
            <Button variant="secondary" onClick={() => setDialog('remove')}>
              Remove this fee
            </Button>
          )}
        </div>
      )}

      <h2 className="mt-10 mb-3 text-lg font-semibold">Payments</h2>
      {receiptError && (
        <p role="alert" className="mb-3 text-red-700">
          {receiptError}
        </p>
      )}
      {fee.payments.length === 0 ? (
        <p className="text-slate-600">No payments yet.</p>
      ) : (
        <Table
          columns={[
            { label: 'Receipt' },
            { label: 'Date' },
            { label: 'Paid by' },
            { label: 'Amount', className: 'text-right' },
          ]}
        >
          {fee.payments.map((payment) => (
            <tr key={payment.id}>
              <td className="whitespace-nowrap">{payment.receipt_number}</td>
              <td className="whitespace-nowrap">{formatDate(payment.paid_on)}</td>
              <td>
                {METHODS[payment.method]}
                {payment.reference && (
                  <div className="text-sm break-all text-slate-600">{payment.reference}</div>
                )}
                {payment.reverse_reason && (
                  <div className="text-sm text-red-700">Reversed: {payment.reverse_reason}</div>
                )}
              </td>
              <td className="text-right tabular-nums">
                {payment.reverse_reason ? (
                  <s>{formatMoney(payment.amount)}</s>
                ) : (
                  formatMoney(payment.amount)
                )}
              </td>
              <td>
                <div className="flex justify-end gap-4 text-sm font-medium">
                  <button
                    onClick={() => downloadReceipt(payment)}
                    aria-label={`Download receipt ${payment.receipt_number}`}
                    className="text-teal-800 hover:underline"
                  >
                    Receipt (PDF)
                  </button>
                  {isAdmin && !payment.reverse_reason && (
                    <button
                      onClick={() => setDialog(payment)}
                      aria-label={`Reverse payment ${payment.receipt_number}`}
                      className="text-red-700 hover:underline"
                    >
                      Reverse
                    </button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}

      {dialog === 'pay' && (
        <FormDialog
          title="Record payment"
          fields={[
            { ...amountField, max: Number(fee.balance) },
            {
              name: 'method',
              label: 'Paid by',
              options: Object.entries(METHODS).map(([value, label]) => ({ value, label })),
            },
            {
              name: 'reference',
              label: 'Reference, such as a UPI or cheque number (optional)',
              required: false,
              maxLength: 60,
            },
            { name: 'paid_on', label: 'Payment date', type: 'date', max: today() },
          ]}
          initial={{ amount: fee.balance, method: '', reference: '', paid_on: today() }}
          onSave={(values) => api.studentFees.pay(fee.id, values)}
          onDone={finish}
          onClose={close}
        />
      )}
      {dialog === 'concession' && (
        <FormDialog
          title="Set concession"
          fields={[{ ...amountField, name: 'concession', min: 0 }]}
          initial={{ concession: fee.concession }}
          onSave={(values) => api.studentFees.setConcession(fee.id, values)}
          onDone={finish}
          onClose={close}
        />
      )}
      {dialog === 'remove' && (
        <ConfirmDialog
          title="Remove this fee?"
          confirmLabel="Remove"
          variant="danger"
          onConfirm={() => api.studentFees.remove(fee.id)}
          onDone={() => navigate(listUrl)}
          onClose={close}
        >
          {fee.full_name} will no longer be charged for this semester.
        </ConfirmDialog>
      )}
      {dialog?.receipt_number && (
        <FormDialog
          title={`Reverse payment ${dialog.receipt_number}`}
          fields={[{ name: 'reason', label: 'Reason', minLength: 3, maxLength: 200 }]}
          initial={{ reason: '' }}
          saveLabel="Reverse payment"
          onSave={(values) => api.payments.reverse(dialog.id, values)}
          onDone={finish}
          onClose={close}
        />
      )}
    </>
  )
}
