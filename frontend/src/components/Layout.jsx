import {
  Award,
  BookOpen,
  Briefcase,
  Building2,
  CalendarCheck,
  CalendarDays,
  CalendarOff,
  CalendarRange,
  ChevronDown,
  CircleUser,
  ClipboardList,
  ConciergeBell,
  Contact,
  FileCheck,
  FileText,
  GraduationCap,
  Inbox,
  IndianRupee,
  LayoutDashboard,
  Library,
  LogOut,
  Megaphone,
  Menu,
  MessageSquareText,
  NotebookPen,
  Presentation,
  School,
  ScrollText,
  UserCog,
  UserPlus,
  Users,
  X,
} from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import { useAuth } from '../auth'
import { ROLE_LABELS } from '../roles'
import Avatar from './Avatar'

// Each group is [heading, [path inside the role's area, label, icon][]].
const TIMETABLE = ['timetable', 'Timetable', CalendarDays]
const NOTES = ['notes', 'E-notes', FileText]
const HOMEWORK = ['assignments', 'Assignments', NotebookPen]
const FEEDBACK = ['feedback', 'Teacher feedback', MessageSquareText]
const CERTIFICATES = [
  ['bonafide', 'Bonafide', ScrollText],
  ['attendance-certificate', 'Attendance certificate', FileCheck],
]
const APPLICATIONS = ['Applications', [['leave', 'Leave', CalendarOff], ...CERTIFICATES]]
const TEACHER_MENU = [
  [
    'Teaching',
    [
      ['classes', 'My classes', Presentation],
      TIMETABLE,
      NOTES,
      HOMEWORK,
      ['exams', 'Exam timetable', ClipboardList],
      FEEDBACK,
    ],
  ],
]
const GROUP_ICONS = {
  Academics: GraduationCap,
  Applications: Inbox,
  College: School,
  Office: Briefcase,
  People: Contact,
  Teaching: GraduationCap,
}
const MENU = {
  admin: [
    [
      'College',
      [
        ['departments', 'Departments', Building2],
        ['courses', 'Courses', BookOpen],
      ],
    ],
    [
      'People',
      [
        ['requests', 'Account requests', UserPlus],
        ['faculty', 'Faculty', UserCog],
        ['students', 'Students', Users],
        ['receptionists', 'Receptionists', ConciergeBell],
      ],
    ],
    [
      'Academics',
      [
        ['classes', 'Classes', Presentation],
        TIMETABLE,
        NOTES,
        HOMEWORK,
        ['exams', 'Exams', ClipboardList],
      ],
    ],
    APPLICATIONS,
    ['Office', [['fees', 'Fees', IndianRupee], FEEDBACK]],
  ],
  hod: [...TEACHER_MENU, APPLICATIONS],
  faculty: TEACHER_MENU,
  receptionist: [['Applications', CERTIFICATES]],
  student: [
    [
      'Academics',
      [
        ['subjects', 'My subjects', Library],
        TIMETABLE,
        NOTES,
        HOMEWORK,
        ['attendance', 'My attendance', CalendarCheck],
        ['exams', 'My exams', ClipboardList],
        ['results', 'My results', Award],
      ],
    ],
    APPLICATIONS,
    ['Office', [['fees', 'My fees', IndianRupee], FEEDBACK]],
  ],
}

export function Logo() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-semibold">
      <span className="rounded-md bg-amber-400 p-1.5 text-teal-950">
        <GraduationCap aria-hidden="true" size={20} />
      </span>
      EduConnect
    </span>
  )
}

function MenuLink({ to, end, icon: Icon, onClick, children }) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onClick}
      className={({ isActive }) =>
        `flex items-center gap-3 rounded-md px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-amber-400 ${
          isActive ? 'bg-teal-800 font-medium text-white' : 'text-teal-100 hover:bg-teal-900'
        }`
      }
    >
      <Icon aria-hidden="true" size={18} className="shrink-0" />
      {children}
    </NavLink>
  )
}

