/**
 * "2026-12-28" -> "Mon, 28 Dec 2026" in the user's own format.
 * Also takes a full date and time from the API, and shows its local date.
 */
export const formatDate = (iso) =>
  new Date(iso.includes('T') ? iso : `${iso}T00:00`).toLocaleDateString(undefined, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

/** "2026-12-01" -> "Dec" (short) or "December 2026" (long) */
export const formatMonth = (isoDate, style) =>
  new Date(`${isoDate}T00:00`).toLocaleDateString(
    undefined,
    style === 'short' ? { month: 'short' } : { month: 'long', year: 'numeric' },
  )

/** Today as YYYY-MM-DD in local time (toISOString would give the UTC date). */
export function today() {
  const now = new Date()
  const pad = (number) => String(number).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

/** The academic year is taken to start in July. This only fills in forms. */
export function currentAcademicYear() {
  const now = new Date()
  const start = now.getFullYear() - (now.getMonth() >= 6 ? 0 : 1)
  return `${start}-${String((start + 1) % 100).padStart(2, '0')}`
}
