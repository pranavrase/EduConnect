import { api } from '../api'
import { useLoad } from '../useLoad'
import { inputClass } from './ui'

/** A drop-down for the admin to show one department. `value` is its id, or '' for all. */
export default function DepartmentFilter({ value, onChange }) {
  const { data: departments } = useLoad(api.departments.list)

  return (
    <label className="block w-full text-sm font-medium sm:w-80">
      Department
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={inputClass}
      >
        <option value="">All departments</option>
        {(departments ?? []).map(({ id, name }) => (
          <option key={id} value={String(id)}>
            {name}
          </option>
        ))}
      </select>
    </label>
  )
}
