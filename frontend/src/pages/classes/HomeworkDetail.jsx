import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { api } from '../../api'
import { useAuth } from '../../auth'
import DownloadButton from '../../components/DownloadButton'
import HomeworkForm from '../../components/HomeworkForm'
import { ConfirmDialog, DeleteDialog, FormDialog } from '../../components/dialogs'
import { BackLink, Button, LoadState } from '../../components/ui'
import { formatDate } from '../../dates'
import { Instructions, WorkStatus, className, dueText } from '../../homework'
import { fileSize } from '../../text'
import { useLoad } from '../../useLoad'

/** One assignment with every student's work. Its teacher can mark it here. */
export default function HomeworkDetail() {
  const { user } = useAuth()
  const { homeworkId } = useParams()
  const navigate = useNavigate()
  const { data, error, reload } = useLoad(
    useCallback(() => api.homework.get(homeworkId), [homeworkId]),
  )
  const [dialog, setDialog] = useState(null) // { kind, student }
  const list = `/${user.role}/assignments`

  const close = () => setDialog(null)
  const finish = () => {
    close()
    reload()
  }

  if (!data) {
    return (
      <>
        <BackLink to={list}>All assignments</BackLink>
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      </>
    )
  }

  const { homework, students } = data
  const { title, max_marks, can_change } = homework

  return (
    <>
      <BackLink to={list}>All assignments</BackLink>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold break-words">{title}</h1>
          <p className="mt-1 text-slate-600">
            {className(homework.assignment)}. {dueText(homework)}, {max_marks} marks.{' '}
            {homework.allow_late ? 'Late work is accepted.' : 'Late work is not accepted.'}
          </p>
        </div>
        {can_change && (
          <div className="flex gap-3">
            <Button variant="secondary" onClick={() => setDialog({ kind: 'edit' })}>
              Edit
            </Button>
            {homework.submitted === 0 && (
              <Button variant="danger" onClick={() => setDialog({ kind: 'delete' })}>
                Delete
              </Button>
            )}
          </div>
        )}
      </div>
      <Instructions>{homework.instructions}</Instructions>

      <h2 className="mt-8 mb-3 text-lg font-semibold">
        Submitted: {homework.submitted} of {students.length}
        {homework.to_mark > 0 && `, ${homework.to_mark} to mark`}
      </h2>
      {students.length === 0 ? (
        <p className="text-slate-600">No students are enrolled in this class yet.</p>
      ) : (
        <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
          {students.map((student) => (
            <StudentRow
              key={student.enrollment_id}
              student={student}
              homework={homework}
              onMark={() => setDialog({ kind: 'mark', student })}
              onClear={() => setDialog({ kind: 'clear', student })}
            />
          ))}
        </ul>
      )}

      {dialog?.kind === 'edit' && (
        <HomeworkForm homework={homework} onDone={finish} onClose={close} />
      )}
      {dialog?.kind === 'delete' && (
        <DeleteDialog
          name={`"${title}"`}
          onDelete={() => api.homework.remove(homework.id)}
          onDone={() => navigate(list)}
          onClose={close}
        />
      )}
      {dialog?.kind === 'mark' && (
        <FormDialog
          title={`Marks for ${dialog.student.full_name}`}
          fields={[
            {
              name: 'score',
              label: `Marks (out of ${max_marks})`,
              type: 'number',
              min: 0,
              max: max_marks,
              step: 0.5,
            },
            {
              name: 'feedback',
              label: 'Feedback (optional)',
              rows: 4,
              maxLength: 1000,
              required: false,
            },
          ]}
          initial={{
            score: dialog.student.submission.score ?? '',
            feedback: dialog.student.submission.feedback ?? '',
          }}
          onSave={({ score, feedback }) =>
            api.homework.mark(dialog.student.submission, Number(score), feedback)
          }
          onDone={finish}
          onClose={close}
        >
          <p className="mt-2 text-slate-600">The student sees these at once.</p>
        </FormDialog>
      )}
      {dialog?.kind === 'clear' && (
        <ConfirmDialog
          title={`Take back the marks of ${dialog.student.full_name}?`}
          confirmLabel="Take back"
          variant="danger"
          onConfirm={() => api.homework.mark(dialog.student.submission, null, null)}
          onDone={finish}
          onClose={close}
        >
          The marks and feedback are deleted.
          {!homework.is_over && ' The student can then replace the file until the due date.'}
        </ConfirmDialog>
      )}
    </>
  )
}

function StudentRow({ student, homework, onMark, onClear }) {
  const { full_name, roll_number, submission } = student
  const isMarked = submission?.score != null

  return (
    <li className="flex flex-wrap items-start gap-x-6 gap-y-2 p-4">
      <div className="w-full min-w-0 sm:w-auto sm:flex-1">
        <h3 className="font-medium break-words">{full_name}</h3>
        <p className="text-sm text-slate-600">{roll_number}</p>
        {submission?.feedback && (
          <p className="mt-1 text-sm break-words whitespace-pre-line">{submission.feedback}</p>
        )}
      </div>
      <div className="w-full text-sm sm:w-52">
        <WorkStatus submission={submission} homework={homework} />
        {submission && (
          <p className="mt-1 text-slate-600">
            {formatDate(submission.submitted_at)}
            {isMarked && submission.is_late && ', late'}, {fileSize(submission.size)}
          </p>
        )}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm font-medium empty:hidden sm:w-56 sm:justify-end sm:empty:block">
        {submission && (
          <DownloadButton
            name={`work of ${full_name}`}
            onDownload={() =>
              api.homework.downloadSubmission(submission, `${roll_number} ${homework.title}`)
            }
          />
        )}
        {submission && homework.can_change && (
          <button
            onClick={onMark}
            aria-label={`${isMarked ? 'Change marks' : 'Give marks'}: ${full_name}`}
            className="text-teal-800 hover:underline"
          >
            {isMarked ? 'Change marks' : 'Give marks'}
          </button>
        )}
        {isMarked && homework.can_change && (
          <button
            onClick={onClear}
            aria-label={`Take back marks: ${full_name}`}
            className="text-red-700 hover:underline"
          >
            Take back
          </button>
        )}
      </div>
    </li>
  )
}
