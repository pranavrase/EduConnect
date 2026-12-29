import { useState } from 'react'
import { api } from '../../api'
import {
  DeleteDialog,
  FormDialog,
  accountFields,
  codeField,
  statusField,
} from '../../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { ROLE_LABELS } from '../../roles'
import { useLoad } from '../../useLoad'

const NEW = {
  full_name: '',
  email: '',
  mobile: '',
  password: '',
  role: 'faculty',
  department_id: '',
  employee_code: '',
}

const load = async () => {
  const [faculty, departments] = await Promise.all([api.faculty.list(), api.departments.list()])
  return { faculty, departments }
}

const toForm = ({ id, employee_code, department, user }) => ({
  id,
  employee_code,
  department_id: department.id,
  full_name: user.full_name,
  email: user.email,
  mobile: user.mobile ?? '',
  role: user.role,
  is_active: String(user.is_active),
  password: '',
})

function save({ id, is_active, password, department_id, ...values }) {
  const body = { ...values, department_id: Number(department_id) }
  return id
    ? api.faculty.update(id, {
        ...body,
        is_active: is_active === 'true',
        password: password || null,
      })
    : api.faculty.create({ ...body, password })
}

/** The people of one department: the HOD first, then by name as the API sorts them */
const staffOf = (department, faculty) =>
  faculty
    .filter((person) => person.department.id === department.id)
    .sort((a, b) => (b.user.role === 'hod') - (a.user.role === 'hod'))

function StaffTable({ people, onEdit, onDelete }) {
  if (people.length === 0) return <p className="text-slate-600">No faculty yet.</p>
  return (
    // Fixed widths line up the columns of all departments.
    <Table
      columns={[
        { label: 'Name' },
        { label: 'Employee code', className: 'sm:w-40' },
        { label: 'Role', className: 'sm:w-32' },
      ]}
    >
      {people.map((person) => (
        <tr key={person.id}>
          <td>
            <span className={person.user.role === 'hod' ? 'font-semibold' : ''}>
              {person.user.full_name}
            </span>
            {!person.user.is_active && ' (disabled)'}
            <div className="text-sm text-slate-600">{person.user.email}</div>
            <div className="text-sm text-slate-600">{person.user.mobile}</div>
          </td>
          <td>{person.employee_code}</td>
          <td>{ROLE_LABELS[person.user.role]}</td>
          <td className="w-36">
            <RowActions
              name={person.user.full_name}
              onEdit={() => onEdit(person)}
              onDelete={() => onDelete(person)}
            />
          </td>
        </tr>
      ))}
    </Table>
  )
}

export default function Faculty() {
  const { data, error, reload } = useLoad(load)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  const fields = editing && [
    ...accountFields(!editing.id),
    { ...codeField, name: 'employee_code', label: 'Employee code' },
    {
      name: 'department_id',
      label: 'Department',
      options: data.departments.map(({ id, name }) => ({ value: id, label: name })),
    },
    {
      name: 'role',
      label: 'Role',
      options: ['faculty', 'hod'].map((role) => ({ value: role, label: ROLE_LABELS[role] })),
    },
    ...(editing.id ? [statusField] : []),
  ]

  return (
    <>
      <PageHeader title="Faculty">
        {data && <Button onClick={() => setEditing(NEW)}>Add faculty</Button>}
      </PageHeader>

      {!data ? (
        <LoadState error={error} />
      ) : data.departments.length === 0 ? (
        <p className="text-slate-600">No faculty yet. Add a department first.</p>
      ) : (
        data.departments.map((department) => (
          <section key={department.id} className="mt-8 first-of-type:mt-0">
            <h2 className="mb-3 text-lg font-semibold">{department.name}</h2>
            <StaffTable
              people={staffOf(department, data.faculty)}
              onEdit={(person) => setEditing(toForm(person))}
              onDelete={setDeleting}
            />
          </section>
        ))
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit faculty' : 'Add faculty'}
          fields={fields}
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
          onDelete={() => api.faculty.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
