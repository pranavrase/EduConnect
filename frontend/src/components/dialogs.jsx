import { useEffect, useId, useRef, useState } from 'react'
import { Button, inputClass } from './ui'

// Uses the browser's <dialog>, which handles focus and the Escape key.
function Dialog({ title, onClose, children }) {
  const ref = useRef(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    dialog.querySelector('input, select, textarea, button').focus()
    return () => dialog.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-lg p-6 shadow-xl backdrop:bg-slate-900/40"
    >
      <h2 id={titleId} className="text-lg font-semibold">
        {title}
      </h2>
      {children}
    </dialog>
  )
}

/** Runs an action, then closes the dialog, or shows the error and stays open. */
function useSubmit(action, onDone) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit() {
    setError('')
    setBusy(true)
    try {
      await action()
      onDone()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }
  return { error, busy, submit }
}

function Footer({ error, children }) {
  return (
    <>
      {error && (
        <p role="alert" className="mt-4 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="mt-6 flex justify-end gap-3">{children}</div>
    </>
  )
}

/**
 * Add or edit form. Each field is { name, label, ...input attributes }.
 * A field with `options` ([{ value, label }]) becomes a drop-down list, and one
 * with `rows` a box for longer text. With type "file" its value is the chosen File.
 * `options` can also be a function of the form's values. If they depend on another
 * field, that field has `clears`, the name of the field to empty when it changes.
 * Children are shown above the fields.
 */
export function FormDialog({
  title,
  fields,
  initial,
  saveLabel = 'Save',
  onSave,
  onDone,
  onClose,
  children,
}) {
  const [values, setValues] = useState(initial)
  const { error, busy, submit } = useSubmit(() => onSave(values), onDone)

  return (
    <Dialog title={title} onClose={onClose}>
      {children}
      <form
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
      >
        {fields.map(({ name, label, options, clears, ...attributes }) => {
          const props = {
            required: true,
            value: values[name],
            onChange: (event) =>
              setValues({
                ...values,
                [name]: event.target.value,
                ...(clears && { [clears]: '' }),
              }),
            className: inputClass,
            ...attributes,
          }
          return (
            <label key={name} className="mt-4 block text-sm font-medium">
              {label}
              {options ? (
                <select {...props}>
                  <option value="">Choose…</option>
                  {(typeof options === 'function' ? options(values) : options).map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              ) : attributes.rows ? (
                <textarea {...props} />
              ) : attributes.type === 'file' ? (
                // The browser does not let a page set the value of a file input.
                <input
                  {...props}
                  value={undefined}
                  onChange={(event) => setValues({ ...values, [name]: event.target.files[0] })}
                />
              ) : (
                <input {...props} />
              )}
            </label>
          )
        })}
        <Footer error={error}>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? 'Saving…' : saveLabel}
          </Button>
        </Footer>
      </form>
    </Dialog>
  )
}

/** Asks before an important action. Children explain what will happen. */
export function ConfirmDialog({
  title,
  confirmLabel,
  variant = 'primary',
  onConfirm,
  onDone,
  onClose,
  children,
}) {
  const { error, busy, submit } = useSubmit(onConfirm, onDone)

  return (
    <Dialog title={title} onClose={onClose}>
      <p className="mt-2 text-slate-600">{children}</p>
      <Footer error={error}>
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button variant={variant} onClick={submit} disabled={busy}>
          {confirmLabel}
        </Button>
      </Footer>
    </Dialog>
  )
}

export function DeleteDialog({ name, note, onDelete, ...props }) {
  return (
    <ConfirmDialog
      title={`Delete ${name}?`}
      confirmLabel="Delete"
      variant="danger"
      onConfirm={onDelete}
      {...props}
    >
      {note} This cannot be undone.
    </ConfirmDialog>
  )
}

// Same limits as the API, so most mistakes are caught before sending.
export const nameField = { name: 'name', label: 'Name', minLength: 2, maxLength: 120 }
export const codeField = {
  name: 'code',
  label: 'Code',
  minLength: 2,
  maxLength: 20,
  pattern: '[A-Za-z0-9][A-Za-z0-9 .\\-]*',
  title: 'Letters, numbers, spaces, dots and hyphens',
}
export const sectionField = {
  name: 'section',
  label: 'Section',
  maxLength: 5,
  pattern: '[A-Za-z0-9]+',
  title: 'Up to 5 letters or numbers, such as A',
}

export const mobileField = {
  name: 'mobile',
  label: 'Mobile number',
  type: 'tel',
  pattern: '[6-9][0-9]{9}',
  title: '10 digits, starting with 6, 7, 8 or 9',
  maxLength: 10,
}

/** Name, email, mobile and password fields for a person's login account. */
export const accountFields = (isNew) => [
  { ...nameField, name: 'full_name', label: 'Full name' },
  { name: 'email', label: 'Email', type: 'email', maxLength: 255, autoComplete: 'off' },
  // Optional here, as older accounts have no number.
  { ...mobileField, label: 'Mobile number (optional)', required: false, autoComplete: 'off' },
  {
    name: 'password',
    // Shown as plain text because the admin has to pass it on to the person.
    label: isNew ? 'First password' : 'New password (leave empty to keep the current one)',
    required: isNew,
    minLength: 8,
    maxLength: 128,
    autoComplete: 'off',
  },
]

export const statusField = {
  name: 'is_active',
  label: 'Account',
  options: [
    { value: 'true', label: 'Active' },
    { value: 'false', label: 'Disabled (cannot log in)' },
  ],
}
export const academicYearField = {
  name: 'academic_year',
  label: 'Academic year',
  pattern: '20[0-9]{2}-[0-9]{2}',
  title: 'Such as 2026-27',
}
