import { useCallback, useState } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { api } from '../../api'
import DepartmentFilter from '../../components/DepartmentFilter'
import DownloadButton from '../../components/DownloadButton'
import PaperTable from '../../components/PaperTable'
import { ConfirmDialog, DeleteDialog, FormDialog } from '../../components/dialogs'
import { BackLink, Button, LoadState, RowActions, inputClass } from '../../components/ui'
import { FormStatus, formDates } from '../../exams'
import { inDepartment } from '../../semesters'
import { useLoad } from '../../useLoad'

const TIME_FIELDS = [
  { name: 'date', label: 'Date', type: 'date' },
  { name: 'starts_at', label: 'Starts at', type: 'time' },
  { name: 'ends_at', label: 'Ends at', type: 'time' },
]

/** One exam: its timetable, the forms of the students and the hall tickets */
export default function ExamDetail() {
  const { examId } = useParams()
  const { data, error, reload } = useLoad(
    useCallback(
      async () => {
        const [detail, subjects] = await Promise.all([api.exams.get(examId), api.subjects.list()])
        return { ...detail, subjects }
      },
      [examId],
    ),
  )
  // The open dialog: { kind, ...what it is about }
  const [dialog, setDialog] = useState(null)
  const [filter, setFilter] = useState('')
  // The list of exams links here with its department already chosen.
  const [params] = useSearchParams()
  const [department, setDepartment] = useState(params.get('department') ?? '')

  const close = () => setDialog(null)
  const finish = () => {
    close()
    reload()
  }

  if (!data) {
    return (
      <>
        <BackLink to="/admin/exams">All exams</BackLink>
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      </>
    )
  }

  const { exam, papers, forms, subjects } = data
  // Releasing the hall tickets is for all departments, so it needs all the forms.
  const allWaiting = forms.filter(({ status }) => status === 'submitted').length
  const papersHere = papers.filter(({ subject }) => inDepartment(department, subject.course))
  const formsHere = forms.filter(({ student }) => inDepartment(department, student.course))
  const waiting = formsHere.filter(({ status }) => status === 'submitted').length
  const shown = filter ? formsHere.filter(({ status }) => status === filter) : formsHere
  const taken = new Set(papers.map(({ subject }) => subject.id))
  const subjectField = {
    name: 'subject_id',
    label: 'Subject',
    options: subjects
      .filter(({ id, course }) => !taken.has(id) && inDepartment(department, course))
      .map(({ id, name, course, semester_number }) => ({
        value: id,
        label: `${course.code} semester ${semester_number}: ${name}`,
      })),
  }

  return (
    <>
      <BackLink to="/admin/exams">All exams</BackLink>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">
            {exam.name}, {exam.academic_year}
          </h1>
          <p className="mt-1 text-slate-600">
            {formDates(exam)}.{' '}
            {exam.released
              ? 'Hall tickets are released.'
              : 'Hall tickets can be released after that.'}
          </p>
        </div>
        {exam.released ? (
          <Button variant="secondary" onClick={() => setDialog({ kind: 'takeBack' })}>
            Take back hall tickets
          </Button>
        ) : (
          exam.state === 'closed' &&
          papers.length > 0 && (
            <Button onClick={() => setDialog({ kind: 'release' })}>Release hall tickets</Button>
          )
        )}
      </div>

      <div className="mt-6">
        <DepartmentFilter value={department} onChange={setDepartment} />
      </div>

      <div className="mt-8 mb-3 flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Exam timetable</h2>
        {!exam.released && (
          <Button
            variant="secondary"
            className="text-sm"
            onClick={() =>
              setDialog({
                kind: 'paper',
                paper: { subject_id: '', date: '', starts_at: '10:00', ends_at: '13:00' },
              })
            }
          >
            Add paper
          </Button>
        )}
      </div>
      {papersHere.length === 0 ? (
        <p className="text-slate-600">
          No papers {papers.length > 0 && 'of this department '}yet. Add every subject before
          students send their forms.
        </p>
      ) : (
        <PaperTable
          papers={papersHere}
          actions={
            exam.released
              ? undefined
              : (paper) => (
                  <RowActions
                    name={paper.subject.name}
                    onEdit={() =>
                      setDialog({
                        kind: 'paper',
                        paper: {
                          ...paper,
                          starts_at: paper.starts_at.slice(0, 5),
                          ends_at: paper.ends_at.slice(0, 5),
                        },
                      })
                    }
                    onDelete={() => setDialog({ kind: 'deletePaper', paper })}
                  />
                )
          }
        />
      )}

      <div className="mt-8 mb-3 flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-lg font-semibold">Exam forms</h2>
        {formsHere.length > 0 && (
          <label className="text-sm font-medium">
            Show
            <select
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
              className={inputClass}
            >
              <option value="">All ({formsHere.length})</option>
              <option value="submitted">Waiting for approval ({waiting})</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </label>
        )}
      </div>
      {shown.length === 0 ? (
        <p className="text-slate-600">
          {formsHere.length === 0 ? 'No student has sent the form yet.' : 'No forms here.'}
        </p>
      ) : (
        <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
          {shown.map((form) => (
            <FormRow
              key={form.id}
              form={form}
              released={exam.released}
              onApprove={() => setDialog({ kind: 'approve', form })}
              onReject={() => setDialog({ kind: 'reject', form })}
            />
          ))}
        </ul>
      )}

      {dialog?.kind === 'paper' && (
        <FormDialog
          title={dialog.paper.id ? `Move ${dialog.paper.subject.name}` : 'Add paper'}
          fields={dialog.paper.id ? TIME_FIELDS : [subjectField, ...TIME_FIELDS]}
          initial={dialog.paper}
          onSave={({ id, subject_id, date, starts_at, ends_at }) =>
            id
              ? api.exams.movePaper(id, { date, starts_at, ends_at })
              : api.exams.addPaper(examId, {
                  subject_id: Number(subject_id),
                  date,
                  starts_at,
                  ends_at,
                })
          }
          onDone={finish}
          onClose={close}
        />
      )}
      {dialog?.kind === 'deletePaper' && (
        <DeleteDialog
          name={`the ${dialog.paper.subject.name} paper`}
          onDelete={() => api.exams.removePaper(dialog.paper.id)}
          onDone={finish}
          onClose={close}
        />
      )}
      {dialog?.kind === 'approve' && dialog.form.issues.length > 0 && (
        <FormDialog
          title={`Approve ${dialog.form.student.user.full_name} anyway?`}
          saveLabel="Approve"
          fields={[
            { name: 'reason', label: 'Reason for the exemption', minLength: 3, maxLength: 200 },
          ]}
          initial={{ reason: '' }}
          onSave={({ reason }) => api.exams.approve(dialog.form.id, reason)}
          onDone={finish}
          onClose={close}
        >
          <Issues issues={dialog.form.issues} />
        </FormDialog>
      )}
      {dialog?.kind === 'approve' && dialog.form.issues.length === 0 && (
        <ConfirmDialog
          title={`Approve ${dialog.form.student.user.full_name}?`}
          confirmLabel="Approve"
          onConfirm={() => api.exams.approve(dialog.form.id)}
          onDone={finish}
          onClose={close}
        >
          The student cannot change the form after this.
        </ConfirmDialog>
      )}
      {dialog?.kind === 'reject' && (
        <FormDialog
          title={`Reject ${dialog.form.student.user.full_name}'s form`}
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
          onSave={(values) => api.exams.reject(dialog.form.id, values)}
          onDone={finish}
          onClose={close}
        />
      )}
      {dialog?.kind === 'release' && (
        <ConfirmDialog
          title="Release hall tickets?"
          confirmLabel="Release"
          onConfirm={() => api.exams.release(examId)}
          onDone={finish}
          onClose={close}
        >
          Students with an approved form can then download them, and the timetable cannot be
          changed.
          {allWaiting > 0 && ` Forms still waiting for approval: ${allWaiting}.`}
        </ConfirmDialog>
      )}
      {dialog?.kind === 'takeBack' && (
        <ConfirmDialog
          title="Take back hall tickets?"
          confirmLabel="Take back"
          onConfirm={() => api.exams.takeBack(examId)}
          onDone={finish}
          onClose={close}
        >
          Downloads stop and you can change the timetable. Tickets that students already
          downloaded stay with them, so tell them about any change.
        </ConfirmDialog>
      )}
    </>
  )
}

