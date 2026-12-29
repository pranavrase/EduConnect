import { plural } from './text'

/** What the student can do about a low percentage */
export const lowAdvice = (stats, minimum) =>
  `Attend the next ${plural(stats.classes_needed, 'class', 'classes')} without a miss to reach ${minimum}%.`

export function Percentage({ stats, minimum }) {
  if (stats.percentage === null) return <span className="text-slate-600">No classes yet</span>
  return (
    <span className="whitespace-nowrap tabular-nums">
      {stats.is_low && (
        <span className="mr-2 rounded bg-red-100 px-2 py-0.5 text-sm font-medium text-red-800">
          Below {minimum}%
        </span>
      )}
      {stats.percentage}%
    </span>
  )
}
