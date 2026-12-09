export type SafetyStatus = 'HAZARD' | 'SAFE_REPAIR' | 'NEEDS_MORE_INFO'

export type TicketStatus =
  | 'DIAGNOSED'
  | 'PARTS_ORDERED'
  | 'PARTS_READY'
  | 'REPAIRING'
  | 'COMPLETED'
  | 'FAILED'

export interface ManualReference {
  title: string
  url: string
  snippet: string
  steps: string[]
}

export interface PartListing {
  title: string
  vendor: string
  url: string
  price_sgd: number | null
  price_text: string
  snippet: string
}

export interface CostComparison {
  part_cost_sgd: number | null
  replacement_device_sgd: number
  savings_sgd: number | null
  summary: string
}

export interface IntakeResponse {
  intake_id: string
  transcript: string
  device_name: string
  device_model: string
  fault_summary: string
  confidence: number
  needs_more_info: boolean
  retake_prompt: string | null
  safety_status: SafetyStatus
  safety_flags: string[]
  recommended_part_name: string
  recommended_part_number: string
  manual: ManualReference | null
  part_listings: PartListing[]
  cost_comparison: CostComparison
  photo_urls: string[]
  model_used: string
}

export interface RepairSummary {
  summary: string
  before_photo_url: string | null
  after_photo_url: string | null
  actions_count: number
  run_id: string | null
  completed_at: string
}

export interface Ticket {
  ticket_id: string
  intake_id: string
  device_name: string
  device_model: string
  fault_summary: string
  safety_status: SafetyStatus
  safety_flags: string[]
  status: TicketStatus
  recommended_part_name: string
  recommended_part_number: string
  manual: ManualReference | null
  part_listings: PartListing[]
  cost_comparison: CostComparison | null
  photo_urls: string[]
  transcript: string
  verified_part_number: string | null
  verified_part_note: string | null
  verified_by_photo: boolean
  verified_photo_url: string | null
  operator_note: string | null
  repair_summary: RepairSummary | null
  trace_path: string | null
  created_at: string
  updated_at: string
}

export interface TicketCreateRequest {
  intake_id: string
  device_name: string
  device_model: string
  fault_summary: string
  safety_status: SafetyStatus
  safety_flags: string[]
  recommended_part_name: string
  recommended_part_number: string
  manual: ManualReference | null
  part_listings: PartListing[]
  cost_comparison: CostComparison | null
  photo_urls: string[]
  transcript: string
  operator_note?: string | null
}

export interface ServiceCheck {
  name: string
  ok: boolean
  detail: string
}

export interface PreflightStatus {
  ready: boolean
  services: ServiceCheck[]
}

export interface SampleItem {
  filename: string
  kind: 'audio' | 'image'
  mime_type: string
  url: string
  size_bytes: number
}

export interface SimSceneStatus {
  phase?: string
  fasteners_removed?: number
  fasteners_fastened?: number
  fasteners_total?: number
  driver_held?: boolean
  driver_docked?: boolean
  connector_unplugged?: boolean
  cover_angle_rad?: number
  cover_open?: boolean
  swollen_removed?: boolean
  replacement_seated?: boolean
  repair_complete?: boolean
  [key: string]: unknown
}

export interface RuaTelemetry {
  connected: boolean
  server_url: string
  viewer_url: string
  active_ticket_id: string | null
  running: boolean
  phase: string
  cameras: string[]
  arm_name: string | null
  joint_positions: Record<string, number>
  sim_status: SimSceneStatus
  supervisor_log?: string
  error: string | null
}

export type IntakeStage =
  | 'transcribing'
  | 'diagnosing'
  | 'searching_manual'
  | 'searching_parts'
  | 'guardrails'
  | 'log'
  | 'complete'
  | 'error'

export interface IntakeStageEvent {
  stage: IntakeStage
  log_stage?: string
  message?: string
  transcript?: string
  result?: IntakeResponse
  detail?: string
}

export interface TraceActionStep {
  turn?: number
  timestamp?: string
  tool_calls?: Array<{
    name?: string
    args?: Record<string, unknown>
    result?: unknown
  }>
  model_text?: string
  [key: string]: unknown
}

export interface RepairTrace {
  ticket_id?: string
  device_name?: string
  fault_summary?: string
  status?: string
  started_at?: string
  completed_at?: string
  error?: string
  before_photo_url?: string
  after_photo_url?: string
  run_ids?: string[]
  actions?: TraceActionStep[]
  last_sim_status?: SimSceneStatus
  [key: string]: unknown
}

export interface ReplayFrame {
  index: number
  t_s: number
  phase: string
  overview_url: string
  wrist_url: string | null
  supervisor_log: string
  sim_status: SimSceneStatus
}

export interface TicketReplay {
  ticket_id: string
  device: string
  fault: string
  duration_s: number
  frame_count: number
  frames: ReplayFrame[]
}
