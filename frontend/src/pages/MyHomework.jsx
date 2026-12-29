import { useCallback, useState } from 'react'
import { api } from '../api'
import DownloadButton from '../components/DownloadButton'
import Pager from '../components/Pager'
import SemesterFilter from '../components/SemesterFilter'
import { FormDialog } from '../components/dialogs'
import { Button, LoadState, PageHeader } from '../components/ui'
import { formatDate } from '../dates'
import { MAX_MEGABYTES, checkSize } from '../files'
import { Instructions, WorkStatus, className, dueText } from '../homework'
import { fileSize } from '../text'
import { useLoad } from '../useLoad'

/** The student's assignments */
export default function MyHomework() {
  const [page, setPage] = useState(1)
  const [choice, setChoice] = useState('')
  const { data, error, reload } = useLoad(useCallback(() => api.homework.list(page, choice), [page, choice]))
  const [submitting, setSubmitting] = useState(null)

  return (
    <>
      <PageHeader title="Assignments" />
      {data && (
        <div className="mb-4">
          <SemesterFilter
            semesters={data.semesters}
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
        <p className="text-slate-600">No assignments yet.</p>
      ) : (
        <>
          <ul className="space-y-4">
            {data.items.map((homework) => (
              <HomeworkCard
                key={homework.id}
                homework={homework}
                onSubmit={() => setSubmitting(homework)}
              />
            ))}
          </ul>
          <Pager
            page={page}
            total={data.total}
            pageSize={data.page_size}
            noun="assignment"
            onPage={setPage}
          />
        </>
      )}

      {submitting && (
        <FormDialog
          title={submitting.submission ? 'Replace your file' : 'Submit your work'}
          saveLabel="Submit"
          fields={[
            {
              name: 'file',
              label: `PDF file (up to ${MAX_MEGABYTES} MB)`,
              type: 'file',
              accept: 'application/pdf,.pdf',
            },
          ]}
          initial={{ file: null }}
          onSave={async ({ file }) => {
            checkSize(file)
            await api.homework.submit(submitting.id, file)
          }}
          onDone={() => {
            setSubmitting(null)
            reload()
          }}
          onClose={() => setSubmitting(null)}
        >
          <p className="mt-2 text-slate-600">
            {submitting.is_over
              ? 'This will be marked as late, and you can submit only once.'
              : submitting.submission
                ? 'The new file takes the place of the old one.'
                : 'You can replace the file until the due date, unless it is marked before.'}
          </p>
        </FormDialog>
      )}
    </>
  )
}

function HomeworkCard({ homework, onSubmit }) {
  const { title, instructions, assignment, submission, max_marks, can_submit } = homework
  return (
    <li className="rounded-md border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <h2 className="font-semibold break-words">{title}</h2>
          <p className="text-sm text-slate-600">
            {className(assignment)}, {assignment.teacher.full_name}
          </p>
          <p className="text-sm text-slate-600">
            {dueText(homework)}, {max_marks} marks
          </p>
        </div>
        <WorkStatus submission={submission} homework={homework} />
      </div>
      <Instructions>{instructions}</Instructions>
      {submission?.feedback && (
        <div className="mt-3 rounded-md bg-teal-50 p-3">
          <p className="text-sm font-medium text-teal-950">Feedback</p>
          <p className="break-words whitespace-pre-line">{submission.feedback}</p>
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-3">
        {can_submit && (
          <Button
            variant={submission ? 'secondary' : 'primary'}
            onClick={onSubmit}
            aria-label={`${submission ? 'Replace file' : 'Submit PDF'}: ${title}`}
          >
            {submission ? 'Replace file' : homework.is_over ? 'Submit late' : 'Submit PDF'}
          </Button>
        )}
        {submission && (
          <span className="text-sm text-slate-600">
            Your file, {fileSize(submission.size)}, sent {formatDate(submission.submitted_at)}{' '}
            <DownloadButton
              name={`your work for ${title}`}
              onDownload={() => api.homework.downloadSubmission(submission, title)}
            />
          </span>
        )}
      </div>
    </li>
  )
}
