import { useCallback, useState } from 'react'
import { useParams } from 'react-router'
import { api } from '../../api'
import { useAuth } from '../../auth'
import { ConfirmDialog, FormDialog } from '../../components/dialogs'
import { BackLink, Button, LoadState, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

const ABSENT = 'AB'

/** What is saved, as text: { "enrollmentId:component": "12.5" | "AB" }. Empty cells are left out. */
const savedCells = (students) =>
  Object.fromEntries(
    students.flatMap(({ enrollment_id, marks }) =>
      marks.map(({ key, score, absent }) => [
        `${enrollment_id}:${key}`,
        absent ? ABSENT : String(score),
      ]),
    ),
  )

const clean = (text = '') => text.trim().toUpperCase()

const isValid = (text, maximum) =>
  text === '' ||
  text === ABSENT ||
  (/^\d+(\.[05]0*)?$/.test(text) && Number(text) <= maximum)

/** "8.0" and "8" are the same mark. */
const isSame = (a, b) => a === b || (a !== '' && b !== '' && Number(a) === Number(b))

export default function Marks() {
  const { user } = useAuth()
  const { classId } = useParams()
  const { data, error, reload } = useLoad(
    useCallback(() => api.marks.forClass(classId), [classId]),
  )

  return (
    <>
      <BackLink to={`/${user.role}/classes/${classId}`}>Class details</BackLink>
      {!data ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <h1 className="mt-2 text-2xl font-semibold">{data.assignment.subject.name}: marks</h1>
          <p className="mt-1 mb-6 text-slate-600">
            {data.assignment.course.code}, semester {data.assignment.semester_number}, section{' '}
            {data.assignment.section}, {data.assignment.academic_year}
          </p>
          {data.students.length === 0 ? (
            <p className="text-slate-600">No students are enrolled in this class yet.</p>
          ) : (
            <MarksSheet data={data} isAdmin={user.role === 'admin'} reload={reload} />
          )}
        </>
      )}
    </>
  )
}

