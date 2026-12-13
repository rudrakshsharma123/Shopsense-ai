const BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export async function getReadiness(): Promise<true> {
  const res = await fetch(`${BASE}/health/ready`, { signal: AbortSignal.timeout(5000) })
  if (!res.ok) throw new Error(res.status === 503 ? 'database' : 'api')
  return true
}
