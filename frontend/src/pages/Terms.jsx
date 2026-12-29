import { useNavigate, useSearchParams } from 'react-router'
import { Button } from '../components/ui'

const TERMS = [
  'The details you give are true and are your own.',
  'The college office checks your request and can approve or reject it. Registering here does not confirm your admission.',
  'EduConnect saves your name, email, mobile number, course and roll number. Only you and the college office can see your mobile number. Your password is saved in a form that nobody can read.',
  'After approval, your teachers and your HOD can see your name, roll number, attendance and marks.',
  'Keep your password to yourself. You are responsible for what is done with your account.',
]

/** Opened in its own tab from the registration form */
export default function Terms() {
  const navigate = useNavigate()
  const [params] = useSearchParams()

  function goBack() {
    // The form is still open in the other tab, with everything typed there.
    window.close()
    // Browsers refuse to close a tab that was not opened from the form.
    const form = params.get('from') === 'contact-admin' ? '/contact-admin' : '/register'
    setTimeout(() => navigate(form), 200)
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-12">
      <h1 className="text-2xl font-semibold">Terms and conditions</h1>
      <ol className="mt-6 list-decimal space-y-3 pl-5">
        {TERMS.map((term) => (
          <li key={term}>{term}</li>
        ))}
      </ol>
      <Button onClick={goBack} className="mt-8">
        Close and go back to the form
      </Button>
    </main>
  )
}
