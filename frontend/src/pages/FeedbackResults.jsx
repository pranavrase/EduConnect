import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import DepartmentFilter from '../components/DepartmentFilter'
import { BarList } from '../components/charts'
import { DeleteDialog, FormDialog, academicYearField } from '../components/dialogs'
import { Button, LoadState, PageHeader, inputClass } from '../components/ui'
import { currentAcademicYear, formatDate, today } from '../dates'
import { className } from '../homework'
import { inDepartment } from '../semesters'
import { plural } from '../text'
import { useLoad } from '../useLoad'

const roundName = ({ academic_year, odd_semesters }) =>
  `${academic_year}, ${odd_semesters ? 'odd' : 'even'} semesters`

const STATUS_TEXT = {
  planned: ({ opens_on }) => `Opens on ${formatDate(opens_on)}.`,
  open: ({ closes_on }) =>
    `Open until ${formatDate(closes_on)}. The results are shown after that day.`,
  closed: ({ closes_on }) => `Closed on ${formatDate(closes_on)}.`,
}

const dateFields = [
  { name: 'opens_on', label: 'First day', type: 'date' },
  { name: 'closes_on', label: 'Last day', type: 'date', min: today() },
]

/** Feedback results for teachers, HODs and the admin, who also opens the rounds */
export default function FeedbackResults() {
  const isAdmin = useAuth().user.role === 'admin'
  const { data: rounds, error, reload } = useLoad(api.feedback.rounds)
  const [chosen, setChosen] = useState(null)
  const [department, setDepartment] = useState('')
  const [dialog, setDialog] = useState(null) // "create", "edit" or "delete"

  // At first the newest round that has results, or else the newest one
  const round =
    rounds?.find(({ id }) => id === chosen) ??
    rounds?.find(({ status }) => status === 'closed') ??
    rounds?.[0]

  function finish() {
    setDialog(null)
    reload()
  }

  return (
    <>
      <PageHeader title="Teacher feedback">
        {isAdmin && rounds && <Button onClick={() => setDialog('create')}>New round</Button>}
      </PageHeader>

      {!rounds ? (
        <LoadState error={error} />
      ) : !round ? (
        <p className="text-slate-600">There has been no feedback round yet.</p>
      ) : (
        <>
          <div className="flex flex-wrap gap-4">
            <label className="block w-full text-sm font-medium sm:w-80">
              Round
              <select
                value={round.id}
                onChange={(event) => setChosen(Number(event.target.value))}
                className={inputClass}
              >
                {rounds.map((option) => (
                  <option key={option.id} value={option.id}>
                    {roundName(option)}
                  </option>
                ))}
              </select>
            </label>
            {isAdmin && <DepartmentFilter value={department} onChange={setDepartment} />}
          </div>
          <div className="mt-2 mb-6 flex flex-wrap items-center gap-x-4 gap-y-1">
            <p className="text-slate-600">{STATUS_TEXT[round.status](round)}</p>
            {isAdmin && round.status !== 'closed' && (
              <>
                <button
                  onClick={() => setDialog('edit')}
                  className="text-sm font-medium text-teal-800 hover:underline"
                >
                  Change dates
                </button>
                <button
                  onClick={() => setDialog('delete')}
                  className="text-sm font-medium text-red-700 hover:underline"
                >
                  Delete round
                </button>
              </>
            )}
          </div>
          <Results key={round.id} round={round} department={department} />
        </>
      )}

      {dialog === 'create' && (
        <FormDialog
          title="New feedback round"
          saveLabel="Create round"
          fields={[
            academicYearField,
            {
              name: 'semesters',
              label: 'Semesters',
              options: [
                { value: 'odd', label: 'Odd (1, 3, 5…)' },
                { value: 'even', label: 'Even (2, 4, 6…)' },
              ],
            },
            ...dateFields,
          ]}
          initial={{
            academic_year: currentAcademicYear(),
            semesters: '',
            opens_on: today(),
            closes_on: '',
          }}
          onSave={async ({ semesters, ...values }) => {
            const created = await api.feedback.create({
              ...values,
              odd_semesters: semesters === 'odd',
            })
            setChosen(created.id)
          }}
          onDone={finish}
          onClose={() => setDialog(null)}
        >
          <p className="mt-2 text-slate-600">
            Students can rate every class of these semesters once. After the last day the round
            cannot be opened again.
          </p>
        </FormDialog>
      )}
      {dialog === 'edit' && (
        <FormDialog
          title="Change dates"
          fields={dateFields}
          initial={{ opens_on: round.opens_on, closes_on: round.closes_on }}
          onSave={(values) => api.feedback.update(round.id, values)}
          onDone={finish}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === 'delete' && (
        <DeleteDialog
          name="this feedback round"
          note="This works only while no student has answered."
          onDelete={() => api.feedback.remove(round.id)}
          onDone={finish}
          onClose={() => setDialog(null)}
        />
      )}
    </>
  )
}

function Results({ round, department }) {
  const { id, status } = round
  const { data, error } = useLoad(useCallback(() => api.feedback.results(id), [id]))

  if (!data) return <LoadState error={error} />
  if (data.classes.length === 0) {
    return <p className="text-slate-600">You have no classes in this round.</p>
  }
  const shown = data.classes.filter(({ assignment }) =>
    inDepartment(department, assignment.course),
  )
  if (shown.length === 0) {
    return <p className="text-slate-600">This department has no classes in this round.</p>
  }
  return (
    <ul className="grid items-start gap-6 lg:grid-cols-2">
      {shown.map(({ assignment, responses, averages, overall, comments }) => (
        <li key={assignment.id} className="rounded-md border border-slate-200 bg-white p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <h2 className="font-semibold break-words">{className(assignment)}</h2>
              <p className="text-sm text-slate-600">
                {assignment.teacher.full_name}, {responses} of{' '}
                {plural(assignment.student_count, 'student')} answered
              </p>
            </div>
            {overall !== null && (
              <p className="shrink-0 text-right">
                <span className="text-2xl font-semibold tabular-nums">{overall.toFixed(1)}</span>
                <span className="text-sm text-slate-600"> of 5</span>
              </p>
            )}
          </div>
          {averages.length > 0 ? (
            <div className="mt-4">
              <BarList
                max={5}
                items={averages.map(({ key, text, average }) => ({
                  key,
                  name: text,
                  value: average,
                  text: average.toFixed(1),
                }))}
              />
            </div>
          ) : (
            status === 'closed' && (
              <p className="mt-3 text-slate-600">
                Not shown, because fewer than {data.min_responses} students answered and they could
                be recognised.
              </p>
            )
          )}
          {comments.length > 0 && (
            <>
              <h3 className="mt-5 text-sm font-medium text-slate-600">Comments</h3>
              <ul className="mt-1 divide-y divide-slate-200">
                {comments.map((comment, index) => (
                  <li key={index} className="py-2 break-words whitespace-pre-line">
                    {comment}
                  </li>
                ))}
              </ul>
            </>
          )}
        </li>
      ))}
    </ul>
  )
}
