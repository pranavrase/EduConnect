/** Weekday 1 is Monday, like in the API. There are no classes on Sunday (7). */
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

export const currentWeekday = () => new Date().getDay() || 7

/** Is it now between "09:00" and "09:50"? */
export function isNow({ starts, ends }) {
  if (!starts) return false
  const now = new Date().toTimeString().slice(0, 5)
  return starts <= now && now < ends
}

/** What a user wants to know next to the subject: who teaches it, or which class it is */
export const slotDetail = ({ assignment }, role) =>
  role === 'student' || role === 'section'
    ? assignment.teacher.full_name
    : `${assignment.course.code} ${assignment.section}`
