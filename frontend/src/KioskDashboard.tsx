import { useEffect, useState } from 'react'
import { SO101Scene3D } from './SO101Scene3D'
import type {
  KioskExecuteResponse,
  RuaStatusResponse,
  SO101PoseStep,
  Ticket,
  TicketStatus,
} from './types'

interface KioskDashboardProps {
  tickets: Ticket[]
  onRefresh: () => Promise<void>
}

const DEFAULT_TRAJECTORY: SO101PoseStep[] = [
  { phase: 'HOME_POSE', description: 'Calibrating 6-DOF SO-101 joints', joints_deg: [0, 15, 55, 35, 0, 15] },
  { phase: 'ALIGN_JIG', description: 'Positioning above router reset pin', joints_deg: [-5, 42, 72, 56, 0, 12] },
  { phase: 'ENGAGE_PIN', description: 'Depressing reset pin (3.2s)', joints_deg: [-5, 56, 73, 46, 0, 2] },
  { phase: 'POWER_CYCLE', description: 'Toggling 12V DC power switch', joints_deg: [7, 58, 70, 47, 18, 2] },
  { phase: 'VERIFY_LED', description: 'Polling WAN/SYS LED recovery', joints_deg: [0, 26, 62, 42, 0, 15] },
  { phase: 'RELEASE', description: 'Returning arm to park pose', joints_deg: [0, 15, 55, 35, 0, 15] },
]

