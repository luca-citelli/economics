import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type EventRow, type MetricRow, type Snapshot } from './api'

const storageKey = 'economic-sim-run'

export function useRun(reportError: (message: string) => void) {
  const [runId, setRunId] = useState(() => localStorage.getItem(storageKey) || '')
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)
  const [rows, setRows] = useState<MetricRow[]>([])
  const [eventRows, setEventRows] = useState<EventRow[]>([])
  const [connected, setConnected] = useState(false)
  const currentRun = useRef(runId)
  const latest = useRef<Snapshot | null>(null)
  const synchronize = useRef<() => void>(() => {})

  const select = useCallback((id: string, initial: Snapshot | null = null) => {
    if (id === currentRun.current && !initial) return
    currentRun.current = id
    latest.current = initial
    setSnapshot(initial)
    setRows([])
    setEventRows([])
    setConnected(false)
    setRunId(id)
  }, [])

  const choose = useCallback((initial: Snapshot) => {
    select(initial.run_id, initial)
    localStorage.setItem(storageKey, initial.run_id)
  }, [select])

  const leave = useCallback(() => {
    select('')
    localStorage.removeItem(storageKey)
  }, [select])

  const accept = useCallback((next: Snapshot) => {
    if (next.run_id !== currentRun.current) return
    if (latest.current && next.sequence_number <= latest.current.sequence_number) return
    latest.current = next
    setSnapshot(next)
    synchronize.current()
  }, [])

  useEffect(() => {
    const sync = (event: StorageEvent) => {
      if (event.key === storageKey) select(event.newValue || '')
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [select])

  useEffect(() => {
    if (!runId) return
    const controller = new AbortController()
    const { signal } = controller
    const active = () => !signal.aborted && currentRun.current === runId
    let socket: WebSocket | undefined
    let timer: number | undefined
    let cursor = 0
    let reading = false

    const readHistory = async () => {
      if (reading || !active()) return
      reading = true
      try {
        while (active() && latest.current && cursor < latest.current.week) {
          const from = cursor + 1
          const to = latest.current.week
          const [metrics, events] = await Promise.allSettled([
            api.metrics(runId, from, to, signal),
            api.events(runId, from, to, signal),
          ])
          if (!active()) return
          if (metrics.status === 'rejected') throw metrics.reason
          if (events.status === 'rejected') throw events.reason
          const expected = to - from + 1
          if (metrics.value.run_id !== runId || events.value.run_id !== runId ||
              metrics.value.rows.length !== expected || events.value.rows.length !== expected ||
              metrics.value.rows.some((row, index) => row.week !== from + index) ||
              events.value.rows.some((row, index) => row.week !== from + index)) {
            throw new Error('Intervallo dello storico incompleto')
          }
          cursor = to
          setRows(previous => [...previous, ...metrics.value.rows])
          setEventRows(previous => [...previous, ...events.value.rows])
        }
      } catch (error) {
        if (active() && !(error instanceof ApiError && error.status === 404)) {
          reportError(String(error))
        }
      } finally {
        reading = false
      }
    }

    const refresh = async () => {
      try {
        const current = await api.snapshot(runId, signal)
        if (!active()) return
        accept(current)
        void readHistory()
      } catch (error) {
        if (!active()) return
        if (error instanceof ApiError && error.status === 404) {
          const stored = localStorage.getItem(storageKey)
          if (stored && stored !== runId) select(stored)
          else {
            leave()
            reportError('Run non trovato. Carica un checkpoint oppure crea una nuova simulazione.')
          }
        } else {
          reportError(`Riconnessione: ${String(error)}`)
        }
      }
    }

    const connect = () => {
      if (!active()) return
      const connection = new WebSocket(api.websocket(runId))
      socket = connection
      connection.onopen = () => {
        if (!active()) return
        setConnected(true)
        reportError('')
        void refresh()
      }
      connection.onmessage = event => {
        if (!active()) return
        try { accept(JSON.parse(event.data) as Snapshot); void readHistory() } catch { void refresh() }
      }
      connection.onclose = () => {
        if (!active()) return
        setConnected(false)
        void refresh()
        timer = window.setTimeout(connect, 1500)
      }
      connection.onerror = () => connection.close()
    }

    synchronize.current = () => { void readHistory() }
    void refresh()
    connect()
    return () => {
      controller.abort()
      socket?.close()
      window.clearTimeout(timer)
      synchronize.current = () => {}
    }
  }, [runId, accept, leave, reportError, select])

  return { runId, snapshot, rows, eventRows, connected, accept, choose, leave }
}
