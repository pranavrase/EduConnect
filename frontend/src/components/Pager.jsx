import { plural } from '../text'
import { Button } from './ui'

/** "26 students, page 1 of 2" with Previous and Next */
export default function Pager({ page, total, pageSize, noun, onPage }) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize))
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
      <span className="text-slate-600">
        {plural(total, noun)}
        {pageCount > 1 && `, page ${page} of ${pageCount}`}
      </span>
      {pageCount > 1 && (
        <div className="flex gap-3">
          <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Previous
          </Button>
          <Button variant="secondary" disabled={page >= pageCount} onClick={() => onPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  )
}
