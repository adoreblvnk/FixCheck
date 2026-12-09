import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { fetchTicketReplay } from '../api'
import type { SimSceneStatus, TicketReplay } from '../types'

interface ReplayPlayerProps {
  ticketId: string
  onSwitchToLive?: () => void
}

type ReplaySpeed = 1 | 2 | 4 | 8
type ReplayCamera = 'overview' | 'wrist'

const SPEEDS: ReplaySpeed[] = [1, 2, 4, 8]

interface ReasoningEntry {
  key: string
  frameIndex: number
  phase: string
  text: string
}

function formatFasteners(sim: SimSceneStatus): {
  value: string
  tag: string
  ok: boolean
} {
  const total =
    typeof sim.fasteners_total === 'number' ? sim.fasteners_total : 5
  const removed =
    typeof sim.fasteners_removed === 'number' ? sim.fasteners_removed : null
  const fastened =
    typeof sim.fasteners_fastened === 'number' ? sim.fasteners_fastened : null

  if (removed === null && fastened === null) {
    return { value: '—', tag: '', ok: false }
  }

  const r = removed ?? 0
  const f = fastened ?? 0

  if (sim.replacement_seated || sim.repair_complete) {
    return { value: `${f}/${total}`, tag: 'SECURED', ok: f >= total }
  }
  if (r > 0) {
    return { value: `${r}/${total}`, tag: 'REMOVED', ok: r >= total }
  }
  return { value: `${f}/${total}`, tag: 'SECURED', ok: false }
}

