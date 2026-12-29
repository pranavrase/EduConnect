import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api } from '../../api'
import { useAuth } from '../../auth'
import { DeleteDialog, FormDialog, codeField } from '../../components/dialogs'
import { BackLink, Button, LoadState, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

/** One class and its students. The admin can also change who is enrolled. */
export default function ClassDetail() {
  const { user } = useAuth()
  const { classId } = useParams()
  const { data: item, error, reload } = useLoad(
    useCallback(() => api.classes.get(classId), [classId]),
  )
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState(null)
  const [message, setMessage] = useState('')
  const isAdmin = user.role === 'admin'

  function finish() {
    setAdding(false)
    setRemoving(null)
    setMessage('')
    reload()
  }

  async function enrollSection() {
    try {
      const { added } = await api.classes.enrollSection(classId)
      setMessage(
        added === 0
          ? `No new students to enroll in section ${item.section}.`
          : `Enrolled ${added} ${added === 1 ? 'student' : 'students'}.`,
      )
      reload()
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <>
      <BackLink to={`/${user.role}/classes`}>{isAdmin ? 'All classes' : 'My classes'}</BackLink>

      {!item ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <h1 className="mt-2 text-2xl font-semibold">{item.subject.name}</h1>
          <p className="mt-1 text-slate-600">
            {item.course.code}, semester {item.semester_number}, section {item.section},{' '}
            {item.academic_year}. Taught by {item.teacher.full_name}.
          </p>

          <div className="mt-8 mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Students ({item.students.length})</h2>
            <div className="flex gap-5 font-medium text-teal-800 underline sm:ml-auto">
              <Link to="attendance">Attendance</Link>
              <Link to="marks">Marks</Link>
            </div>
            {isAdmin && (
              <div className="flex flex-wrap gap-3">
                <Button variant="secondary" onClick={() => setAdding(true)}>
                  Add one student
                </Button>
                <Button onClick={enrollSection}>Enroll section {item.section}</Button>
              </div>
            )}
          </div>
          <p role="status" className={message ? 'mb-3 text-slate-700' : ''}>
            {message}
          </p>

          {item.students.length === 0 ? (
            <p className="text-slate-600">No students are enrolled yet.</p>
          ) : (
            <Table
              actions={isAdmin}
              columns={[{ label: 'Roll number' }, { label: 'Name' }, { label: 'Email' }]}
            >
              {item.students.map((student) => (
                <tr key={student.enrollment_id}>
                  <td>{student.roll_number}</td>
                  <td>{student.full_name}</td>
                  <td>{student.email}</td>
                  {isAdmin && (
                    <td className="text-right">
                      <button
                        onClick={() => setRemoving(student)}
                        aria-label={`Remove ${student.full_name}`}
                        className="text-sm font-medium text-red-700 hover:underline"
                      >
                        Remove
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </Table>
          )}
        </>
      )}

      {adding && (
        <FormDialog
          title="Add one student"
          fields={[{ ...codeField, name: 'roll_number', label: 'Roll number' }]}
          initial={{ roll_number: '' }}
          onSave={(values) => api.classes.enroll(classId, values)}
          onDone={finish}
          onClose={() => setAdding(false)}
        />
      )}
      {removing && (
        <DeleteDialog
          name={`${removing.full_name}'s enrollment`}
          note="The student's account is kept."
          onDelete={() => api.enrollments.remove(removing.enrollment_id)}
          onDone={finish}
          onClose={() => setRemoving(null)}
        />
      )}
    </>
  )
}
