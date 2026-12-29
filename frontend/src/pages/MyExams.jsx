import { useState } from 'react'
import { api } from '../api'
import DownloadButton from '../components/DownloadButton'
import { Button, LoadState, PageHeader } from '../components/ui'
import { formatDate } from '../dates'
import { FormStatus, formDates, formatTimes } from '../exams'
import { useLoad } from '../useLoad'

export default function MyExams() {
  const { data, error, reload } = useLoad(api.exams.mine)

  return (
    <>
      <PageHeader title="My exams" />
      {!data ? (
        <LoadState error={error} />
      ) : data.length === 0 ? (
        <p className="text-slate-600">There are no exams for you now.</p>
      ) : (
        <div className="space-y-6">
          {data.map((item) => (
            <ExamCard key={item.exam.id} item={item} onSent={reload} />
          ))}
        </div>
      )}
    </>
  )
}

function ExamCard({ item, onSent }) {
  const { exam, papers, issues, form, can_apply, can_download } = item
  const saved = papers.filter(({ backlog, chosen }) => backlog && chosen).map(({ id }) => id)
  const [backlogs, setBacklogs] = useState(saved)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const regular = papers.filter(({ backlog }) => !backlog)
  const backlog = papers.filter((paper) => paper.backlog)
  const isSent = form?.status === 'submitted'
  const changed = saved.length !== backlogs.length || saved.some((id) => !backlogs.includes(id))
  const count = regular.length + backlogs.length

  const toggle = (id) =>
    setBacklogs(backlogs.includes(id) ? backlogs.filter((b) => b !== id) : [...backlogs, id])

  async function send(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.exams.sendForm(exam.id, backlogs)
      onSent()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="rounded-md border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">
            {exam.name}, {exam.academic_year}
          </h2>
          <p className="text-sm text-slate-600">{formDates(exam)}</p>
        </div>
        {form && <FormStatus status={form.status} />}
      </div>

      {form?.reject_reason && (
        <p className="mt-3 text-red-800">
          Reason: {form.reject_reason}
          {can_apply && '. Correct this and send the form again.'}
        </p>
      )}
      {!form && exam.state === 'closed' && (
        <p className="mt-3 text-red-800">You did not send the form. Ask the college office.</p>
      )}
      {issues.length > 0 && (
        <div className="mt-4 rounded-md bg-amber-50 p-3 text-sm text-amber-950">
          <p className="font-medium">The office will look at this before approving your form:</p>
          <ul className="mt-1 list-disc pl-5">
            {issues.map((issue) => (
              <li key={issue}>{issue}</li>
            ))}
          </ul>
        </div>
      )}

      <form onSubmit={send}>
        {regular.length > 0 && (
          <PaperList title="Regular papers">
            {regular.map((paper) => (
              <Paper key={paper.id} paper={paper} />
            ))}
          </PaperList>
        )}
        {backlog.length > 0 && (
          <PaperList title={can_apply ? 'Backlog papers: choose what to write' : 'Backlog papers'}>
            {backlog.map((paper) => (
              <Paper
                key={paper.id}
                paper={paper}
                checked={can_apply ? backlogs.includes(paper.id) : undefined}
                onToggle={() => toggle(paper.id)}
              />
            ))}
          </PaperList>
        )}
        {error && (
          <p role="alert" className="mt-4 text-sm text-red-700">
            {error}
          </p>
        )}
        {can_apply && (
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={busy || count === 0 || (isSent && !changed)}>
              {isSent ? 'Send changes' : 'Send exam form'}
            </Button>
            <span className="text-sm text-slate-600">
              {isSent && !changed
                ? 'Your form is sent.'
                : `${count} ${count === 1 ? 'paper' : 'papers'}`}
            </span>
          </div>
        )}
      </form>

      {form?.status === 'approved' && (
        <div className="mt-5 border-t border-slate-200 pt-4">
          {can_download ? (
            <p>
              Hall ticket {form.number}:{' '}
              <DownloadButton
                name={`hall ticket ${form.number}`}
                onDownload={() => api.exams.downloadTicket(form)}
              />
            </p>
          ) : (
            <p className="text-slate-600">
              Your hall ticket will be here once the college releases it.
            </p>
          )}
        </div>
      )}
    </section>
  )
}

function PaperList({ title, children }) {
  return (
    <>
      <h3 className="mt-5 text-sm font-medium text-slate-600">{title}</h3>
      <ul className="mt-1 divide-y divide-slate-200">{children}</ul>
    </>
  )
}

/** One paper. With `checked` it has a checkbox. */
function Paper({ paper, checked, onToggle }) {
  const Row = checked === undefined ? 'div' : 'label'
  return (
    <li>
      <Row className="flex items-start gap-3 py-2.5">
        {checked !== undefined && (
          <input
            type="checkbox"
            checked={checked}
            onChange={onToggle}
            className="mt-1 size-4 shrink-0 accent-teal-800"
          />
        )}
        <span className="flex flex-1 flex-wrap justify-between gap-x-6">
          <span>
            <span className="font-medium">{paper.subject.name}</span>{' '}
            <span className="text-sm text-slate-600">
              {paper.subject.code}, semester {paper.subject.semester_number}
            </span>
          </span>
          <span className="text-sm tabular-nums">
            {formatDate(paper.date)}, {formatTimes(paper)}
          </span>
        </span>
      </Row>
    </li>
  )
}
