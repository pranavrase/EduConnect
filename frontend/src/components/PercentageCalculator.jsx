import { useId, useState } from 'react'
import { inputClass } from './ui'

/** "(SGPA - 0.75) x 10", from the rule that the API sends */
export const ruleText = ({ factor, deduction }) =>
  deduction ? `(SGPA - ${deduction}) x ${factor}` : `SGPA x ${factor}`

/** Turns any SGPA or CGPA into a percentage, also from semesters not in EduConnect */
export default function PercentageCalculator({ rule }) {
  const [average, setAverage] = useState('')
  const resultId = useId()
  const value = Number(average)
  const valid = average !== '' && value >= 0 && value <= 10
  const percentage = Math.max(0, (value - rule.deduction) * rule.factor)

  return (
    <section className="mt-8 max-w-md rounded-md border border-slate-200 bg-white p-5">
      <h2 className="font-semibold">SGPA to percentage</h2>
      <label className="mt-3 block text-sm font-medium">
        SGPA or CGPA (0 to 10)
        <input
          type="number"
          inputMode="decimal"
          min="0"
          max="10"
          step="0.01"
          value={average}
          onChange={(event) => setAverage(event.target.value)}
          aria-describedby={resultId}
          className={inputClass}
        />
      </label>
      <p id={resultId} role="status" className="mt-3">
        {valid ? (
          <strong className="text-2xl font-semibold tabular-nums">{percentage.toFixed(2)}%</strong>
        ) : (
          <span className="text-slate-600">
            {average === '' ? 'Type a number to see the percentage.' : 'It must be from 0 to 10.'}
          </span>
        )}
      </p>
      <p className="mt-3 text-sm text-slate-600">
        Percentage = {ruleText(rule)}, the rule printed on your grade report.
      </p>
    </section>
  )
}
