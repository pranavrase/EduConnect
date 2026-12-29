import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import TimetableGrid from '../components/TimetableGrid'
import { ConfirmDialog, FormDialog } from '../components/dialogs'
import { LoadState, PageHeader, inputClass } from '../components/ui'
import { semesterName, yearName, yearOf } from '../semesters'
import { WEEKDAYS } from '../timetable'
import { useLoad } from '../useLoad'

/** The timetables a user may look at: their own, those of sections, or both */
export default function Timetable() {
  const { user } = useAuth()
  const [view, setView] = useState('sections')
  const isHod = user.role === 'hod'
  const showsSections = user.role === 'admin' || (isHod && view === 'sections')

  return (
    <>
      <PageHeader title="Timetable">
        {isHod && (
          <Choice
            label="Show"
            value={view}
            onChange={setView}
            options={[
              { value: 'sections', label: 'My department' },
              { value: 'mine', label: 'My classes' },
            ]}
          />
        )}
      </PageHeader>
      {showsSections ? <Sections canEdit={user.role === 'admin'} /> : <MyWeek role={user.role} />}
    </>
  )
}

function Choice({ label, value, onChange, options }) {
  return (
    <label className="text-sm font-medium">
      {label}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={inputClass}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

/** One option for each different value */
const distinct = (rows, toOption) => [
  ...new Map(rows.map(toOption).map((option) => [option.value, option])).values(),
]

// Start where there is something to see.
const firstOf = (rows) => rows.find(({ sections }) => sections.length > 0) ?? rows[0]

/** Pick a department, year, semester and section. A HOD has one department. */
function Sections({ canEdit }) {
  const { data: semesters, error } = useLoad(api.timetable.semesters)
  const [chosen, setChosen] = useState({ id: null, section: null })

  if (!semesters) return <LoadState error={error} />
  if (semesters.length === 0) return <p className="text-slate-600">No courses yet.</p>

  const semester = semesters.find(({ id }) => id === chosen.id) ?? firstOf(semesters)
  const section = semester.sections.find((name) => name === chosen.section) ?? semester.sections[0]
  const show = (rows) => setChosen({ id: firstOf(rows).id, section })

  const inDepartment = semesters.filter((s) => s.department.id === semester.department.id)
  const inCourse = inDepartment.filter((s) => s.course.id === semester.course.id)
  const inYear = inCourse.filter((s) => yearOf(s.number) === yearOf(semester.number))
  const departments = distinct(semesters, ({ department }) => ({
    value: department.id,
    label: department.name,
  }))
  const courses = distinct(inDepartment, ({ course }) => ({ value: course.id, label: course.code }))
  const place = `${semester.course.code}, ${semesterName(semester.number)}`

  return (
    <>
      <div className="mb-6 flex flex-wrap gap-4">
        {departments.length > 1 && (
          <Choice
            label="Department"
            value={semester.department.id}
            options={departments}
            onChange={(id) => show(semesters.filter((s) => s.department.id === Number(id)))}
          />
        )}
        {courses.length > 1 && (
          <Choice
            label="Course"
            value={semester.course.id}
            options={courses}
            onChange={(id) => show(inDepartment.filter((s) => s.course.id === Number(id)))}
          />
        )}
        <Choice
          label="Year"
          value={yearOf(semester.number)}
          options={distinct(inCourse, ({ number }) => ({
            value: yearOf(number),
            label: yearName(yearOf(number)),
          }))}
          onChange={(year) => show(inCourse.filter((s) => yearOf(s.number) === Number(year)))}
        />
        <Choice
          label="Semester"
          value={semester.id}
          options={inYear.map(({ id, number }) => ({ value: id, label: `Semester ${number}` }))}
          onChange={(id) => setChosen({ id: Number(id), section })}
        />
        <Choice
          label="Section"
          value={section ?? ''}
          options={
            section
              ? semester.sections.map((name) => ({ value: name, label: `Section ${name}` }))
              : [{ value: '', label: 'None yet' }]
          }
          onChange={(name) => setChosen({ id: semester.id, section: name })}
        />
      </div>
      {section ? (
        <SectionWeek
          key={`${semester.id}:${section}`}
          semesterId={semester.id}
          name={section}
          label={`${place}, section ${section}`}
          canEdit={canEdit}
        />
      ) : (
        <p className="text-slate-600">
          {place} has no classes this year.{' '}
          {canEdit
            ? 'Add them on the Classes page first. Then you can fill in the timetable.'
            : 'The admin adds them.'}
        </p>
      )}
    </>
  )
}

function MyWeek({ role }) {
  const { data, error } = useLoad(api.timetable.mine)
  if (!data) return <LoadState error={error} />
  if (data.slots.length === 0) {
    return <p className="text-slate-600">You have no classes in the timetable yet.</p>
  }
  return <TimetableGrid {...data} viewer={role} />
}

const toForm = ({ id, assignment, weekday, period, room }) => ({
  id,
  assignment_id: assignment.id,
  weekday,
  period,
  room: room ?? '',
})

function saveSlot({ id, assignment_id, weekday, period, room }) {
  const body = {
    assignment_id: Number(assignment_id),
    weekday: Number(weekday),
    period: Number(period),
    room: room.trim() || null,
  }
  return id ? api.timetable.update(id, body) : api.timetable.add(body)
}

const timeFields = (periods) => [
  {
    name: 'weekday',
    label: 'Day',
    options: WEEKDAYS.map((label, index) => ({ value: index + 1, label })),
  },
  {
    name: 'period',
    label: 'Period',
    options: periods.map(({ number, starts, ends }) => ({
      value: number,
      label: `${number}, ${starts} to ${ends}`,
    })),
  },
]

function SectionWeek({ semesterId, name, label, canEdit }) {
  const { data, error, reload } = useLoad(
    useCallback(() => api.timetable.ofSection(semesterId, name), [semesterId, name]),
  )
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)

  function finish() {
    setEditing(null)
    setRemoving(null)
    reload()
  }

  if (!data) return <LoadState error={error} />
  return (
    <>
      <h2 className="mb-3 text-lg font-semibold">{label}</h2>
      <TimetableGrid
        periods={data.periods}
        slots={data.slots}
        viewer="section"
        onAdd={
          canEdit ? (cell) => setEditing({ ...cell, assignment_id: '', room: '' }) : undefined
        }
        onEdit={canEdit ? (slot) => setEditing(toForm(slot)) : undefined}
        onRemove={canEdit ? setRemoving : undefined}
      />
      {editing && (
        <FormDialog
          title={editing.id ? 'Edit class in timetable' : `Add class: ${editing.place}`}
          fields={[
            {
              name: 'assignment_id',
              label: 'Class',
              options: data.classes.map(({ id, subject, teacher }) => ({
                value: id,
                label: `${subject.name}, ${teacher.full_name}`,
              })),
            },
            // For a new class, the chosen cell already says when.
            ...(editing.id ? timeFields(data.periods) : []),
            {
              name: 'room',
              label: 'Room (optional)',
              required: false,
              maxLength: 20,
              pattern: '[A-Za-z0-9][A-Za-z0-9 .\\-]*',
              title: 'Letters, numbers, spaces, dots and hyphens',
            },
          ]}
          initial={editing}
          onSave={saveSlot}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Remove ${removing.assignment.subject.name}?`}
          confirmLabel="Remove"
          variant="danger"
          onConfirm={() => api.timetable.remove(removing.id)}
          onDone={finish}
          onClose={() => setRemoving(null)}
        >
          {removing.place} becomes free every week. The class and its attendance are kept.
        </ConfirmDialog>
      )}
    </>
  )
}
