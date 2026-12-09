import { CharReveal } from './CharReveal'
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  fetchRuaStatus,
  getCameraUrl,
  resetRuaBench,
  runTicketRepair,
  stopRuaArm,
  updateTicketStatus,
  verifyTicketPart,
} from '../api'
import type { RuaTelemetry, Ticket, TicketStatus } from '../types'
import { ReplayPlayer } from './ReplayPlayer'

interface QueueBenchViewProps {
  tickets: Ticket[]
  selectedTicketId: string | null
  onSelectTicket: (ticketId: string) => void
  onTicketUpdated: (ticket: Ticket) => void
  onRefreshTickets: () => Promise<void>
}

type CameraMode = 'sim_overview' | 'sim_wrist'

function formatTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

function statusClass(status: TicketStatus): string {
  switch (status) {
    case 'COMPLETED':
      return 'is-ok'
    case 'FAILED':
      return 'is-bad'
    case 'REPAIRING':
      return 'is-accent'
    case 'PARTS_READY':
      return 'is-ready'
    case 'PARTS_ORDERED':
      return 'is-pending'
    default:
      return 'is-muted'
  }
}

export function QueueBenchView({
  tickets,
  selectedTicketId,
  onSelectTicket,
  onTicketUpdated,
  onRefreshTickets,
}: QueueBenchViewProps) {
  const activeTicket =
    tickets.find((t) => t.ticket_id === selectedTicketId) ?? tickets[0] ?? null

  const [telemetry, setTelemetry] = useState<RuaTelemetry | null>(null)
  const [telemetryError, setTelemetryError] = useState<string | null>(null)
  const [cameraMode, setCameraMode] = useState<CameraMode>('sim_overview')
  const [cameraTick, setCameraTick] = useState(0)
  const [overviewBroken, setOverviewBroken] = useState(false)
  const [wristBroken, setWristBroken] = useState(false)
  const [showLiveBench, setShowLiveBench] = useState(false)
  const [showPartModal, setShowPartModal] = useState(false)
  const [liveLogs, setLiveLogs] = useState<Array<{ phase: string; text: string }>>(
    [],
  )

  const [actionBusy, setActionBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  // Verify arrived part inline form
  const [showVerifyPanel, setShowVerifyPanel] = useState(false)
  const [verifyPartNumber, setVerifyPartNumber] = useState('')
  const [verifyNote, setVerifyNote] = useState('')
  const [verifyPhoto, setVerifyPhoto] = useState<File | null>(null)
  const verifyFileRef = useRef<HTMLInputElement | null>(null)

  // Reset per-ticket UI state on ticket switch
  useEffect(() => {
    setShowVerifyPanel(false)
    setShowPartModal(false)
    setActionError(null)
    setVerifyPhoto(null)
    setVerifyNote('')
    setShowLiveBench(false)
    setLiveLogs([])
    setVerifyPartNumber(
      activeTicket?.verified_part_number ||
        activeTicket?.recommended_part_number ||
        '',
    )
  }, [activeTicket?.ticket_id])

  useEffect(() => {
    if (!showPartModal) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowPartModal(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [showPartModal])

  const isCompletedTicket = activeTicket?.status === 'COMPLETED'
  const displayingReplay = isCompletedTicket && !showLiveBench
  const pollTelemetry = useCallback(async () => {
    try {
      const data = await fetchRuaStatus()
      setTelemetry(data)
      setTelemetryError(data.error)
      const logLine = (data.supervisor_log || '').trim()
      if (logLine) {
        const phase = String(
          data.sim_status?.phase || data.sim_status?.scene || 'active',
        ).replace(/_/g, ' ')
        setLiveLogs((prev) => {
          if (prev.length > 0 && prev[prev.length - 1].text === logLine) {
            return prev
          }
          return [...prev, { phase, text: logLine }]
        })
      }
    } catch (err) {
      setTelemetryError(
        err instanceof Error ? err.message : 'SO-101 telemetry unavailable',
      )
    }
  }, [])

  const isRunning =
    Boolean(telemetry?.running) || activeTicket?.status === 'REPAIRING'

  useEffect(() => {
    if (displayingReplay) return
    void pollTelemetry()
    const id = window.setInterval(() => {
      void pollTelemetry()
    }, isRunning ? 1200 : 3500)
    return () => window.clearInterval(id)
  }, [pollTelemetry, isRunning, displayingReplay])

  useEffect(() => {
    if (displayingReplay) return
    const id = window.setInterval(() => {
      setOverviewBroken(false)
      setWristBroken(false)
      setCameraTick((t) => t + 1)
    }, isRunning ? 900 : 3500)
    return () => window.clearInterval(id)
  }, [isRunning, displayingReplay])

  const refreshCamerasNow = () => {
    setOverviewBroken(false)
    setWristBroken(false)
    setCameraTick((t) => t + 1)
    void pollTelemetry()
  }

  const handleMarkOrdered = async () => {
    if (!activeTicket) return
    setActionBusy(true)
    setActionError(null)
    try {
      const updated = await updateTicketStatus(
        activeTicket.ticket_id,
        'PARTS_ORDERED',
      )
      onTicketUpdated(updated)
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to update status.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleVerifyPart = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!activeTicket) return
    setActionBusy(true)
    setActionError(null)
    try {
      const updated = await verifyTicketPart(activeTicket.ticket_id, {
        partNumber: verifyPartNumber,
        note: verifyNote,
        photo: verifyPhoto,
      })
      onTicketUpdated(updated)
      setShowVerifyPanel(false)
      setVerifyPhoto(null)
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Part verification failed.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleRunArm = async () => {
    if (!activeTicket) return
    setActionBusy(true)
    setActionError(null)
    setShowLiveBench(true)
    try {
      const updated = await runTicketRepair(activeTicket.ticket_id)
      onTicketUpdated(updated)
      void pollTelemetry()
      void onRefreshTickets()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to start SO-101.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleStopArm = async () => {
    setActionBusy(true)
    setActionError(null)
    try {
      await stopRuaArm()
      await pollTelemetry()
      await onRefreshTickets()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to stop SO-101.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleResetBench = async () => {
    setActionBusy(true)
    setActionError(null)
    setLiveLogs([])
    try {
      await resetRuaBench()
      refreshCamerasNow()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to reset bench.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const simStatus = telemetry?.sim_status ?? {}
  const coverRad =
    typeof simStatus.cover_angle_rad === 'number'
      ? simStatus.cover_angle_rad
      : null
  const coverDeg =
    coverRad !== null ? Math.round((coverRad * 180) / Math.PI) : null
  const coverOpen = Boolean(simStatus.cover_open)
  const swollenRemoved = Boolean(simStatus.swollen_removed)
  const replacementSeated = Boolean(simStatus.replacement_seated)
  const connectorUnplugged = Boolean(simStatus.connector_unplugged)
  const livePhase = String(
    simStatus.phase || simStatus.scene || (telemetry?.connected ? 'ready' : 'offline'),
  )
  const driverLabel = simStatus.driver_held
    ? 'HELD'
    : simStatus.driver_docked
      ? 'DOCKED'
      : '—'
  const fastenersTotal =
    typeof simStatus.fasteners_total === 'number'
      ? simStatus.fasteners_total
      : 5
  const fastenersRemoved =
    typeof simStatus.fasteners_removed === 'number'
      ? simStatus.fasteners_removed
      : 0
  const fastenersFastened =
    typeof simStatus.fasteners_fastened === 'number'
      ? simStatus.fasteners_fastened
      : 0
  const hasFastenerMetrics =
    typeof simStatus.fasteners_removed === 'number' ||
    typeof simStatus.fasteners_fastened === 'number'
  const fastenersText = !hasFastenerMetrics
    ? { value: '—', tag: '', ok: false }
    : replacementSeated || simStatus.repair_complete
      ? {
          value: `${fastenersFastened}/${fastenersTotal}`,
          tag: 'SECURED',
          ok: fastenersFastened >= fastenersTotal,
        }
      : fastenersRemoved > 0
        ? {
            value: `${fastenersRemoved}/${fastenersTotal}`,
            tag: 'REMOVED',
            ok: fastenersRemoved >= fastenersTotal,
          }
        : {
            value: `${fastenersFastened}/${fastenersTotal}`,
            tag: 'SECURED',
            ok: false,
          }

  return (
    <main className="page-shell queue-layout">
      {/* Left column: Queue */}
      <aside className="panel queue-column">
        <div className="panel-head">
          <CharReveal text="QUEUE" className="screen-h1" />
          <span className="mono queue-count-badge">{tickets.length}</span>
        </div>

        {tickets.length === 0 ? (
          <div className="empty-state">
            <p className="empty-title">No tickets</p>
            <p className="empty-sub">Run an intake diagnosis and add it here.</p>
          </div>
        ) : (
          <div className="ticket-list">
            {tickets.map((ticket) => {
              const selected = activeTicket?.ticket_id === ticket.ticket_id
              return (
                <button
                  key={ticket.ticket_id}
                  type="button"
                  className={`ticket-item ${selected ? 'is-selected' : ''}`}
                  onClick={() => onSelectTicket(ticket.ticket_id)}
                >
                  <div className="ticket-item-top">
                    <span className="ticket-status-tag mono">
                      <span className={`status-dot ${statusClass(ticket.status)}`} />
                      {ticket.status}
                    </span>
                    <span className="mono text-dim">
                      {formatTimestamp(ticket.created_at)}
                    </span>
                  </div>
                  <div className="ticket-item-device">{ticket.device_name}</div>
                  <div className="ticket-item-fault">{ticket.fault_summary}</div>
                  <div className="ticket-item-id mono">{ticket.ticket_id}</div>
                </button>
              )
            })}
          </div>
        )}
      </aside>

      {/* Right column: Active Ticket + (Repair Replay OR Live SO-101 Bench) */}
      <section className="bench-column">
        {activeTicket && (
          <div className="panel ticket-detail-panel">
            <div className="result-head">
              <div className="result-titles">
                <div className="ticket-meta-row">
                  <span className="mono text-dim">{activeTicket.ticket_id}</span>
                  <span className="ticket-status-tag mono">
                    <span
                      className={`status-dot ${statusClass(activeTicket.status)}`}
                    />
                    {activeTicket.status}
                  </span>
                  <span
                    className={`badge mono ${
                      activeTicket.safety_status === 'HAZARD'
                        ? 'badge-hazard'
                        : activeTicket.safety_status === 'SAFE_REPAIR'
                          ? 'badge-ok'
                          : 'badge-warn'
                    }`}
                  >
                    {activeTicket.safety_status}
                  </span>
                </div>
                <h2 className="device-headline">{activeTicket.device_name}</h2>
                <p className="fault-headline">{activeTicket.fault_summary}</p>
              </div>

              {activeTicket.recommended_part_name && (
                <button
                  type="button"
                  className="btn-secondary part-trigger"
                  onClick={() => setShowPartModal(true)}
                >
                  <span>
                    {activeTicket.verified_part_number ||
                      activeTicket.recommended_part_number ||
                      'Part'}
                  </span>
                  {activeTicket.cost_comparison?.part_cost_sgd != null && (
                    <span className="is-ok-text">
                      S${Math.round(activeTicket.cost_comparison.part_cost_sgd)}
                    </span>
                  )}
                </button>
              )}
            </div>

            {/* Stage progression controls (only for incomplete tickets) */}
            {!isCompletedTicket && (
              <div className="stage-controls">
                {activeTicket.status === 'DIAGNOSED' && (
                  <>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => void handleMarkOrdered()}
                      disabled={actionBusy}
                    >
                      Mark Parts Ordered
                    </button>
                    <button
                      type="button"
                      className="btn-ghost"
                      onClick={() => setShowVerifyPanel((v) => !v)}
                      disabled={actionBusy}
                    >
                      Verify Arrived Part
                    </button>
                  </>
                )}

                {activeTicket.status === 'PARTS_ORDERED' && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setShowVerifyPanel((v) => !v)}
                    disabled={actionBusy}
                  >
                    {showVerifyPanel ? 'Hide Verification' : 'Verify & Mark Parts Ready'}
                  </button>
                )}

                {(activeTicket.status === 'PARTS_READY' ||
                  activeTicket.status === 'FAILED') && (
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => void handleRunArm()}
                    disabled={actionBusy || isRunning}
                  >
                    Confirm &amp; Run SO-101
                  </button>
                )}

                {activeTicket.status === 'REPAIRING' && (
                  <span className="mono running-pill">
                    <span className="status-dot is-accent" />
                    SO-101 active
                  </span>
                )}
              </div>
            )}

            {/* Inline Verify Arrived Part Panel */}
            {showVerifyPanel &&
              (activeTicket.status === 'DIAGNOSED' ||
                activeTicket.status === 'PARTS_ORDERED') && (
                <form className="verify-panel" onSubmit={handleVerifyPart}>
                  <div className="verify-fields">
                    <input
                      type="text"
                      className="input-field mono"
                      placeholder="Part number (e.g. FRANBBAT01)"
                      value={verifyPartNumber}
                      onChange={(e) => setVerifyPartNumber(e.target.value)}
                      disabled={actionBusy}
                    />
                    <input
                      type="text"
                      className="input-field"
                      placeholder="Arrival note (optional)"
                      value={verifyNote}
                      onChange={(e) => setVerifyNote(e.target.value)}
                      disabled={actionBusy}
                    />
                  </div>
                  <div className="verify-actions">
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => verifyFileRef.current?.click()}
                      disabled={actionBusy}
                    >
                      {verifyPhoto ? verifyPhoto.name : 'Attach part photo'}
                    </button>
                    <input
                      ref={verifyFileRef}
                      type="file"
                      accept="image/*"
                      capture="environment"
                      hidden
                      onChange={(e) => {
                        setVerifyPhoto(e.target.files?.[0] ?? null)
                        e.target.value = ''
                      }}
                    />
                    <button
                      type="submit"
                      className="btn-primary"
                      disabled={actionBusy}
                    >
                      {actionBusy ? 'Verifying…' : 'Verify & Mark Parts Ready'}
                    </button>
                  </div>
                </form>
              )}

            {activeTicket.operator_note && activeTicket.status === 'FAILED' && (
              <div className="error-banner" role="alert">
                {activeTicket.operator_note}
              </div>
            )}

            {actionError && (
              <div className="error-banner" role="alert">
                {actionError}
              </div>
            )}
          </div>
        )}

        {/* Mutually Exclusive: Repair Replay (completed) OR Live SO-101 Bench */}
        {displayingReplay && activeTicket ? (
          <ReplayPlayer
            ticketId={activeTicket.ticket_id}
            onSwitchToLive={() => setShowLiveBench(true)}
          />
        ) : (
          <div className="cli-window bench-panel">
            <div className="cli-chrome">
              <div className="cli-chrome-left">
                <span className="cli-dots" aria-hidden="true">
                  <span className="cli-dot" />
                  <span className="cli-dot" />
                  <span className="cli-dot" />
                </span>
                <span className="cli-chrome-title mono">ROBOT-USE AGENT · LIVE</span>
                <span className="mono bench-conn">
                  <span
                    className={`status-dot ${telemetry?.connected ? 'is-ok' : 'is-bad'}`}
                  />
                  {telemetry?.connected ? 'ONLINE' : 'OFFLINE'}
                </span>
              </div>

              <div className="bench-controls">
                <div className="camera-switch" role="group" aria-label="Live camera">
                  <button
                    type="button"
                    className={`cam-tab ${cameraMode === 'sim_overview' ? 'is-active' : ''}`}
                    onClick={() => setCameraMode('sim_overview')}
                  >
                    Overview
                  </button>
                  <button
                    type="button"
                    className={`cam-tab ${cameraMode === 'sim_wrist' ? 'is-active' : ''}`}
                    onClick={() => setCameraMode('sim_wrist')}
                  >
                    Wrist
                  </button>
                </div>

                <button
                  type="button"
                  className="btn-ghost"
                  onClick={refreshCamerasNow}
                  disabled={actionBusy}
                >
                  Refresh
                </button>

                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => void handleResetBench()}
                  disabled={actionBusy || isRunning}
                >
                  Reset Bench
                </button>

                <button
                  type="button"
                  className="btn-danger"
                  onClick={() => void handleStopArm()}
                  disabled={actionBusy}
                >
                  Stop Arm
                </button>

                {isCompletedTicket && (
                  <button
                    type="button"
                    className="btn-ghost"
                    onClick={() => setShowLiveBench(false)}
                  >
                    Replay
                  </button>
                )}
              </div>
            </div>

            <div className="cli-body">
              {/* Single Large 16:9 Live Camera */}
              <div className="camera-frame camera-frame-lg">
                <span className="camera-tag mono">
                  {cameraMode === 'sim_overview' ? 'OVERVIEW' : 'WRIST'}
                </span>
                {cameraMode === 'sim_overview' ? (
                  overviewBroken ? (
                    <div className="camera-fallback mono">Camera feed offline</div>
                  ) : (
                    <img
                      src={getCameraUrl('sim_overview', cameraTick)}
                      alt="SO-101 bench overview"
                      onError={() => setOverviewBroken(true)}
                    />
                  )
                ) : wristBroken ? (
                  <div className="camera-fallback mono">Camera feed offline</div>
                ) : (
                  <img
                    src={getCameraUrl('sim_wrist', cameraTick)}
                    alt="SO-101 wrist view"
                    onError={() => setWristBroken(true)}
                  />
                )}
              </div>

              {/* Live Telemetry Strip */}
              <div className="telemetry-strip">
                <div className="telemetry-cell">
                  <span className="telemetry-label">Phase</span>
                  <span className="telemetry-value mono">
                    {livePhase.replace(/_/g, ' ')}
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Fasteners</span>
                  <span
                    className={`telemetry-value mono ${fastenersText.ok ? 'is-ok-text' : ''}`}
                  >
                    {fastenersText.value}{' '}
                    {fastenersText.tag && (
                      <span className="text-dim">{fastenersText.tag}</span>
                    )}
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Driver</span>
                  <span
                    className={`telemetry-value mono ${simStatus.driver_held ? 'is-accent' : ''}`}
                  >
                    {driverLabel}
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Cover</span>
                  <span className="telemetry-value mono">
                    {coverDeg !== null ? `${coverDeg}°` : '—'}{' '}
                    <span className="text-dim">{coverOpen ? 'OPEN' : 'CLOSED'}</span>
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Connector</span>
                  <span
                    className={`telemetry-value mono ${connectorUnplugged ? 'is-accent' : ''}`}
                  >
                    {connectorUnplugged ? 'UNPLUGGED' : 'PLUGGED'}
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Swollen cell</span>
                  <span
                    className={`telemetry-value mono ${swollenRemoved ? 'is-ok-text' : ''}`}
                  >
                    {swollenRemoved ? 'REMOVED' : 'IN BAY'}
                  </span>
                </div>
                <div className="telemetry-cell">
                  <span className="telemetry-label">Replacement</span>
                  <span
                    className={`telemetry-value mono ${replacementSeated ? 'is-ok-text' : ''}`}
                  >
                    {replacementSeated ? 'SEATED' : 'PENDING'}
                  </span>
                </div>
              </div>

              {/* Cumulative Live Agent Reasoning Log */}
              {liveLogs.length > 0 && (
                <div className="rua-log-box">
                  <div className="rua-log-head mono">
                    <span>AGENT REASONING</span>
                  </div>
                  <div className="rua-log-list mono">
                    {liveLogs.map((entry, idx) => (
                      <div
                        key={`${idx}-${entry.phase}`}
                        className={`rua-log-row ${idx === liveLogs.length - 1 ? 'is-active' : ''}`}
                      >
                        <span className="rua-log-idx">
                          {String(idx + 1).padStart(2, '0')}
                        </span>
                        <span className="rua-log-phase">{entry.phase}</span>
                        <span className="rua-log-text">{entry.text}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {telemetryError && (
                <p className="telemetry-error mono">{telemetryError}</p>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Part & Cost Details Modal */}
      {showPartModal && activeTicket && (
        <div
          className="photo-lightbox"
          role="dialog"
          aria-modal="true"
          aria-label="Replacement part details"
          onClick={() => setShowPartModal(false)}
        >
          <div
            className="part-modal-dialog"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="part-modal-head">
              <span className="mono section-kicker">REPLACEMENT PART</span>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => setShowPartModal(false)}
              >
                Close
              </button>
            </div>

            <div className="part-modal-body">
              <div className="part-modal-title-row">
                <h3 className="panel-title">
                  {activeTicket.recommended_part_name}
                </h3>
                {(activeTicket.verified_part_number ||
                  activeTicket.recommended_part_number) && (
                  <span className="mono part-number">
                    {activeTicket.verified_part_number ||
                      activeTicket.recommended_part_number}
                  </span>
                )}
              </div>

              {activeTicket.cost_comparison && (
                <div className="cost-grid">
                  <div className="cost-cell">
                    <span className="cost-label">Part</span>
                    <span className="cost-value mono">
                      {activeTicket.cost_comparison.part_cost_sgd != null
                        ? `S$${Math.round(activeTicket.cost_comparison.part_cost_sgd)}`
                        : '—'}
                    </span>
                  </div>
                  <div className="cost-cell">
                    <span className="cost-label">New device</span>
                    <span className="cost-value mono">
                      S${Math.round(activeTicket.cost_comparison.replacement_device_sgd)}
                    </span>
                  </div>
                  <div className="cost-cell">
                    <span className="cost-label">Savings</span>
                    <span className="cost-value mono is-accent">
                      {activeTicket.cost_comparison.savings_sgd != null
                        ? `S$${Math.round(activeTicket.cost_comparison.savings_sgd)}`
                        : '—'}
                    </span>
                  </div>
                </div>
              )}

              {activeTicket.part_listings.length > 0 && (
                <div className="listing-list">
                  {activeTicket.part_listings.map((item, idx) => (
                    <a
                      key={`${item.url}-${idx}`}
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="listing-row"
                    >
                      <div className="listing-main">
                        <span className="listing-vendor mono">
                          {item.vendor}
                        </span>
                        <span className="listing-title">{item.title}</span>
                      </div>
                      <span className="listing-price mono">
                        {item.price_sgd !== null
                          ? `S$${Math.round(item.price_sgd)}`
                          : item.price_text || 'View'}
                      </span>
                    </a>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </main>
  )
}
