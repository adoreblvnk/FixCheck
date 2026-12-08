export type SafetyStatus = 'SAFE_DIY' | 'HAZARD_BLOCKED' | 'KIOSK_REQUIRED'
export type TicketStatus = 'QUEUED' | 'IN_PROGRESS' | 'COMPLETED'
export type LangCode = 'en' | 'zh' | 'ms' | 'ta' | 'singlish'

export interface VisualSignals {
  filename: string | null
  content_type: string | null
  size_bytes: number
  detected_leds: string[]
  visual_hazards: string[]
  notes: string
}

export interface BOMItem {
  part_name: string
  qty: number
  estimated_sgd: number
  source_name: string
  source_url: string
  in_stock_hint: string
}

export interface DiagnoseResponse {
  diagnosis_id: string
  device_summary: string
  detected_language: string
  visual_signals: VisualSignals
  safety_status: SafetyStatus
  safety_flags: string[]
  safety_message: string
  steps: string[]
  bom: BOMItem[]
  model_source: string
}

export interface X402PaymentRequirement {
  scheme: string
  network: string
  asset: string
  amount_usdc: string
  amount_sgd: number
  pay_to: string
  facilitator_url: string
  resource: string
  description: string
}

export interface X402OrderResponse {
  order_id: string
  diagnosis_id: string
  status: string
  total_sgd: number
  total_usdc: string
  tx_reference: string
  items: BOMItem[]
  created_at: string
}

export interface Ticket {
  ticket_id: string
  diagnosis_id: string
  device_summary: string
  detected_language: string
  safety_status: SafetyStatus
  safety_flags: string[]
  client_id?: string | null
  customer_contact?: string | null
  user_notes: string | null
  kiosk_location: string
  status: TicketStatus
  operator_note: string | null
  created_at: string
  updated_at: string
}

export interface RuaStatusResponse {
  connected: boolean
  mode: string
  server_url: string
  viewer_url: string
  measured_joints: number[]
}

export interface SO101PoseStep {
  phase: string
  description: string
  joints_deg: number[]
}

export interface KioskExecuteResponse {
  ticket: Ticket
  mode: string
  rua_connected: boolean
  trajectory: SO101PoseStep[]
}
