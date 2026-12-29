import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api'
import {
  DeleteDialog,
  FormDialog,
  academicYearField,
  sectionField,
} from '../../components/dialogs'
import DepartmentFilter from '../../components/DepartmentFilter'
import SemesterSections from '../../components/SemesterSections'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { currentAcademicYear } from '../../dates'
import { inDepartment } from '../../semesters'
import { useLoad } from '../../useLoad'

const load = async () => {
  const [classes, subjects, faculty] = await Promise.all([
    api.classes.list(),
    api.subjects.list(),
    api.faculty.list(),
  ])
  return { classes, subjects, faculty }
}

function save({ id, subject_id, faculty_id, section, academic_year }) {
  const teacher = { faculty_id: Number(faculty_id) }
  return id
    ? api.classes.update(id, teacher)
    : api.classes.create({ ...teacher, subject_id: Number(subject_id), section, academic_year })
}

export default function ManageClasses() {
  const { data, error, reload } = useLoad(load)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [department, setDepartment] = useState('')

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  if (!data) {
    return (
      <>
        <PageHeader title="Classes" />
        <LoadState error={error} />
      </>
    )
  }

  const { classes, subjects, faculty } = data
  const ready = subjects.length > 0 && faculty.length > 0
  const teacherField = {
    name: 'faculty_id',
    label: 'Teacher',
    options: faculty
      .filter((person) => person.user.is_active || person.id === editing?.faculty_id)
      .map((person) => ({
        value: person.id,
        label: `${person.user.full_name} (${person.employee_code})`,
      })),
  }
  const newClassFields = [
    {
      name: 'subject_id',
      label: 'Subject',
      options: subjects
        .filter(({ course }) => inDepartment(department, course))
        .map((subject) => ({
          value: subject.id,
          label: `${subject.course.code} semester ${subject.semester_number}: ${subject.name}`,
        })),
    },
    teacherField,
    sectionField,
    academicYearField,
  ]

  return (
    <>
      <PageHeader title="Classes">
        {ready && (
          <Button
            onClick={() =>
              setEditing({
                subject_id: '',
                faculty_id: '',
                section: 'A',
                academic_year: currentAcademicYear(),
              })
            }
          >
            Add class
          </Button>
        )}
      </PageHeader>

      {classes.length === 0 ? (
        <p className="text-slate-600">
          {ready
            ? 'No classes yet. A class is one subject taught to one section by a teacher.'
            : 'Add at least one subject and one faculty member before creating a class.'}
        </p>
      ) : (
        <SemesterSections
          items={classes.filter(({ course }) => inDepartment(department, course))}
          allYears
          filters={<DepartmentFilter value={department} onChange={setDepartment} />}
        >
          {(rows) => (
            <Table
              columns={[
                { label: 'Subject' },
                { label: 'Section' },
                { label: 'Year' },
                { label: 'Teacher' },
                { label: 'Students', className: 'text-right' },
              ]}
            >
              {rows.map((item) => (
                <tr key={item.id}>
                  <td>
                    <Link
                      to={`/admin/classes/${item.id}`}
                      className="font-medium text-teal-800 hover:underline"
                    >
                      {item.subject.name}
                    </Link>
                    <div className="text-sm text-slate-600">
                      {item.course.code}
                    </div>
                  </td>
                  <td>{item.section}</td>
                  <td className="whitespace-nowrap">{item.academic_year}</td>
                  <td>{item.teacher.full_name}</td>
                  <td className="text-right tabular-nums">{item.student_count}</td>
                  <td>
                    <RowActions
                      name={`${item.subject.name}, section ${item.section}, ${item.academic_year}`}
                      onEdit={() => setEditing({ id: item.id, faculty_id: item.teacher.id })}
                      onDelete={() => setDeleting(item)}
                    />
                  </td>
                </tr>
              ))}
            </Table>
          )}
        </SemesterSections>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Change teacher' : 'Add class'}
          fields={editing.id ? [teacherField] : newClassFields}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={`${deleting.subject.name}, section ${deleting.section}`}
          note={
            deleting.student_count > 0 &&
            `Enrollments in this class (${deleting.student_count}) are removed too.`
          }
          onDelete={() => api.classes.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
