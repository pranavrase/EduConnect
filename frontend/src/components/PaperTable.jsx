import { formatDate } from '../dates'
import { formatTimes } from '../exams'
import { Table } from './ui'

/** The exam timetable. `actions(paper)` gives the buttons of a row. */
export default function PaperTable({ papers, actions }) {
  return (
    <Table
      actions={Boolean(actions)}
      columns={[
        { label: 'Date' },
        { label: 'Time' },
        { label: 'Subject' },
        { label: 'Course' },
      ]}
    >
      {papers.map((paper) => (
        <tr key={paper.id}>
          <td className="whitespace-nowrap">{formatDate(paper.date)}</td>
          <td className="whitespace-nowrap tabular-nums">{formatTimes(paper)}</td>
          <td>
            <div className="font-medium">{paper.subject.name}</div>
            <div className="text-sm text-slate-600">{paper.subject.code}</div>
          </td>
          <td className="whitespace-nowrap">
            {paper.subject.course.code}, semester {paper.subject.semester_number}
          </td>
          {actions && <td>{actions(paper)}</td>}
        </tr>
      ))}
    </Table>
  )
}
