import { useCallback, useState } from 'react'
import { api } from '../../api'
import DepartmentFilter from '../../components/DepartmentFilter'
import Pager from '../../components/Pager'
import SemesterFilter from '../../components/SemesterFilter'
import { DeleteDialog, FormDialog, codeField, sectionField } from '../../components/dialogs'
import { LoadState, PageHeader, inputClass } from '../../components/ui'
import { formatDate } from '../../dates'
import { listQuery, semesterName } from '../../semesters'
import { useLoad } from '../../useLoad'

const STATUS = {
  pending: { label: 'Waiting for you', style: 'bg-amber-100 text-amber-950' },
  approved: { label: 'Approved', style: 'bg-teal-100 text-teal-950' },
  rejected: { label: 'Rejected', style: 'bg-red-100 text-red-900' },
}

/** Registrations for semester 1, and requests from students of later semesters */
export default function AccountRequests() {
  const [status, setStatus] = useState('pending')
  const [department, setDepartment] = useState('')
  const [choice, setChoice] = useState('')
  const [page, setPage] = useState(1)
  const { data, error, reload } = useLoad(
    useCallback(
      () => api.accountRequests.list(page, status, listQuery(choice, department)),
      [page, status, choice, department],
    ),
  )
  const [doing, setDoing] = useState(null) // { action, request }

  // Every filter starts again on the first page.
  const filter = (setValue) => (value) => {
    setValue(value)
    setPage(1)
  }

  function finish() {
    setDoing(null)
    if (page === 1) reload()
    else setPage(1)
  }

  const dialog = { onDone: finish, onClose: () => setDoing(null) }

  return (
    <>
      <PageHeader title="Account requests" />
      <div className="mb-4 flex flex-wrap gap-4">
        <label className="block w-full text-sm font-medium sm:w-48">
          Show
          <select
            value={status}
            onChange={(event) => filter(setStatus)(event.target.value)}
            className={inputClass}
          >
            <option value="">All requests</option>
            {Object.entries(STATUS).map(([value, { label }]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <DepartmentFilter value={department} onChange={filter(setDepartment)} />
        <SemesterFilter
          allYears
          semesters={data?.semesters ?? []}
          value={choice}
          onChange={filter(setChoice)}
        />
      </div>

      {!data ? (
        <LoadState error={error} />
      ) : data.total === 0 ? (
        <p className="text-slate-600">No requests here.</p>
      ) : (
        <>
          <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
            {data.items.map((request) => (
              <RequestRow
                key={request.id}
                request={request}
                onAction={(action) => setDoing({ action, request })}
              />
            ))}
          </ul>
          <Pager
            page={page}
            total={data.total}
            pageSize={data.page_size}
            noun="request"
            onPage={setPage}
          />
        </>
      )}

      {doing?.action === 'approve' && (
        <FormDialog
          title={`Approve ${doing.request.full_name}`}
          saveLabel="Approve"
          fields={[{ ...codeField, name: 'roll_number', label: 'Roll number' }, sectionField]}
          initial={{ roll_number: doing.request.roll_number ?? '', section: 'A' }}
          onSave={(values) => api.accountRequests.approve(doing.request.id, values)}
          {...dialog}
        >
          <p className="mt-2 text-slate-600">
            This creates a student account in {doing.request.course.code},{' '}
            {semesterName(doing.request.semester_number)}, with the password the student chose.
          </p>
        </FormDialog>
      )}
      {doing?.action === 'reject' && (
        <FormDialog
          title={`Reject ${doing.request.full_name}`}
          saveLabel="Reject"
          fields={[
            {
              name: 'reason',
              label: 'Reason (emailed to the student if email is set up)',
              minLength: 3,
              maxLength: 200,
            },
          ]}
          initial={{ reason: '' }}
          onSave={(values) => api.accountRequests.reject(doing.request.id, values)}
          {...dialog}
        />
      )}
      {doing?.action === 'delete' && (
        <DeleteDialog
          name={`the request of ${doing.request.full_name}`}
          note="Only the request is deleted, not a student account."
          onDelete={() => api.accountRequests.remove(doing.request.id)}
          {...dialog}
        />
      )}
    </>
  )
}

function RequestRow({ request, onAction }) {
  const { label, style } = STATUS[request.status]
  const actions =
    request.status === 'pending'
      ? [
          ['approve', 'Approve', 'text-teal-800'],
          ['reject', 'Reject', 'text-red-700'],
        ]
      : [['delete', 'Delete', 'text-red-700']]

  return (
    <li className="flex flex-wrap items-start gap-x-6 gap-y-3 p-4">
      <div className="w-full min-w-0 sm:w-auto sm:flex-1">
        <h2 className="font-medium break-words">{request.full_name}</h2>
        <p className="text-sm text-slate-600">
          {request.semester_number === 1 ? 'New student' : `Roll number ${request.roll_number}`},{' '}
          {request.course.code}, {semesterName(request.semester_number)}
        </p>
        <p className="mt-1 text-sm break-words">
          {request.email}, {request.mobile}
        </p>
        {request.message && (
          <p className="mt-1 text-sm break-words whitespace-pre-line">{request.message}</p>
        )}
        <p className="mt-1 text-sm text-slate-600">Sent on {formatDate(request.created_at)}</p>
      </div>
      <div className="w-full text-sm sm:w-52">
        <span className={`rounded px-2 py-0.5 font-medium ${style}`}>{label}</span>
        {request.reject_reason && (
          <p className="mt-1 break-words">Reason: {request.reject_reason}</p>
        )}
        {request.already_used && (
          <p className="mt-1 text-red-700">Another account has this email or mobile number.</p>
        )}
      </div>
      <div className="flex gap-4 text-sm font-medium sm:w-32 sm:justify-end">
        {actions.map(([action, text, color]) => (
          <button
            key={action}
            onClick={() => onAction(action)}
            aria-label={`${text} ${request.full_name}`}
            className={`hover:underline ${color}`}
          >
            {text}
          </button>
        ))}
      </div>
    </li>
  )
}
