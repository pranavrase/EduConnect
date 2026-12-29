import { useCallback, useEffect, useState } from 'react'

/**
 * Load data when a page opens. `load` must be a stable function: one defined
 * outside the component, or wrapped in useCallback.
 */
export function useLoad(load) {
  const [state, setState] = useState({ data: null, error: null })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let current = true // ignore a slow reply after the page has changed
    load()
      .then((data) => current && setState({ data, error: null }))
      .catch((error) => current && setState({ data: null, error }))
    return () => {
      current = false
    }
  }, [load, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { ...state, reload }
}
