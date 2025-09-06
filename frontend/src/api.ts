import type { ProcessingResult } from './types'

const API = (path: string) => `${import.meta.env.VITE_BACKEND_URL || ''}${path}`

export async function uploadImage(file: File, paperSize: string, toolName: string) {
  const form = new FormData()
  form.append('file', file)
  form.append('paper_size', paperSize)
  form.append('tool_name', toolName)
  const res = await fetch(API('/api/upload/image'), { method: 'POST', body: form })
  if (!res.ok) throw new Error(await res.text())
  return res.json() as Promise<{ job_id: string }>
}

export async function startProcessing(jobId: string, pocketDepth: number, offset: number, addFingerNotches: boolean, orientation = 0) {
  const res = await fetch(API('/api/process/start'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ job_id: jobId, pocket_depth_mm: pocketDepth, offset_mm: offset, add_finger_notches: addFingerNotches, orientation })
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function getStatus(jobId: string): Promise<ProcessingResult> {
  const res = await fetch(API(`/api/process/status/${jobId}`))
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

