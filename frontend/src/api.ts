import type { Batch, Inspection, User } from './types'

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}
type Options = RequestInit & { timeout?: number; public?: boolean }
export function localPath(path:string) {
  if (!/^\/(?:api\/v1\/|health$|ready$)/.test(path) || path.includes('\\')) throw new Error('Invalid API path.')
  const origin = 'http://127.0.0.1'
  const parsed = new URL(path, origin)
  if(parsed.origin!==origin||!/^\/(?:api\/v1\/|health$|ready$)/.test(parsed.pathname)||parsed.hash)
    throw new Error('Invalid API path.')
  return parsed.pathname + parsed.search
}
export async function request(path:string, token:string|null, options:Options = {}) {
  const {timeout=15000, public: anonymous, signal, ...init} = options
  const headers = new Headers(init.headers)
  if (token && !anonymous) headers.set('Authorization', 'Bearer ' + token)
  const combined = signal ? AbortSignal.any([signal, AbortSignal.timeout(timeout)]) : AbortSignal.timeout(timeout)
  let response: Response
  try { response = await fetch(localPath(path), {...init, headers, signal:combined, redirect:'error', cache:'no-store'}) }
  catch (error) {
    if (signal?.aborted) throw error
    if (combined.aborted) throw new ApiError(0,'The request timed out. Check history before submitting again.')
    throw new ApiError(0, 'Backend unavailable. Check the local API and try again.')
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    const fallback = response.status === 403 ? 'Your role does not permit this action.' : response.status >= 500 ? 'Backend unavailable or busy. Try again.' : 'The request could not be completed.'
    const detail = body as {error?:{message?:unknown}} | null
    throw new ApiError(response.status, typeof detail?.error?.message === 'string' ? detail.error.message : fallback)
  }
  return response
}
export type Client = ReturnType<typeof makeClient>
export function makeClient(token:string|null, expire:()=>void) {
  async function send(path:string, options?:Options) {
    try { return await request(path, token, options) }
    catch (error) { if (error instanceof ApiError && error.status === 401 && !options?.public) expire(); throw error }
  }
  return {
    async get<T>(path:string, options?:Options):Promise<T> { return (await send(path, options)).json() as Promise<T> },
    async post<T>(path:string, body: unknown):Promise<T> {
      const multipart = body instanceof FormData
      const result = await send(path, {method:'POST', ...(multipart ? {body} : {body:JSON.stringify(body),headers:{'Content-Type':'application/json'}}), timeout:multipart?120000:15000})
      return result.status === 204 ? undefined as T : result.json() as Promise<T>
    },
    async blob(path:string, signal?:AbortSignal) { return (await send(path,{signal})).blob() },
    async status(path:string, signal?:AbortSignal) { return send(path,{public:true,signal}) },
    inspect(file:File, model:string, localisation=true, mode:'individual'|'complete'='individual', localiser='patchcore') {
      const body = new FormData(); body.set('image',file); body.set('model',model); body.set('localisation',String(localisation)); body.set('mode',mode); body.set('localiser',localiser)
      return this.post<Inspection>('/api/v1/inspections',body)
    },
    batch(files:File[],model:string,mode:'individual'|'complete'='individual',localiser='patchcore') {
      const body = new FormData(); files.forEach(file=>body.append('images',file)); body.set('model',model); body.set('mode',mode); body.set('localiser',localiser)
      return this.post<Batch>('/api/v1/inspections/batch',body)
    },
  }
}
export async function authenticate(username:string,password:string) {
  const response=await request('/api/v1/auth/login',null,{method:'POST',public:true,
    headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})})
  const payload=await response.json() as {access_token:string}
  const user=await (await request('/api/v1/auth/me',payload.access_token)).json() as User
  return {user,token:payload.access_token}
}
export function download(file:Blob, name:string) {
  const url=URL.createObjectURL(file)
  const anchor=document.createElement('a'); anchor.href=url; anchor.download=name; anchor.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}


