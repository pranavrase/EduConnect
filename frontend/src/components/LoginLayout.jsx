import { Award, CalendarCheck, IndianRupee, Megaphone } from 'lucide-react'
import { Logo } from './Layout'

const FEATURES = [
  [CalendarCheck, 'Attendance with a warning before it is too late'],
  [Award, 'Marks, SGPA and CGPA'],
  [IndianRupee, 'Fees and PDF receipts'],
  [Megaphone, 'Notices from your college and teachers'],
]

/** The page around logging in, registering and choosing a new password */
export default function LoginLayout({ title, text, wide = false, children }) {
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-2">
      <aside className="bg-teal-950 px-6 py-6 text-white lg:flex lg:flex-col lg:justify-between lg:p-12">
        <Logo />
        <div className="hidden lg:block">
          <p className="max-w-md text-4xl leading-tight font-semibold">
            Your whole engineering campus in one place
          </p>
          <ul className="mt-8 space-y-4 text-teal-100">
            {FEATURES.map(([Icon, text]) => (
              <li key={text} className="flex items-center gap-3">
                <Icon aria-hidden="true" size={20} className="shrink-0 text-amber-400" />
                {text}
              </li>
            ))}
          </ul>
        </div>
        <p className="hidden text-sm text-teal-300 lg:block">
          For students, faculty, HODs and the college office
        </p>
      </aside>

      <main
        className={`mx-auto flex w-full flex-col justify-center px-4 py-12 ${wide ? 'max-w-xl' : 'max-w-sm'}`}
      >
        <h1 className="text-2xl font-semibold">{title}</h1>
        <p className="mt-1 text-slate-600">{text}</p>
        {children}
      </main>
    </div>
  )
}
