const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })

/** The API sends amounts as text, such as "45000.00". This only displays them. */
export const formatMoney = (amount) => rupees.format(Number(amount) || 0) // no "-₹0.00"

const shortRupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  notation: 'compact',
  maximumSignificantDigits: 3,
})

/** "165000.00" -> "₹1.65L", for a chart */
export const formatMoneyShort = (amount) => shortRupees.format(Number(amount))

const STATUS = {
  paid: ['Paid', 'bg-teal-100 text-teal-900'],
  partial: ['Partly paid', 'bg-amber-100 text-amber-900'],
  unpaid: ['Unpaid', 'bg-slate-200 text-slate-800'],
  overdue: ['Overdue', 'bg-red-100 text-red-800'],
}

export function FeeStatus({ status }) {
  const [label, colors] = STATUS[status]
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium whitespace-nowrap ${colors}`}>
      {label}
    </span>
  )
}

export const METHODS = {
  cash: 'Cash',
  upi: 'UPI',
  card: 'Card',
  bank_transfer: 'Bank transfer',
  cheque: 'Cheque',
}

export const amountField = {
  name: 'amount',
  label: 'Amount (₹)',
  type: 'number',
  min: 0.01,
  max: 10_000_000,
  step: 0.01,
}
