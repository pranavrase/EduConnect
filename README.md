# EduConnect

A management system for an engineering college. A student project with sample data only.

- **Frontend:** React, Vite, Tailwind CSS
- **Backend:** FastAPI, SQLAlchemy, Alembic, JWT login
- **Database:** PostgreSQL
- **Tests:** Pytest, against a real PostgreSQL database

## Features

- JWT login with five roles (admin, HOD, faculty, student, receptionist), using an email, roll number or
  employee code
- College structure: the admin manages departments, courses, semesters and subjects
- People: the admin manages faculty, HODs and students, each with a login account
- Classes: the admin assigns a teacher to a subject and section, and enrolls students. Faculty
  open only the classes they teach, and students see only their own subjects
- Attendance: teachers take and correct attendance by date and period. Students see their
  percentage per subject, with a warning below 75% (`ATTENDANCE_MINIMUM` in `backend/.env`)
- Results: teachers enter marks and publish them, which locks them. Students see their marks,
  SGPA and CGPA. Only the admin can unpublish results for a correction
- Fees: the admin sets a semester fee, charges students, gives concessions and records payments.
  Each payment has a PDF receipt with the `COLLEGE_NAME` from `backend/.env`. Payments are never
  deleted, only reversed with a reason. There is no online payment
- Dashboards: each role starts on a page with its own key numbers and charts, such as fees
  collected for the admin, attendance by class for the HOD, classes with missing marks for faculty
  and the student's own attendance, marks and fees
- Timetable: the admin plans each section's week. A teacher, section or room cannot be booked twice
  at the same time. Teachers and students see today's classes on their dashboard, and teachers take
  attendance from there. HODs can look at every section of their department. Period times are
  `PERIOD_TIMES` in `backend/.env`
- Notices: the admin writes to everyone or a department, HODs to their department and faculty to
  their classes. Each person sees only the notices meant for them
- E-notes: teachers upload PDF files (up to 10 MB) for their classes. Only students enrolled in the
  class can download them. The files are stored in PostgreSQL, so a database backup includes them
- Assignments: teachers set work for a class with a due date, students upload a PDF, and the teacher
  gives marks and feedback. A student can replace the file until the due date or until it is marked.
  The teacher decides whether late work is accepted. These marks are separate from the results
- Exams: the admin adds an exam with its papers and the days the form is open. Students send the
  form with their regular papers and choose which backlog subjects to write. Low attendance or
  overdue fees stop the approval unless the admin gives a reason. After the form closes the admin
  releases the hall tickets, which students download as a PDF. Papers of one student never overlap
- Teacher feedback: the admin opens a round per term and students rate each class once. Answers are
  saved without a name, time or running number. Results appear only after the round has closed and
  only with at least 5 answers (`backend/app/feedback.py`), and a closed round stays closed
- Academic calendar: the admin adds holidays, exams and events. Everyone sees the next ones on the
  dashboard, and a holiday replaces today's classes there
- Bonafide certificate: the student applies, the HOD approves and the receptionist issues it. The
  student then downloads the PDF. What it says is saved when it is issued and does not change
  later. The HOD or the receptionist can reject it with a reason. The admin
  adds receptionists and can look at every application, but does not decide
- Leave: a student applies with dates, a reason and an optional PDF, and the HOD decides. Classes
  missed on approved leave do not count in the percentage (`backend/app/leave.py`). Teachers see who
  is on leave when they take attendance, but not the PDF
- Attendance certificate: the same steps as the bonafide certificate. The PDF shows the attendance in
  each subject of the current semester, as it was on the day of issue
- Year and semester: students, classes, fees, results, notes, assignments and applications can be
  shown for one year or semester, and the admin and HOD dashboards have key numbers for each
- Profile: everyone can see their details and change their password, which logs out their other
  devices. The admin can set a new password for anyone
- Registration: new students register for semester 1. Students of later semesters contact the admin
  with their roll number. Both arrive under Account requests, and the account is created only when
  the admin approves. The student chooses the password, which is saved only as a hash
- Email and mobile number belong to one person only. Both are shown in the profile, and apart from
  that person only the admin sees the mobile number
- Forgot password: the person gets an email with a link to choose a new password. It works once and
  for 30 minutes

## Marks and grades

Each subject has a marks system, which the admin chooses on the course page.

| System | Parts | Total | To pass | Grades |
|---|---|---|---|---|
| Standard | Assignment 10, unit tests 15 + 15, End Sem 60 | 100 | 40% | O, A+, A, B+, B, C, P, F |
| College theory | Teacher's Assessment 10, MSE 15 + 15, End Sem 60 | 100 | 40% | AA to FF |
| College theory | Continuous Evaluation 20, End Sem 30 | 50 | 40% | AA to FF |
| College practical | Continuous Evaluation 25, Practical Exam 25 | 50 | 50% | AA to FF |
| College continuous evaluation | Continuous Evaluation 50 | 50 | 50% | AA to FF |
| College major project | Continuous Evaluation 100, Project Exam 100 | 200 | 50% | AA to FF |

