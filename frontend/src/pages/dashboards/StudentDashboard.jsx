import { lowAdvice } from '../../attendance'
import { BarList, Panel, Stat, StatRow } from '../../components/charts'
import { formatMoney } from '../../money'
import { plural } from '../../text'

export default function StudentDashboard({ data }) {
  const { minimum, subjects, results } = data
  const low = subjects.filter(({ stats }) => stats.is_low)
  // The dashed line makes sense only if every subject needs the same to pass.
  const passLimits = new Set(results.map(({ pass_percent }) => pass_percent))
  const overdue = Number(data.fee_overdue) > 0

  return (
    <>
      <StatRow>
        <Stat
          label="Attendance"
          value={data.attendance === null ? 'No data' : `${data.attendance}%`}
          alert={low.length > 0}
          note={low.length > 0 && `Below ${minimum}% in ${plural(low.length, 'subject')}`}
        />
        <Stat
          label="CGPA"
          value={data.cgpa ?? 'Not ready'}
          note={data.cgpa === null && 'Shown when all results of a semester are published'}
        />
        <Stat
          label="Fees to pay"
          value={formatMoney(data.fee_balance)}
          alert={overdue}
          note={overdue && `${formatMoney(data.fee_overdue)} overdue`}
        />
      </StatRow>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Attendance by subject">
          {subjects.length > 0 ? (
            <>
              <BarList
                max={100}
                limit={{ value: minimum, label: `${minimum}% needed` }}
                items={subjects.map(({ assignment_id, subject, stats }) => ({
                  key: assignment_id,
                  name: subject.name,
                  detail: stats.held > 0 && `${stats.attended} of ${stats.held} classes`,
                  to: `/student/attendance/${assignment_id}`,
                  value: stats.percentage,
                  text: stats.percentage === null ? 'No classes yet' : `${stats.percentage}%`,
                  low: stats.is_low,
                  lowText: `Below ${minimum}%`,
                }))}
              />
              {low.length > 0 && (
                <ul className="mt-5 space-y-1 border-t border-slate-200 pt-4 text-sm">
                  {low.map(({ assignment_id, subject, stats }) => (
                    <li key={assignment_id}>
                      <span className="font-medium">{subject.name}:</span> {lowAdvice(stats, minimum)}
                    </li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <p className="text-slate-600">You are not enrolled in any subjects this year.</p>
          )}
        </Panel>
        <Panel
          title={results.length > 0 ? `Semester ${data.results_semester} marks` : 'Marks'}
          note={results.length > 0 && 'Total of each subject'}
        >
          {results.length > 0 ? (
            <BarList
              max={100}
              limit={
                passLimits.size === 1
                  ? { value: results[0].pass_percent, label: `${results[0].pass_percent}% needed to pass` }
                  : undefined
              }
              items={results.map(({ subject, total, maximum, passed }) => ({
                key: subject.id,
                name: subject.name,
                to: '/student/results',
                value: (100 * total) / maximum,
                text: `${total} of ${maximum}`,
                low: !passed,
                lowText: 'Fail',
              }))}
            />
          ) : (
            <p className="text-slate-600">No results are published yet.</p>
          )}
        </Panel>
      </div>
    </>
  )
}
