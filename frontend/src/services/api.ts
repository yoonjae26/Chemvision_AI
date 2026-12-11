import { useSession } from '../stores/session'

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '/api/v1'

export class ApiError extends Error {
  status: number
  code: string
  details: Record<string, unknown>
  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

async function refresh(): Promise<boolean> {
  const { refreshToken, setTokens, logout } = useSession.getState()
  if (!refreshToken) return false
  const r = await fetch(`${BASE}/auth/refresh`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
  if (!r.ok) { logout(); return false }
  const d = await r.json()
  setTokens(d.access_token, d.refresh_token)
  return true
}

async function raw(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const token = useSession.getState().accessToken
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  let r: Response
  try {
    r = await fetch(`${BASE}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'network_error', 'Network error')
  }
  if (r.status === 401 && retry && token && (await refresh())) return raw(path, init, false)
  if (!r.ok) {
    let code = 'http_' + r.status, message = r.statusText, details = {}
    try {
      const body = await r.json()
      if (body.error) ({ code, message, details = {} } = body.error)
      else if (typeof body.detail === 'string') message = body.detail
      else if (body.detail?.code) ({ code, message } = body.detail)
    } catch { /* non-JSON */ }
    throw new ApiError(r.status, code, message, details)
  }
  return r
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await raw(path, init)
  if (r.status === 204) return undefined as T
  return r.json() as Promise<T>
}

export const post = <T = any>(path: string, body?: unknown) =>
  api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
export const patch = <T = any>(path: string, body: unknown) => api<T>(path, { method: 'PATCH', body: JSON.stringify(body) })
export const del = (path: string) => api(path, { method: 'DELETE' })

/** Fetch an authenticated HTML export and open it in a new tab for printing / Save as PDF. */
export async function openPrintable(path: string) {
  const win = window.open('', '_blank')
  const r = await raw(path, { method: path.includes('/report') ? 'GET' : 'POST' })
  const html = await r.text()
  if (win) {
    win.document.open()
    win.document.write(html)
    win.document.close()
  }
}

export const put = <T = any>(path: string, body: unknown) => api<T>(path, { method: 'PUT', body: JSON.stringify(body) })

/** Authenticated binary fetch (images, files) → object URL. Caller revokes it. */
export async function blobUrl(path: string): Promise<string> {
  const r = await raw(path)
  return URL.createObjectURL(await r.blob())
}

/** Download a protected file: the bearer token is sent in the header, never in the URL. */
export async function downloadFile(path: string, fallbackName: string) {
  const r = await raw(path)
  const cd = r.headers.get('Content-Disposition') ?? ''
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd)
  const name = m ? decodeURIComponent(m[1]) : fallbackName
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}

/** POST a JSON body and open the returned printable HTML in a new tab. */
export async function openPrintablePost(path: string, body: unknown) {
  const win = window.open('', '_blank')
  const r = await raw(path, { method: 'POST', body: JSON.stringify(body) })
  const html = await r.text()
  if (win) {
    win.document.open()
    win.document.write(html)
    win.document.close()
  }
}

/** POST a JSON body and download the returned file (e.g. a PDF). */
export async function downloadPost(path: string, body: unknown, fallbackName: string) {
  const r = await raw(path, { method: 'POST', body: JSON.stringify(body) })
  const cd = r.headers.get('Content-Disposition') ?? ''
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd)
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = m ? decodeURIComponent(m[1]) : fallbackName
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}

/** multipart/form-data upload (the browser sets the boundary header). */
export const upload = <T = any>(path: string, form: FormData) => api<T>(path, { method: 'POST', body: form })