function MarksSheet({ data, isAdmin, reload }) {
  const { assignment, components, students, maximum, pass_marks, relative_from, statistics } = data
  const published = assignment.results_published
  const saved = savedCells(students)
  const [edits, setEdits] = useState({}) // only the cells that were typed in
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [official, setOfficial] = useState(null) // { action: 'enter' or 'remove', student }
  const canSetOfficial = isAdmin && !published

  const changed = Object.keys(edits).filter(
    (key) => !isSame(clean(edits[key]), saved[key] ?? ''),
  )
  const maximumOf = Object.fromEntries(components.map((c) => [c.key, c.maximum]))
  const hasInvalid = changed.some(
    (key) => !isValid(clean(edits[key]), maximumOf[key.split(':')[1]]),
  )
  const isComplete = students.every((student) => student.result)

  async function handleSave(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    if (hasInvalid) {
      setError('Correct the marks shown in red first. Use whole or half marks, or AB for absent.')
      return
    }
    setBusy(true)
    try {
      await api.marks.save(
        assignment.id,
        changed.map((key) => {
          const [enrollmentId, component] = key.split(':')
          const text = clean(edits[key])
          return {
            enrollment_id: Number(enrollmentId),
            component,
            absent: text === ABSENT,
            score: text === '' || text === ABSENT ? null : Number(text),
          }
        }),
      )
      setEdits(Object.fromEntries(changed.map((key) => [key, clean(edits[key])])))
      setMessage('Marks saved.')
      reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function finishOfficial() {
    setOfficial(null)
    setMessage('')
    reload()
  }

  return (
    <>
      <form onSubmit={handleSave}>
        <p className="mb-4">
          {published
            ? 'These results are published. Students can see them, and the marks are locked.'
            : `Type AB for an absent student. A student passes with ${pass_marks} of ${maximum} overall.`}
        </p>
        {relative_from && (
          <p className="mb-4 text-sm text-slate-600">
            {statistics
              ? `Grades depend on the class: the average is ${statistics.mean} and the standard deviation ${statistics.deviation}.`
              : `Grades use fixed limits, because fewer than ${relative_from} students have all marks. In a larger class they depend on the class average.`}
          </p>
        )}
        <Table
          actions={false}
          columns={[
            { label: 'Student' },
            ...components.map((c) => ({ label: `${c.label} (${c.maximum})` })),
            { label: 'Total', className: 'text-right' },
            { label: 'Grade' },
            ...(canSetOfficial ? [{ label: 'Official result' }] : []),
          ]}
        >
          {students.map(({ enrollment_id, roll_number, full_name, result }) => (
            <tr key={enrollment_id}>
              <td>
                {full_name}
                <div className="text-sm text-slate-600">{roll_number}</div>
              </td>
              {result?.official ? (
                <td colSpan={components.length} className="text-slate-600">
                  Official result, declared outside EduConnect
                </td>
              ) : (
                components.map((component) => {
                  const key = `${enrollment_id}:${component.key}`
                  const text = edits[key] ?? saved[key] ?? ''
                  if (published) return <td key={key}>{text}</td>
                  const valid = isValid(clean(text), component.maximum)
                  return (
                    <td key={key}>
                      <input
                        value={text}
                        onChange={(event) => setEdits({ ...edits, [key]: event.target.value })}
                        aria-label={`${component.label}, ${full_name}, out of ${component.maximum}`}
                        aria-invalid={!valid}
                        maxLength={5}
                        autoComplete="off"
                        className={`w-18 rounded-md border bg-white px-2 py-1.5 tabular-nums focus:outline-2 ${
                          valid
                            ? 'border-slate-400 focus:outline-teal-700'
                            : 'border-red-700 text-red-700 focus:outline-red-700'
                        }`}
                      />
                    </td>
                  )
                })
              )}
              <td className="text-right tabular-nums">{result?.total}</td>
              <td className={result && !result.passed ? 'font-medium text-red-700' : ''}>
                {result && `${result.grade}${result.passed ? '' : ' (fail)'}`}
              </td>
              {canSetOfficial && (
                <td className="text-sm font-medium whitespace-nowrap">
                  <button
                    type="button"
                    disabled={changed.length > 0}
                    onClick={() => setOfficial({ action: 'enter', enrollment_id, full_name, result })}
                    aria-label={`${result?.official ? 'Change' : 'Enter'} official result of ${full_name}`}
                    className="text-teal-800 hover:underline disabled:opacity-60"
                  >
                    {result?.official ? 'Change' : 'Enter'}
                  </button>
                  {result?.official && (
                    <button
                      type="button"
                      disabled={changed.length > 0}
                      onClick={() => setOfficial({ action: 'remove', enrollment_id, full_name })}
                      aria-label={`Remove official result of ${full_name}`}
                      className="ml-4 text-red-700 hover:underline disabled:opacity-60"
                    >
                      Remove
                    </button>
                  )}
                </td>
              )}
            </tr>
          ))}
        </Table>

        {error && (
          <p role="alert" className="mt-4 text-red-700">
            {error}
          </p>
        )}
        <p role="status" className={message ? 'mt-4' : ''}>
          {changed.length === 0 && message}
        </p>

        <div className="mt-6 flex flex-wrap items-center gap-3">
          {!published && (
            <>
              <Button type="submit" disabled={busy || changed.length === 0}>
                {busy ? 'Saving…' : 'Save marks'}
              </Button>
              <Button
                variant="secondary"
                disabled={!isComplete || changed.length > 0}
                onClick={() => setConfirming(true)}
              >
                Publish results
              </Button>
              <span className="text-sm text-slate-600">
                {changed.length > 0
                  ? 'You have unsaved marks.'
                  : !isComplete && 'You can publish once every student has all marks.'}
              </span>
            </>
          )}
          {published &&
            (isAdmin ? (
              <Button variant="secondary" onClick={() => setConfirming(true)}>
                Unpublish results
              </Button>
            ) : (
              <p className="text-sm text-slate-600">
                To correct a mark, ask the admin to unpublish the results.
              </p>
            ))}
        </div>

        {confirming && (
          <ConfirmDialog
            title={published ? 'Unpublish these results?' : 'Publish these results?'}
            confirmLabel={published ? 'Unpublish' : 'Publish'}
            onConfirm={() =>
              published ? api.marks.unpublish(assignment.id) : api.marks.publish(assignment.id)
            }
            onDone={() => {
              setConfirming(false)
              setMessage('')
              setEdits({})
              reload()
            }}
            onClose={() => setConfirming(false)}
          >
            {published
              ? 'Students will no longer see them, and the marks can be changed again.'
              : 'All students of this class will see their marks. After that, only the admin can unpublish them for a correction.'}
          </ConfirmDialog>
        )}
      </form>
      {official?.action === 'enter' && (
        <FormDialog
          title={`Official result: ${official.full_name}`}
          fields={[
            {
              name: 'total',
              label: `Total (out of ${maximum})`,
              type: 'number',
              min: 0,
              max: maximum,
              step: 0.5,
            },
            {
              name: 'grade',
              label: 'Grade',
              options: data.grades.map((grade) => ({ value: grade, label: grade })),
            },
          ]}
          initial={{
            total: official.result?.official ? official.result.total : '',
            grade: official.result?.official ? official.result.grade : '',
          }}
          onSave={({ total, grade }) =>
            api.marks.setOfficial(official.enrollment_id, { total: Number(total), grade })
          }
          onDone={finishOfficial}
          onClose={() => setOfficial(null)}
        >
          <p className="mt-2 text-slate-600">
            For a result that was declared outside EduConnect. It is shown in place of the marks.
          </p>
        </FormDialog>
      )}
      {official?.action === 'remove' && (
        <ConfirmDialog
          title={`Remove the official result of ${official.full_name}?`}
          confirmLabel="Remove"
          variant="danger"
          onConfirm={() => api.marks.removeOfficial(official.enrollment_id)}
          onDone={finishOfficial}
          onClose={() => setOfficial(null)}
        >
          The result is then worked out from the marks again.
        </ConfirmDialog>
      )}
    </>
  )
}
