// One drop-down picks the course and semester together, as "courseId:number".
export const semesterOptions = (courses) =>
  courses.flatMap(({ id, code, semester_count }) =>
    Array.from({ length: semester_count }, (_, index) => ({
      value: `${id}:${index + 1}`,
      label: `${code}, semester ${index + 1}`,
    })),
  )

export function parseSemester(value) {
  const [course_id, semester_number] = value.split(':').map(Number)
  return { course_id, semester_number }
}

// Two semesters make a year of study.
export const yearOf = (semester) => Math.ceil(semester / 2)

// B.Tech has four years.
export const ALL_SEMESTERS = [1, 2, 3, 4, 5, 6, 7, 8]

const ENDINGS = { 1: 'st', 2: 'nd', 3: 'rd' }
export const yearName = (year) => `${year}${ENDINGS[year] ?? 'th'} year`

/** 7 -> "4th year, semester 7" */
export const semesterName = (number) => `${yearName(yearOf(number))}, semester ${number}`

// A choice is '' for everything, or such as 'year=4' or 'semester=7'. The API
// takes it in the URL just like that.
export function isChosen(choice, semester) {
  const [kind, number] = choice.split('=')
  if (!choice) return true
  return Number(number) === (kind === 'year' ? yearOf(semester) : semester)
}

/** The same choice and a department (an id or ''), for the URL of a list */
export const listQuery = (choice, department) =>
  [choice, department && `department_id=${department}`].filter(Boolean).join('&')

/** Does a course belong to the chosen department? */
export const inDepartment = (department, course) =>
  !department || course.department_id === Number(department)
