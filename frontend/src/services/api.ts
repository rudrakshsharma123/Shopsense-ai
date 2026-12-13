const BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export async function getReadiness(): Promise<true> {
  const res = await fetch(`${BASE}/health/ready`, { signal: AbortSignal.timeout(5000) })
  if (!res.ok) throw new Error(res.status === 503 ? 'database' : 'api')
  return true
}

export async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { signal: AbortSignal.timeout(8000) })
  if (!res.ok) throw new Error(String(res.status))
  return res.json() as Promise<T>
}

export async function send<T>(method: string, path: string, body?: unknown, key?: string) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', ...(key && { 'Idempotency-Key': key }) },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(10000),
  })
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'Check your input and retry.')
  }
  return data as T
}
