import { useEffect, useState } from 'react'
import { DEMO_PRESETS, LANGUAGES, UI_COPY } from './i18n'
import { KioskDashboard } from './KioskDashboard'
import type {
  DiagnoseResponse,
  LangCode,
  Ticket,
  X402OrderResponse,
  X402PaymentRequirement,
} from './types'

function getOrCreateClientId(): string {
  const key = 'fixcheck_client_id'
  try {
    const existing = window.localStorage.getItem(key)
    if (existing) return existing
    const created = `usr_${Math.random().toString(16).slice(2, 10)}`
    window.localStorage.setItem(key, created)
    return created
  } catch {
    return `usr_${Math.random().toString(16).slice(2, 10)}`
  }
}

export function App() {
  const isKiosk = window.location.pathname.startsWith('/kiosk')
  const [clientId] = useState<string>(() => getOrCreateClientId())
  const [lang, setLang] = useState<LangCode>('en')
  const [description, setDescription] = useState('')
  const [customerContact, setCustomerContact] = useState('')
  const [ticketLookup, setTicketLookup] = useState('')
  const [imageFile, setImageFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [apiOnline, setApiOnline] = useState(false)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<DiagnoseResponse | null>(null)

  const [x402Challenge, setX402Challenge] = useState<X402PaymentRequirement | null>(null)
  const [x402Order, setX402Order] = useState<X402OrderResponse | null>(null)
  const [x402Busy, setX402Busy] = useState(false)

  const [tickets, setTickets] = useState<Ticket[]>([])
  const [ticketBusy, setTicketBusy] = useState(false)

  const copy = UI_COPY[lang]

  async function refreshTickets(overrideLookup?: string) {
    try {
      const q = (overrideLookup ?? ticketLookup).trim()
      const url = isKiosk
        ? '/api/tickets'
        : q
          ? `/api/tickets?lookup=${encodeURIComponent(q)}`
          : `/api/tickets?client_id=${encodeURIComponent(clientId)}`
      const resp = await fetch(url)
      if (resp.ok) {
        const data: Ticket[] = await resp.json()
        setTickets(data)
      }
    } catch {
      // ignore background poll failures
    }
  }

  useEffect(() => {
    fetch('/health')
      .then((r) => setApiOnline(r.ok))
      .catch(() => setApiOnline(false))

    refreshTickets()
    const timer = setInterval(() => refreshTickets(), 5000)
    return () => clearInterval(timer)
  }, [isKiosk, clientId, ticketLookup])

  function handleFileChange(file: File | null) {
    setImageFile(file)
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setPreviewUrl(file ? URL.createObjectURL(file) : null)
  }

  async function handleDiagnose(e: React.FormEvent) {
    e.preventDefault()
    if (!description.trim()) return

    setLoading(true)
    setError(null)
    setX402Challenge(null)
    setX402Order(null)

    try {
      const formData = new FormData()
      formData.append('description', description)
      formData.append('language', lang)
      if (imageFile) {
        formData.append('image', imageFile)
      }

      const resp = await fetch('/api/diagnose', {
        method: 'POST',
        body: formData,
      })

      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`)
      }
      const data: DiagnoseResponse = await resp.json()
      setResult(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Diagnostic request failed')
    } finally {
      setLoading(false)
    }
  }

  async function handleStartX402() {
    if (!result || result.bom.length === 0) return
    setX402Busy(true)
    setError(null)

    try {
      const resp = await fetch('/api/orders/x402', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          diagnosis_id: result.diagnosis_id,
          items: result.bom,
          client_id: clientId,
        }),
      })

      if (resp.status === 402) {
        const body = await resp.json()
        setX402Challenge(body.payment_requirements)
        return
      }

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const order: X402OrderResponse = await resp.json()
      setX402Order(order)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'x402 checkout failed')
    } finally {
      setX402Busy(false)
    }
  }

  async function handleAuthorizeX402() {
    if (!result || result.bom.length === 0) return
    setX402Busy(true)
    setError(null)

    try {
      const demoHeader = `demo_signed_payload_${Date.now().toString(16)}`
      const resp = await fetch('/api/orders/x402', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-PAYMENT': demoHeader,
        },
        body: JSON.stringify({
          diagnosis_id: result.diagnosis_id,
          items: result.bom,
          client_id: clientId,
        }),
      })

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const order: X402OrderResponse = await resp.json()
      setX402Challenge(null)
      setX402Order(order)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'x402 settlement failed')
    } finally {
      setX402Busy(false)
    }
  }

  async function handleSendToKiosk() {
    if (!result) return
    setTicketBusy(true)
    setError(null)

    try {
      const resp = await fetch('/api/tickets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          diagnosis_id: result.diagnosis_id,
          device_summary: result.device_summary,
          detected_language: result.detected_language,
          safety_status: result.safety_status,
          safety_flags: result.safety_flags,
          client_id: clientId,
          customer_contact: customerContact.trim() || null,
          user_notes: description,
        }),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      await refreshTickets()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ticket submission failed')
    } finally {
      setTicketBusy(false)
    }
  }

  const totalSgd = result
    ? result.bom.reduce((acc, item) => acc + item.estimated_sgd * item.qty, 0).toFixed(2)
    : '0.00'

  const activeDiagnosisTicket = result
    ? tickets.find((t) => t.diagnosis_id === result.diagnosis_id) ?? null
    : null

  return (
    <div className={isKiosk ? 'kiosk-shell' : 'phone-shell'}>
      <header className="topbar">
        <div>
          <div className="brand">FIXCHECK // 0.1</div>
          <div className="subtitle">
            {isKiosk ? 'KIOSK OPERATOR DASHBOARD // SO-101' : copy.subtitle}
          </div>
        </div>
        <div className="health-pill">
          <span className={`dot ${apiOnline ? 'online' : ''}`} />
          {apiOnline ? 'API LIVE' : 'OFFLINE'}
        </div>
      </header>

      {isKiosk ? (
        <KioskDashboard tickets={tickets} onRefresh={refreshTickets} />
      ) : (
        <>

      <section className="section">
        <div className="section-header">
          <span>01 // MULTILINGUAL INTAKE</span>
          <span>5 LANGS</span>
        </div>

        <div className="lang-row">
          {LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              className={`lang-btn ${lang === l.code ? 'active' : ''}`}
              onClick={() => setLang(l.code)}
            >
              {l.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleDiagnose}>
          <label className="upload-box">
            <input
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
            />
            <div className="upload-label">
              {imageFile ? `ATTACHED: ${imageFile.name}` : `+ ${copy.photoLabel}`}
            </div>
            {previewUrl && <img src={previewUrl} alt="Device preview" className="preview-img" />}
          </label>

          <label className="field-label" htmlFor="fault-desc">
            {copy.descLabel}
          </label>
          <textarea
            id="fault-desc"
            className="textarea"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={copy.descPlaceholder}
          />

          <div className="preset-row">
            {DEMO_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                className="preset-btn"
                onClick={() => {
                  setLang(p.lang)
                  setDescription(p.text)
                }}
              >
                {p.label}
              </button>
            ))}
          </div>

          <button type="submit" className="btn-primary" disabled={loading || !description.trim()}>
            {loading ? copy.runningBtn : copy.runBtn}
          </button>
        </form>

        {error && <div className="error-box">ERR // {error}</div>}
      </section>

      {result && (
        <section className="section">
          <div className="section-header">
            <span>02 // TRIAGE RESULT</span>
            <span>{result.diagnosis_id}</span>
          </div>

          <div className={`status-banner ${result.safety_status}`}>
            <div className={`status-tag ${result.safety_status}`}>{result.safety_status}</div>
            <div className="device-title">{result.device_summary}</div>
            <div className="muted-text">{result.safety_message}</div>

            {(result.safety_flags.length > 0 || result.visual_signals.detected_leds.length > 0) && (
              <div className="mono-chips">
                {result.safety_flags.map((f) => (
                  <span key={f} className="chip">
                    {f}
                  </span>
                ))}
                {result.visual_signals.detected_leds.map((led) => (
                  <span key={led} className="chip">
                    LED:{led}
                  </span>
                ))}
                <span className="chip">LANG:{result.detected_language.toUpperCase()}</span>
              </div>
            )}
          </div>

          <ol className="steps-list">
            {result.steps.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>

          {result.safety_status === 'KIOSK_REQUIRED' && (
            <div style={{ marginTop: 12 }}>
              {activeDiagnosisTicket ? (
                <div
                  className={`status-banner ${
                    activeDiagnosisTicket.status === 'COMPLETED' ? 'SAFE_DIY' : 'KIOSK_REQUIRED'
                  }`}
                  style={{ marginBottom: 0 }}
                >
                  <div
                    className={`status-tag ${
                      activeDiagnosisTicket.status === 'COMPLETED' ? 'SAFE_DIY' : 'KIOSK_REQUIRED'
                    }`}
                  >
                    {activeDiagnosisTicket.status === 'COMPLETED'
                      ? 'COMPLETED // READY FOR PICKUP'
                      : `TICKET ${activeDiagnosisTicket.status}`}
                  </div>
                  <div className="muted-text" style={{ marginTop: 4 }}>
                    {activeDiagnosisTicket.ticket_id} @ {activeDiagnosisTicket.kiosk_location}
                  </div>
                  {activeDiagnosisTicket.operator_note && (
                    <div className="muted-text" style={{ marginTop: 4 }}>
                      OP: {activeDiagnosisTicket.operator_note}
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <label className="field-label" htmlFor="cust-contact">
                    NAME / PHONE (FOR KIOSK DROP-OFF)
                  </label>
                  <input
                    id="cust-contact"
                    type="text"
                    className="input-line"
                    value={customerContact}
                    onChange={(e) => setCustomerContact(e.target.value)}
                    placeholder="Optional e.g. Alex · 91234567"
                  />
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={handleSendToKiosk}
                    disabled={ticketBusy}
                  >
                    {ticketBusy ? 'DISPATCHING...' : 'SEND TO KIOSK (SO-101)'}
                  </button>
                </>
              )}
            </div>
          )}
        </section>
      )}

      {result && result.bom.length > 0 && (
        <section className="section">
          <div className="section-header">
            <span>03 // ITEMIZED BOM & x402</span>
            <span className="num">TOTAL S${totalSgd}</span>
          </div>

          <table className="bom-table">
            <thead>
              <tr>
                <th>PART</th>
                <th>QTY</th>
                <th>SGD</th>
              </tr>
            </thead>
            <tbody>
              {result.bom.map((item, idx) => (
                <tr key={idx}>
                  <td>
                    <div>{item.part_name}</div>
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="bom-link"
                    >
                      {item.source_name}
                    </a>
                  </td>
                  <td className="num">{item.qty}</td>
                  <td className="num">S${item.estimated_sgd.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {!x402Challenge && !x402Order && (
            <button
              type="button"
              className="btn-primary"
              onClick={handleStartX402}
              disabled={x402Busy}
            >
              {x402Busy ? 'REQUESTING 402...' : `ORDER VIA x402 (S$${totalSgd})`}
            </button>
          )}

          {x402Challenge && (
            <div className="x402-box">
              <div className="section-header" style={{ marginBottom: 8 }}>
                <span>HTTP 402 // PAYMENT REQUIRED</span>
                <span>{x402Challenge.network}</span>
              </div>
              <div className="kv-row">
                <span>AMOUNT</span>
                <span>
                  {x402Challenge.amount_usdc} {x402Challenge.asset} (S$
                  {x402Challenge.amount_sgd.toFixed(2)})
                </span>
              </div>
              <div className="kv-row">
                <span>PAY TO</span>
                <span>
                  {x402Challenge.pay_to.slice(0, 10)}...{x402Challenge.pay_to.slice(-6)}
                </span>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={handleAuthorizeX402}
                disabled={x402Busy}
              >
                {x402Busy ? 'SETTLING...' : 'AUTHORIZE x402 PAYMENT'}
              </button>
            </div>
          )}

          {x402Order && (
            <div className="x402-box">
              <div className="status-tag SAFE_DIY">ORDER {x402Order.status}</div>
              <div className="kv-row">
                <span>ORDER ID</span>
                <span>{x402Order.order_id}</span>
              </div>
              <div className="kv-row">
                <span>SETTLED</span>
                <span>
                  {x402Order.total_usdc} USDC (S${x402Order.total_sgd.toFixed(2)})
                </span>
              </div>
              <div className="kv-row">
                <span>TX REF</span>
                <span>{x402Order.tx_reference}</span>
              </div>
            </div>
          )}
        </section>
      )}

      <section className="section">
        <div className="section-header">
          <span>04 // MY KIOSK TICKETS ({clientId})</span>
          <button
            type="button"
            className="preset-btn"
            style={{ margin: 0 }}
            onClick={() => refreshTickets()}
          >
            REFRESH
          </button>
        </div>

        <input
          type="text"
          className="input-line"
          value={ticketLookup}
          onChange={(e) => {
            setTicketLookup(e.target.value)
            refreshTickets(e.target.value)
          }}
          placeholder="Cleared storage? Lookup by Ticket ID (tkt_...) or phone"
        />

        {tickets.length === 0 ? (
          <div className="muted-text">No active kiosk tickets queued.</div>
        ) : (
          tickets.slice(0, 5).map((t) => (
            <div key={t.ticket_id} className="ticket-card">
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
                  {t.status === 'COMPLETED' ? 'COMPLETED // PICKUP READY' : t.status}
                </span>
              </div>
              <div style={{ fontSize: 13, fontWeight: 500 }}>{t.device_summary}</div>
              {t.operator_note && (
                <div className="muted-text" style={{ marginTop: 4 }}>
                  OP: {t.operator_note}
                </div>
              )}
            </div>
          ))
        )}
      </section>
        </>
      )}
    </div>
  )
}

export default App
