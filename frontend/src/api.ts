import type {
  IntakeResponse,
  IntakeStageEvent,
  PreflightStatus,
  RepairTrace,
  RuaTelemetry,
  SampleItem,
  Ticket,
  TicketCreateRequest,
  TicketReplay,
  TicketStatus,
} from './types'

async function extractError(res: Response): Promise<string> {
  const text = await res.text().catch(() => '')
  if (!text) return `HTTP ${res.status} ${res.statusText}`
  try {
    const parsed = JSON.parse(text) as { detail?: unknown; message?: unknown }
    if (typeof parsed.detail === 'string') return parsed.detail
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) => (typeof item === 'object' && item && 'msg' in item ? String(item.msg) : String(item)))
        .join('; ')
    }
    if (typeof parsed.message === 'string') return parsed.message
  } catch {
    // Plain text error body
  }
  return text.slice(0, 400)
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    throw new Error(await extractError(res))
  }
  return (await res.json()) as T
}

export async function fetchPreflight(): Promise<PreflightStatus> {
  return requestJson<PreflightStatus>('/api/preflight')
}

export async function fetchSamples(): Promise<SampleItem[]> {
  const data = await requestJson<{ samples: SampleItem[] }>('/api/samples')
  return data.samples ?? []
}

export async function fetchSampleAsFile(sample: SampleItem): Promise<File> {
  const res = await fetch(sample.url)
  if (!res.ok) {
    throw new Error(`Failed to fetch sample ${sample.filename}: ${await extractError(res)}`)
  }
  const blob = await res.blob()
  return new File([blob], sample.filename, {
    type: sample.mime_type || blob.type || 'application/octet-stream',
  })
}

export async function runIntakeStream(params: {
  audio: File | null
  textNote: string
  photos: File[]
  onEvent: (event: IntakeStageEvent) => void
  signal?: AbortSignal
}): Promise<IntakeResponse> {
  const form = new FormData()
  if (params.audio) {
    form.append('audio', params.audio, params.audio.name)
  }
  if (params.textNote.trim()) {
    form.append('text_note', params.textNote.trim())
  }
  for (const photo of params.photos) {
    form.append('photos', photo, photo.name)
  }

  const res = await fetch('/api/intake?stream=true', {
    method: 'POST',
    body: form,
    signal: params.signal,
  })

  if (!res.ok) {
    throw new Error(await extractError(res))
  }

  if (!res.body) {
    throw new Error('Streaming response body unavailable.')
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finalResult: IntakeResponse | null = null

  const processBlock = (rawBlock: string) => {
    const lines = rawBlock.split(/\r?\n/)
    const dataLines: string[] = []
    for (const line of lines) {
      if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trimStart())
      }
    }
    if (dataLines.length === 0) return

    const payloadText = dataLines.join('\n')
    let parsed: IntakeStageEvent
    try {
      parsed = JSON.parse(payloadText) as IntakeStageEvent
    } catch {
      return
    }

    params.onEvent(parsed)

    if (parsed.stage === 'error') {
      throw new Error(parsed.detail || 'Intake pipeline failed.')
    }
    if (parsed.stage === 'complete' && parsed.result) {
      finalResult = parsed.result
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (value) {
      buffer += decoder.decode(value, { stream: !done })
      const blocks = buffer.split(/\r?\n\r?\n/)
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        if (block.trim()) processBlock(block)
      }
    }
    if (done) {
      if (buffer.trim()) processBlock(buffer)
      break
    }
  }

  if (!finalResult) {
    throw new Error('Intake stream closed without returning a diagnosis.')
  }

  return finalResult
}

export async function createTicket(req: TicketCreateRequest): Promise<Ticket> {
  return requestJson<Ticket>('/api/tickets', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
}

export async function fetchTickets(status?: TicketStatus): Promise<Ticket[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return requestJson<Ticket[]>(`/api/tickets${query}`)
}

export async function updateTicketStatus(
  ticketId: string,
  status: TicketStatus,
  operatorNote?: string,
): Promise<Ticket> {
  return requestJson<Ticket>(`/api/tickets/${encodeURIComponent(ticketId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      status,
      operator_note: operatorNote?.trim() || null,
    }),
  })
}

export async function verifyTicketPart(
  ticketId: string,
  params: {
    partNumber?: string
    note?: string
    photo?: File | null
  },
): Promise<Ticket> {
  const form = new FormData()
  if (params.partNumber?.trim()) {
    form.append('part_number', params.partNumber.trim())
  }
  if (params.note?.trim()) {
    form.append('note', params.note.trim())
  }
  if (params.photo) {
    form.append('photo', params.photo, params.photo.name)
    form.append('verified_by_photo', 'true')
  }

  return requestJson<Ticket>(`/api/tickets/${encodeURIComponent(ticketId)}/verify-part`, {
    method: 'POST',
    body: form,
  })
}

export async function runTicketRepair(ticketId: string): Promise<Ticket> {
  return requestJson<Ticket>(`/api/tickets/${encodeURIComponent(ticketId)}/run`, {
    method: 'POST',
  })
}

export async function stopTicketRepair(ticketId: string): Promise<{ stopped: boolean; ticket_id: string }> {
  return requestJson<{ stopped: boolean; ticket_id: string }>(
    `/api/tickets/${encodeURIComponent(ticketId)}/stop`,
    { method: 'POST' },
  )
}

export async function stopRuaArm(): Promise<{ stopped: boolean; ticket_id?: string | null }> {
  return requestJson<{ stopped: boolean; ticket_id?: string | null }>('/api/rua/stop', {
    method: 'POST',
  })
}

export async function resetRuaBench(): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>('/api/rua/reset', {
    method: 'POST',
  })
}

export async function fetchRuaStatus(): Promise<RuaTelemetry> {
  return requestJson<RuaTelemetry>('/api/rua/status')
}

export async function fetchTicketTrace(ticketId: string): Promise<RepairTrace> {
  return requestJson<RepairTrace>(`/api/tickets/${encodeURIComponent(ticketId)}/trace`)
}

export async function fetchTicketReplay(ticketId: string): Promise<TicketReplay> {
  return requestJson<TicketReplay>(`/api/tickets/${encodeURIComponent(ticketId)}/replay`)
}

export function getCameraUrl(cameraName: 'sim_overview' | 'sim_wrist', ts: number): string {
  return `/api/rua/camera/${cameraName}?t=${ts}`
}
