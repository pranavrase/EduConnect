import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../../api'
import { useAuth } from '../../auth'
import DepartmentFilter from '../../components/DepartmentFilter'
import HomeworkForm from '../../components/HomeworkForm'
import Pager from '../../components/Pager'
import SemesterFilter from '../../components/SemesterFilter'
import { Button, LoadState, PageHeader, Table } from '../../components/ui'
import { currentAcademicYear } from '../../dates'
import { className, dueText } from '../../homework'
import { listQuery } from '../../semesters'
import { useLoad } from '../../useLoad'

const noClasses = async () => []

/** Assignments, as teachers and the admin see them */
export default function HomeworkList() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [choice, setChoice] = useState('')
  const [department, setDepartment] = useState('')
  const { data, error, reload } = useLoad(
    useCallback(
      () => api.homework.list(page, listQuery(choice, department)),
      [page, choice, department],
    ),
  )
  // The admin only looks, so there is no class to set work for.
  const { data: classes } = useLoad(user.role === 'admin' ? noClasses : api.myClasses)
  const [creating, setCreating] = useState(false)
  const current = (classes ?? []).filter((c) => c.academic_year === currentAcademicYear())

  function finish() {
    setCreating(false)
    if (page === 1) reload()
    else setPage(1)
  }

  return (
    <>
      <PageHeader title="Assignments">
        {current.length > 0 && <Button onClick={() => setCreating(true)}>New assignment</Button>}
      </PageHeader>
      {data && (
        <div className="mb-4 flex flex-wrap gap-4">
          {user.role === 'admin' && (
            <DepartmentFilter
              value={department}
              onChange={(value) => {
                setDepartment(value)
                setPage(1)
              }}
            />
          )}
          <SemesterFilter
            allYears
            semesters={data.semesters}
            value={choice}
            onChange={(value) => {
              setChoice(value)
              setPage(1)
            }}
          />
        </div>
      )}
      {!data ? (
        <LoadState error={error} />
      ) : data.total === 0 ? (
        <p className="text-slate-600">No assignments yet.</p>
      ) : (
        <>
          <Table
            actions={false}
            columns={[
              { label: 'Assignment' },
              { label: 'Submitted', className: 'text-right' },
              { label: 'To mark', className: 'text-right' },
            ]}
          >
            {data.items.map((homework) => (
              <tr key={homework.id}>
                <td>
                  <Link
                    to={`/${user.role}/assignments/${homework.id}`}
                    className="font-medium break-words text-teal-800 hover:underline"
                  >
                    {homework.title}
                  </Link>
                  <div className="text-sm text-slate-600">{className(homework.assignment)}</div>
                  <div className="text-sm text-slate-600">{dueText(homework)}</div>
                </td>
                <td className="text-right whitespace-nowrap tabular-nums">
                  {homework.submitted} of {homework.assignment.student_count}
                </td>
                <td
                  className={`text-right tabular-nums ${homework.to_mark > 0 ? 'font-semibold' : ''}`}
                >
                  {homework.to_mark}
                </td>
              </tr>
            ))}
          </Table>
          <Pager
            page={page}
            total={data.total}
            pageSize={data.page_size}
            noun="assignment"
            onPage={setPage}
          />
        </>
      )}
      {creating && (
        <HomeworkForm classes={current} onDone={finish} onClose={() => setCreating(false)} />
      )}
    </>
  )
}