export function ReplayPlayer({ ticketId, onSwitchToLive }: ReplayPlayerProps) {
  const [replay, setReplay] = useState<TicketReplay | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState<ReplaySpeed>(4)
  const [cameraMode, setCameraMode] = useState<ReplayCamera>('overview')
  const [frameIndex, setFrameIndex] = useState(0)

  const logListRef = useRef<HTMLDivElement | null>(null)
  const rowRefs = useRef<Array<HTMLButtonElement | null>>([])

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    setPlaying(false)
    setFrameIndex(0)

    fetchTicketReplay(ticketId)
      .then((data) => {
        if (!active) return
        setReplay(data)
        setFrameIndex(0)
      })
      .catch((err) => {
        if (!active) return
        setReplay(null)
        setError(
          err instanceof Error ? err.message : 'Replay unavailable for this ticket.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [ticketId])

  const frames = replay?.frames ?? []
  const totalFrames = frames.length
  const safeIndex = totalFrames > 0 ? Math.min(frameIndex, totalFrames - 1) : 0
  const currentFrame = totalFrames > 0 ? frames[safeIndex] : null

  // Deduplicate chronological reasoning entries across frames
  const reasoningEntries = useMemo<ReasoningEntry[]>(() => {
    const out: ReasoningEntry[] = []
    let lastText = ''
    for (let i = 0; i < frames.length; i += 1) {
      const f = frames[i]
      const text = (f.supervisor_log || '').trim()
      if (!text || text === lastText) continue
      lastText = text
      out.push({
        key: `${i}-${f.phase}`,
        frameIndex: i,
        phase: String(f.phase || f.sim_status?.phase || 'active').replace(/_/g, ' '),
        text,
      })
    }
    return out
  }, [frames])

  // Active reasoning entry index synced to scrubber position
  const activeEntryIdx = useMemo(() => {
    let found = -1
    for (let i = 0; i < reasoningEntries.length; i += 1) {
      if (reasoningEntries[i].frameIndex <= safeIndex) {
        found = i
      } else {
        break
      }
    }
    return found
  }, [reasoningEntries, safeIndex])

  // Scroll ONLY the internal log container so the active orange row pins to the top
  // without ever shifting the page viewport away from the robot replay.
  useEffect(() => {
    if (activeEntryIdx < 0) return
    const listEl = logListRef.current
    const rowEl = rowRefs.current[activeEntryIdx]
    if (!listEl || !rowEl) return
    const targetTop = Math.max(0, rowEl.offsetTop - listEl.offsetTop)
    listEl.scrollTo({ top: targetTop, behavior: 'smooth' })
  }, [activeEntryIdx])

  // Playback timer
  useEffect(() => {
    if (!playing || totalFrames <= 1) return
    if (safeIndex >= totalFrames - 1) {
      setPlaying(false)
      return
    }

    const cur = frames[safeIndex]
    const next = frames[safeIndex + 1]
    const rawDeltaMs =
      cur && next && next.t_s > cur.t_s ? (next.t_s - cur.t_s) * 1000 : 600
    const delayMs = Math.max(40, Math.round(rawDeltaMs / speed))

    const timer = window.setTimeout(() => {
      setFrameIndex((prev) => {
        const nextIdx = prev + 1
        if (nextIdx >= totalFrames - 1) {
          setPlaying(false)
          return totalFrames - 1
        }
        return nextIdx
      })
    }, delayMs)

    return () => window.clearTimeout(timer)
  }, [playing, safeIndex, speed, totalFrames, frames])

  // Preload next 3 frames for smooth scrubbing/playback
  useEffect(() => {
    if (totalFrames === 0) return
    for (let offset = 1; offset <= 3; offset += 1) {
      const upcoming = frames[safeIndex + offset]
      if (!upcoming) break
      const url =
        cameraMode === 'overview'
          ? upcoming.overview_url
          : upcoming.wrist_url
      if (url) {
        const img = new Image()
        img.src = url
      }
    }
  }, [safeIndex, totalFrames, frames, cameraMode])

  const handleTogglePlay = () => {
    if (totalFrames <= 1) return
    if (playing) {
      setPlaying(false)
    } else {
      if (safeIndex >= totalFrames - 1) {
        setFrameIndex(0)
      }
      setPlaying(true)
    }
  }

  const progressPct = useMemo(() => {
    if (totalFrames <= 1) return 0
    return (safeIndex / (totalFrames - 1)) * 100
  }, [safeIndex, totalFrames])

  if (loading) {
    return (
      <div className="cli-window replay-player">
        <div className="cli-chrome">
          <div className="cli-chrome-left">
            <span className="cli-dots" aria-hidden="true">
              <span className="cli-dot" />
              <span className="cli-dot" />
              <span className="cli-dot" />
            </span>
            <span className="cli-chrome-title mono">ROBOT-USE AGENT · REPLAY</span>
          </div>
          <span className="mono text-dim">Loading…</span>
        </div>
      </div>
    )
  }

  if (error || !replay || totalFrames === 0 || !currentFrame) {
    return (
      <div className="cli-window replay-player">
        <div className="cli-chrome">
          <div className="cli-chrome-left">
            <span className="cli-dots" aria-hidden="true">
              <span className="cli-dot" />
              <span className="cli-dot" />
              <span className="cli-dot" />
            </span>
            <span className="cli-chrome-title mono">ROBOT-USE AGENT · REPLAY</span>
          </div>
          {onSwitchToLive && (
            <button type="button" className="btn-ghost" onClick={onSwitchToLive}>
              Live Bench
            </button>
          )}
        </div>
        <div className="cli-body">
          <div className="replay-empty mono">
            No replay recorded for this ticket.
          </div>
        </div>
      </div>
    )
  }

  const simStatus = currentFrame.sim_status ?? {}
  const phaseLabel = String(currentFrame.phase || simStatus.phase || 'idle')
  const fasteners = formatFasteners(simStatus)
  const coverRad =
    typeof simStatus.cover_angle_rad === 'number'
      ? simStatus.cover_angle_rad
      : null
  const coverDeg = coverRad !== null ? Math.round((coverRad * 180) / Math.PI) : null
  const coverOpen = Boolean(simStatus.cover_open)
  const connectorUnplugged = Boolean(simStatus.connector_unplugged)
  const swollenRemoved = Boolean(simStatus.swollen_removed)
  const replacementSeated = Boolean(simStatus.replacement_seated)

  const scrubberStyle = {
    '--progress': `${progressPct.toFixed(2)}%`,
  } as CSSProperties

  return (
    <div className="cli-window replay-player">
      <div className="cli-chrome">
        <div className="cli-chrome-left">
          <span className="cli-dots" aria-hidden="true">
            <span className="cli-dot" />
            <span className="cli-dot" />
            <span className="cli-dot" />
          </span>
          <span className="cli-chrome-title mono">ROBOT-USE AGENT · REPLAY</span>
        </div>

        <div className="bench-controls">
          <div className="camera-switch" role="group" aria-label="Replay camera">
            <button
              type="button"
              className={`cam-tab ${cameraMode === 'overview' ? 'is-active' : ''}`}
              onClick={() => setCameraMode('overview')}
            >
              Overview
            </button>
            <button
              type="button"
              className={`cam-tab ${cameraMode === 'wrist' ? 'is-active' : ''}`}
              onClick={() => setCameraMode('wrist')}
            >
              Wrist
            </button>
          </div>
          {onSwitchToLive && (
            <button type="button" className="btn-ghost" onClick={onSwitchToLive}>
              Live Bench
            </button>
          )}
        </div>
      </div>

      <div className="cli-body">
        {/* Single Large 16:9 Viewport */}
        <div className="camera-frame camera-frame-lg">
          <span className="camera-tag mono">
            {cameraMode === 'overview' ? 'OVERVIEW' : 'WRIST'} · {speed}X
          </span>
          {cameraMode === 'overview' ? (
            <img
              src={currentFrame.overview_url}
              alt={`Replay overview frame ${safeIndex + 1}`}
            />
          ) : currentFrame.wrist_url ? (
            <img
              src={currentFrame.wrist_url}
              alt={`Replay wrist frame ${safeIndex + 1}`}
            />
          ) : (
            <div className="camera-fallback mono">Wrist frame unavailable</div>
          )}
        </div>

        {/* Playback Controls + Scrubber */}
        <div className="replay-controls">
          <div className="replay-controls-left">
            <button
              type="button"
              className={playing ? 'btn-secondary' : 'btn-primary'}
              onClick={handleTogglePlay}
              disabled={totalFrames <= 1}
            >
              {playing ? 'Pause' : 'Play'}
            </button>

            <div className="speed-switch" role="group" aria-label="Playback speed">
              {SPEEDS.map((s) => (
                <button
                  key={s}
                  type="button"
                  className={`speed-pill mono ${speed === s ? 'is-active' : ''}`}
                  onClick={() => setSpeed(s)}
                >
                  {s}X
                </button>
              ))}
            </div>
          </div>

          <span className="mono is-accent replay-phase-tag">
            {phaseLabel.replace(/_/g, ' ')}
          </span>
        </div>

        <div className="replay-scrubber-track">
          <div className="replay-ticks" aria-hidden="true">
            {totalFrames > 1 &&
              reasoningEntries.map((entry) => {
                const pct = (entry.frameIndex / (totalFrames - 1)) * 100
                return (
                  <span
                    key={`tick-${entry.key}`}
                    className="replay-tick"
                    style={{ left: `${pct.toFixed(2)}%` }}
                    title={entry.phase}
                  />
                )
              })}
          </div>
          <input
            type="range"
            className="replay-scrubber"
            min={0}
            max={Math.max(0, totalFrames - 1)}
            step={1}
            value={safeIndex}
            style={scrubberStyle}
            aria-label="Replay timeline"
            onChange={(e) => {
              setPlaying(false)
              setFrameIndex(Number(e.target.value))
            }}
          />
        </div>

        {/* Synchronized Telemetry */}
        <div className="telemetry-strip">
          <div className="telemetry-cell">
            <span className="telemetry-label">Fasteners</span>
            <span
              className={`telemetry-value mono ${fasteners.ok ? 'is-ok-text' : ''}`}
            >
              {fasteners.value}{' '}
              {fasteners.tag && <span className="text-dim">{fasteners.tag}</span>}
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

        {/* Cumulative Robot-Use Agent Reasoning Log (click any step to seek) */}
        {reasoningEntries.length > 0 && (
          <div className="rua-log-box">
            <div className="rua-log-head mono">
              <span>AGENT REASONING</span>
            </div>
            <div ref={logListRef} className="rua-log-list mono">
              {reasoningEntries.map((entry, idx) => {
                const isActive = idx === activeEntryIdx
                const isFuture = idx > activeEntryIdx
                return (
                  <button
                    key={entry.key}
                    ref={(el) => {
                      rowRefs.current[idx] = el
                    }}
                    type="button"
                    className={`rua-log-row ${isActive ? 'is-active' : ''} ${isFuture ? 'is-future' : ''}`}
                    onClick={() => {
                      setPlaying(false)
                      setFrameIndex(entry.frameIndex)
                    }}
                  >
                    <span className="rua-log-idx">
                      {String(idx + 1).padStart(2, '0')}
                    </span>
                    <span className="rua-log-phase">{entry.phase}</span>
                    <span className="rua-log-text">{entry.text}</span>
                  </button>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
