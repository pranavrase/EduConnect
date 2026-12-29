import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api'
import { DeleteDialog, FormDialog, codeField, nameField } from '../../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

const NEW = { name: '', code: '', department_id: '', semester_count: 6 }

const load = async () => {
  const [courses, departments] = await Promise.all([api.courses.list(), api.departments.list()])
  return { courses, departments }
}

function save({ id, name, code, department_id, semester_count }) {
  const body = {
    name,
    code,
    department_id: Number(department_id),
    semester_count: Number(semester_count),
  }
  return id ? api.courses.update(id, body) : api.courses.create(body)
}

export default function Courses() {
  const { data, error, reload } = useLoad(load)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  if (!data) {
    return (
      <>
        <PageHeader title="Courses" />
        <LoadState error={error} />
      </>
    )
  }

  const { courses, departments } = data
  const fields = [
    nameField,
    codeField,
    {
      name: 'department_id',
      label: 'Department',
      options: departments.map(({ id, name }) => ({ value: id, label: name })),
    },
    { name: 'semester_count', label: 'Number of semesters', type: 'number', min: 1, max: 12 },
  ]

  return (
    <>
      <PageHeader title="Courses">
        {departments.length > 0 && <Button onClick={() => setEditing(NEW)}>Add course</Button>}
      </PageHeader>

      {departments.length === 0 ? (
        <p className="text-slate-600">
          Every course belongs to a department.{' '}
          <Link to="/admin/departments" className="font-medium text-teal-800 underline">
            Add a department first
          </Link>
          .
        </p>
      ) : courses.length === 0 ? (
        <p className="text-slate-600">No courses yet.</p>
      ) : (
        <Table
          columns={[
            { label: 'Name' },
            { label: 'Code' },
            { label: 'Department' },
            { label: 'Semesters', className: 'text-right' },
          ]}
        >
          {courses.map((course) => (
            <tr key={course.id}>
              <td>
                <Link
                  to={`/admin/courses/${course.id}`}
                  className="font-medium text-teal-800 hover:underline"
                >
                  {course.name}
                </Link>
              </td>
              <td className="whitespace-nowrap">{course.code}</td>
              <td>{course.department.name}</td>
              <td className="text-right tabular-nums">{course.semester_count}</td>
              <td>
                <RowActions
                  name={course.name}
                  onEdit={() => setEditing({ ...course, department_id: course.department.id })}
                  onDelete={() => setDeleting(course)}
                />
              </td>
            </tr>
          ))}
        </Table>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit course' : 'Add course'}
          fields={fields}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.name}
          onDelete={() => api.courses.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
