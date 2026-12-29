import { Eye, EyeOff } from 'lucide-react'
import { useId, useState } from 'react'
import { inputClass } from './ui'

/** A password field with a button to show what was typed */
export default function PasswordInput({ label, ...props }) {
  const id = useId()
  const [shown, setShown] = useState(false)
  const Icon = shown ? EyeOff : Eye

  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type={shown ? 'text' : 'password'}
          required
          className={`${inputClass} pr-11`}
          {...props}
        />
        <button
          type="button"
          onClick={() => setShown(!shown)}
          aria-label={shown ? 'Hide password' : 'Show password'}
          className="absolute inset-y-0 right-0 mt-1 px-3 text-slate-600 hover:text-slate-900"
        >
          <Icon aria-hidden="true" size={18} />
        </button>
      </div>
    </div>
  )
}
