import type { PreflightStatus } from '../types'

export type AppView = 'intake' | 'queue'

interface TopBarProps {
  view: AppView
  onViewChange: (view: AppView) => void
  ticketCount: number
  preflight: PreflightStatus | null
  preflightLoading: boolean
  preflightError: string | null
  onRefreshPreflight: () => void
}

const SERVICE_LABELS: Record<string, string> = {
  adaption: 'Adaption',
  gemini: 'Gemini',
  exa: 'Exa',
  rua: 'SO-101',
}

const SERVICE_ORDER = ['adaption', 'gemini', 'exa', 'rua']

export function TopBar({
  view,
  onViewChange,
  ticketCount,
  preflight,
  preflightLoading,
  preflightError,
  onRefreshPreflight,
}: TopBarProps) {
  const serviceMap = new Map(
    (preflight?.services ?? []).map((s) => [s.name.toLowerCase(), s]),
  )

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="wordmark"
          onClick={() => onViewChange('intake')}
        >
          <svg
            className="wordmark-emblem"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M12 2L14.8 8.2L21.5 7.5L16.5 12L21.5 16.5L14.8 15.8L12 22L9.2 15.8L2.5 16.5L7.5 12L2.5 7.5L9.2 8.2L12 2Z"
              fill="currentColor"
            />
            <circle cx="12" cy="12" r="2.4" fill="var(--bg-page)" />
          </svg>
          <span className="wordmark-text">FIXCHECK</span>
        </button>

        <nav className="mode-nav" aria-label="Workspace">
          <button
            type="button"
            className={`mode-tab ${view === 'intake' ? 'is-active' : ''}`}
            onClick={() => onViewChange('intake')}
          >
            Intake
          </button>
          <button
            type="button"
            className={`mode-tab ${view === 'queue' ? 'is-active' : ''}`}
            onClick={() => onViewChange('queue')}
          >
            <span>Queue</span>
            <span className="mono mode-count">{ticketCount}</span>
          </button>
        </nav>
      </div>

      <div className="preflight-bar" aria-label="System status">
        {preflightError ? (
          <span className="preflight-error mono" title={preflightError}>
            <span className="status-dot is-bad" />
            Offline
          </span>
        ) : (
          <div className="preflight-services">
            {SERVICE_ORDER.map((key) => {
              const svc = serviceMap.get(key)
              const label = SERVICE_LABELS[key] ?? key
              const statusClass = !svc
                ? 'is-pending'
                : svc.ok
                  ? 'is-ok'
                  : 'is-bad'
              const tooltip = svc
                ? `${label}: ${svc.ok ? 'Ready' : svc.detail}`
                : `${label}: Checking`
              return (
                <span key={key} className="preflight-item" title={tooltip}>
                  <span className={`status-dot ${statusClass}`} />
                  <span className="preflight-label">{label}</span>
                </span>
              )
            })}
          </div>
        )}

        <button
          type="button"
          className={`icon-btn ${preflightLoading ? 'is-spinning' : ''}`}
          onClick={onRefreshPreflight}
          disabled={preflightLoading}
          title="Refresh system status"
          aria-label="Refresh system status"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 16 16"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M13.5 8A5.5 5.5 0 1 1 11.89 4.11M13.5 2.5v3h-3"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="square"
            />
          </svg>
        </button>
      </div>
    </header>
  )
}
