import { ALL_SEMESTERS, yearName, yearOf } from '../semesters'
import { inputClass } from './ui'

/**
 * A drop-down to show one year or one semester. `semesters` are the numbers that
 * occur in the list. With fewer than two there is nothing to choose. Staff get
 * `allYears`: every semester, also those without data yet.
 */
export default function SemesterFilter({ semesters, value, onChange, allYears = false }) {
  const numbers = [...new Set([...semesters, ...(allYears ? ALL_SEMESTERS : [])])].sort(
    (a, b) => a - b,
  )
  if (numbers.length < 2 && !value) return null
  const years = [...new Set(numbers.map(yearOf))]

  return (
    <label className="block w-full text-sm font-medium sm:w-56">
      Year or semester
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={inputClass}
      >
        <option value="">All years</option>
        {years.map((year) => (
          <optgroup key={year} label={yearName(year)}>
            <option value={`year=${year}`}>{yearName(year)}, all</option>
            {numbers
              .filter((number) => yearOf(number) === year)
              .map((number) => (
                <option key={number} value={`semester=${number}`}>
                  Semester {number}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </label>
  )
}
