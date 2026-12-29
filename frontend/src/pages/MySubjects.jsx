import { api } from '../api'
import SemesterSections from '../components/SemesterSections'
import { LoadState, PageHeader, Table } from '../components/ui'
import { useLoad } from '../useLoad'

export default function MySubjects() {
  const { data: subjects, error } = useLoad(api.mySubjects)

  return (
    <>
      <PageHeader title="My subjects" />
      {!subjects ? (
        <LoadState error={error} />
      ) : subjects.length === 0 ? (
        <p className="text-slate-600">You are not enrolled in any subjects yet.</p>
      ) : (
        <SemesterSections items={subjects}>
          {(rows) => (
            <Table
              actions={false}
              columns={[
                { label: 'Code' },
                { label: 'Subject' },
                { label: 'Year' },
                { label: 'Teacher' },
              ]}
            >
              {rows.map((item) => (
                <tr key={item.id}>
                  <td className="whitespace-nowrap">{item.subject.code}</td>
                  <td>{item.subject.name}</td>
                  <td className="whitespace-nowrap">{item.academic_year}</td>
                  <td>{item.teacher.full_name}</td>
                </tr>
              ))}
            </Table>
          )}
        </SemesterSections>
      )}
    </>
  )
}
