import { FileText } from 'lucide-react'
import { useCallback, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import DepartmentFilter from '../components/DepartmentFilter'
import DownloadButton from '../components/DownloadButton'
import Pager from '../components/Pager'
import SemesterFilter from '../components/SemesterFilter'
import { DeleteDialog, FormDialog, nameField } from '../components/dialogs'
import { Button, LoadState, PageHeader, inputClass } from '../components/ui'
import { formatDate } from '../dates'
import { MAX_MEGABYTES, checkSize } from '../files'
import { inDepartment, isChosen, listQuery } from '../semesters'
import { fileSize } from '../text'
import { useLoad } from '../useLoad'

const className = ({ subject, course, section, academic_year }) =>
  `${subject.name} (${course.code} ${section}, ${academic_year})`

async function upload({ assignment_id, title, file }) {
  checkSize(file)
  await api.notes.upload({ assignment_id, title, file })
}

export default function Notes() {
  const { user } = useAuth()
  const [classId, setClassId] = useState('')
  const [choice, setChoice] = useState('')
  const [department, setDepartment] = useState('')
  const [page, setPage] = useState(1)
  const { data: classes, reload: reloadClasses } = useLoad(api.notes.classes)
  const { data, error, reload } = useLoad(
    useCallback(
      () => api.notes.list(page, classId, listQuery(choice, department)),
      [page, classId, choice, department],
    ),
  )
  const [uploading, setUploading] = useState(false)
  const [deleting, setDeleting] = useState(null)

  const options = (classes ?? []).map((item) => ({
    value: String(item.id),
    label: className(item),
    canUpload: item.can_upload,
    semester: item.semester_number,
    course: item.course,
  }))
  const uploadOptions = options.filter(({ canUpload }) => canUpload)
  const shownOptions = options.filter(
    ({ semester, course }) => isChosen(choice, semester) && inDepartment(department, course),
  )

  function show(newClassId) {
    setClassId(newClassId)
    setPage(1)
  }

  function finish() {
    setUploading(false)
    setDeleting(null)
    reloadClasses()
    // A new note is on page 1, and the last page may have become empty.
    if (page === 1) reload()
    else setPage(1)
  }

  return (
    <>
      <PageHeader title="E-notes">
        {uploadOptions.length > 0 && (
          <Button onClick={() => setUploading(true)}>Upload notes</Button>
        )}
      </PageHeader>

      <div className="mb-4 flex flex-wrap gap-4 empty:hidden">
        {user.role === 'admin' && (
          <DepartmentFilter
            value={department}
            onChange={(value) => {
              setDepartment(value)
              show('')
            }}
          />
        )}
        <SemesterFilter
          allYears={user.role !== 'student'}
          semesters={data?.semesters ?? []}
          value={choice}
          onChange={(value) => {
            setChoice(value)
            show('')
          }}
        />
        {options.length > 1 && (
          <label className="block w-full max-w-md text-sm font-medium">
            Class
            <select
              value={classId}
              onChange={(event) => show(event.target.value)}
              className={inputClass}
            >
              <option value="">All classes</option>
              {shownOptions.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {!data ? (
        <LoadState error={error} />
      ) : data.total === 0 ? (
        <p className="text-slate-600">No notes yet.</p>
      ) : (
        <>
          <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
            {data.items.map((note) => (
              <li key={note.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
                <FileText aria-hidden="true" className="shrink-0 text-teal-800" />
                <div className="min-w-0 flex-1">
                  <h2 className="font-medium break-words">{note.title}</h2>
                  <p className="text-sm text-slate-600">{className(note.assignment)}</p>
                  <p className="text-sm text-slate-600">
                    {note.assignment.teacher.full_name}, {formatDate(note.created_at)}, PDF,{' '}
                    {fileSize(note.size)}
                  </p>
                </div>
                <div className="flex w-full gap-4 pl-10 sm:w-auto sm:pl-0">
                  <DownloadButton name={note.title} onDownload={() => api.notes.download(note)} />
                  {note.can_delete && (
                    <button
                      onClick={() => setDeleting(note)}
                      aria-label={`Delete ${note.title}`}
                      className="text-sm font-medium text-red-700 hover:underline"
                    >
                      Delete
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <Pager
            page={page}
            total={data.total}
            pageSize={data.page_size}
            noun="note"
            onPage={setPage}
          />
        </>
      )}

      {uploading && (
        <FormDialog
          title="Upload notes"
          saveLabel="Upload"
          fields={[
            { name: 'assignment_id', label: 'Class', options: uploadOptions },
            { ...nameField, name: 'title', label: 'Title' },
            {
              name: 'file',
              label: `PDF file (up to ${MAX_MEGABYTES} MB)`,
              type: 'file',
              accept: 'application/pdf,.pdf',
            },
          ]}
          initial={{
            assignment_id: uploadOptions.some(({ value }) => value === classId) ? classId : '',
            title: '',
            file: null,
          }}
          onSave={upload}
          onDone={finish}
          onClose={() => setUploading(false)}
        />
      )}
      {deleting && (
        <DeleteDialog
          name={`"${deleting.title}"`}
          note="Students will not be able to download it any more."
          onDelete={() => api.notes.remove(deleting.id)}
          onDone={finish}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
