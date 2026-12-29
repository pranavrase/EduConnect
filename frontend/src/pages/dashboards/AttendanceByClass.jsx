import { BarList } from '../../components/charts'

/** `linkTo` gives the page of a class. Leave it out when the user may not open them. */
export default function AttendanceByClass({ classes, minimum, linkTo }) {
  if (classes.length === 0) return <p className="text-slate-600">No classes this year yet.</p>
  return (
    <BarList
      max={100}
      limit={{ value: minimum, label: `${minimum}% needed` }}
      items={classes.map((item) => ({
        key: item.id,
        name: item.subject.name,
        detail: `${item.course.code} ${item.section}`,
        to: linkTo?.(item),
        value: item.attendance,
        text: item.attendance === null ? 'No attendance yet' : `${item.attendance}%`,
        low: item.attendance_is_low,
        lowText: `Below ${minimum}%`,
      }))}
    />
  )
}
