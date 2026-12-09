import { useCallback, useEffect, useRef, useState } from 'react'
import {
  fetchRuaStatus,
  fetchTicketTrace,
  getCameraUrl,
  resetRuaBench,
  runTicketRepair,
  stopRuaArm,
  stopTicketRepair,
  updateTicketStatus,
  verifyTicketPart,
} from '../api'
import type {
  RepairTrace,
  RuaTelemetry,
  Ticket,
  TicketStatus,
} from '../types'
import { ReplayPlayer } from './ReplayPlayer'

interface QueueBenchViewProps {
  tickets: Ticket[]
  selectedTicketId: string | null
  onSelectTicket: (ticketId: string) => void
  onTicketUpdated: (ticket: Ticket) => void
  onRefreshTickets: () => Promise<void>
}

type CameraMode = 'dual' | 'sim_overview' | 'sim_wrist'

function formatTimestamp(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function statusClass(status: TicketStatus): string {
  switch (status) {
    case 'COMPLETED':
      return 'is-ok'
    case 'REPAIRING':
      return 'is-accent'
    case 'FAILED':
      return 'is-bad'
    case 'PARTS_READY':
      return 'is-ready'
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
  const [cameraMode, setCameraMode] = useState<CameraMode>('dual')
  const [cameraTick, setCameraTick] = useState(() => Date.now())
  const [overviewBroken, setOverviewBroken] = useState(false)
  const [wristBroken, setWristBroken] = useState(false)

  // Stage actions state
  const [actionBusy, setActionBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  // Verify arrived part inline panel
  const [showVerifyPanel, setShowVerifyPanel] = useState(false)
  const [verifyPartNumber, setVerifyPartNumber] = useState('')
  const [verifyNote, setVerifyNote] = useState('')
  const [verifyPhoto, setVerifyPhoto] = useState<File | null>(null)
  const verifyFileRef = useRef<HTMLInputElement | null>(null)

  // Trace replay drawer
  const [traceOpen, setTraceOpen] = useState(false)
  const [traceLoading, setTraceLoading] = useState(false)
  const [traceData, setTraceData] = useState<RepairTrace | null>(null)
  const [traceError, setTraceError] = useState<string | null>(null)

  const isRunning =
    Boolean(telemetry?.running) || activeTicket?.status === 'REPAIRING'

  // Sync verify form defaults when selected ticket changes
  useEffect(() => {
    setActionError(null)
    setTraceOpen(false)
    setTraceData(null)
    setTraceError(null)
    setVerifyPhoto(null)
    setVerifyNote('')
    if (activeTicket) {
      setVerifyPartNumber(activeTicket.recommended_part_number || '')
      setShowVerifyPanel(activeTicket.status === 'PARTS_ORDERED')
    } else {
      setShowVerifyPanel(false)
    }
  }, [activeTicket?.ticket_id, activeTicket?.status])

  const pollTelemetry = useCallback(async () => {
    try {
      const data = await fetchRuaStatus()
      setTelemetry(data)
      setTelemetryError(data.error)
    } catch (err) {
      setTelemetryError(
        err instanceof Error ? err.message : 'Unable to reach SO-101 bench.',
      )
    }
  }, [])

  // Telemetry polling (faster while active/running)
  useEffect(() => {
    void pollTelemetry()
    const intervalMs = isRunning ? 1000 : 4000
    const id = window.setInterval(() => {
      void pollTelemetry()
    }, intervalMs)
    return () => window.clearInterval(id)
  }, [pollTelemetry, isRunning])

  // Live camera feed refresh (~2.5 fps while running)
  useEffect(() => {
    if (!isRunning) return
    const id = window.setInterval(() => {
      setOverviewBroken(false)
      setWristBroken(false)
      setCameraTick(Date.now())
    }, 400)
    return () => window.clearInterval(id)
  }, [isRunning])

  const refreshCamerasNow = () => {
    setOverviewBroken(false)
    setWristBroken(false)
    setCameraTick(Date.now())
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
      setShowVerifyPanel(true)
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to update ticket status.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleVerifyPart = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!activeTicket) return
    if (!verifyPartNumber.trim() && !verifyPhoto) {
      setActionError('Enter a part number or attach a photo of the arrived part.')
      return
    }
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
      setVerifyNote('')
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
    try {
      const updated = await runTicketRepair(activeTicket.ticket_id)
      onTicketUpdated(updated)
      refreshCamerasNow()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to start SO-101 run.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleStopArm = async () => {
    setActionBusy(true)
    setActionError(null)
    try {
      if (activeTicket && activeTicket.status === 'REPAIRING') {
        await stopTicketRepair(activeTicket.ticket_id)
      } else {
        await stopRuaArm()
      }
      await Promise.all([pollTelemetry(), onRefreshTickets()])
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Failed to stop arm.',
      )
    } finally {
      setActionBusy(false)
    }
  }

  const handleResetBench = async () => {
    setActionBusy(true)
    setActionError(null)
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

  const handleToggleTrace = async () => {
    if (!activeTicket) return
    if (traceOpen) {
      setTraceOpen(false)
      return
    }
    setTraceOpen(true)
    if (traceData && traceData.ticket_id === activeTicket.ticket_id) return
    setTraceLoading(true)
    setTraceError(null)
    try {
      const trace = await fetchTicketTrace(activeTicket.ticket_id)
      setTraceData(trace)
    } catch (err) {
      setTraceError(
        err instanceof Error ? err.message : 'Execution trace unavailable.',
      )
    } finally {
      setTraceLoading(false)
    }
  }

  const simStatus = telemetry?.sim_status ?? {}
  const livePhase = String(simStatus.phase || telemetry?.phase || 'idle')
  const hasFastenerMetrics =
    typeof simStatus.fasteners_removed === 'number' ||
    typeof simStatus.fasteners_fastened === 'number'
  const fastenersTotal =
    typeof simStatus.fasteners_total === 'number' && simStatus.fasteners_total > 0
      ? simStatus.fasteners_total
      : 5
  const fastenersRemoved =
    typeof simStatus.fasteners_removed === 'number' ? simStatus.fasteners_removed : 0
  const fastenersFastened =
    typeof simStatus.fasteners_fastened === 'number'
      ? simStatus.fasteners_fastened
      : Math.max(0, fastenersTotal - fastenersRemoved)
  const coverRad =
    typeof simStatus.cover_angle_rad === 'number'
      ? simStatus.cover_angle_rad
      : null
  const coverDeg = coverRad !== null ? Math.round((coverRad * 180) / Math.PI) : null
  const coverOpen = Boolean(simStatus.cover_open)
  const connectorUnplugged = Boolean(simStatus.connector_unplugged)
  const hasDriverMetric =
    typeof simStatus.driver_held === 'boolean' ||
    typeof simStatus.driver_docked === 'boolean'
  const driverLabel = !hasDriverMetric
    ? '—'
    : simStatus.driver_held
      ? 'HELD'
      : simStatus.driver_docked
        ? 'DOCKED'
        : 'FREE'
  const swollenRemoved = Boolean(simStatus.swollen_removed)
  const replacementSeated = Boolean(simStatus.replacement_seated)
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
            tag: 'OUT',
            ok: fastenersRemoved >= fastenersTotal,
          }
        : {
            value: `${fastenersFastened}/${fastenersTotal}`,
            tag: 'SECURED',
            ok: false,
          }
  const jointEntries = Object.entries(telemetry?.joint_positions ?? {})
  return (
    <main className="page-shell queue-layout">
      {/* Left column: Queue */}
      <aside className="panel queue-column">
        <div className="panel-head">
          <h1 className="panel-title">Queue</h1>
          <span className="mono text-dim">{tickets.length}</span>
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

      {/* Right column: Active Ticket & SO-101 Bench */}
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
                <div className="part-pill">
                  <span className="part-pill-name">
                    {activeTicket.recommended_part_name}
                  </span>
                  {(activeTicket.verified_part_number ||
                    activeTicket.recommended_part_number) && (
                    <span className="mono text-dim">
                      {activeTicket.verified_part_number ||
                        activeTicket.recommended_part_number}
                    </span>
                  )}
                  {activeTicket.cost_comparison?.part_cost_sgd != null && (
                    <span className="mono is-ok-text">
                      S${Math.round(activeTicket.cost_comparison.part_cost_sgd)} vs S$
                      {Math.round(activeTicket.cost_comparison.replacement_device_sgd)}
                      {activeTicket.cost_comparison.savings_sgd != null
                        ? ` · save S$${Math.round(activeTicket.cost_comparison.savings_sgd)}`
                        : ''}
                    </span>
                  )}
                </div>
              )}
            </div>

            {/* Stage progression controls */}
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

        {/* Live SO-101 Camera & Telemetry Panel */}
        <div className="panel bench-panel">
          <div className="bench-head">
            <div className="bench-title-group">
              <h2 className="panel-title">SO-101 Bench</h2>
              <span className="mono bench-conn">
                <span
                  className={`status-dot ${telemetry?.connected ? 'is-ok' : 'is-bad'}`}
                />
                {telemetry?.connected ? 'Connected' : 'Disconnected'}
              </span>
            </div>

            <div className="bench-controls">
              <div className="camera-switch">
                <button
                  type="button"
                  className={`cam-tab ${cameraMode === 'dual' ? 'is-active' : ''}`}
                  onClick={() => setCameraMode('dual')}
                >
                  Dual
                </button>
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
            </div>
          </div>

          {/* Camera Feeds */}
          <div className={`camera-grid mode-${cameraMode}`}>
            {(cameraMode === 'dual' || cameraMode === 'sim_overview') && (
              <div className="camera-frame">
                <span className="camera-tag mono">OVERVIEW</span>
                {overviewBroken ? (
                  <div className="camera-fallback mono">Camera feed offline</div>
                ) : (
                  <img
                    src={getCameraUrl('sim_overview', cameraTick)}
                    alt="SO-101 bench overview"
                    onError={() => setOverviewBroken(true)}
                  />
                )}
              </div>
            )}

            {(cameraMode === 'dual' || cameraMode === 'sim_wrist') && (
              <div className="camera-frame">
                <span className="camera-tag mono">WRIST</span>
                {wristBroken ? (
                  <div className="camera-fallback mono">Camera feed offline</div>
                ) : (
                  <img
                    src={getCameraUrl('sim_wrist', cameraTick)}
                    alt="SO-101 wrist view"
                    onError={() => setWristBroken(true)}
                  />
                )}
              </div>
            )}
          </div>

          {telemetry?.supervisor_log && (
            <div className="supervisor-bar mono">
              <span className="status-dot is-accent" />
              <span>{telemetry.supervisor_log}</span>
            </div>
          )}

          {/* Live Geist Mono Telemetry Strip */}
          <div className="telemetry-strip">
            <div className="telemetry-cell">
              <span className="telemetry-label">Phase</span>
              <span className="telemetry-value mono">{livePhase.replace(/_/g, ' ')}</span>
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

          {jointEntries.length > 0 && (
            <div className="joints-strip">
              {jointEntries.map(([name, val]) => (
                <div key={name} className="joint-item mono">
                  <span className="text-dim">{name}</span>
                  <span>{Number(val).toFixed(2)}</span>
                </div>
              ))}
            </div>
          )}

          {telemetryError && (
            <p className="telemetry-error mono">{telemetryError}</p>
          )}
        </div>

        {/* Completion Summary & Trace Replay */}
        {activeTicket?.status === 'COMPLETED' && activeTicket.repair_summary && (
          <div className="panel completion-panel">
            <div className="panel-head">
              <div className="completion-head-left">
                <span className="badge badge-ok mono">COMPLETED</span>
                <span className="mono text-dim">
                  {activeTicket.repair_summary.actions_count} steps ·{' '}
                  {formatTimestamp(activeTicket.repair_summary.completed_at)}
                </span>
              </div>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void handleToggleTrace()}
              >
                {traceOpen ? 'Hide Trace' : 'Execution Trace'}
              </button>
            </div>

            <p className="completion-summary">
              {activeTicket.repair_summary.summary}
            </p>

            <ReplayPlayer ticketId={activeTicket.ticket_id} />

            {(activeTicket.repair_summary.before_photo_url ||
              activeTicket.repair_summary.after_photo_url) && (
              <div className="snapshot-pair">
                {activeTicket.repair_summary.before_photo_url && (
                  <div className="snapshot-card">
                    <span className="camera-tag mono">BEFORE</span>
                    <img
                      src={activeTicket.repair_summary.before_photo_url}
                      alt="Before repair"
                    />
                  </div>
                )}
                {activeTicket.repair_summary.after_photo_url && (
                  <div className="snapshot-card">
                    <span className="camera-tag mono">AFTER</span>
                    <img
                      src={activeTicket.repair_summary.after_photo_url}
                      alt="After repair"
                    />
                  </div>
                )}
              </div>
            )}

            {traceOpen && (
              <div className="trace-drawer">
                {traceLoading && (
                  <p className="mono text-dim">Loading trace…</p>
                )}
                {traceError && (
                  <div className="error-banner">{traceError}</div>
                )}
                {traceData && (
                  <div className="trace-list">
                    {(traceData.actions ?? []).length === 0 ? (
                      <pre className="trace-json mono">
                        {JSON.stringify(traceData, null, 2)}
                      </pre>
                    ) : (
                      (traceData.actions ?? []).map((step, idx) => (
                        <div key={idx} className="trace-step">
                          <div className="trace-step-head mono">
                            <span>STEP {String(step.turn ?? idx + 1).padStart(2, '0')}</span>
                            {step.timestamp && (
                              <span className="text-dim">
                                {formatTimestamp(step.timestamp)}
                              </span>
                            )}
                          </div>
                          {step.tool_calls && step.tool_calls.length > 0 && (
                            <div className="trace-tools mono">
                              {step.tool_calls.map((tc, tIdx) => (
                                <div key={tIdx} className="trace-tool-call">
                                  <span className="is-accent">{tc.name}</span>
                                  {tc.args && (
                                    <span className="text-dim">
                                      {' '}
                                      {JSON.stringify(tc.args)}
                                    </span>
                                  )}
                                </div>
                              ))}
                            </div>
                          )}
                          {step.model_text && (
                            <p className="trace-note">{step.model_text}</p>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </section>
    </main>
  )
}
