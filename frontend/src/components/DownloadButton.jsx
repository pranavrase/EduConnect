import { useState } from 'react'

/** Downloads a file and shows an error below the button if that fails. */
export default function DownloadButton({ name, onDownload }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function download() {
    setBusy(true)
    setError('')
    try {
      await onDownload()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <span>
      <button
        onClick={download}
        disabled={busy}
        aria-label={`Download ${name}`}
        className="text-sm font-medium text-teal-800 hover:underline disabled:opacity-60"
      >
        {busy ? 'Downloading…' : 'Download'}
      </button>
      {error && (
        <span role="alert" className="block text-sm text-red-700">
          {error}
        </span>
      )}
    </span>
  )
}
