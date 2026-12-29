import { Link } from 'react-router'

export const inputClass =
  'mt-1 w-full rounded-md border border-slate-400 bg-white px-3 py-2 focus:outline-2 focus:outline-teal-700'

const BUTTON_STYLES = {
  primary: 'bg-teal-800 text-white hover:bg-teal-900',
  secondary: 'border border-slate-400 bg-white hover:bg-slate-100',
  danger: 'bg-red-700 text-white hover:bg-red-800',
}

export function Button({ variant = 'primary', className = '', ...props }) {
  return (
    <button
      type="button"
      className={`rounded-md px-4 py-2 font-medium disabled:opacity-60 ${BUTTON_STYLES[variant]} ${className}`}
      {...props}
    />
  )
}

/** Edit and Delete for one row. `name` tells screen readers which row it is. */
export function RowActions({ name, onEdit, onDelete }) {
  return (
    <div className="flex justify-end gap-4 text-sm font-medium">
      <button onClick={onEdit} aria-label={`Edit ${name}`} className="text-teal-800 hover:underline">
        Edit
      </button>
      <button onClick={onDelete} aria-label={`Delete ${name}`} className="text-red-700 hover:underline">
        Delete
      </button>
    </div>
  )
}

export function BackLink({ to, children }) {
  return (
    <Link to={to} className="text-sm font-medium text-teal-800 hover:underline">
      {children}
    </Link>
  )
}

export function PageHeader({ title, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {children}
    </div>
  )
}

/** Shown in place of a page's data until it has loaded. */
export function LoadState({ error }) {
  return error ? (
    <p role="alert" className="text-red-700">
      {error.message}
    </p>
  ) : (
    <p className="text-slate-600">Loading…</p>
  )
}

/**
 * `columns` are { label, className }; children are the table rows.
 * Set `actions` to false when the rows have no buttons.
 */
export function Table({ columns, actions = true, children }) {
  return (
    <div className="relative overflow-x-auto rounded-md border border-slate-200 bg-white">
      <table className="w-full text-left [&_td]:px-4 [&_td]:py-3 [&_th]:px-4 [&_th]:py-2.5">
        <thead className="border-b border-slate-200 text-sm text-slate-600">
          <tr>
            {columns.map(({ label, className }) => (
              <th key={label} className={`font-medium ${className ?? ''}`}>
                {label}
              </th>
            ))}
            {actions && (
              <th>
                <span className="sr-only">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">{children}</tbody>
      </table>
    </div>
  )
}
