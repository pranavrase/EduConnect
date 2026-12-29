import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import DepartmentFilter from '../components/DepartmentFilter'
import DownloadButton from '../components/DownloadButton'
import Pager from '../components/Pager'
import SemesterFilter from '../components/SemesterFilter'
import { ConfirmDialog, FormDialog, nameField } from '../components/dialogs'
import { Button, LoadState, PageHeader, inputClass } from '../components/ui'
import { formatDate } from '../dates'
import { listQuery, semesterName } from '../semesters'
import { useLoad } from '../useLoad'

const STATUS = {
  pending: { label: 'Waiting for the HOD', style: 'bg-amber-100 text-amber-950' },
  approved: { label: 'Waiting for the receptionist', style: 'bg-sky-100 text-sky-950' },
  issued: { label: 'Issued', style: 'bg-teal-100 text-teal-950' },
  rejected: { label: 'Rejected', style: 'bg-red-100 text-red-900' },
}

// The HOD and the receptionist start with the applications that wait for them.
const FIRST_FILTER = { hod: 'pending', receptionist: 'approved', admin: '', student: '' }

const KINDS = {
  bonafide: { title: 'Bonafide certificates', apply: 'Apply for a bonafide certificate' },
  attendance: { title: 'Attendance certificates', apply: 'Apply for an attendance certificate' },
}

const ACTIONS = {
  approve: {
    button: 'Approve',
    title: 'Approve this application?',
    text: 'It then goes to the receptionist, who issues the certificate.',
    run: api.bonafide.approve,
  },
  issue: {
    button: 'Issue',
    title: 'Issue this certificate?',
    text: 'The student can then download it. This cannot be undone.',
    run: api.bonafide.issue,
  },
  cancel: {
    button: 'Cancel application',
    title: 'Cancel this application?',
    text: 'You can apply again at any time.',
    variant: 'danger',
    run: api.bonafide.cancel,
  },
}

