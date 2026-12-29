import { useState } from 'react'
import { isChosen, semesterName } from '../semesters'
import SemesterFilter from './SemesterFilter'

const ownSemester = (item) => item.semester_number

/**
 * A list under one heading per semester, latest first, with a filter above it.
 * `filters` are shown next to it. `children` is a function that shows the items of one semester.
 */
export default function SemesterSections({ items, semesterOf = ownSemester, allYears, filters, children }) {
  const [choice, setChoice] = useState('')
  const all = [...new Set(items.map(semesterOf))].sort((a, b) => b - a)
  const shown = all.filter((number) => isChosen(choice, number))

  const semesterFilter = (
    <SemesterFilter semesters={all} value={choice} onChange={setChoice} allYears={allYears} />
  )

  return (
    <>
      {filters ? (
        <div className="flex flex-wrap gap-4">
          {filters}
          {semesterFilter}
        </div>
      ) : (
        semesterFilter
      )}
      {shown.length === 0 && (
        <p className="mt-6 text-slate-600">Nothing here for this choice yet.</p>
      )}
      {shown.map((number) => (
        <section key={number} className="mt-6 first:mt-0">
          <h2 className="mb-3 text-lg font-semibold">{semesterName(number)}</h2>
          {children(items.filter((item) => semesterOf(item) === number))}
        </section>
      ))}
    </>
  )
}
