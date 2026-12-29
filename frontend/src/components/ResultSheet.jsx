import { useState } from 'react'
import { isChosen, semesterName } from '../semesters'
import { plural } from '../text'
import { ruleText } from './PercentageCalculator'
import SemesterFilter from './SemesterFilter'
import { Table } from './ui'

/** A student's results by semester. Used by the student and by the admin. */
export default function ResultSheet({ results }) {
  const { semesters, cgpa, percentage, percentage_rule } = results
  const [choice, setChoice] = useState('')

  if (semesters.length === 0) {
    return <p className="text-slate-600">Not enrolled in any subjects yet.</p>
  }
  return (
    <>
      <p className="text-lg">
        CGPA: <strong className="tabular-nums">{cgpa === null ? 'not yet' : cgpa.toFixed(2)}</strong>
        {percentage !== null && (
          <span className="text-slate-600 tabular-nums"> ({percentage.toFixed(2)}%)</span>
        )}
      </p>
      <div className="mt-4">
        <SemesterFilter
          semesters={semesters.map(({ number }) => number)}
          value={choice}
          onChange={setChoice}
        />
      </div>
      {semesters
        .filter(({ number }) => isChosen(choice, number))
        .map((semester) => (
          <section key={semester.number} className="mt-8">
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-3">
              <h2 className="text-lg font-semibold">{semesterName(semester.number)}</h2>
              <span>
                {semester.sgpa === null ? (
                  'SGPA appears when all subjects are published'
                ) : (
                  <>
                    SGPA: <strong className="tabular-nums">{semester.sgpa.toFixed(2)}</strong>
                    <span className="text-slate-600 tabular-nums">
                      {' '}
                      ({semester.percentage.toFixed(2)}%)
                    </span>
                  </>
                )}
              </span>
            </div>
            <Table
              actions={false}
              columns={[
                { label: 'Subject' },
                // On phones the credits stand below the subject.
                { label: 'Credits', className: 'hidden text-right sm:table-cell' },
                { label: 'Marks', className: 'text-right' },
                { label: 'Grade' },
              ]}
            >
              {semester.subjects.map(({ subject, credits, academic_year, marks, result }) => (
                <tr key={subject.id}>
                  <td>
                    {subject.name}
                    <div className="text-sm text-slate-600">
                      {subject.code}, {academic_year}
                      <span className="sm:hidden">, {plural(credits, 'credit')}</span>
                    </div>
                    {marks.length > 0 && <Parts marks={marks} />}
                  </td>
                  <td className="hidden text-right tabular-nums sm:table-cell">{credits}</td>
                  {result ? (
                    <>
                      <td className="text-right whitespace-nowrap tabular-nums">
                        <span className="font-medium">{result.total}</span>
                        <span className="text-slate-600"> of {result.maximum}</span>
                      </td>
                      <td className={result.passed ? '' : 'font-medium text-red-700'}>
                        {result.grade}
                        {!result.passed && ' (fail)'}
                      </td>
                    </>
                  ) : (
                    <td colSpan={2} className="text-slate-600">
                      Not published yet
                    </td>
                  )}
                </tr>
              ))}
            </Table>
          </section>
        ))}
      <p className="mt-6 text-sm text-slate-600">
        Theory needs 40% to pass and college practicals need 50%. AB in the marks of a part means
        absent. SGPA and CGPA are out of 10 and weighted by credits. CGPA covers only semesters with
        an SGPA. Percentage = {ruleText(percentage_rule)}, and the same for CGPA.
      </p>
    </>
  )
}

/** "Assignment 8/10" for each part of the marks */
function Parts({ marks }) {
  return (
    <ul className="mt-1 flex flex-wrap gap-x-4 text-sm text-slate-600">
      {marks.map(({ key, label, score, maximum, absent }) => (
        <li key={key} className="whitespace-nowrap">
          {label}{' '}
          <span className="text-slate-900 tabular-nums">{absent ? 'AB' : `${score}/${maximum}`}</span>
        </li>
      ))}
    </ul>
  )
}
