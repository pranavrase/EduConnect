import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import Notice from '../components/Notice'
import Pager from '../components/Pager'
import { DeleteDialog, FormDialog, nameField } from '../components/dialogs'
import { Button, LoadState, PageHeader } from '../components/ui'
import { useLoad } from '../useLoad'

const noAudiences = async () => []

export default function Notices() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const { data, error, reload } = useLoad(useCallback(() => api.notices.list(page), [page]))
  // Whom this user may write to. Students and receptionists write to no one.
  const { data: audiences } = useLoad(
    ['student', 'receptionist'].includes(user.role) ? noAudiences : api.notices.audiences,
  )
  const [writing, setWriting] = useState(false)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setWriting(false)
    setDeleting(null)
    // A new notice is on page 1, and the last page may have become empty.
    if (page === 1) reload()
    else setPage(1)
  }

  // The form holds the position of the chosen audience in the list.
  function send({ title, body, audience }) {
    const { department_id, assignment_id } = audiences[Number(audience)]
    return api.notices.create({ title, body, department_id, assignment_id })
  }

  return (
    <>
      <PageHeader title="Notices">
        {audiences?.length > 0 && <Button onClick={() => setWriting(true)}>Write notice</Button>}
      </PageHeader>

      {!data ? (
        <LoadState error={error} />
      ) : data.total === 0 ? (
        <p className="text-slate-600">No notices yet.</p>
      ) : (
        <>
          <ul className="space-y-4">
            {data.items.map((notice) => (
              <li key={notice.id} className="rounded-md border border-slate-200 bg-white p-5">
                <Notice notice={notice}>
                  {notice.can_delete && (
                    <button
                      onClick={() => setDeleting(notice)}
                      aria-label={`Delete ${notice.title}`}
                      className="text-sm font-medium text-red-700 hover:underline"
                    >
                      Delete
                    </button>
                  )}
                </Notice>
              </li>
            ))}
          </ul>
          <Pager page={page} total={data.total} pageSize={data.page_size} noun="notice" onPage={setPage} />
        </>
      )}

      {writing && (
        <FormDialog
          title="Write notice"
          saveLabel="Send notice"
          fields={[
            {
              name: 'audience',
              label: 'To',
              options: audiences.map(({ label }, index) => ({ value: String(index), label })),
            },
            { ...nameField, name: 'title', label: 'Title' },
            { name: 'body', label: 'Message', rows: 6, maxLength: 5000 },
          ]}
          initial={{ audience: audiences.length === 1 ? '0' : '', title: '', body: '' }}
          onSave={send}
          onDone={finish}
          onClose={() => setWriting(false)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={`"${deleting.title}"`}
          note="Nobody will see this notice any more."
          onDelete={() => api.notices.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
