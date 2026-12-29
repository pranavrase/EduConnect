import { Link } from 'react-router'
import { eventDates, isToday } from '../calendar'
import EventKind from './EventKind'

/** The next few events of the academic calendar, for a dashboard */
export default function UpcomingEvents({ events, role }) {
  return (
    <section className="mt-6 rounded-md border border-slate-200 bg-white p-5">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-semibold">Coming up</h2>
        <Link
          to={`/${role}/calendar`}
          className="shrink-0 text-sm font-medium text-teal-800 hover:underline"
        >
          Full calendar
        </Link>
      </div>
      {events.length === 0 ? (
        <p className="mt-3 text-slate-600">Nothing planned yet.</p>
      ) : (
        <ul className="mt-2 divide-y divide-slate-200">
          {events.map((event) => (
            <li
              key={event.id}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 last:pb-0"
            >
              <div className="min-w-0">
                <div className="font-medium break-words">{event.title}</div>
                <div className="text-sm text-slate-600">
                  {isToday(event) && 'Today: '}
                  {eventDates(event)}
                </div>
              </div>
              <EventKind kind={event.kind} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
