import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api'
import { DeleteDialog, FormDialog, academicYearField } from '../../components/dialogs'
import DepartmentFilter from '../../components/DepartmentFilter'
import SemesterSections from '../../components/SemesterSections'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { currentAcademicYear, formatDate, today } from '../../dates'
import { amountField, formatMoney } from '../../money'
import { inDepartment, parseSemester, semesterOptions } from '../../semesters'
import { useLoad } from '../../useLoad'

const load = async () => {
  const [fees, courses] = await Promise.all([api.fees.list(), api.courses.list()])
  return { fees, courses }
}

const dueDateField = { name: 'due_date', label: 'Due date', type: 'date' }

function save({ id, amount, due_date, semester, academic_year }) {
  return id
    ? api.fees.update(id, { amount, due_date })
    : api.fees.create({ amount, due_date, academic_year, ...parseSemester(semester) })
}

export default function Fees() {
  const { data, error, reload } = useLoad(load)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [department, setDepartment] = useState('')

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  return (
    <>
      <PageHeader title="Fees">
        {data?.courses.length > 0 && (
          <Button
            onClick={() =>
              setEditing({
                semester: '',
                academic_year: currentAcademicYear(),
                amount: '',
                due_date: today(),
              })
            }
          >
            Add semester fee
          </Button>
        )}
      </PageHeader>

      {!data ? (
        <LoadState error={error} />
      ) : data.fees.length === 0 ? (
        <p className="text-slate-600">
          {data.courses.length > 0
            ? 'No fees yet. Add the fee for a semester, then charge its students.'
            : 'Add a course before setting its fees.'}
        </p>
      ) : (
        <SemesterSections
          items={data.fees.filter(({ course }) => inDepartment(department, course))}
          allYears
          filters={<DepartmentFilter value={department} onChange={setDepartment} />}
        >
          {(rows) => (
            <Table
              columns={[
                { label: 'Semester' },
                { label: 'Fee', className: 'text-right' },
                { label: 'Due date' },
                { label: 'Students', className: 'text-right' },
                { label: 'Collected', className: 'text-right' },
                { label: 'Pending', className: 'text-right' },
              ]}
            >
              {rows.map((fee) => {
                const name = `${fee.course.code}, semester ${fee.semester_number}`
                return (
                  <tr key={fee.id}>
                    <td>
                      <Link
                        to={`/admin/fees/${fee.id}`}
                        className="font-medium text-teal-800 hover:underline"
                      >
                        {name}
                      </Link>
                      <div className="text-sm text-slate-600">{fee.academic_year}</div>
                    </td>
                    <td className="text-right tabular-nums">{formatMoney(fee.amount)}</td>
                    <td className="whitespace-nowrap">{formatDate(fee.due_date)}</td>
                    <td className="text-right tabular-nums">{fee.student_count}</td>
                    <td className="text-right tabular-nums">{formatMoney(fee.collected)}</td>
                    <td className="text-right tabular-nums">{formatMoney(fee.pending)}</td>
                    <td>
                      <RowActions
                        name={`${name}, ${fee.academic_year}`}
                        onEdit={() => setEditing(fee)}
                        onDelete={() => setDeleting({ ...fee, name })}
                      />
                    </td>
                  </tr>
                )
              })}
            </Table>
          )}
        </SemesterSections>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit semester fee' : 'Add semester fee'}
          fields={
            editing.id
              ? // The amount is fixed once students have been charged.
                [{ ...amountField, readOnly: editing.student_count > 0 }, dueDateField]
              : [
                  {
                    name: 'semester',
                    label: 'Course and semester',
                    options: semesterOptions(
                      data.courses.filter(
                        (course) => !department || course.department.id === Number(department),
                      ),
                    ),
                  },
                  academicYearField,
                  amountField,
                  dueDateField,
                ]
          }
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={`the fee for ${deleting.name}`}
          onDelete={() => api.fees.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
