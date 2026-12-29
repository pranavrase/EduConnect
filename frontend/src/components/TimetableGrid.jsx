import { WEEKDAYS, currentWeekday, slotDetail } from '../timetable'

/**
 * A week: one column per day, one row per period.
 * With `onAdd`, `onEdit` and `onRemove` (admin) free cells get an Add button, and classes
 * an Edit and a Remove button.
 */
export default function TimetableGrid({ periods, slots, viewer, onAdd, onEdit, onRemove }) {
  // Keep a slot visible even if the college day was made shorter later.
  const lastPeriod = Math.max(periods.length, ...slots.map((slot) => slot.period))
  const rows = Array.from({ length: lastPeriod }, (_, index) => index + 1)
  const today = currentWeekday()

  return (
    <div
      tabIndex={0}
      role="region"
      aria-label="Timetable"
      className="relative overflow-x-auto rounded-md border border-slate-200 bg-white focus-visible:outline-2 focus-visible:outline-teal-700"
    >
      <table className="w-full min-w-[56rem] table-fixed text-left text-sm">
        <thead className="border-b border-slate-200">
          <tr>
            <th className="sticky left-0 z-10 w-24 bg-white px-3 py-2.5 font-medium text-slate-600">
              Period
            </th>
            {WEEKDAYS.map((name, index) => (
              <th
                key={name}
                className={`px-2 py-2.5 ${
                  index + 1 === today ? 'font-semibold text-teal-900' : 'font-medium text-slate-600'
                }`}
              >
                {name}
                {index + 1 === today && ' (today)'}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {rows.map((period) => {
            const time = periods[period - 1]
            return (
              <tr key={period} className="align-top">
                <th className="sticky left-0 z-10 bg-white px-3 py-3 font-medium">
                  {period}
                  {time && (
                    <span className="block text-xs font-normal text-slate-600">
                      {time.starts} to {time.ends}
                    </span>
                  )}
                </th>
                {WEEKDAYS.map((dayName, index) => {
                  const weekday = index + 1
                  const here = slots.filter((s) => s.weekday === weekday && s.period === period)
                  const place = `${dayName}, period ${period}`
                  return (
                    <td key={weekday} className="space-y-1 p-1.5">
                      {here.map((slot) => (
                        <div key={slot.id} className="rounded bg-teal-50 p-2">
                          <div className="font-medium break-words text-teal-950">
                            {slot.assignment.subject.name}
                          </div>
                          <div className="text-xs text-slate-700">{slotDetail(slot, viewer)}</div>
                          {slot.room && (
                            <div className="text-xs text-slate-700">Room {slot.room}</div>
                          )}
                          {onEdit && (
                            <div className="mt-1 flex flex-wrap gap-x-3 text-xs font-medium">
                              <button
                                onClick={() => onEdit(slot)}
                                aria-label={`Edit ${slot.assignment.subject.name}, ${place}`}
                                className="py-1 text-teal-800 hover:underline"
                              >
                                Edit
                              </button>
                              <button
                                onClick={() => onRemove({ ...slot, place })}
                                aria-label={`Remove ${slot.assignment.subject.name}, ${place}`}
                                className="py-1 text-red-700 hover:underline"
                              >
                                Remove
                              </button>
                            </div>
                          )}
                        </div>
                      ))}
                      {onAdd && here.length === 0 && (
                        <button
                          onClick={() => onAdd({ weekday, period, place })}
                          aria-label={`Add class, ${place}`}
                          className="w-full rounded border border-dashed border-slate-300 py-3 text-slate-600 hover:border-teal-700 hover:text-teal-800"
                        >
                          Add
                        </button>
                      )}
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
