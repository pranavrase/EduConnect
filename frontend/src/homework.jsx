import { formatDate } from './dates'

const COLORS = {
  green: 'bg-teal-100 text-teal-950',
  amber: 'bg-amber-100 text-amber-950',
  red: 'bg-red-100 text-red-900',
  gray: 'bg-slate-200 text-slate-800',
}

function describe(submission, homework) {
  if (submission?.score != null) return [`${submission.score} of ${homework.max_marks}`, 'green']
  if (submission) return submission.is_late ? ['Submitted late', 'amber'] : ['Submitted', 'gray']
  return homework.is_over ? ['Not submitted', 'red'] : ['Not submitted yet', 'amber']
}

/** Where one student's work stands. `homework` is what the teacher set. */
export function WorkStatus({ submission, homework }) {
  const [label, color] = describe(submission, homework)
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium whitespace-nowrap ${COLORS[color]}`}>
      {label}
    </span>
  )
}

export const dueText = ({ due_on, is_over }) => `${is_over ? 'Was due' : 'Due'} ${formatDate(due_on)}`

export const className = ({ subject, course, section }) =>
  `${subject.name} (${course.code} ${section})`

/** Shown as typed, with line breaks */
export function Instructions({ children }) {
  return <p className="mt-3 break-words whitespace-pre-line">{children}</p>
}
