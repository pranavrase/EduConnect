import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api } from '../../api'
import { DeleteDialog, FormDialog, codeField, nameField } from '../../components/dialogs'
import { Button, LoadState, RowActions, Table } from '../../components/ui'
import { SCHEMES } from '../../marks'
import { useLoad } from '../../useLoad'

const FIELDS = [
  nameField,
  codeField,
  { name: 'credits', label: 'Credits', type: 'number', min: 0, max: 20, step: 0.5 },
  {
    name: 'scheme',
    label: 'Marks system',
    options: Object.entries(SCHEMES).map(([value, label]) => ({ value, label })),
  },
  {
    name: 'minor',
    label: 'Minor (leave empty if it is not a minor subject)',
    required: false,
    minLength: 2,
    maxLength: 80,
  },
]

function save({ id, semester_id, name, code, credits, scheme, minor }) {
  const body = { semester_id, name, code, credits: Number(credits), scheme, minor: minor?.trim() || null }
  return id ? api.subjects.update(id, body) : api.subjects.create(body)
}

/** The credits one student takes: every subject, but only one of the minors. */
function totalCredits(subjects) {
  const minors = subjects.filter((subject) => subject.minor)
  const common = subjects
    .filter((subject) => !subject.minor)
    .reduce((sum, subject) => sum + subject.credits, 0)
  return common + Math.max(0, ...minors.map((subject) => subject.credits))
}

function SubjectTable({ subjects, onEdit, onDelete }) {
  return (
    <Table
      columns={[
        { label: 'Code', className: 'w-32' },
        { label: 'Subject' },
        { label: 'Credits', className: 'w-24 text-right' },
      ]}
    >
      {subjects.map((subject) => (
        <tr key={subject.id}>
          <td className="whitespace-nowrap">{subject.code}</td>
          <td>
            {subject.name}
            <div className="text-sm text-slate-600">
              {subject.minor && `${subject.minor} · `}
              {SCHEMES[subject.scheme]}
            </div>
          </td>
          <td className="text-right tabular-nums">{subject.credits}</td>
          <td className="w-36">
            <RowActions
              name={subject.name}
              onEdit={() => onEdit({ ...subject, minor: subject.minor ?? '' })}
              onDelete={() => onDelete(subject)}
            />
          </td>
        </tr>
      ))}
    </Table>
  )
}

export default function CourseDetail() {
  const { courseId } = useParams()
  const { data: course, error, reload } = useLoad(
    useCallback(() => api.courses.get(courseId), [courseId]),
  )
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  return (
    <>
      <Link to="/admin/courses" className="text-sm font-medium text-teal-800 hover:underline">
        All courses
      </Link>

      {!course ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <h1 className="mt-2 text-2xl font-semibold">{course.name}</h1>
          <p className="mt-1 text-slate-600">
            {course.code}, {course.department.name}
          </p>

          {course.semesters.map((semester) => {
            const minors = semester.subjects.filter((subject) => subject.minor)
            const credits = totalCredits(semester.subjects)
            return (
              <section key={semester.id} className="mt-8">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <h2 className="text-lg font-semibold">
                    Semester {semester.number}
                    {credits > 0 && (
                      <span className="ml-3 text-sm font-normal text-slate-600">
                        {credits} credits
                      </span>
                    )}
                  </h2>
                  <Button
                    variant="secondary"
                    className="text-sm"
                    aria-label={`Add subject to semester ${semester.number}`}
                    onClick={() =>
                      setEditing({
                        semester_id: semester.id,
                        name: '',
                        code: '',
                        credits: '',
                        // Most often the same as the subject before it
                        scheme:
                          semester.subjects.findLast((subject) => !subject.minor)?.scheme ??
                          'standard',
                        minor: '',
                      })
                    }
                  >
                    Add subject
                  </Button>
                </div>
                {semester.subjects.length === 0 ? (
                  <p className="text-slate-600">No subjects yet.</p>
                ) : (
                  <SubjectTable
                    subjects={semester.subjects.filter((subject) => !subject.minor)}
                    onEdit={setEditing}
                    onDelete={setDeleting}
                  />
                )}
                {minors.length > 0 && (
                  <>
                    <h3 className="mt-5 mb-2 font-medium">Minor: each student takes one</h3>
                    <SubjectTable subjects={minors} onEdit={setEditing} onDelete={setDeleting} />
                  </>
                )}
              </section>
            )
          })}
        </>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit subject' : 'Add subject'}
          fields={FIELDS}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.name}
          onDelete={() => api.subjects.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
