import { formatDate, today } from './dates'

export const EVENT_KINDS = {
  holiday: { label: 'Holiday', style: 'bg-red-100 text-red-900' },
  exam: { label: 'Exam', style: 'bg-amber-100 text-amber-950' },
  event: { label: 'Event', style: 'bg-sky-100 text-sky-950' },
}

export const eventDates = ({ starts_on, ends_on }) =>
  starts_on === ends_on
    ? formatDate(starts_on)
    : `${formatDate(starts_on)} to ${formatDate(ends_on)}`

export const isOver = ({ ends_on }) => ends_on < today()
export const isToday = ({ starts_on, ends_on }) => starts_on <= today() && ends_on >= today()

/** ["2025-26", "2026-27", "2027-28"] around "2026-27" */
export function yearsAround(academicYear) {
  const start = Number(academicYear.slice(0, 4))
  return [start - 1, start, start + 1].map(
    (year) => `${year}-${String((year + 1) % 100).padStart(2, '0')}`,
  )
}
