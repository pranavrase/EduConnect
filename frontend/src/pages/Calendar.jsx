import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { EVENT_KINDS, eventDates, isOver, isToday, yearsAround } from '../calendar'
import EventKind from '../components/EventKind'
import { DeleteDialog, FormDialog, nameField } from '../components/dialogs'
import { Button, LoadState, PageHeader, RowActions, inputClass } from '../components/ui'
import { currentAcademicYear, formatMonth } from '../dates'
import { useLoad } from '../useLoad'

const EMPTY = { title: '', kind: '', starts_on: '', ends_on: '' }

/** [["2026-08-01", events that start in that month], …] The API sends them in order. */
function byMonth(events) {
  const months = new Map()
  for (const event of events) {
    const month = `${event.starts_on.slice(0, 7)}-01`
    months.set(month, [...(months.get(month) ?? []), event])
  }
  return [...months]
}

/** The academic calendar. The admin can change it. */
export default function Calendar() {
  const isAdmin = useAuth().user.role === 'admin'
  const [year, setYear] = useState(currentAcademicYear)
  const { data, error, reload } = useLoad(useCallback(() => api.calendar.list(year), [year]))
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)

  function finish() {
    setEditing(null)
    setDeleting(null)
    reload()
  }

  return (
    <>
      <PageHeader title="Academic calendar">
        {isAdmin && <Button onClick={() => setEditing(EMPTY)}>Add event</Button>}
      </PageHeader>
      <label className="mb-6 block max-w-xs text-sm font-medium">
        Academic year
        <select value={year} onChange={(e) => setYear(e.target.value)} className={inputClass}>
          {yearsAround(currentAcademicYear()).map((option) => (
            <option key={option}>{option}</option>
          ))}
        </select>
      </label>

      {!data ? (
        <LoadState error={error} />
      ) : data.length === 0 ? (
        <p className="text-slate-600">Nothing is planned for this year yet.</p>
      ) : (
        byMonth(data).map(([month, events]) => (
          <section key={month} className="mb-6">
            <h2 className="mb-2 font-semibold">{formatMonth(month, 'long')}</h2>
            <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
              {events.map((event) => (
                <li key={event.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
                  <div className="w-full min-w-0 sm:w-auto sm:flex-1">
                    <h3 className="font-medium break-words">{event.title}</h3>
                    <p className="text-sm text-slate-600">
                      {eventDates(event)}
                      {isOver(event) && ' (over)'}
                    </p>
                  </div>
                  {isToday(event) && (
                    <span className="rounded bg-teal-100 px-2 py-0.5 text-sm font-medium text-teal-950">
                      Today
                    </span>
                  )}
                  <EventKind kind={event.kind} />
                  {isAdmin && (
                    <RowActions
                      name={event.title}
                      onEdit={() => setEditing(event)}
                      onDelete={() => setDeleting(event)}
                    />
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))
      )}

      {editing && (
        <FormDialog
          title={editing.id ? 'Edit event' : 'Add event'}
          fields={[
            { ...nameField, name: 'title', label: 'Title' },
            {
              name: 'kind',
              label: 'Kind',
              options: Object.entries(EVENT_KINDS).map(([value, { label }]) => ({ value, label })),
            },
            { name: 'starts_on', label: 'First day', type: 'date' },
            {
              name: 'ends_on',
              label: 'Last day (leave empty for a single day)',
              type: 'date',
              required: false,
            },
          ]}
          initial={editing}
          onSave={(values) => {
            const event = { ...values, ends_on: values.ends_on || values.starts_on }
            return editing.id ? api.calendar.update(editing.id, event) : api.calendar.create(event)
          }}
          onDone={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={`"${deleting.title}"`}
          note="It disappears from everyone's calendar."
          onDelete={() => api.calendar.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
