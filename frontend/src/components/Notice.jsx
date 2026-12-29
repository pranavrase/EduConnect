import { formatDate } from '../dates'

/** One notice. `children` are its buttons. */
export default function Notice({ notice, children }) {
  return (
    <article>
      <div className="flex items-start justify-between gap-4">
        <h3 className="font-semibold break-words">{notice.title}</h3>
        {children}
      </div>
      <p className="mt-0.5 text-sm text-slate-600">
        {notice.author ?? 'Former staff'} to {notice.audience},{' '}
        {formatDate(notice.created_at)}
      </p>
      <p className="mt-2 break-words whitespace-pre-line">{notice.body}</p>
    </article>
  )
}
