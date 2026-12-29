const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const TOKEN_KEY = 'educonnect_token'

// sessionStorage: the login ends when the browser tab is closed.
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// AuthProvider sets this, so an expired login sends the user to the login page
// no matter which request noticed it.
let handleExpiredLogin = () => {}
export const onExpiredLogin = (handler) => {
  handleExpiredLogin = handler
}

function errorMessage(detail) {
  if (typeof detail === 'string') return detail
  // FastAPI reports invalid input as a list of { loc: ['body', field], msg }.
  if (Array.isArray(detail) && detail[0]) {
    return `${detail[0].loc.at(-1)}: ${detail[0].msg}`.replaceAll('_', ' ')
  }
  return 'Something went wrong. Please try again.'
}

async function send(path, options = {}) {
  const token = tokenStore.get()
  const headers = { ...options.headers }
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(API_URL + path, { ...options, headers })
  } catch {
    throw new ApiError('Cannot reach the server. Is the API running?', 0)
  }

  if (!response.ok) {
    const data = await response.json().catch(() => null)
    if (response.status === 401 && token) handleExpiredLogin()
    throw new ApiError(errorMessage(data?.detail), response.status)
  }
  return response
}

async function request(path, options) {
  const response = await send(path, options)
  return response.status === 204 ? null : response.json()
}