- **Standard** grade points: 90+ is 10, 80+ is 9, 70+ is 8, 60+ is 7, 50+ is 6, 45+ is 5, 40+ is 4
- **College** grade points: AA 10, AB 9, BA 8.25, BB 7.5, CA 6.75, CB 6, CC 5, FF 0. In a class of 25
  or more, the grade depends on how many standard deviations the marks are above or below the class
  average. Smaller classes use fixed limits. This follows the college's draft Exam Process Manual
- **Official results**: the admin can enter a total and grade that were declared elsewhere. They
  replace the calculated result, because a relative grade needs the marks of the whole class
- **SGPA** = sum of (credits x grade point) / sum of credits, for one semester
- **CGPA** = the same over all semesters whose results are complete
- A repeated subject counts once, with the student's best result
- **Percentage** = (SGPA - 0.75) x 10, and the same for CGPA, from the college's grade report. To
  change it, edit `PERCENTAGE_FACTOR` and `PERCENTAGE_DEDUCTION`

All of these rules are in `backend/app/grading.py`.

## Setup (Windows PowerShell)

You need Python 3.12+, Node.js and PostgreSQL.

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Replace the `CHANGE_ME` values in `backend/.env`, then create the databases, tables and
demo accounts. This asks for your PostgreSQL admin password, uses it once and does not save it:

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_database
```

### 2. Frontend

```powershell
cd frontend
npm install
```

## Update an existing setup

After getting new code, apply new database changes and add any missing sample data:

```powershell
cd backend; .\.venv\Scripts\python.exe -m alembic upgrade head; .\.venv\Scripts\python.exe -m scripts.seed
```

## Run

Use two terminals, both starting in the project folder.

```powershell
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

```powershell
cd frontend; npm run dev
```

- App: http://localhost:5173
- API docs: http://localhost:8000/docs

## Demo accounts

`admin@educonnect.demo`, `hod@educonnect.demo`, `faculty@educonnect.demo`,
`student@educonnect.demo` and `receptionist@educonnect.demo`. They share the `DEMO_PASSWORD` set in `backend/.env`.
The demo student can also log in as `BCA001`, the HOD as `EMP001` and the teacher as `EMP002`.
Every other department has an HOD and a teacher, such as `hod.civil@educonnect.demo` and
`faculty.civil@educonnect.demo`. The words are aiml, aids, entc, electrical, mechanical and civil.
The sample data also adds five classmates for the demo student.

Changing `DEMO_PASSWORD` later does not change accounts that already exist. To apply it to them:

```powershell
cd backend; .\.venv\Scripts\python.exe -m scripts.reset_demo_passwords
```

## Email for "Forgot password"

Without these settings the page says that reset by email is not set up. With [Brevo](https://www.brevo.com):

1. Verify a sender address in Brevo.
2. Under Settings > SMTP & API > SMTP, copy the login and create an SMTP key (not an API key).
3. Add them to `backend/.env` and restart the backend:

```
SMTP_USER=the SMTP login
SMTP_PASSWORD=the SMTP key
MAIL_FROM=the verified sender address
```

4. Send yourself a test email:

```powershell
cd backend; .\.venv\Scripts\python.exe -m scripts.send_test_email you@example.com
```

The link in the email opens `FRONTEND_URL`, which is `http://localhost:5173` unless you change it.
The demo accounts have made-up addresses, so give an account a real one before you try it.

## Deploy

For example with Neon (database), Render (API) and Vercel (website). Secrets are only set as
environment variables on the host, never in the code.

1. **Database:** change the start of the address from `postgresql://` to `postgresql+psycopg://`. Set
   it as `DATABASE_URL`, with a new `DEMO_PASSWORD` and your `ADMIN_EMAIL`, in a new terminal on your computer. Then run
   `alembic upgrade head` and `scripts.seed` as under "Update an existing setup", and close the terminal.
2. **API:** root directory `backend`, build with `pip install -r requirements.txt` and start with
   `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `PYTHON_VERSION`
   (3.12.10), `DATABASE_URL`, a new `SECRET_KEY`, `CORS_ORIGINS`, `FRONTEND_URL` and `TZ`
   (such as `Asia/Kolkata`, because the rules about dates use the day of the server).
3. **Website:** root directory `frontend`, with `VITE_API_URL` set to the address of the API.
   `frontend/vercel.json` makes every address open the app.

`CORS_ORIGINS` is a list, such as `["https://example.vercel.app"]`. Write all addresses without a
`/` at the end.

## Tests

```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest
```

Tests use the separate `educonnect_test_db` database.

## How login works

1. The API checks the password against an Argon2 hash and returns a signed JWT.
2. React sends that token with every request.
3. The API loads the user from the database and checks the role, so hiding a page in React is
   never the only protection. See `backend/app/deps.py`.
4. Each token carries the user's `token_version`. Changing a password raises that number, so all
   older tokens stop working at once.
