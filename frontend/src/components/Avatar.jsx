/** The initials of a person: "Aarav Shah" -> "AS" */
export default function Avatar({ name, large = false }) {
  const words = name.split(' ').filter(Boolean)
  const initials = [words[0], words.length > 1 && words.at(-1)]
    .map((word) => (word ? [...word][0] : ''))
    .join('')
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center rounded-full bg-teal-700 font-semibold text-white uppercase ${
        large ? 'size-14 text-xl' : 'size-9 text-sm'
      }`}
    >
      {initials}
    </span>
  )
}
