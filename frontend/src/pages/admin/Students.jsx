import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { api } from '../../api'
import Pager from '../../components/Pager'
import SemesterFilter from '../../components/SemesterFilter'
import {
  DeleteDialog,
  FormDialog,
  accountFields,
  codeField,
  sectionField,
  statusField,
} from '../../components/dialogs'
import {
  Button,
  LoadState,
  PageHeader,
  RowActions,
  Table,
  inputClass,
} from '../../components/ui'
import { parseSemester, semesterName, semesterOptions } from '../../semesters'
import { useLoad } from '../../useLoad'

const NEW = {
  full_name: '',
  email: '',
  mobile: '',
  password: '',
  roll_number: '',
  department: '',
  semester: '',
  section: 'A',
}

const toForm = ({ id, roll_number, section, course, semester_number, user }) => ({
  id,
  roll_number,
  section,
  department: String(course.department_id),
  semester: `${course.id}:${semester_number}`,
  full_name: user.full_name,
  email: user.email,
  mobile: user.mobile ?? '',
  is_active: String(user.is_active),
  password: '',
})

// The department only shortens the list of semesters. The course decides it.
function save({ id, is_active, password, department: _, semester, ...values }) {
  const body = { ...values, ...parseSemester(semester) }
  return id
    ? api.students.update(id, {
        ...body,
        is_active: is_active === 'true',
        password: password || null,
      })
    : api.students.create({ ...body, password })
}

/** The departments that have a course, by name */
function departmentOptions(courses) {
  const names = new Map(courses.map(({ department }) => [department.id, department.name]))
  return [...names]
    .map(([id, name]) => ({ value: String(id), label: name }))
    .sort((a, b) => a.label.localeCompare(b.label))
}

export default function Students() {
  // The dashboard links here with a semester already chosen.
  const [params] = useSearchParams()
  const [choice, setChoice] = useState(() =>
    /^\d{1,2}$/.test(params.get('semester')) ? `semester=${params.get('semester')}` : '',
  )
  const [filters, setFilters] = useState({ search: '', course_id: '', page: 1 })
  const { data: courses, error: coursesError } = useLoad(api.courses.list)
  const {
    data: students,
    error,
    reload,
  } = useLoad(
    useCallback(() => {
      const { course_id, ...rest } = filters
      return api.students.list(course_id ? { ...rest, course_id } : rest, choice)
    }, [filters, choice]),
  )
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  function handleFilter(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setFilters({ search: form.get('search'), course_id: form.get('course_id'), page: 1 })
  }

  if (!courses) {
    return (
      <>
        <PageHeader title="Students" />
        <LoadState error={coursesError} />
      </>
    )
  }

  return (
    <>
      <PageHeader title="Students">
        <Button onClick={() => setEditing(NEW)}>Add student</Button>
      </PageHeader>

      <form onSubmit={handleFilter} className="mb-6 flex flex-wrap items-end gap-3">
        <label className="min-w-48 flex-1 text-sm font-medium">
          Name or roll number
          <input type="search" name="search" maxLength={100} className={inputClass} />
        </label>
        <label className="text-sm font-medium">
          Course
          <select name="course_id" className={inputClass}>
            <option value="">All courses</option>
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.code}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" variant="secondary">
          Search
        </Button>
      </form>

      {students && (
        <div className="mb-6">
          <SemesterFilter
            allYears
            semesters={students.semesters}
            value={choice}
            onChange={(value) => {
              setChoice(value)
              setFilters({ ...filters, page: 1 })
            }}
          />
        </div>
      )}

      {!students ? (
        <LoadState error={error} />
      ) : students.total === 0 ? (
        <p className="text-slate-600">No students found.</p>
      ) : (
        <>
          <Table
            columns={[
              { label: 'Roll number' },
              { label: 'Name' },
              { label: 'Course' },
              { label: 'Year and semester' },
              { label: 'Section' },
            ]}
          >
            {students.items.map((student) => (
              <tr key={student.id}>
                <td>{student.roll_number}</td>
                <td>
                  <Link
                    to={`/admin/students/${student.id}/results`}
                    className="font-medium text-teal-800 hover:underline"
                  >
                    {student.user.full_name}
                  </Link>
                  {!student.user.is_active && ' (disabled)'}
                  <div className="text-sm text-slate-600">{student.user.email}</div>
                  <div className="text-sm text-slate-600">{student.user.mobile}</div>
                </td>
                <td className="whitespace-nowrap">{student.course.code}</td>
                <td>{semesterName(student.semester_number)}</td>
                <td>{student.section}</td>
                <td>
                  <RowActions
                    name={student.user.full_name}
                    onEdit={() => setEditing(toForm(student))}
                    onDelete={() => setDeleting(student)}
                  />
                </td>
              </tr>
            ))}
          </Table>
          <Pager
            page={filters.page}
            total={students.total}
            pageSize={students.page_size}
            noun="student"
            onPage={(page) => setFilters({ ...filters, page })}
          />
        </>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit student' : 'Add student'}
          fields={[
            ...accountFields(!editing.id),
            { ...codeField, name: 'roll_number', label: 'Roll number' },
            {
              name: 'department',
              label: 'Department',
              options: departmentOptions(courses),
              clears: 'semester',
            },
            {
              name: 'semester',
              label: 'Course and semester',
              options: ({ department }) =>
                semesterOptions(
                  courses.filter((course) => String(course.department.id) === department),
                ),
            },
            sectionField,
            ...(editing.id ? [statusField] : []),
          ]}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.user.full_name}
          note="Their login account is deleted too."
          onDelete={() => api.students.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
