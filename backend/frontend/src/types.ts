export type ProcessingStatus = 'queued' | 'processing' | 'completed' | 'failed'

export interface Progress {
  current: number
  total: number
  percent: number
  step?: string
}

export interface ProcessingResult {
  job_id: string
  status: ProcessingStatus
  message: string
  stl_url?: string
  preview_url?: string
  error?: string
  debug_urls?: string[]
  progress?: Progress
}

