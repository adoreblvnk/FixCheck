import { useCallback, useEffect, useState } from 'react'
import { fetchPreflight, fetchTickets } from './api'
import { IntakeView } from './components/IntakeView'
import { QueueBenchView } from './components/QueueBenchView'
import { TopBar, type AppView } from './components/TopBar'
import type { PreflightStatus, Ticket } from './types'

export default function App() {
  const [view, setView] = useState<AppView>('intake')
  const [preflight, setPreflight] = useState<PreflightStatus | null>(null)
  const [preflightLoading, setPreflightLoading] = useState(false)
  const [preflightError, setPreflightError] = useState<string | null>(null)

  const [tickets, setTickets] = useState<Ticket[]>([])
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null)

  const refreshPreflight = useCallback(async () => {
    setPreflightLoading(true)
    try {
      const status = await fetchPreflight()
      setPreflight(status)
      setPreflightError(null)
    } catch (err) {
      setPreflightError(
        err instanceof Error ? err.message : 'Backend unreachable',
      )
    } finally {
      setPreflightLoading(false)
    }
  }, [])

  const refreshTickets = useCallback(async () => {
    try {
      const list = await fetchTickets()
      setTickets(list)
      setSelectedTicketId((prev) => {
        if (prev && list.some((t) => t.ticket_id === prev)) return prev
        return list[0]?.ticket_id ?? null
      })
    } catch {
      // Keep last known tickets; preflight bar surfaces backend availability
    }
  }, [])

  // Initial load + periodic preflight check
  useEffect(() => {
    void refreshPreflight()
    void refreshTickets()
    const preflightId = window.setInterval(() => {
      void refreshPreflight()
    }, 20000)
    return () => window.clearInterval(preflightId)
  }, [refreshPreflight, refreshTickets])

  // Poll tickets faster when any ticket is actively repairing or when on queue view
  const hasRepairing = tickets.some((t) => t.status === 'REPAIRING')
  useEffect(() => {
    if (view !== 'queue' && !hasRepairing) return
    const intervalMs = hasRepairing ? 2000 : 8000
    const id = window.setInterval(() => {
      void refreshTickets()
    }, intervalMs)
    return () => window.clearInterval(id)
  }, [view, hasRepairing, refreshTickets])

  const handleTicketCreated = (ticket: Ticket) => {
    setTickets((prev) => [
      ticket,
      ...prev.filter((t) => t.ticket_id !== ticket.ticket_id),
    ])
    setSelectedTicketId(ticket.ticket_id)
    setView('queue')
  }

  const handleTicketUpdated = (updated: Ticket) => {
    setTickets((prev) =>
      prev.map((t) => (t.ticket_id === updated.ticket_id ? updated : t)),
    )
  }

  return (
    <div className="app-root">
      <TopBar
        view={view}
        onViewChange={setView}
        ticketCount={tickets.length}
        preflight={preflight}
        preflightLoading={preflightLoading}
        preflightError={preflightError}
        onRefreshPreflight={() => void refreshPreflight()}
      />

      <div key={view} className="view-transition">
        {view === 'intake' ? (
          <IntakeView onTicketCreated={handleTicketCreated} />
        ) : (
          <QueueBenchView
            tickets={tickets}
            selectedTicketId={selectedTicketId}
            onSelectTicket={setSelectedTicketId}
            onTicketUpdated={handleTicketUpdated}
            onRefreshTickets={refreshTickets}
          />
        )}
      </div>
    </div>
  )
}
