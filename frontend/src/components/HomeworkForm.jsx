import { api } from '../api'
import { className } from '../homework'
import { FormDialog, nameField } from './dialogs'

const FIELDS = [
  { ...nameField, name: 'title', label: 'Title' },
  { name: 'instructions', label: 'What to do', rows: 5, maxLength: 5000 },
  { name: 'due_on', label: 'Due date (last day)', type: 'date' },
  { name: 'max_marks', label: 'Marks out of', type: 'number', min: 1, max: 100, step: 1 },
  {
    name: 'allow_late',
    label: 'Late work',
    options: [
      { value: 'true', label: 'Accept, and show it as late' },
      { value: 'false', label: 'Do not accept' },
    ],
  },
]

/** Set new work for one of `classes`, or edit `homework` */
export default function HomeworkForm({ classes, homework, ...props }) {
  function save({ assignment_id, title, instructions, due_on, max_marks, allow_late }) {
    const data = {
      title,
      instructions,
      due_on,
      max_marks: Number(max_marks),
      allow_late: String(allow_late) === 'true',
    }
    return homework
      ? api.homework.update(homework.id, data)
      : api.homework.create({ ...data, assignment_id: Number(assignment_id) })
  }

  const classField = {
    name: 'assignment_id',
    label: 'Class',
    options: classes?.map((item) => ({ value: item.id, label: className(item) })),
  }
  return (
    <FormDialog
      title={homework ? 'Edit assignment' : 'New assignment'}
      fields={homework ? FIELDS : [classField, ...FIELDS]}
      initial={
        homework
          ? { ...homework, allow_late: String(homework.allow_late) }
          : {
              assignment_id: classes.length === 1 ? classes[0].id : '',
              title: '',
              instructions: '',
              due_on: '',
              max_marks: 10,
              allow_late: 'true',
            }
      }
      onSave={save}
      {...props}
    />
  )
}