/** A heading that shows or hides its links. */
function MenuGroup({ heading, isOpen, isCurrent, onToggle, children }) {
  const id = useId()
  const Icon = GROUP_ICONS[heading]
  return (
    <div>
      <button
        onClick={onToggle}
        aria-expanded={isOpen}
        aria-controls={id}
        className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-left text-sm hover:bg-teal-900 focus-visible:outline-2 focus-visible:outline-amber-400 ${
          isCurrent ? 'font-medium text-white' : 'text-teal-100'
        }`}
      >
        <Icon aria-hidden="true" size={18} className="shrink-0" />
        <span className="flex-1">{heading}</span>
        <ChevronDown aria-hidden="true" size={16} className={isOpen ? 'rotate-180' : ''} />
      </button>
      <div id={id} hidden={!isOpen} className="mt-1 ml-5 space-y-1 border-l border-teal-800 pl-1">
        {children}
      </div>
    </div>
  )
}

function SideMenu({ onNavigate }) {
  const { user, logout } = useAuth()
  const base = `/${user.role}`
  const groups = MENU[user.role]

  // The group of the current page opens by itself. One group is open at a time.
  const page = useLocation().pathname.split('/')[2]
  const current = groups.find(([, links]) => links.some(([path]) => path === page))?.[0]
  const [open, setOpen] = useState(current)
  const [lastPage, setLastPage] = useState(page)
  if (page !== lastPage) {
    setLastPage(page)
    if (current) setOpen(current)
  }

  return (
    <div className="flex min-h-full flex-col bg-teal-950 p-4 text-white">
      <div className="px-2 py-1">
        <Logo />
      </div>
      <nav aria-label="Main" className="mt-6 flex-1 space-y-1">
        <MenuLink to={base} end icon={LayoutDashboard} onClick={onNavigate}>
          Dashboard
        </MenuLink>
        <MenuLink to={`${base}/notices`} icon={Megaphone} onClick={onNavigate}>
          Notices
        </MenuLink>
        <MenuLink to={`${base}/calendar`} icon={CalendarRange} onClick={onNavigate}>
          Calendar
        </MenuLink>
        {groups.map(([heading, links]) => (
          <MenuGroup
            key={heading}
            heading={heading}
            isOpen={open === heading}
            isCurrent={current === heading}
            onToggle={() => setOpen(open === heading ? null : heading)}
          >
            {links.map(([path, label, icon]) => (
              <MenuLink key={path} to={`${base}/${path}`} icon={icon} onClick={onNavigate}>
                {label}
              </MenuLink>
            ))}
          </MenuGroup>
        ))}
      </nav>
      <div className="mt-6 space-y-1 border-t border-teal-800 pt-4">
        <div className="flex items-center gap-3 px-3 pb-2">
          <Avatar name={user.full_name} />
          <div className="min-w-0 text-sm">
            <div className="truncate font-medium">{user.full_name}</div>
            <div className="text-teal-300">{ROLE_LABELS[user.role]}</div>
          </div>
        </div>
        <MenuLink to={`${base}/profile`} icon={CircleUser} onClick={onNavigate}>
          My profile
        </MenuLink>
        <button
          onClick={logout}
          className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm text-teal-100 hover:bg-teal-900 focus-visible:outline-2 focus-visible:outline-amber-400"
        >
          <LogOut aria-hidden="true" size={18} />
          Log out
        </button>
      </div>
    </div>
  )
}

export default function Layout() {
  // On small screens the menu is a <dialog>, which handles focus and Escape.
  const drawer = useRef(null)
  const closeDrawer = () => drawer.current.close()

  // Close it when the window grows, where the menu is always visible.
  useEffect(() => {
    const wide = window.matchMedia('(min-width: 64rem)')
    const close = () => drawer.current?.close()
    wide.addEventListener('change', close)
    return () => wide.removeEventListener('change', close)
  }, [])

  return (
    <div className="lg:flex">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto bg-teal-950 lg:block">
        <SideMenu />
      </aside>

      <header className="flex items-center justify-between bg-teal-950 px-4 py-3 text-white lg:hidden">
        <Logo />
        <button
          onClick={() => drawer.current.showModal()}
          aria-label="Open menu"
          className="rounded-md p-2 hover:bg-teal-900"
        >
          <Menu aria-hidden="true" size={22} />
        </button>
      </header>
      <dialog
        ref={drawer}
        aria-label="Menu"
        // A click on the dialog itself, not its content, is on the backdrop.
        onClick={(event) => event.target === drawer.current && closeDrawer()}
        className="m-0 h-dvh max-h-none w-64 bg-teal-950 backdrop:bg-slate-900/50"
      >
        <button
          onClick={closeDrawer}
          aria-label="Close menu"
          className="absolute top-3 right-3 rounded-md p-2 text-white hover:bg-teal-900"
        >
          <X aria-hidden="true" size={20} />
        </button>
        <SideMenu onNavigate={closeDrawer} />
      </dialog>

      <main className="min-w-0 flex-1 px-4 py-8 lg:px-8">
        <div className="mx-auto max-w-5xl">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
