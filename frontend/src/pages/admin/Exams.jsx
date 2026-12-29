import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api'
import DepartmentFilter from '../../components/DepartmentFilter'
import {
  DeleteDialog,
  FormDialog,
  academicYearField,
  nameField,
} from '../../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { currentAcademicYear, today } from '../../dates'
import { formDates } from '../../exams'
import { useLoad } from '../../useLoad'

const FIELDS = [
  { ...nameField, placeholder: 'Such as End Sem Exam, Winter' },
  academicYearField,
  { name: 'opens_on', label: 'Form opens on', type: 'date' },
  { name: 'closes_on', label: 'Form closes on (last day)', type: 'date' },
]

const save = ({ id, name, academic_year, opens_on, closes_on }) =>
  id
    ? api.exams.update(id, { name, opens_on, closes_on })
    : api.exams.create({ name, academic_year, opens_on, closes_on })

export default function Exams() {
  const [department, setDepartment] = useState('')
  const { data: exams, error, reload } = useLoad(
    useCallback(() => api.exams.list(department), [department]),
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
      <PageHeader title="Exams">
        <Button
          onClick={() =>
            setEditing({
              name: '',
              academic_year: currentAcademicYear(),
              opens_on: today(),
              closes_on: '',
            })
          }
        >
          Add exam
        </Button>
      </PageHeader>

      <div className="mb-4">
        <DepartmentFilter value={department} onChange={setDepartment} />
        {department && (
          <p className="mt-2 text-sm text-slate-600">
            An exam is for the whole college. The numbers are those of this department.
          </p>
        )}
      </div>

      {!exams ? (
        <LoadState error={error} />
      ) : exams.length === 0 ? (
        <p className="text-slate-600">No exams yet. Add one, then add its papers.</p>
      ) : (
        <Table
          columns={[
            { label: 'Exam' },
            { label: 'Papers', className: 'text-right' },
            { label: 'To approve', className: 'text-right' },
            { label: 'Approved', className: 'text-right' },
          ]}
        >
          {exams.map((exam) => (
            <tr key={exam.id}>
              <td>
                <Link
                  to={`/admin/exams/${exam.id}${department && `?department=${department}`}`}
                  className="font-medium text-teal-800 hover:underline"
                >
                  {exam.name}, {exam.academic_year}
                </Link>
                <div className="text-sm text-slate-600">
                  {exam.released ? 'Hall tickets released' : formDates(exam)}
                </div>
              </td>
              <td className="text-right tabular-nums">{exam.paper_count}</td>
              <td className="text-right tabular-nums">{exam.submitted}</td>
              <td className="text-right tabular-nums">{exam.approved}</td>
              <td>
                <RowActions
                  name={exam.name}
                  onEdit={() => setEditing(exam)}
                  onDelete={() => setDeleting(exam)}
                />
              </td>
            </tr>
          ))}
        </Table>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit exam' : 'Add exam'}
          fields={editing.id ? FIELDS.filter((field) => field !== academicYearField) : FIELDS}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.name}
          note="Its papers are deleted too."
          onDelete={() => api.exams.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
