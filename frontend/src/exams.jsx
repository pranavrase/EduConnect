import { formatDate } from './dates'

/** The API sends times as "10:00:00". */
export const formatTimes = ({ starts_at, ends_at }) =>
  `${starts_at.slice(0, 5)} to ${ends_at.slice(0, 5)}`

const FORM_STATUS = {
  submitted: ['Waiting for approval', 'bg-amber-100 text-amber-950'],
  approved: ['Approved', 'bg-teal-100 text-teal-950'],
  rejected: ['Rejected', 'bg-red-100 text-red-900'],
}

export function FormStatus({ status }) {
  const [label, colors] = FORM_STATUS[status]
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium whitespace-nowrap ${colors}`}>
      {label}
    </span>
  )
}

/** When students can fill in the form, seen from today */
export function formDates({ state, opens_on, closes_on }) {
  if (state === 'upcoming') return `Form opens on ${formatDate(opens_on)}`
  if (state === 'open') return `Form open until ${formatDate(closes_on)}`
  return `Form closed on ${formatDate(closes_on)}`
}
