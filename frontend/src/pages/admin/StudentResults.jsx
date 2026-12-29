import { useCallback } from 'react'
import { useParams } from 'react-router'
import { api } from '../../api'
import ResultSheet from '../../components/ResultSheet'
import { BackLink, LoadState } from '../../components/ui'
import { useLoad } from '../../useLoad'

export default function StudentResults() {
  const { studentId } = useParams()
  const { data, error } = useLoad(
    useCallback(() => api.results.ofStudent(studentId), [studentId]),
  )

  return (
    <>
      <BackLink to="/admin/students">All students</BackLink>
      {!data ? (
        <div className="mt-4">
          <LoadState error={error} />
        </div>
      ) : (
        <>
          <h1 className="mt-2 text-2xl font-semibold">{data.full_name}: results</h1>
          <p className="mt-1 mb-6 text-slate-600">
            {data.roll_number}, {data.course.name}
          </p>
          <ResultSheet results={data} />
        </>
      )}
    </>
  )
}