export function KioskDashboard({ tickets, onRefresh }: KioskDashboardProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [operatorNote, setOperatorNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [trajectory, setTrajectory] = useState<SO101PoseStep[]>(DEFAULT_TRAJECTORY)
  const [simStep, setSimStep] = useState<number>(-1)
  const [ruaStatus, setRuaStatus] = useState<RuaStatusResponse | null>(null)

  const selected = tickets.find((t) => t.ticket_id === selectedId) ?? tickets[0] ?? null

  useEffect(() => {
    if (selected && !selectedId) {
      setSelectedId(selected.ticket_id)
    }
  }, [selected, selectedId])

  useEffect(() => {
    fetch('/api/kiosk/rua/status')
      .then((r) => (r.ok ? r.json() : null))
      .then((data: RuaStatusResponse | null) => {
        if (data) setRuaStatus(data)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (simStep < 0 || simStep >= trajectory.length - 1) return
    const timer = setTimeout(() => {
      setSimStep((prev) => prev + 1)
    }, 900)
    return () => clearTimeout(timer)
  }, [simStep, trajectory.length])

  async function updateStatus(ticketId: string, status: TicketStatus, note?: string) {
    setBusy(true)
    try {
      const resp = await fetch(`/api/tickets/${ticketId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status,
          operator_note: note ?? (operatorNote.trim() || undefined),
        }),
      })
      if (resp.ok) {
        await onRefresh()
      }
    } finally {
      setBusy(false)
    }
  }

  async function handleRunSO101() {
    if (!selected) return
    setBusy(true)
    try {
      const resp = await fetch(`/api/kiosk/tickets/${selected.ticket_id}/execute`, {
        method: 'POST',
      })
      if (resp.ok) {
        const data: KioskExecuteResponse = await resp.json()
        setTrajectory(data.trajectory)
        setSimStep(0)
        await onRefresh()
      }
    } finally {
      setBusy(false)
    }
  }

  async function handleComplete() {
    if (!selected) return
    setSimStep(trajectory.length - 1)
    await updateStatus(
      selected.ticket_id,
      'COMPLETED',
      operatorNote.trim() || 'SO-101 recovery verified & device ready for pickup',
    )
  }

  const activePose = simStep >= 0 ? trajectory[simStep] : trajectory[0]
  const queuedCount = tickets.filter((t) => t.status === 'QUEUED').length
  const activeCount = tickets.filter((t) => t.status === 'IN_PROGRESS').length
  const doneCount = tickets.filter((t) => t.status === 'COMPLETED').length

  return (
    <div className="kiosk-grid">
      <div className="kiosk-col">
        <div className="section">
          <div className="section-header">
            <span>01 // TICKET QUEUE</span>
            <button type="button" className="preset-btn" style={{ margin: 0 }} onClick={onRefresh}>
              SYNC
            </button>
          </div>

          <div className="kpi-row">
            <div className="kpi-box">
              <div className="kpi-val">{queuedCount}</div>
              <div className="kpi-lbl">QUEUED</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-val">{activeCount}</div>
              <div className="kpi-lbl">IN_PROGRESS</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-val">{doneCount}</div>
              <div className="kpi-lbl">COMPLETED</div>
            </div>
          </div>

          {tickets.length === 0 ? (
            <div className="muted-text">
              No tickets in queue. Submit a ticket from the Phone App to see it live here.
            </div>
          ) : (
            tickets.map((t) => (
              <button
                key={t.ticket_id}
                type="button"
                className={`ticket-select ${selected?.ticket_id === t.ticket_id ? 'active' : ''}`}
                onClick={() => {
                  setSelectedId(t.ticket_id)
                  setSimStep(-1)
                }}
              >
                <div className="ticket-top">
                  <span>{t.ticket_id}</span>
                  <span
                    className={`status-tag ${
                      t.status === 'COMPLETED'
                        ? 'SAFE_DIY'
                        : t.status === 'IN_PROGRESS'
                          ? 'KIOSK_REQUIRED'
                          : ''
                    }`}
                  >
                    {t.status}
                  </span>
                </div>
                <div style={{ fontSize: 13, fontWeight: 600, textAlign: 'left' }}>
                  {t.device_summary}
                </div>
                <div className="muted-text" style={{ textAlign: 'left', marginTop: 2 }}>
                  {t.customer_contact ? `${t.customer_contact} // ` : ''}
                  LANG: {t.detected_language.toUpperCase()} // {t.safety_status}
                </div>
              </button>
            ))
          )}
        </div>
      </div>

      <div className="kiosk-col">
        <div className="section">
          <div className="section-header">
            <span>02 // SO-101 OPERATOR BENCH</span>
            <span>{ruaStatus ? ruaStatus.mode : 'CHECKING RUA...'}</span>
          </div>

          {!selected ? (
            <div className="muted-text">
              Select a ticket from the queue to inspect diagnostics and run SO-101.
            </div>
          ) : (
            <>
              <div className={`status-banner ${selected.safety_status}`}>
                <div className={`status-tag ${selected.safety_status}`}>
                  {selected.status} // {selected.safety_status}
                </div>
                <div className="device-title">{selected.device_summary}</div>
                {selected.customer_contact && (
                  <div className="muted-text">OWNER: {selected.customer_contact}</div>
                )}
                {selected.user_notes && (
                  <div className="muted-text">USER: "{selected.user_notes}"</div>
                )}
                {selected.safety_flags.length > 0 && (
                  <div className="mono-chips">
                    {selected.safety_flags.map((f) => (
                      <span key={f} className="chip">
                        {f}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <SO101Scene3D
                jointsDeg={activePose?.joints_deg ?? [0, -25, 45, -20, 0, 15]}
                phase={simStep >= 0 ? activePose.phase : 'STANDBY'}
              />

              {ruaStatus?.connected && (
                <div style={{ marginBottom: 10 }}>
                  <a
                    href={ruaStatus.viewer_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-secondary"
                    style={{ display: 'block', textAlign: 'center', textDecoration: 'none' }}
                  >
                    OPEN LIVE RUA 3D VIEWER ({ruaStatus.viewer_url})
                  </a>
                </div>
              )}

              <div className="so101-panel">
                <div className="section-header" style={{ marginBottom: 8 }}>
                  <span>RUA // SO-101 RECOVERY SEQUENCE</span>
                  <span>
                    {simStep >= 0 ? `STEP ${simStep + 1}/${trajectory.length}` : 'STANDBY'}
                  </span>
                </div>
                <div className="so101-log">
                  {trajectory.map((step, idx) => {
                    const state =
                      simStep < 0
                        ? 'pending'
                        : idx < simStep
                          ? 'done'
                          : idx === simStep
                            ? 'active'
                            : 'pending'
                    return (
                      <div key={step.phase} className={`so101-step ${state}`}>
                        <span>
                          {state === 'done' ? '[OK]' : state === 'active' ? '[>>]' : '[  ]'}
                        </span>
                        <span>
                          {step.phase} // {step.description}
                        </span>
                      </div>
                    )
                  })}
                </div>
              </div>

              {selected.status === 'COMPLETED' ? (
                <div className="status-banner SAFE_DIY" style={{ marginTop: 12, marginBottom: 0 }}>
                  <div className="status-tag SAFE_DIY">COMPLETED // READY FOR PICKUP</div>
                  {selected.operator_note && (
                    <div className="muted-text" style={{ marginTop: 4 }}>
                      OP: {selected.operator_note}
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <label className="field-label" htmlFor="op-note" style={{ marginTop: 12 }}>
                    OPERATOR NOTE
                  </label>
                  <input
                    id="op-note"
                    type="text"
                    className="input-line"
                    value={operatorNote}
                    onChange={(e) => setOperatorNote(e.target.value)}
                    placeholder="Optional bench note (e.g. ESP32-S3 jig reset OK)"
                  />

                  <div className="kiosk-actions">
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={busy}
                      onClick={handleRunSO101}
                    >
                      CLAIM & RUN SO-101
                    </button>
                    <button
                      type="button"
                      className="btn-secondary"
                      disabled={busy}
                      onClick={handleComplete}
                    >
                      MARK COMPLETED
                    </button>
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
