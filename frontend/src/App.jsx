import { Navigate, Route, Routes } from 'react-router'
import Layout from './components/Layout'
import Message from './components/Message'
import ProtectedRoute from './components/ProtectedRoute'
import Dashboard from './pages/Dashboard'
import ForgotPassword from './pages/ForgotPassword'
import Login from './pages/Login'
import Register from './pages/Register'
import ResetPassword from './pages/ResetPassword'
import StudentFee from './pages/StudentFee'
import MySubjects from './pages/MySubjects'
import MyAttendance from './pages/MyAttendance'
import MyFees from './pages/MyFees'
import MyResults from './pages/MyResults'
import Bonafide from './pages/Bonafide'
import Calendar from './pages/Calendar'
import Leave from './pages/Leave'
import ExamTimetable from './pages/ExamTimetable'
import FeedbackResults from './pages/FeedbackResults'
import MyExams from './pages/MyExams'
import MyFeedback from './pages/MyFeedback'
import MyHomework from './pages/MyHomework'
import Notes from './pages/Notes'
import Notices from './pages/Notices'
import Profile from './pages/Profile'
import MySubjectAttendance from './pages/MySubjectAttendance'
import ClassAttendance from './pages/classes/ClassAttendance'
import ClassDetail from './pages/classes/ClassDetail'
import HomeworkDetail from './pages/classes/HomeworkDetail'
import HomeworkList from './pages/classes/HomeworkList'
import ManageClasses from './pages/classes/ManageClasses'
import Marks from './pages/classes/Marks'
import MyClasses from './pages/classes/MyClasses'
import TakeAttendance from './pages/classes/TakeAttendance'
import Terms from './pages/Terms'
import Timetable from './pages/Timetable'
import AccountRequests from './pages/admin/AccountRequests'
import CourseDetail from './pages/admin/CourseDetail'
import Courses from './pages/admin/Courses'
import Departments from './pages/admin/Departments'
import ExamDetail from './pages/admin/ExamDetail'
import Exams from './pages/admin/Exams'
import Faculty from './pages/admin/Faculty'
import FeeDetail from './pages/admin/FeeDetail'
import Fees from './pages/admin/Fees'
import StudentResults from './pages/admin/StudentResults'
import Receptionists from './pages/admin/Receptionists'
import Students from './pages/admin/Students'

// Everything under /admin, /hod and so on needs that role.
// The receptionist has no classes, so no notes and timetable.
const area = (role, pages) => (
  <Route
    path={`/${role}`}
    element={
      <ProtectedRoute role={role}>
        <Layout />
      </ProtectedRoute>
    }
  >
    <Route index element={<Dashboard role={role} />} />
    <Route path="notices" element={<Notices />} />
    <Route path="calendar" element={<Calendar />} />
    {role !== 'receptionist' && (
      <>
        <Route path="notes" element={<Notes />} />
        <Route path="timetable" element={<Timetable />} />
      </>
    )}
    <Route path="profile" element={<Profile />} />
    {pages}
  </Route>
)

// For everyone except faculty
const bonafidePage = (
  <>
    <Route path="bonafide" element={<Bonafide key="bonafide" />} />
    <Route
      path="attendance-certificate"
      element={<Bonafide key="attendance" kind="attendance" />}
    />
  </>
)
const leavePage = <Route path="leave" element={<Leave />} />

// Shared by the admin and by the teacher of the class
const classPages = (
  <Route path="classes/:classId">
    <Route index element={<ClassDetail />} />
    <Route path="attendance" element={<ClassAttendance />} />
    <Route path="attendance/new" element={<TakeAttendance />} />
    <Route path="attendance/:sessionId" element={<TakeAttendance />} />
    <Route path="marks" element={<Marks />} />
  </Route>
)

// For teachers, and for the admin to look at
const homeworkPages = (
  <Route path="assignments">
    <Route index element={<HomeworkList />} />
    <Route path=":homeworkId" element={<HomeworkDetail />} />
  </Route>
)

const feedbackPage = <Route path="feedback" element={<FeedbackResults />} />

const teacherPages = (
  <>
    {feedbackPage}
    <Route path="classes" element={<MyClasses />} />
    <Route path="exams" element={<ExamTimetable />} />
    {homeworkPages}
    {classPages}
  </>
)

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      {/* Login sends users who are already logged in to their dashboard. */}
      <Route path="/login" element={<Login />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      {/* Different keys, so that going from one form to the other starts empty. */}
      <Route path="/register" element={<Register key="new" />} />
      <Route path="/contact-admin" element={<Register key="existing" existing />} />
      <Route path="/terms" element={<Terms />} />
      {area(
        'admin',
        <>
          {bonafidePage}
          {leavePage}
          {feedbackPage}
          <Route path="departments" element={<Departments />} />
          <Route path="courses" element={<Courses />} />
          <Route path="courses/:courseId" element={<CourseDetail />} />
          <Route path="faculty" element={<Faculty />} />
          <Route path="requests" element={<AccountRequests />} />
          <Route path="receptionists" element={<Receptionists />} />
          <Route path="students" element={<Students />} />
          <Route path="students/:studentId/results" element={<StudentResults />} />
          <Route path="classes" element={<ManageClasses />} />
          {homeworkPages}
          {classPages}
          <Route path="exams" element={<Exams />} />
          <Route path="exams/:examId" element={<ExamDetail />} />
          <Route path="fees" element={<Fees />} />
          <Route path="fees/:feeId" element={<FeeDetail />} />
          <Route path="fees/student/:studentFeeId" element={<StudentFee />} />
        </>,
      )}
      {area(
        'hod',
        <>
          {bonafidePage}
          {leavePage}
          {teacherPages}
        </>,
      )}
      {area('faculty', teacherPages)}
      {area('receptionist', bonafidePage)}
      {area(
        'student',
        <>
          {bonafidePage}
          {leavePage}
          <Route path="subjects" element={<MySubjects />} />
          <Route path="attendance" element={<MyAttendance />} />
          <Route path="attendance/:classId" element={<MySubjectAttendance />} />
          <Route path="assignments" element={<MyHomework />} />
          <Route path="exams" element={<MyExams />} />
          <Route path="feedback" element={<MyFeedback />} />
          <Route path="results" element={<MyResults />} />
          <Route path="fees" element={<MyFees />} />
          <Route path="fees/:studentFeeId" element={<StudentFee />} />
        </>,
      )}
      <Route path="*" element={<Message title="Page not found" text="Check the address and try again." />} />
    </Routes>
  )
}