/** Save a file from the API. A plain link would not send the login token. */
async function download(path, filename) {
  const response = await send(path)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

/** A file name without the characters that Windows does not allow */
const pdfName = (title) => `${title.replace(/[\\/:*?"<>|]/g, '-')}.pdf`

const sendJson = (method, path, body) =>
  request(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

// The same create, update and delete calls for each kind of record
const resource = (path) => ({
  create: (data) => sendJson('POST', path, data),
  update: (id, data) => sendJson('PUT', `${path}/${id}`, data),
  remove: (id) => request(`${path}/${id}`, { method: 'DELETE' }),
})

export const api = {
  departments: { ...resource('/departments'), list: () => request('/departments') },
  courses: {
    ...resource('/courses'),
    list: () => request('/courses'),
    get: (id) => request(`/courses/${encodeURIComponent(id)}`),
  },
  subjects: { ...resource('/subjects'), list: () => request('/subjects') },
  faculty: { ...resource('/faculty'), list: () => request('/faculty') },
  // The two public forms, which work without a login
  registration: {
    courses: () => request('/registration/courses'),
    register: (data) => sendJson('POST', '/registration', data),
    contactAdmin: (data) => sendJson('POST', '/registration/existing', data),
  },
  accountRequests: {
    list: (page, status, choice) =>
      request(
        `/account-requests?page=${page}${status && `&status=${status}`}${choice && `&${choice}`}`,
      ),
    approve: (id, data) => sendJson('POST', `/account-requests/${id}/approve`, data),
    reject: (id, data) => sendJson('POST', `/account-requests/${id}/reject`, data),
    remove: (id) => request(`/account-requests/${id}`, { method: 'DELETE' }),
  },
  receptionists: { ...resource('/receptionists'), list: () => request('/receptionists') },
  // A `choice` is a year or semester, see semesters.js.
  students: {
    ...resource('/students'),
    list: (filters, choice) =>
      request(`/students?${new URLSearchParams(filters)}${choice && `&${choice}`}`),
  },
  // The API calls a class a "subject assignment".
  classes: {
    ...resource('/assignments'),
    list: () => request('/assignments'),
    get: (id) => request(`/assignments/${encodeURIComponent(id)}`),
    enrollSection: (id) => request(`/assignments/${id}/enroll-section`, { method: 'POST' }),
    enroll: (id, data) => sendJson('POST', `/assignments/${id}/enrollments`, data),
  },
  enrollments: resource('/enrollments'),
  attendance: {
    forClass: (classId) => request(`/assignments/${encodeURIComponent(classId)}/attendance`),
    take: (classId, data) => sendJson('POST', `/assignments/${classId}/sessions`, data),
    getSession: (id) => request(`/sessions/${encodeURIComponent(id)}`),
    correct: (id, data) => sendJson('PUT', `/sessions/${id}`, data),
    removeSession: (id) => request(`/sessions/${id}`, { method: 'DELETE' }),
    onLeave: (classId, date) => request(`/assignments/${classId}/on-leave?on=${date}`),
    mine: () => request('/my/attendance'),
    mineForClass: (classId) => request(`/my/attendance/${encodeURIComponent(classId)}`),
  },
  marks: {
    forClass: (classId) => request(`/assignments/${encodeURIComponent(classId)}/marks`),
    save: (classId, marks) => sendJson('PUT', `/assignments/${classId}/marks`, { marks }),
    publish: (classId) => request(`/assignments/${classId}/publish`, { method: 'POST' }),
    unpublish: (classId) => request(`/assignments/${classId}/unpublish`, { method: 'POST' }),
    setOfficial: (enrollmentId, data) =>
      sendJson('PUT', `/enrollments/${enrollmentId}/official-result`, data),
    removeOfficial: (enrollmentId) =>
      request(`/enrollments/${enrollmentId}/official-result`, { method: 'DELETE' }),
  },
  results: {
    mine: () => request('/my/results'),
    ofStudent: (id) => request(`/students/${encodeURIComponent(id)}/results`),
  },
  fees: {
    ...resource('/fees'),
    list: () => request('/fees'),
    get: (id) => request(`/fees/${encodeURIComponent(id)}`),
    charge: (id) => request(`/fees/${id}/charge`, { method: 'POST' }),
    mine: () => request('/my/fees'),
  },
  studentFees: {
    get: (id) => request(`/student-fees/${encodeURIComponent(id)}`),
    remove: (id) => request(`/student-fees/${id}`, { method: 'DELETE' }),
    setConcession: (id, data) => sendJson('PUT', `/student-fees/${id}/concession`, data),
    pay: (id, data) => sendJson('POST', `/student-fees/${id}/payments`, data),
  },
  payments: {
    reverse: (id, data) => sendJson('POST', `/payments/${id}/reverse`, data),
    downloadReceipt: ({ id, receipt_number }) =>
      download(`/payments/${id}/receipt`, `${receipt_number}.pdf`),
  },
  notices: {
    ...resource('/notices'),
    list: (page) => request(`/notices?page=${page}`),
    audiences: () => request('/notices/audiences'),
  },
  timetable: {
    mine: () => request('/timetable/my'),
    day: (date) => request(`/timetable/day?on=${date}`),
    semesters: () => request('/timetable/semesters'),
    ofSection: (semesterId, section) =>
      request(`/timetable/sections/${semesterId}/${encodeURIComponent(section)}`),
    add: (data) => sendJson('POST', '/timetable/slots', data),
    update: (id, data) => sendJson('PUT', `/timetable/slots/${id}`, data),
    remove: (id) => request(`/timetable/slots/${id}`, { method: 'DELETE' }),
  },
  notes: {
    list: (page, classId, choice) =>
      request(
        `/notes?page=${page}${classId && `&assignment_id=${classId}`}${choice && `&${choice}`}`,
      ),
    classes: () => request('/notes/classes'),
    // The browser sets the right content type for a form with a file.
    upload: (data) => {
      const body = new FormData()
      for (const [name, value] of Object.entries(data)) body.append(name, value)
      return request('/notes', { method: 'POST', body })
    },
    remove: (id) => request(`/notes/${id}`, { method: 'DELETE' }),
    download: ({ id, title }) => download(`/notes/${id}/file`, pdfName(title)),
  },
  // Shown as "Assignments". The API calls it homework, because there an
  // assignment is a class.
  homework: {
    ...resource('/homework'),
    list: (page, choice) => request(`/homework?page=${page}${choice && `&${choice}`}`),
    get: (id) => request(`/homework/${encodeURIComponent(id)}`),
    submit: (id, file) => {
      const body = new FormData()
      body.append('file', file)
      return request(`/homework/${id}/submission`, { method: 'PUT', body })
    },
    // `submitted_at` tells the API which file these marks are for.
    mark: ({ id, submitted_at }, score, feedback) =>
      sendJson('PUT', `/submissions/${id}/marks`, { score, feedback, submitted_at }),
    downloadSubmission: ({ id }, title) => download(`/submissions/${id}/file`, pdfName(title)),
  },
  exams: {
    ...resource('/exams'),
    list: (department = '') =>
      request(`/exams${department && `?department_id=${department}`}`),
    get: (id) => request(`/exams/${encodeURIComponent(id)}`),
    release: (id) => request(`/exams/${id}/release`, { method: 'POST' }),
    takeBack: (id) => request(`/exams/${id}/take-back`, { method: 'POST' }),
    addPaper: (id, data) => sendJson('POST', `/exams/${id}/papers`, data),
    movePaper: (paperId, data) => sendJson('PUT', `/exam-papers/${paperId}`, data),
    removePaper: (paperId) => request(`/exam-papers/${paperId}`, { method: 'DELETE' }),
    approve: (formId, exemption_reason = null) =>
      sendJson('POST', `/exam-forms/${formId}/approve`, { exemption_reason }),
    reject: (formId, data) => sendJson('POST', `/exam-forms/${formId}/reject`, data),
    timetable: () => request('/exams/timetable'),
    mine: () => request('/my/exams'),
    sendForm: (id, backlog_paper_ids) =>
      sendJson('PUT', `/my/exams/${id}/form`, { backlog_paper_ids }),
    downloadTicket: ({ id, number }) =>
      download(`/exam-forms/${id}/hall-ticket`, `${number}.pdf`),
  },
  feedback: {
    ...resource('/feedback/rounds'),
    rounds: () => request('/feedback/rounds'),
    results: (roundId) => request(`/feedback/rounds/${roundId}/results`),
    mine: () => request('/my/feedback'),
    give: (data) => sendJson('POST', '/my/feedback', data),
  },
  calendar: {
    ...resource('/calendar'),
    list: (year) => request(`/calendar?year=${year}`),
    upcoming: () => request('/calendar/upcoming'),
  },
  leave: {
    list: (page, status, choice) =>
      request(`/leave?page=${page}${status && `&status=${status}`}${choice && `&${choice}`}`),
    apply: (data) => {
      const body = new FormData()
      for (const [name, value] of Object.entries(data)) if (value) body.append(name, value)
      return request('/leave', { method: 'POST', body })
    },
    approve: (id) => request(`/leave/${id}/approve`, { method: 'POST' }),
    reject: (id, data) => sendJson('POST', `/leave/${id}/reject`, data),
    cancel: (id) => request(`/leave/${id}`, { method: 'DELETE' }),
    download: ({ id }) => download(`/leave/${id}/file`, `leave-${id}.pdf`),
  },
  // Bonafide and attendance certificates, by `kind`
  bonafide: {
    list: (kind, page, status, choice) =>
      request(`/bonafide?kind=${kind}&page=${page}${status && `&status=${status}`}${choice && `&${choice}`}`),
    apply: (data) => sendJson('POST', '/bonafide', data),
    approve: (id) => request(`/bonafide/${id}/approve`, { method: 'POST' }),
    issue: (id) => request(`/bonafide/${id}/issue`, { method: 'POST' }),
    reject: (id, data) => sendJson('POST', `/bonafide/${id}/reject`, data),
    cancel: (id) => request(`/bonafide/${id}`, { method: 'DELETE' }),
    download: ({ id, number }) => download(`/bonafide/${id}/certificate`, `${number}.pdf`),
  },
  myClasses: () => request('/my/classes'),
  mySubjects: () => request('/my/subjects'),

  me: () => request('/auth/me'),
  profile: () => request('/auth/profile'),
  changePassword: (current_password, new_password) =>
    sendJson('POST', '/auth/change-password', { current_password, new_password }),
  forgotPassword: (username) => sendJson('POST', '/auth/forgot-password', { username }),
  resetPassword: (token, new_password) =>
    sendJson('POST', '/auth/reset-password', { token, new_password }),
  dashboard: (role, choice = '') => request(`/dashboard/${role}?${choice}`),
  // FastAPI's login form expects form data with a "username" field.
  // It can be an email, a roll number or an employee code.
  login: (username, password) =>
    request('/auth/login', {
      method: 'POST',
      body: new URLSearchParams({ username, password }),
    }),
}
