import { Link } from 'react-router'

/** A white box with a heading, for one chart or table of a dashboard */
export function Panel({ title, note, children }) {
  return (
    <section className="min-w-0 rounded-md border border-slate-200 bg-white p-5">
      <h2 className="font-semibold">{title}</h2>
      {note && <p className="mt-0.5 text-sm text-slate-600">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

/** One headline number. `alert` marks a note that needs attention. */
export function Stat({ label, value, note, alert = false }) {
  return (
    <div className="rounded-md border border-slate-200 bg-white p-5">
      <dt className="text-sm text-slate-600">{label}</dt>
      <dd>
        <div className="mt-1 text-2xl font-semibold">{value}</div>
        {note && (
          <div className={`mt-1 text-sm ${alert ? 'font-medium text-red-800' : 'text-slate-600'}`}>
            {note}
          </div>
        )}
      </dd>
    </div>
  )
}

export function StatRow({ children }) {
  return (
    <dl className="mb-6 grid gap-4 sm:grid-cols-[repeat(auto-fit,minmax(12rem,1fr))]">{children}</dl>
  )
}

/**
 * Horizontal bars, one per item: { key, name, detail, to, value, text, low, lowText }.
 * The number is always written next to its bar, so nothing depends on color.
 * `limit` ({ value, label }) draws a dashed line, such as the 75% rule.
 * An item whose `value` is null has no bar, only its `text`.
 */
export function BarList({ items, max, limit }) {
  return (
    <>
      {limit && (
        <p className="mb-3 flex items-center gap-2 text-sm text-slate-600">
          <span aria-hidden="true" className="h-4 border-l-2 border-dashed border-slate-600" />
          {limit.label}
        </p>
      )}
      <ul className="space-y-4">
        {items.map(({ key, name, detail, to, value, text, low, lowText }) => (
          <li key={key}>
            <div className="flex items-baseline justify-between gap-4">
              <div className="min-w-0">
                {to ? (
                  <Link to={to} className="font-medium text-teal-800 hover:underline">
                    {name}
                  </Link>
                ) : (
                  <span className="font-medium">{name}</span>
                )}
                {detail && <span className="ml-2 text-sm text-slate-600">{detail}</span>}
              </div>
              <div className="shrink-0 text-right tabular-nums">
                {low && <span className="mr-2 text-sm font-medium text-red-800">{lowText}</span>}
                {text}
              </div>
            </div>
            {value !== null && (
              <div
                aria-hidden="true"
                className={`relative mt-1.5 h-2.5 rounded-r ${low ? 'bg-red-100' : 'bg-teal-100'}`}
              >
                <div
                  className={`h-full rounded-r ${low ? 'bg-red-600' : 'bg-teal-600'}`}
                  style={{ width: `${max ? (100 * value) / max : 0}%` }}
                />
                {limit && (
                  <div
                    className="absolute -inset-y-1 border-l-2 border-dashed border-slate-600"
                    style={{ left: `${(100 * limit.value) / max}%` }}
                  />
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}

/**
 * Upright bars for values over time: { key, label, fullLabel, value, short, text }.
 * `short` stands on the bar. `text` is the exact value, shown on hover or
 * keyboard focus and in the table below the chart.
 */
export function ColumnChart({ items, labelHeading, valueHeading }) {
  const max = Math.max(...items.map((item) => item.value))
  return (
    <>
      <ol className="flex border-b border-slate-300">
        {items.map(({ key, fullLabel, value, short, text }) => (
          <li
            key={key}
            tabIndex={0}
            aria-label={`${fullLabel}: ${text}`}
            className="group relative flex h-48 flex-1 flex-col items-center justify-end rounded-t outline-teal-700 hover:bg-slate-50 focus-visible:outline-2"
          >
            <div className="pointer-events-none absolute top-0 z-10 hidden rounded bg-slate-900 px-2 py-1 text-center text-sm whitespace-nowrap text-white group-hover:block group-focus-visible:block">
              <div className="font-semibold">{text}</div>
              <div className="text-xs text-slate-300">{fullLabel}</div>
            </div>
            {value > 0 && (
              <>
                <div className="mb-1 text-xs text-slate-700 sm:text-sm">{short}</div>
                <div
                  className="w-6 rounded-t bg-teal-600 group-hover:bg-teal-700"
                  style={{ height: `${(65 * value) / max}%` }}
                />
              </>
            )}
          </li>
        ))}
      </ol>
      <div aria-hidden="true" className="mt-1.5 flex text-sm text-slate-600">
        {items.map(({ key, label }) => (
          <div key={key} className="flex-1 text-center">
            {label}
          </div>
        ))}
      </div>
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer font-medium text-teal-800">Show as a table</summary>
        <table className="mt-2 w-full text-left [&_td]:py-1.5 [&_th]:py-1.5">
          <thead className="border-b border-slate-200 text-slate-600">
            <tr>
              <th className="font-medium">{labelHeading}</th>
              <th className="text-right font-medium">{valueHeading}</th>
            </tr>
          </thead>
          <tbody>
            {items.map(({ key, fullLabel, text }) => (
              <tr key={key}>
                <td>{fullLabel}</td>
                <td className="text-right tabular-nums">{text}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  )
}
