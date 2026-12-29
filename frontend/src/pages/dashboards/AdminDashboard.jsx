import { Link } from 'react-router'
import { BarList, ColumnChart, Panel, Stat, StatRow } from '../../components/charts'
import { formatMonth } from '../../dates'
import { formatMoney, formatMoneyShort } from '../../money'
import { plural } from '../../text'
import SemesterTable from './SemesterTable'

export default function AdminDashboard({ data }) {
  const courses = data.students_by_course
  const months = data.collected_by_month
  const collected = months.some(({ amount }) => Number(amount) > 0)

  return (
    <>
      {data.account_requests > 0 && (
        <p className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-300 bg-amber-50 p-4">
          <span className="font-medium">
            {plural(data.account_requests, 'account request')} waiting for you
          </span>
          <Link to="/admin/requests" className="font-medium text-teal-800 underline">
            Open requests
          </Link>
        </p>
      )}
      <StatRow>
        <Stat label="Students" value={data.students} />
        <Stat label="Faculty and HODs" value={data.faculty} />
        <Stat
          label="Classes"
          value={data.classes}
          note={`${data.classes_published} with published results`}
        />
        <Stat
          label="Fees pending"
          value={formatMoney(data.fees_pending)}
          alert={data.students_overdue > 0}
          note={
            data.students_overdue > 0
              ? `${formatMoney(data.fees_overdue)} overdue from ${plural(data.students_overdue, 'student')}`
              : 'Nothing is overdue'
          }
        />
      </StatRow>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Fees collected" note="Last 6 months, without reversed payments">
          {collected ? (
            <ColumnChart
              labelHeading="Month"
              valueHeading="Collected"
              items={months.map(({ month, amount }) => ({
                key: month,
                label: formatMonth(month, 'short'),
                fullLabel: formatMonth(month, 'long'),
                value: Number(amount),
                short: formatMoneyShort(amount),
                text: formatMoney(amount),
              }))}
            />
          ) : (
            <p className="text-slate-600">
              No payments in the last 6 months.{' '}
              <Link to="/admin/fees" className="font-medium text-teal-800 hover:underline">
                Go to fees
              </Link>
            </p>
          )}
        </Panel>
        <Panel title="Students by course">
          {courses.length > 0 ? (
            <BarList
              max={courses[0].students}
              items={courses.map(({ course, students }) => ({
                key: course.id,
                name: course.code,
                detail: course.name,
                to: `/admin/courses/${course.id}`,
                value: students,
                text: students,
              }))}
            />
          ) : (
            <p className="text-slate-600">
              No students yet.{' '}
              <Link to="/admin/students" className="font-medium text-teal-800 hover:underline">
                Add students
              </Link>
            </p>
          )}
        </Panel>
      </div>
      <SemesterTable
        rows={data.semesters}
        linkTo={(number) => `/admin/students?semester=${number}`}
        columns={[
          { label: 'Students', show: (row) => row.students },
          { label: 'Classes', show: (row) => row.classes },
          { label: 'Fees pending', show: (row) => formatMoney(row.fees_pending) },
        ]}
      />
    </>
  )
}
