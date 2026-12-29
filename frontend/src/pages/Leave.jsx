import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import DepartmentFilter from '../components/DepartmentFilter'
import DownloadButton from '../components/DownloadButton'
import Pager from '../components/Pager'
import SemesterFilter from '../components/SemesterFilter'
import { ConfirmDialog, FormDialog } from '../components/dialogs'
import { Button, LoadState, PageHeader, inputClass } from '../components/ui'
import { formatDate, today } from '../dates'
import { checkSize } from '../files'
import { listQuery, semesterName } from '../semesters'
import { useLoad } from '../useLoad'

const STATUS = {
  pending: { label: 'Waiting for the HOD', style: 'bg-amber-100 text-amber-950' },
  approved: { label: 'Approved', style: 'bg-teal-100 text-teal-950' },
  rejected: { label: 'Rejected', style: 'bg-red-100 text-red-900' },
}
const APPLY_FIELDS = [
  { name: 'starts_on', label: 'First day', type: 'date' },
  { name: 'ends_on', label: 'Last day', type: 'date' },
  { name: 'reason', label: 'Reason', minLength: 3, maxLength: 200 },
  {
    name: 'file',
    label: 'PDF, such as a medical certificate (optional)',
    type: 'file',
    accept: 'application/pdf',
    required: false,
  },
]

const days = ({ starts_on, ends_on }) =>
  starts_on === ends_on
    ? formatDate(starts_on)
    : `${formatDate(starts_on)} to ${formatDate(ends_on)}`

/** Students apply for leave, the HOD decides and the admin can look. */
export default function Leave() {
  const { user } = useAuth()
  const isStudent = user.role === 'student'
  // The HOD starts with the applications that wait for a decision.
  const [status, setStatus] = useState(user.role === 'hod' ? 'pending' : '')
  const [department, setDepartment] = useState('')
  const [choice, setChoice] = useState('')
  const [page, setPage] = useState(1)
  const { data, error, reload } = useLoad(
    useCallback(
      () => api.leave.list(page, status, listQuery(choice, department)),
      [page, status, choice, department],
    ),
  )
  const [doing, setDoing] = useState(null) // { action, leave }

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
      <PageHeader title="Leave applications">
        {isStudent && <Button onClick={() => setDoing({ action: 'apply' })}>Apply for leave</Button>}
      </PageHeader>
      {isStudent ? (
        <p className="mb-4 text-slate-600">
          Your HOD decides. Classes you miss on approved leave do not count in your attendance.
        </p>
      ) : (
        <div className="mb-4 flex flex-wrap gap-4">
          <label className="block w-full text-sm font-medium sm:w-56">
            Show
            <select
              value={status}
              onChange={(event) => filter(setStatus)(event.target.value)}
              className={inputClass}
            >
              <option value="">All applications</option>
              {Object.entries(STATUS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {user.role === 'admin' && (
            <DepartmentFilter value={department} onChange={filter(setDepartment)} />
          )}
          <SemesterFilter
            allYears
            semesters={data?.semesters ?? []}
            value={choice}
            onChange={filter(setChoice)}
          />
        </div>
      )}

      {!data ? (
        <LoadState error={error} />
      ) : data.total === 0 ? (
        <p className="text-slate-600">
          {isStudent ? 'You have not applied yet.' : 'No applications here.'}
        </p>
      ) : (
        <>
          <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
            {data.items.map((leave) => (
              <LeaveRow
                key={leave.id}
                leave={leave}
                showStudent={!isStudent}
                onAction={(action) => setDoing({ action, leave })}
              />
            ))}
          </ul>
          <Pager
            page={page}
            total={data.total}
            pageSize={data.page_size}
            noun="application"
            onPage={setPage}
          />
        </>
      )}

      {doing?.action === 'apply' && (
        <FormDialog
          title="Apply for leave"
          saveLabel="Send application"
          fields={APPLY_FIELDS}
          initial={{ starts_on: today(), ends_on: today(), reason: '', file: null }}
          onSave={async (values) => {
            if (values.file) checkSize(values.file)
            await api.leave.apply(values)
          }}
          {...dialog}
        />
      )}
      {doing?.action === 'approve' && (
        <ConfirmDialog
          title="Approve this leave?"
          confirmLabel="Approve"
          onConfirm={() => api.leave.approve(doing.leave.id)}
          {...dialog}
        >
          {doing.leave.student.user.full_name}, {days(doing.leave)}. Classes missed on these days
          do not count in the attendance.
        </ConfirmDialog>
      )}
      {doing?.action === 'reject' && (
        <FormDialog
          title={
            doing.leave.status === 'approved' ? 'Take back this approval' : 'Reject this application'
          }
          saveLabel={doing.leave.status === 'approved' ? 'Take back' : 'Reject'}
          fields={[
            {
              name: 'reason',
              label: 'Reason (the student will see it)',
              minLength: 3,
              maxLength: 200,
            },
          ]}
          initial={{ reason: '' }}
          onSave={(values) => api.leave.reject(doing.leave.id, values)}
          {...dialog}
        />
      )}
      {doing?.action === 'cancel' && (
        <ConfirmDialog
          title="Cancel this application?"
          confirmLabel="Cancel application"
          variant="danger"
          onConfirm={() => api.leave.cancel(doing.leave.id)}
          {...dialog}
        >
          {days(doing.leave)}. You can apply again at any time.
        </ConfirmDialog>
      )}
    </>
  )
}

const buttonText = (action, status) =>
  ({
    approve: 'Approve',
    reject: status === 'approved' ? 'Take back' : 'Reject',
    cancel: 'Cancel application',
  })[action]

function LeaveRow({ leave, showStudent, onAction }) {
  const { student, status } = leave
  const { label, style } = STATUS[status]
  const name = showStudent ? `${student.user.full_name}, ${days(leave)}` : days(leave)

  return (
    <li className="flex flex-wrap items-start gap-x-6 gap-y-3 p-4">
      <div className="w-full min-w-0 sm:w-auto sm:flex-1">
        {showStudent && (
          <>
            <h2 className="font-medium break-words">{student.user.full_name}</h2>
            <p className="text-sm text-slate-600">
              {student.roll_number}, {student.course.code}, {semesterName(student.semester_number)},
              section {student.section}
            </p>
          </>
        )}
        <p className={showStudent ? 'mt-1' : 'font-medium'}>{days(leave)}</p>
        <p className="break-words">{leave.reason}</p>
        <p className="text-sm text-slate-600">Applied on {formatDate(leave.created_at)}</p>
        {leave.has_file && (
          <p className="mt-1 text-sm">
            Attached PDF:{' '}
            <DownloadButton name={`PDF of ${name}`} onDownload={() => api.leave.download(leave)} />
          </p>
        )}
      </div>
      <div className="w-full text-sm sm:w-52">
        <span className={`rounded px-2 py-0.5 font-medium ${style}`}>{label}</span>
        {leave.reject_reason && (
          <p className="mt-1 break-words">Reason: {leave.reject_reason}</p>
        )}
        {leave.decided_by && <p className="mt-1 text-slate-600">Decided by {leave.decided_by}</p>}
      </div>
      <div className="flex gap-4 text-sm font-medium empty:hidden sm:w-36 sm:justify-end sm:empty:block">
        {leave.actions.map((action) => (
          <button
            key={action}
            onClick={() => onAction(action)}
            aria-label={`${buttonText(action, status)}: ${name}`}
            className={`hover:underline ${action === 'approve' ? 'text-teal-800' : 'text-red-700'}`}
          >
            {buttonText(action, status)}
          </button>
        ))}
      </div>
    </li>
  )
}