function Issues({ issues }) {
  return (
    <ul className="mt-2 list-disc pl-5 text-sm text-red-800">
      {issues.map((issue) => (
        <li key={issue}>{issue}</li>
      ))}
    </ul>
  )
}

function FormRow({ form, released, onApprove, onReject }) {
  const { student, subjects, backlogs, issues, status } = form
  const name = student.user.full_name

  return (
    <li className="flex flex-wrap items-start gap-x-6 gap-y-3 p-4">
      <div className="w-full min-w-0 sm:w-auto sm:flex-1">
        <h3 className="font-medium break-words">{name}</h3>
        <p className="text-sm text-slate-600">
          {student.roll_number}, {student.course.code} semester {student.semester_number}, section{' '}
          {student.section}
        </p>
        {subjects.length > 0 && <p className="mt-1 text-sm">Regular: {subjects.join(', ')}</p>}
        {backlogs.length > 0 && <p className="mt-1 text-sm">Backlog: {backlogs.join(', ')}</p>}
        {issues.length > 0 && <Issues issues={issues} />}
      </div>
      <div className="w-full text-sm sm:w-52">
        <FormStatus status={status} />
        {form.reject_reason && <p className="mt-1 break-words">Reason: {form.reject_reason}</p>}
        {form.exemption_reason && (
          <p className="mt-1 break-words">Exemption: {form.exemption_reason}</p>
        )}
      </div>
      <div className="flex gap-4 text-sm font-medium sm:w-32 sm:justify-end">
        {status === 'approved' && released ? (
          <DownloadButton
            name={`hall ticket of ${name}`}
            onDownload={() => api.exams.downloadTicket(form)}
          />
        ) : (
          <>
            {status !== 'approved' && (
              <button
                onClick={onApprove}
                aria-label={`Approve ${name}`}
                className="text-teal-800 hover:underline"
              >
                Approve
              </button>
            )}
            {status !== 'rejected' && (
              <button
                onClick={onReject}
                aria-label={`Reject ${name}`}
                className="text-red-700 hover:underline"
              >
                Reject
              </button>
            )}
          </>
        )}
      </div>
    </li>
  )
}
