import { useState } from 'react'
import { api } from '../api'
import { FormDialog } from '../components/dialogs'
import { Button, LoadState, PageHeader } from '../components/ui'
import { formatDate } from '../dates'
import { useLoad } from '../useLoad'

const RATINGS = [
  { value: '5', label: '5, excellent' },
  { value: '4', label: '4, good' },
  { value: '3', label: '3, average' },
  { value: '2', label: '2, weak' },
  { value: '1', label: '1, poor' },
]

/** The student rates each of their classes, once and without their name */
export default function MyFeedback() {
  const { data, error, reload } = useLoad(api.feedback.mine)
  const [rating, setRating] = useState(null)

  return (
    <>
      <PageHeader title="Teacher feedback" />
      {!data ? (
        <LoadState error={error} />
      ) : (
        <>
          <p className="mb-4 max-w-2xl text-slate-600">
            Your answers are saved without your name. Teachers see only the averages and the
            comments, after the last day, and only if at least {data.min_responses} students answer.
          </p>
          {data.classes.length === 0 ? (
            <p>Feedback is not open for your classes now.</p>
          ) : (
            <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
              {data.classes.map(({ round_id, closes_on, assignment, given }) => (
                <li
                  key={assignment.id}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 p-4"
                >
                  <div className="min-w-0">
                    <h2 className="font-medium break-words">{assignment.subject.name}</h2>
                    <p className="text-sm text-slate-600">
                      {assignment.teacher.full_name}, open until {formatDate(closes_on)}
                    </p>
                  </div>
                  {given ? (
                    <span className="rounded bg-teal-100 px-2 py-0.5 text-sm font-medium text-teal-950">
                      Feedback given
                    </span>
                  ) : (
                    <Button
                      aria-label={`Give feedback: ${assignment.subject.name}`}
                      onClick={() => setRating({ round_id, assignment })}
                    >
                      Give feedback
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {rating && (
        <FormDialog
          title={`Feedback: ${rating.assignment.subject.name}`}
          saveLabel="Send feedback"
          fields={[
            ...data.questions.map(({ key, text }) => ({
              name: key,
              label: text,
              options: RATINGS,
            })),
            {
              name: 'comment',
              label: 'Comment (you can leave this empty)',
              rows: 3,
              maxLength: 1000,
              required: false,
            },
          ]}
          initial={{
            ...Object.fromEntries(data.questions.map(({ key }) => [key, ''])),
            comment: '',
          }}
          onSave={({ comment, ...ratings }) =>
            api.feedback.give({
              round_id: rating.round_id,
              assignment_id: rating.assignment.id,
              comment,
              ...Object.fromEntries(
                Object.entries(ratings).map(([key, value]) => [key, Number(value)]),
              ),
            })
          }
          onDone={() => {
            setRating(null)
            reload()
          }}
          onClose={() => setRating(null)}
        >
          <p className="mt-2 text-slate-600">
            For {rating.assignment.teacher.full_name}. You cannot change it after sending. Do not
            write your name in the comment.
          </p>
        </FormDialog>
      )}
    </>
  )
}
