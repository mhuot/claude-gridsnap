import React, { useEffect, useMemo, useRef, useState } from 'react'
import { getStatus, startProcessing, uploadImage } from './api'
import type { ProcessingResult } from './types'

function Label({ children }: { children: React.ReactNode }) {
  return <label style={{ display: 'block', marginTop: 12, fontWeight: 600 }}>{children}</label>
}

export default function App() {
  const [file, setFile] = useState<File | null>(null)
  const [paperSize, setPaperSize] = useState('A4')
  const [toolName, setToolName] = useState('tool')
  const [jobId, setJobId] = useState<string | null>(null)
  const [status, setStatus] = useState<ProcessingResult | null>(null)
  const [pocketDepth, setPocketDepth] = useState(15)
  const [offset, setOffset] = useState(2)
  const [addNotches, setAddNotches] = useState(true)
  const [loading, setLoading] = useState(false)
  const pollRef = useRef<number | null>(null)

  const canStart = useMemo(() => !!jobId, [jobId])

  useEffect(() => {
    return () => { if (pollRef.current) window.clearInterval(pollRef.current) }
  }, [])

  const onUpload = async () => {
    if (!file) return
    setLoading(true)
    try {
      const { job_id } = await uploadImage(file, paperSize, toolName)
      setJobId(job_id)
      setStatus(null)
    } catch (e: any) {
      alert(`Upload failed: ${e.message || e}`)
    } finally {
      setLoading(false)
    }
  }

  const onStart = async () => {
    if (!jobId) return
    setLoading(true)
    try {
      await startProcessing(jobId, pocketDepth, offset, addNotches, 0)
      // start polling
      if (pollRef.current) window.clearInterval(pollRef.current)
      pollRef.current = window.setInterval(async () => {
        try {
          const s = await getStatus(jobId)
          setStatus(s)
          if (s.status === 'completed' || s.status === 'failed') {
            if (pollRef.current) window.clearInterval(pollRef.current)
          }
        } catch (e) {
          // stop polling on error
          if (pollRef.current) window.clearInterval(pollRef.current)
        }
      }, 1500)
    } catch (e: any) {
      alert(`Start failed: ${e.message || e}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 940, margin: '24px auto', padding: '0 16px', fontFamily: 'system-ui, sans-serif' }}>
      <h1>Gridsnap</h1>
      <p>Generate Gridfinity-compatible bins from tool photos.</p>

      <section style={{ border: '1px solid #ddd', padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h2 style={{ marginTop: 0 }}>1. Upload</h2>
        <Label>Tool image (JPG/PNG)</Label>
        <input type="file" accept="image/*" onChange={e => setFile(e.target.files?.[0] || null)} />
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <div>
            <Label>Paper size</Label>
            <select value={paperSize} onChange={e => setPaperSize(e.target.value)}>
              <option>A4</option>
              <option>LETTER</option>
              <option>A3</option>
            </select>
          </div>
          <div>
            <Label>Tool name</Label>
            <input value={toolName} onChange={e => setToolName(e.target.value)} />
          </div>
        </div>
        <button style={{ marginTop: 12 }} disabled={!file || loading} onClick={onUpload}>Upload</button>
        {jobId && <div style={{ marginTop: 8, color: '#555' }}>Job ID: {jobId}</div>}
      </section>

      <section style={{ border: '1px solid #ddd', padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h2 style={{ marginTop: 0 }}>2. Configure & Start</h2>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <div>
            <Label>Pocket depth (mm)</Label>
            <input type="number" min={1} value={pocketDepth} onChange={e => setPocketDepth(parseFloat(e.target.value))} />
          </div>
          <div>
            <Label>Offset (mm)</Label>
            <input type="number" min={0} value={offset} onChange={e => setOffset(parseFloat(e.target.value))} />
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <input id="notches" type="checkbox" checked={addNotches} onChange={e => setAddNotches(e.target.checked)} />
            <label htmlFor="notches">Add finger notches</label>
          </div>
        </div>
        <button style={{ marginTop: 12 }} disabled={!canStart || loading} onClick={onStart}>Start Processing</button>
      </section>

      <section style={{ border: '1px solid #ddd', padding: 16, borderRadius: 8 }}>
        <h2 style={{ marginTop: 0 }}>3. Status & Preview</h2>
        {!status && <div>Waiting for status...</div>}
        {status && (
          <div>
            <div style={{ marginBottom: 8 }}>
              <strong>Status:</strong> {status.status} — {status.message}
            </div>
            {status.progress && (
              <div style={{ marginBottom: 12 }}>
                <div style={{ height: 10, background: '#eee', borderRadius: 6, overflow: 'hidden', width: 300 }}>
                  <div style={{ width: `${status.progress.percent}%`, height: '100%', background: '#2b8a3e' }} />
                </div>
                <div style={{ fontSize: 12, color: '#666' }}>{status.progress.percent}% ({status.progress.current}/{status.progress.total})</div>
              </div>
            )}
            {status.preview_url && (
              <div style={{ marginTop: 12 }}>
                <img src={status.preview_url} alt="Preview" style={{ maxWidth: '100%', border: '1px solid #eee' }} />
              </div>
            )}
            {status.debug_urls && status.debug_urls.length > 0 && (
              <details style={{ marginTop: 12 }}>
                <summary>Diagnostics</summary>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
                  {status.debug_urls.map((u) => (
                    <img key={u} src={u} style={{ width: 160, border: '1px solid #eee' }} />
                  ))}
                </div>
              </details>
            )}
            {status.stl_url && (
              <div style={{ marginTop: 12 }}>
                <a href={status.stl_url} download>Download STL</a>
              </div>
            )}
            {status.error && (
              <div style={{ marginTop: 12, color: '#b00020' }}>
                <strong>Error:</strong> {status.error}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  )
}