/** Applications for one `kind` of certificate. Both kinds go through the same steps. */
export default function Bonafide({ kind = 'bonafide' }) {
  const { user } = useAuth()
  const isStudent = user.role === 'student'
  // The receptionist gets an application only after the HOD has approved it.
  const statuses = Object.entries(STATUS).filter(
    ([value]) => user.role !== 'receptionist' || value !== 'pending',
  )
  const [filter, setFilter] = useState(FIRST_FILTER[user.role])
  const [choice, setChoice] = useState('')
  const [department, setDepartment] = useState('')
  const [page, setPage] = useState(1)
  const { data, error, reload } = useLoad(
    useCallback(
      () => api.bonafide.list(kind, page, filter, listQuery(choice, department)),
      [kind, page, filter, choice, department],
    ),
  )
  const [applying, setApplying] = useState(false)
  const [doing, setDoing] = useState(null) // { action, request }

  function finish() {
    setApplying(false)
    setDoing(null)
    if (page === 1) reload()
    else setPage(1)
  }

  // One application at a time. The API checks this too.
  const hasOpen = data?.items.some(({ status }) => status === 'pending' || status === 'approved')

  return (
    <>
      <PageHeader title={KINDS[kind].title}>
        {isStudent && data && !hasOpen && (
          <Button onClick={() => setApplying(true)}>Apply</Button>
        )}
      </PageHeader>

      {isStudent ? (
        <p className="mb-4 text-slate-600">
          Your HOD approves the application, then the receptionist issues the certificate.
          {kind === 'attendance' &&
            ' It shows your attendance in each subject of this semester on the day it is issued.'}
        </p>
      ) : (
        <div className="mb-4 flex flex-wrap gap-4">
          <label className="block w-full text-sm font-medium sm:w-64">
            Show
            <select
              value={filter}
              onChange={(event) => {
                setFilter(event.target.value)
                setPage(1)
              }}
              className={inputClass}
            >
              <option value="">All applications</option>
              {statuses.map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {user.role === 'admin' && (
            <DepartmentFilter
              value={department}
              onChange={(value) => {
                setDepartment(value)
                setPage(1)
              }}
            />
          )}
          <SemesterFilter
            allYears
            semesters={data?.semesters ?? []}
            value={choice}
            onChange={(value) => {
              setChoice(value)
              setPage(1)
            }}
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
            {data.items.map((request) => (
              <RequestRow
                key={request.id}
                request={request}
                showStudent={!isStudent}
                onAction={(action) => setDoing({ action, request })}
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

      {applying && (
        <FormDialog
          title={KINDS[kind].apply}
          saveLabel="Send application"
          fields={[
            {
              ...nameField,
              name: 'purpose',
              label: 'What is it for?',
              placeholder: 'Such as a scholarship form',
            },
          ]}
          initial={{ purpose: '' }}
          onSave={(values) => api.bonafide.apply({ ...values, kind })}
          onDone={finish}
          onClose={() => setApplying(false)}
        />
      )}
      {doing?.action === 'reject' && (
        <FormDialog
          title="Reject this application"
          saveLabel="Reject"
          fields={[
            {
              name: 'reason',
              label: 'Reason (the student will see it)',
              minLength: 3,
              maxLength: 200,
            },
          ]}
          initial={{ reason: '' }}
          onSave={(values) => api.bonafide.reject(doing.request.id, values)}
          onDone={finish}
          onClose={() => setDoing(null)}
        />
      )}
      {doing && doing.action !== 'reject' && (
        <ConfirmDialog
          title={ACTIONS[doing.action].title}
          confirmLabel={ACTIONS[doing.action].button}
          variant={ACTIONS[doing.action].variant}
          onConfirm={() => ACTIONS[doing.action].run(doing.request.id)}
          onDone={finish}
          onClose={() => setDoing(null)}
        >
          {!isStudent &&
            `${doing.request.student.user.full_name}, for: ${doing.request.purpose}. `}
          {ACTIONS[doing.action].text}
        </ConfirmDialog>
      )}
    </>
  )
}

function RequestRow({ request, showStudent, onAction }) {
  const { student, status, actions } = request
  const { label, style } = STATUS[status]
  const name = showStudent ? `${student.user.full_name}, ${request.purpose}` : request.purpose

  return (
    <li className="flex flex-wrap items-start gap-x-6 gap-y-3 p-4">
      <div className="w-full min-w-0 sm:w-auto sm:flex-1">
        {showStudent && (
          <>
            <h2 className="font-medium break-words">{student.user.full_name}</h2>
            <p className="text-sm text-slate-600">
              {student.roll_number}, {student.course.code},{' '}
              {semesterName(student.semester_number)}, section {student.section}
            </p>
          </>
        )}
        <p className={`break-words ${showStudent ? 'mt-1' : 'font-medium'}`}>{request.purpose}</p>
        <p className="text-sm text-slate-600">Applied on {formatDate(request.created_at)}</p>
      </div>
      <div className="w-full text-sm sm:w-60">
        <span className={`rounded px-2 py-0.5 font-medium ${style}`}>{label}</span>
        {request.reject_reason && (
          <p className="mt-1 break-words">Reason: {request.reject_reason}</p>
        )}
        {request.approved_by && (
          <p className="mt-1 text-slate-600">Approved by {request.approved_by}</p>
        )}
        {request.closed_by && (
          <p className="mt-1 text-slate-600">
            {status === 'issued' ? 'Issued' : 'Rejected'} by {request.closed_by}
          </p>
        )}
        {request.number && (
          <p className="mt-1 text-slate-600">
            {request.number}, {formatDate(request.closed_at)}
          </p>
        )}
      </div>
      <div className="flex gap-4 text-sm font-medium empty:hidden sm:w-36 sm:justify-end sm:empty:block">
        {actions.map((action) =>
          action === 'download' ? (
            <DownloadButton
              key={action}
              name={`certificate ${request.number}`}
              onDownload={() => api.bonafide.download(request)}
            />
          ) : (
            <button
              key={action}
              onClick={() => onAction(action)}
              aria-label={`${ACTIONS[action]?.button ?? 'Reject'}: ${name}`}
              className={`hover:underline ${
                action === 'reject' || action === 'cancel' ? 'text-red-700' : 'text-teal-800'
              }`}
            >
              {ACTIONS[action]?.button ?? 'Reject'}
            </button>
          ),
        )}
      </div>
    </li>
  )
}
