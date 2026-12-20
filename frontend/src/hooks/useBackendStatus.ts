import { useEffect, useState } from 'react'
import { getHealth } from '../services/api'

export type BackendStatus = 'checking' | 'online' | 'offline'

/** Polls /api/v1/health. "online" only after a real successful response. */
export function useBackendStatus(intervalMs = 5000): BackendStatus {
  const [status, setStatus] = useState<BackendStatus>('checking')

  useEffect(() => {
    let alive = true
    const check = async () => {
      const ctrl = new AbortController()
      const timer = setTimeout(() => ctrl.abort(), 3000)
      try {
        const h = await getHealth(ctrl.signal)
        if (alive) setStatus(h.status === 'ok' ? 'online' : 'offline')
      } catch {
        if (alive) setStatus('offline')
      } finally {
        clearTimeout(timer)
      }
    }
    check()
    const id = setInterval(check, intervalMs)
    return () => {
      alive = false
      clearInterval(id)
    }
  }, [intervalMs])

  return status
}
