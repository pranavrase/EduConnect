import { Link } from 'react-router'
import { Stat, StatRow } from '../../components/charts'
import { plural } from '../../text'

export default function ReceptionistDashboard({ data }) {
  return (
    <>
      <StatRow>
        <Stat label="Certificates to issue" value={data.waiting} note="Approved by the HOD" />
        <Stat label="Issued today" value={data.issued_today} />
        <Stat label="Issued this year" value={data.issued_this_year} />
      </StatRow>
      <div className="mt-6 flex flex-wrap gap-x-8 gap-y-2">
        {[
          ['bonafide', 'bonafide certificate', data.waiting - data.waiting_attendance],
          ['attendance-certificate', 'attendance certificate', data.waiting_attendance],
        ].map(([path, name, waiting]) => (
          <Link
            key={path}
            to={`/receptionist/${path}`}
            className="font-medium text-teal-800 hover:underline"
          >
            {waiting > 0 ? `Issue ${plural(waiting, name)}` : `Go to ${name}s`}
          </Link>
        ))}
      </div>
    </>
  )
}
