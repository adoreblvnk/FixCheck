import { useEffect, useMemo, useState, type CSSProperties } from 'react'
import { fetchTicketReplay } from '../api'
import type { SimSceneStatus, TicketReplay } from '../types'

interface ReplayPlayerProps {
  ticketId: string
}

type ReplaySpeed = 1 | 2 | 4 | 8
type ReplayCameraMode = 'dual' | 'overview' | 'wrist'

const SPEEDS: ReplaySpeed[] = [1, 2, 4, 8]

function formatClock(seconds: number): string {
  const safe = Math.max(0, Math.floor(Number.isFinite(seconds) ? seconds : 0))
  const mins = Math.floor(safe / 60)
  const secs = safe % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

function formatFasteners(simStatus: SimSceneStatus): {
  value: string
  tag: string
  ok: boolean
} {
  const hasRemoved = typeof simStatus.fasteners_removed === 'number'
  const hasFastened = typeof simStatus.fasteners_fastened === 'number'
  if (!hasRemoved && !hasFastened) {
    return { value: '—', tag: '', ok: false }
  }
  const total =
    typeof simStatus.fasteners_total === 'number' && simStatus.fasteners_total > 0
      ? simStatus.fasteners_total
      : 5
  const removed = hasRemoved ? (simStatus.fasteners_removed as number) : 0
  const fastened = hasFastened
    ? (simStatus.fasteners_fastened as number)
    : Math.max(0, total - removed)

  if (simStatus.replacement_seated || simStatus.repair_complete) {
    return {
      value: `${fastened}/${total}`,
      tag: 'SECURED',
      ok: fastened >= total,
    }
  }
  if (removed > 0) {
    return {
      value: `${removed}/${total}`,
      tag: 'OUT',
      ok: removed >= total,
    }
  }
  return {
    value: `${fastened}/${total}`,
    tag: 'SECURED',
    ok: false,
  }
}

export function ReplayPlayer({ ticketId }: ReplayPlayerProps) {
  const [replay, setReplay] = useState<TicketReplay | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [frameIndex, setFrameIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState<ReplaySpeed>(4)
  const [cameraMode, setCameraMode] = useState<ReplayCameraMode>('dual')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    setReplay(null)
    setFrameIndex(0)
    setPlaying(false)

    void fetchTicketReplay(ticketId)
      .then((data) => {
        if (cancelled) return
        setReplay(data)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const msg = err instanceof Error ? err.message : 'Replay unavailable.'
        setError(msg)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [ticketId])

  const frames = replay?.frames ?? []
  const totalFrames = frames.length
  const safeIndex = totalFrames > 0 ? Math.min(frameIndex, totalFrames - 1) : 0
  const currentFrame = totalFrames > 0 ? frames[safeIndex] : null

  // Preload upcoming frames for crisp high-speed playback
  useEffect(() => {
    if (totalFrames === 0) return
    const lookahead = [1, 2, 3]
    for (const offset of lookahead) {
      const idx = safeIndex + offset
      if (idx >= totalFrames) break
      const nextFrame = frames[idx]
      if (nextFrame.overview_url) {
        const img = new Image()
        img.src = nextFrame.overview_url
      }
      if (nextFrame.wrist_url) {
        const img = new Image()
        img.src = nextFrame.wrist_url
      }
    }
  }, [frames, safeIndex, totalFrames])

  // Playback timer driven by real t_s delta / speed
  useEffect(() => {
    if (!playing || totalFrames <= 1) return

    if (safeIndex >= totalFrames - 1) {
      setPlaying(false)
      return
    }

    const cur = frames[safeIndex]
    const next = frames[safeIndex + 1]
    const rawDeltaMs = Math.max(0.05, next.t_s - cur.t_s) * 1000
    const delayMs = Math.max(33, Math.min(2000, rawDeltaMs / speed))

    const timer = window.setTimeout(() => {
      setFrameIndex((prev) => {
        if (prev + 1 >= totalFrames - 1) {
          setPlaying(false)
          return totalFrames - 1
        }
        return prev + 1
      })
    }, delayMs)

    return () => window.clearTimeout(timer)
  }, [playing, safeIndex, speed, frames, totalFrames])

  const handleTogglePlay = () => {
    if (totalFrames <= 1) return
    if (playing) {
      setPlaying(false)
      return
    }
    if (safeIndex >= totalFrames - 1) {
      setFrameIndex(0)
    }
    setPlaying(true)
  }

  const progressPct = useMemo(() => {
    if (totalFrames <= 1) return 0
    return (safeIndex / (totalFrames - 1)) * 100
  }, [safeIndex, totalFrames])

  if (loading) {
    return (
      <div className="replay-player">
        <div className="replay-head">
          <span className="section-kicker mono">Repair Replay</span>
          <span className="mono text-dim">Loading…</span>
        </div>
      </div>
    )
  }

  if (error || !replay || totalFrames === 0 || !currentFrame) {
    return (
      <div className="replay-player">
        <div className="replay-head">
          <span className="section-kicker mono">Repair Replay</span>
          <span className="mono text-dim">Unavailable</span>
        </div>
        <div className="replay-empty mono">
          No replay recorded for this ticket.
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

  const gridClass =
    cameraMode === 'dual'
      ? 'mode-dual'
      : cameraMode === 'overview'
        ? 'mode-sim_overview'
        : 'mode-sim_wrist'

  const scrubberStyle = {
    '--progress': `${progressPct.toFixed(2)}%`,
  } as CSSProperties

  return (
    <div className="replay-player">
      <div className="replay-head">
        <span className="section-kicker mono">Repair Replay</span>
        <span className="replay-timecode mono">
          {formatClock(currentFrame.t_s)} / {formatClock(replay.duration_s)} · FRAME{' '}
          {safeIndex + 1}/{totalFrames}
        </span>
      </div>

      {/* Controls Bar */}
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

        <div className="camera-switch" role="group" aria-label="Replay camera">
          <button
            type="button"
            className={`cam-tab ${cameraMode === 'dual' ? 'is-active' : ''}`}
            onClick={() => setCameraMode('dual')}
          >
            Dual
          </button>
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
      </div>

      {/* Replay Frames */}
      <div className={`camera-grid ${gridClass}`}>
        {(cameraMode === 'dual' || cameraMode === 'overview') && (
          <div className="camera-frame">
            <span className="camera-tag mono">OVERVIEW · {speed}X</span>
            <img
              src={currentFrame.overview_url}
              alt={`Replay overview frame ${safeIndex + 1}`}
            />
          </div>
        )}

        {(cameraMode === 'dual' || cameraMode === 'wrist') && (
          <div className="camera-frame">
            <span className="camera-tag mono">WRIST · {speed}X</span>
            {currentFrame.wrist_url ? (
              <img
                src={currentFrame.wrist_url}
                alt={`Replay wrist frame ${safeIndex + 1}`}
              />
            ) : (
              <div className="camera-fallback mono">Wrist frame unavailable</div>
            )}
          </div>
        )}
      </div>

      {/* Scrubber */}
      <div className="replay-scrubber-wrap">
        <div className="replay-scrubber-meta mono">
          <span className="is-accent">{phaseLabel.replace(/_/g, ' ')}</span>
          <span className="text-dim">{Math.round(progressPct)}%</span>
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
          onChange={(e) => setFrameIndex(Number(e.target.value))}
        />
      </div>

      {/* Synchronized Telemetry */}
      <div className="telemetry-strip">
        <div className="telemetry-cell">
          <span className="telemetry-label">Phase</span>
          <span className="telemetry-value mono">
            {phaseLabel.replace(/_/g, ' ')}
          </span>
        </div>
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

      {/* Synchronized Gemini Supervisor Log */}
      {currentFrame.supervisor_log && (
        <div className="supervisor-bar mono">
          <span className="status-dot is-accent" />
          <span>{currentFrame.supervisor_log}</span>
        </div>
      )}
    </div>
  )
}
