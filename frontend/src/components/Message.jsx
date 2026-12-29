import { Link } from 'react-router'

export default function Message({ title, text }) {
  return (
    <main className="mx-auto max-w-md px-4 py-24 text-center">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-slate-600">{text}</p>
      <Link to="/" className="mt-6 inline-block font-medium text-teal-800 underline">
        Go to my dashboard
      </Link>
    </main>
  )
}
