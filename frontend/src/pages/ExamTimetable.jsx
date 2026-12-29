import { api } from '../api'
import PaperTable from '../components/PaperTable'
import { LoadState, PageHeader } from '../components/ui'
import { useLoad } from '../useLoad'

/** For HODs and faculty: the papers of their department */
export default function ExamTimetable() {
  const { data, error } = useLoad(api.exams.timetable)

  return (
    <>
      <PageHeader title="Exam timetable" />
      {!data ? (
        <LoadState error={error} />
      ) : data.length === 0 ? (
        <p className="text-slate-600">Your department has no exams yet.</p>
      ) : (
        data.map(({ exam, papers }) => (
          <section key={exam.id} className="mb-8">
            <h2 className="text-lg font-semibold">
              {exam.name}, {exam.academic_year}
            </h2>
            <p className="mb-3 text-sm text-slate-600">
              {exam.released ? 'Final.' : 'Dates can still change.'}
            </p>
            <PaperTable papers={papers} />
          </section>
        ))
      )}
    </>
  )
}
