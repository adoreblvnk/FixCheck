import { useEffect, useMemo, useRef, useState } from 'react'
import {
  createTicket,
  fetchSampleAsFile,
  fetchSamples,
  runIntakeStream,
} from '../api'
import type {
  IntakeResponse,
  IntakeStage,
  IntakeStageEvent,
  Ticket,
} from '../types'

interface IntakeViewProps {
  onTicketCreated: (ticket: Ticket) => void
}

interface PhotoAttachment {
  id: string
  file: File
  previewUrl: string
}

const PIPELINE_STAGES: Array<{ key: IntakeStage; label: string }> = [
  { key: 'transcribing', label: 'Transcribing' },
  { key: 'diagnosing', label: 'Diagnosing' },
  { key: 'searching_manual', label: 'Manual' },
  { key: 'searching_parts', label: 'Parts' },
  { key: 'guardrails', label: 'Guardrails' },
]

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

function formatSgd(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `S$${value.toFixed(0)}`
}

export function IntakeView({ onTicketCreated }: IntakeViewProps) {
  const [audioFile, setAudioFile] = useState<File | null>(null)
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string | null>(null)
  const [textNote, setTextNote] = useState('')
  const [photos, setPhotos] = useState<PhotoAttachment[]>([])

  // Microphone recording state
  const [isRecording, setIsRecording] = useState(false)
  const [recordSeconds, setRecordSeconds] = useState(0)
  const [waveLevels, setWaveLevels] = useState<number[]>(() =>
    Array.from({ length: 16 }, () => 0.14),
  )
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const audioChunksRef = useRef<Blob[]>([])
  const audioCtxRef = useRef<AudioContext | null>(null)
  const rafRef = useRef<number | null>(null)
  const timerRef = useRef<number | null>(null)

  // Pipeline state
  const [sampleLoading, setSampleLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [currentStage, setCurrentStage] = useState<IntakeStage | null>(null)
  const [completedStages, setCompletedStages] = useState<Set<IntakeStage>>(
    () => new Set(),
  )
  const [stageMessage, setStageMessage] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<IntakeResponse | null>(null)
  const [addingToQueue, setAddingToQueue] = useState(false)

  const photoInputRef = useRef<HTMLInputElement | null>(null)
  const retakePhotoInputRef = useRef<HTMLInputElement | null>(null)
  const audioInputRef = useRef<HTMLInputElement | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    return () => {
      if (audioPreviewUrl) URL.revokeObjectURL(audioPreviewUrl)
    }
  }, [audioPreviewUrl])

  useEffect(() => {
    return () => {
      stopRecordingCleanup()
      abortRef.current?.abort()
    }
  }, [])

  const stopRecordingCleanup = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => undefined)
      audioCtxRef.current = null
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop())
      mediaStreamRef.current = null
    }
    setWaveLevels(Array.from({ length: 16 }, () => 0.14))
  }

  const attachAudioFile = (file: File | null) => {
    setAudioFile(file)
    setAudioPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return file ? URL.createObjectURL(file) : null
    })
  }

  const appendPhotos = (fileList: FileList | File[]) => {
    const incoming = Array.from(fileList).filter((f) => f.size > 0)
    if (incoming.length === 0) return
    const next: PhotoAttachment[] = incoming.map((file) => ({
      id: `${file.name}-${file.size}-${crypto.randomUUID()}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }))
    setPhotos((prev) => [...prev, ...next])
  }

  const removePhoto = (id: string) => {
    setPhotos((prev) => {
      const target = prev.find((p) => p.id === id)
      if (target) URL.revokeObjectURL(target.previewUrl)
      return prev.filter((p) => p.id !== id)
    })
  }

  const toggleRecording = async () => {
    setError(null)
    if (isRecording) {
      mediaRecorderRef.current?.stop()
      setIsRecording(false)
      stopRecordingCleanup()
      return
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setError('Microphone capture is not supported in this browser.')
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      mediaStreamRef.current = stream
      audioChunksRef.current = []

      const preferredMime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported('audio/mp4')
          ? 'audio/mp4'
          : ''

      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream)

      mediaRecorderRef.current = recorder
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) audioChunksRef.current.push(ev.data)
      }
      recorder.onstop = () => {
        const mime = recorder.mimeType || 'audio/webm'
        const ext = mime.includes('mp4') ? 'm4a' : 'webm'
        const blob = new Blob(audioChunksRef.current, { type: mime })
        if (blob.size > 0) {
          const file = new File([blob], `voice-note.${ext}`, { type: mime })
          attachAudioFile(file)
        }
      }

      recorder.start(200)
      setIsRecording(true)
      setRecordSeconds(0)
      timerRef.current = window.setInterval(() => {
        setRecordSeconds((s) => s + 1)
      }, 1000)

      // Live audio waveform bars
      try {
        const ctx = new AudioContext()
        audioCtxRef.current = ctx
        const source = ctx.createMediaStreamSource(stream)
        const analyser = ctx.createAnalyser()
        analyser.fftSize = 64
        source.connect(analyser)
        const data = new Uint8Array(analyser.frequencyBinCount)

        const tick = () => {
          analyser.getByteFrequencyData(data)
          const bars: number[] = []
          const stride = Math.max(1, Math.floor(data.length / 16))
          for (let i = 0; i < 16; i += 1) {
            const raw = data[i * stride] ?? 0
            bars.push(Math.max(0.12, Math.min(1, raw / 190)))
          }
          setWaveLevels(bars)
          rafRef.current = window.requestAnimationFrame(tick)
        }
        rafRef.current = window.requestAnimationFrame(tick)
      } catch {
        // AudioContext optional; timer still runs cleanly
      }
    } catch (err) {
      stopRecordingCleanup()
      setIsRecording(false)
      setError(
        err instanceof Error
          ? err.message
          : 'Microphone access was denied.',
      )
    }
  }

  const handleLoadSample = async () => {
    setError(null)
    setSampleLoading(true)
    try {
      const samples = await fetchSamples()
      if (samples.length === 0) {
        throw new Error('No sample files available on the server.')
      }

      const files = await Promise.all(samples.map((s) => fetchSampleAsFile(s)))
      const loadedAudio = files.find((_, idx) => samples[idx].kind === 'audio') ?? null
      const loadedPhotos = files.filter((_, idx) => samples[idx].kind === 'image')

      if (loadedAudio) {
        attachAudioFile(loadedAudio)
      }
      if (loadedPhotos.length > 0) {
        setPhotos((prev) => {
          prev.forEach((p) => URL.revokeObjectURL(p.previewUrl))
          return loadedPhotos.map((file) => ({
            id: `${file.name}-${file.size}-${crypto.randomUUID()}`,
            file,
            previewUrl: URL.createObjectURL(file),
          }))
        })
      }
      setResult(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sample files.')
    } finally {
      setSampleLoading(false)
    }
  }

  const runDiagnosis = async (overridePhotos?: PhotoAttachment[]) => {
    const activePhotos = overridePhotos ?? photos
    if (!audioFile && !textNote.trim() && activePhotos.length === 0) {
      setError('Attach a photo, record audio, or enter a note.')
      return
    }

    setError(null)
    setSubmitting(true)
    setCurrentStage(audioFile ? 'transcribing' : 'diagnosing')
    setCompletedStages(new Set())
    setStageMessage(audioFile ? 'Transcribing voice note' : 'Analyzing intake')

    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    const stageOrder = PIPELINE_STAGES.map((s) => s.key)

    try {
      const intakeResult = await runIntakeStream({
        audio: audioFile,
        textNote,
        photos: activePhotos.map((p) => p.file),
        signal: controller.signal,
        onEvent: (event: IntakeStageEvent) => {
          if (event.stage === 'complete') {
            setCompletedStages(new Set(stageOrder))
            setCurrentStage('complete')
            setStageMessage('Complete')
            return
          }
          if (event.stage === 'error') {
            return
          }
          const idx = stageOrder.indexOf(event.stage)
          if (idx >= 0) {
            setCompletedStages(new Set(stageOrder.slice(0, idx)))
            setCurrentStage(event.stage)
          }
          if (event.message) {
            setStageMessage(event.message)
          }
        },
      })
      setResult(intakeResult)
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setError(err instanceof Error ? err.message : 'Diagnosis failed.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  const handleRetakePhotoSelected = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    const incoming = Array.from(files).filter((f) => f.size > 0)
    if (incoming.length === 0) return

    const additions: PhotoAttachment[] = incoming.map((file) => ({
      id: `${file.name}-${file.size}-${crypto.randomUUID()}`,
      file,
      previewUrl: URL.createObjectURL(file),
    }))
    const merged = [...photos, ...additions]
    setPhotos(merged)
    await runDiagnosis(merged)
  }

  const handleAddToQueue = async () => {
    if (!result) return
    setAddingToQueue(true)
    setError(null)
    try {
      const ticket = await createTicket({
        intake_id: result.intake_id,
        device_name: result.device_name,
        device_model: result.device_model,
        fault_summary: result.fault_summary,
        safety_status: result.safety_status,
        safety_flags: result.safety_flags,
        recommended_part_name: result.recommended_part_name,
        recommended_part_number: result.recommended_part_number,
        manual: result.manual,
        part_listings: result.part_listings,
        cost_comparison: result.cost_comparison,
        photo_urls: result.photo_urls,
        transcript: result.transcript,
      })
      onTicketCreated(ticket)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add ticket to queue.')
    } finally {
      setAddingToQueue(false)
    }
  }

  const canSubmit = useMemo(
    () => !submitting && !isRecording && (Boolean(audioFile) || Boolean(textNote.trim()) || photos.length > 0),
    [submitting, isRecording, audioFile, textNote, photos.length],
  )

  const deviceHeadline = useMemo(() => {
    if (!result) return ''
    if (
      result.device_model &&
      !result.device_name.toLowerCase().includes(result.device_model.toLowerCase())
    ) {
      return `${result.device_name} ${result.device_model}`
    }
    return result.device_name
  }, [result])

  return (
    <main className="page-shell intake-layout">
      <section className="panel intake-capture">
        <div className="panel-head">
          <h1 className="panel-title">Intake</h1>
          <button
            type="button"
            className="btn-ghost"
            onClick={handleLoadSample}
            disabled={sampleLoading || submitting}
          >
            {sampleLoading ? 'Loading…' : 'Load sample'}
          </button>
        </div>

        {/* Voice capture */}
        <div className="capture-block">
          <div className="voice-controls">
            <button
              type="button"
              className={`btn-record ${isRecording ? 'is-recording' : ''}`}
              onClick={toggleRecording}
              disabled={submitting}
            >
              <span className="record-indicator" aria-hidden="true" />
              <span>{isRecording ? 'Stop recording' : 'Record voice'}</span>
              {isRecording && (
                <span className="mono record-time">
                  {formatDuration(recordSeconds)}
                </span>
              )}
            </button>

            <button
              type="button"
              className="btn-secondary"
              onClick={() => audioInputRef.current?.click()}
              disabled={submitting || isRecording}
            >
              Upload audio
            </button>
            <input
              ref={audioInputRef}
              type="file"
              accept="audio/*"
              hidden
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null
                if (file) attachAudioFile(file)
                e.target.value = ''
              }}
            />
          </div>

          {isRecording && (
            <div className="waveform" aria-label="Recording level">
              {waveLevels.map((lvl, idx) => (
                <span
                  key={idx}
                  className="wave-bar"
                  style={{ transform: `scaleY(${lvl})` }}
                />
              ))}
            </div>
          )}

          {audioFile && !isRecording && (
            <div className="audio-chip">
              <div className="audio-chip-meta">
                <span className="mono audio-filename">{audioFile.name}</span>
                <span className="mono text-dim">
                  {(audioFile.size / 1024).toFixed(0)} KB
                </span>
              </div>
              {audioPreviewUrl && (
                <audio
                  controls
                  src={audioPreviewUrl}
                  className="audio-player"
                />
              )}
              <button
                type="button"
                className="btn-text-danger"
                onClick={() => attachAudioFile(null)}
                disabled={submitting}
              >
                Remove
              </button>
            </div>
          )}
        </div>

        {/* Photos */}
        <div className="capture-block">
          <div className="photo-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => photoInputRef.current?.click()}
              disabled={submitting}
            >
              Add photos
            </button>
            {photos.length > 0 && (
              <span className="mono text-dim">
                {photos.length} {photos.length === 1 ? 'photo' : 'photos'}
              </span>
            )}
            <input
              ref={photoInputRef}
              type="file"
              accept="image/*"
              multiple
              capture="environment"
              hidden
              onChange={(e) => {
                if (e.target.files) appendPhotos(e.target.files)
                e.target.value = ''
              }}
            />
          </div>

          {photos.length > 0 && (
            <div className="photo-strip">
              {photos.map((photo) => (
                <div key={photo.id} className="photo-thumb">
                  <img src={photo.previewUrl} alt={photo.file.name} />
                  <button
                    type="button"
                    className="thumb-remove"
                    onClick={() => removePhoto(photo.id)}
                    disabled={submitting}
                    aria-label={`Remove ${photo.file.name}`}
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Optional brief text note */}
        <div className="capture-block">
          <textarea
            className="input-area"
            rows={2}
            placeholder="Brief note (optional)"
            value={textNote}
            onChange={(e) => setTextNote(e.target.value)}
            disabled={submitting}
          />
        </div>

        {/* Submit */}
        <div className="capture-footer">
          <button
            type="button"
            className="btn-primary btn-full"
            onClick={() => void runDiagnosis()}
            disabled={!canSubmit}
          >
            {submitting ? 'Diagnosing…' : 'Run Diagnosis'}
          </button>
        </div>

        {/* Live SSE Progress Bar */}
        {submitting && (
          <div className="stage-progress" role="status" aria-live="polite">
            <div className="stage-steps">
              {PIPELINE_STAGES.map((step) => {
                const isDone = completedStages.has(step.key)
                const isActive = currentStage === step.key
                return (
                  <div
                    key={step.key}
                    className={`stage-step ${isDone ? 'is-done' : ''} ${isActive ? 'is-active' : ''}`}
                  >
                    <span className="stage-bar" />
                    <span className="stage-label mono">{step.label}</span>
                  </div>
                )
              })}
            </div>
            {stageMessage && (
              <p className="stage-message mono">{stageMessage}</p>
            )}
          </div>
        )}

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}
      </section>

      {/* Diagnosis Result Surface */}
      <section className="panel intake-result">
        {!result ? (
          <div className="empty-state">
            <p className="empty-title">Ready for intake</p>
            <p className="empty-sub">
              Record a voice note, attach photos, or load a sample to diagnose.
            </p>
          </div>
        ) : (
          <div className="result-stack">
            {/* NEEDS_MORE_INFO retake prompt */}
            {(result.needs_more_info ||
              result.safety_status === 'NEEDS_MORE_INFO') && (
              <div className="retake-banner">
                <div className="retake-copy">
                  <span className="badge badge-warn mono">NEEDS_MORE_INFO</span>
                  <p className="retake-text">
                    {result.retake_prompt ||
                      'Capture a clearer close-up photo of the affected component and resubmit.'}
                  </p>
                </div>
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => retakePhotoInputRef.current?.click()}
                  disabled={submitting}
                >
                  Add clearer photo
                </button>
                <input
                  ref={retakePhotoInputRef}
                  type="file"
                  accept="image/*"
                  multiple
                  capture="environment"
                  hidden
                  onChange={(e) => {
                    void handleRetakePhotoSelected(e.target.files)
                    e.target.value = ''
                  }}
                />
              </div>
            )}

            {/* Headline & safety */}
            <div className="result-head">
              <div className="result-titles">
                <h2 className="device-headline">{deviceHeadline}</h2>
                <p className="fault-headline">{result.fault_summary}</p>
              </div>
              <div className="result-metrics">
                <span
                  className={`badge mono ${
                    result.safety_status === 'HAZARD'
                      ? 'badge-hazard'
                      : result.safety_status === 'SAFE_REPAIR'
                        ? 'badge-ok'
                        : 'badge-warn'
                  }`}
                >
                  {result.safety_status}
                </span>
                <span className="confidence-pill mono">
                  {Math.round(result.confidence * 100)}%
                </span>
              </div>
            </div>

            {result.safety_flags.length > 0 && (
              <div className="flag-list">
                {result.safety_flags.map((flag, idx) => (
                  <span key={idx} className="flag-chip mono">
                    {flag}
                  </span>
                ))}
              </div>
            )}

            {/* Transcript */}
            {result.transcript && (
              <div className="sub-surface">
                <span className="section-kicker mono">TRANSCRIPT</span>
                <blockquote className="transcript-quote mono">
                  “{result.transcript}”
                </blockquote>
              </div>
            )}

            {/* Cost comparison */}
            <div className="sub-surface">
              <span className="section-kicker mono">COST COMPARISON</span>
              <div className="cost-grid">
                <div className="cost-cell">
                  <span className="cost-label">Part cost</span>
                  <span className="cost-value mono">
                    {formatSgd(result.cost_comparison.part_cost_sgd)}
                  </span>
                </div>
                <div className="cost-cell">
                  <span className="cost-label">Device replacement</span>
                  <span className="cost-value mono">
                    {formatSgd(result.cost_comparison.replacement_device_sgd)}
                  </span>
                </div>
                <div className="cost-cell">
                  <span className="cost-label">Savings</span>
                  <span className="cost-value mono is-accent">
                    {formatSgd(result.cost_comparison.savings_sgd)}
                  </span>
                </div>
              </div>
              {result.cost_comparison.summary && (
                <p className="cost-summary">{result.cost_comparison.summary}</p>
              )}
            </div>

            {/* Recommended Part & Listings */}
            {(result.recommended_part_name || result.part_listings.length > 0) && (
              <div className="sub-surface">
                <div className="section-row">
                  <span className="section-kicker mono">REPLACEMENT PARTS</span>
                  {result.recommended_part_number && (
                    <span className="mono part-number">
                      {result.recommended_part_number}
                    </span>
                  )}
                </div>
                {result.recommended_part_name && (
                  <p className="recommended-part-name">
                    {result.recommended_part_name}
                  </p>
                )}

                {result.part_listings.length > 0 && (
                  <div className="listing-list">
                    {result.part_listings.map((item, idx) => (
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
                            ? formatSgd(item.price_sgd)
                            : item.price_text || 'View'}
                        </span>
                      </a>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Service Manual */}
            {result.manual && (
              <div className="sub-surface">
                <div className="section-row">
                  <span className="section-kicker mono">SERVICE MANUAL</span>
                  <a
                    href={result.manual.url}
                    target="_blank"
                    rel="noreferrer"
                    className="external-link mono"
                  >
                    Open guide ↗
                  </a>
                </div>
                <p className="manual-title">{result.manual.title}</p>
                {result.manual.steps.length > 0 && (
                  <ol className="manual-steps">
                    {result.manual.steps.map((step, idx) => (
                      <li key={idx}>
                        <span className="step-idx mono">
                          {String(idx + 1).padStart(2, '0')}
                        </span>
                        <span>{step}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            )}

            {/* Primary Add to Queue action */}
            <div className="result-actions">
              <button
                type="button"
                className="btn-primary btn-lg"
                onClick={() => void handleAddToQueue()}
                disabled={addingToQueue}
              >
                {addingToQueue ? 'Adding…' : 'Add to Queue'}
              </button>
              <span className="mono text-dim">{result.model_used}</span>
            </div>
          </div>
        )}
      </section>
    </main>
  )
}
