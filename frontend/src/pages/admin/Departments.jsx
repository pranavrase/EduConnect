import { useState } from 'react'
import { api } from '../../api'
import { DeleteDialog, FormDialog, codeField, nameField } from '../../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, Table } from '../../components/ui'
import { useLoad } from '../../useLoad'

const NEW = { name: '', code: '' }

export default function Departments() {
  const { data: departments, error, reload } = useLoad(api.departments.list)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  return (
    <>
      <PageHeader title="Departments">
        <Button onClick={() => setEditing(NEW)}>Add department</Button>
      </PageHeader>

      {!departments ? (
        <LoadState error={error} />
      ) : departments.length === 0 ? (
        <p className="text-slate-600">No departments yet. Add one to start building courses.</p>
      ) : (
        <Table columns={[{ label: 'Name' }, { label: 'Code' }]}>
          {departments.map((department) => (
            <tr key={department.id}>
              <td>{department.name}</td>
              <td>{department.code}</td>
              <td>
                <RowActions
                  name={department.name}
                  onEdit={() => setEditing(department)}
                  onDelete={() => setDeleting(department)}
                />
              </td>
            </tr>
          ))}
        </Table>
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit department' : 'Add department'}
          fields={[nameField, codeField]}
          initial={editing}
          onSave={({ id, name, code }) =>
            id ? api.departments.update(id, { name, code }) : api.departments.create({ name, code })
          }
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={deleting.name}
          onDelete={() => api.departments.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
