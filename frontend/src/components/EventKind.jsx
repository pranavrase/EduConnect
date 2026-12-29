import { EVENT_KINDS } from '../calendar'

export default function EventKind({ kind }) {
  const { label, style } = EVENT_KINDS[kind]
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium whitespace-nowrap ${style}`}>
      {label}
    </span>
  )
}
