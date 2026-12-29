import { useState } from 'react'
import { api } from '../../api'
import { DeleteDialog, FormDialog, accountFields, statusField } from '../../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

const NEW = { full_name: '', email: '', mobile: '', password: '' }

const toForm = ({ id, full_name, email, mobile, is_active }) => ({
  id,
  full_name,
  email,
  mobile: mobile ?? '',
  is_active: String(is_active),
  password: '',
})

const save = ({ id, is_active, password, ...values }) =>
  id
    ? api.receptionists.update(id, {
        ...values,
        is_active: is_active === 'true',
        password: password || null,
      })
    : api.receptionists.create({ ...values, password })

export default function Receptionists() {
  const { data: people, error, reload } = useLoad(api.receptionists.list)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  return (
    <>
      <PageHeader title="Receptionists">
        {people && <Button onClick={() => setEditing(NEW)}>Add receptionist</Button>}
      </PageHeader>
      <p className="mb-4 text-slate-600">
        Receptionists issue bonafide certificates that the HOD has approved.
      </p>

      {!people ? (
        <LoadState error={error} />
      ) : people.length === 0 ? (
        <p className="text-slate-600">No receptionists yet. Nobody can issue certificates.</p>
      ) : (
        <Table columns={[{ label: 'Name' }, { label: 'Email' }, { label: 'Mobile number' }]}>
          {people.map((person) => (
            <tr key={person.id}>
              <td>
                {person.full_name}
                {!person.is_active && ' (disabled)'}
              </td>
              <td className="break-all">{person.email}</td>
              <td>{person.mobile}</td>
              <td>
                <RowActions
                  name={person.full_name}
                  onEdit={() => setEditing(toForm(person))}
                  onDelete={() => setDeleting(person)}
                />
              </td>
            </tr>
          ))}
        </Table>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit receptionist' : 'Add receptionist'}
          fields={[...accountFields(!editing.id), ...(editing.id ? [statusField] : [])]}
          initial={editing}
          onSave={save}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.full_name}
          note="Their login account is deleted. Certificates they issued stay."
          onDelete={() => api.receptionists.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
