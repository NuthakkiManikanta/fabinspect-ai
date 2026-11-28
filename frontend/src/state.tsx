import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { authenticate, makeClient } from './api'
import type { Client } from './api'
import type { User } from './types'

interface State { user:User|null; api:Client; expired:boolean; signIn:(u:string,p:string)=>Promise<void>; signOut:()=>Promise<void> }
const Auth = createContext<State|null>(null)
export function AuthProvider({children}:{children:ReactNode}) {
  const [session,setSession]=useState<{user:User;token:string}|null>(null)
  const [expired,setExpired]=useState(false)
  const api=useMemo(()=>makeClient(session?.token??null,()=>{setSession(null);setExpired(true)}),[session])
  async function signIn(username:string,password:string) {
    const next=await authenticate(username,password);setExpired(false);setSession(next)
  }
  async function signOut() {
    try { await api.post<void>('/api/v1/auth/logout',undefined) } finally { setSession(null);setExpired(false) }
  }
  return <Auth.Provider value={{user:session?.user??null,api,expired,signIn,signOut}}>{children}</Auth.Provider>
}
export function useAuth() {
  const value=useContext(Auth)
  if (!value) throw new Error('Auth provider missing.')
  return value
}
export function errorMessage(error:unknown) { return error instanceof Error ? error.message : 'The operation failed.' }
export function useResource<T>(path:string, interval=0) {
  const {api}=useAuth()
  const [revision,setRevision]=useState(0)
  const [state,setState]=useState<{key:string;data?:T;error?:string}>({key:''})
  const refresh=useCallback(()=>setRevision(value=>value+1),[])
  useEffect(()=>{
    let active=true
    let controller:AbortController|undefined
    async function load() {
      if (controller) return
      controller=new AbortController()
      try { const data=await api.get<T>(path,{signal:controller.signal}); if(active) setState({key:path,data}) }
      catch(error) { if(active) setState({key:path,error:errorMessage(error)}) }
      finally { controller=undefined }
    }
    void load()
    const timer=interval ? window.setInterval(()=>{if (!document.hidden) void load()},interval) : undefined
    return ()=>{active=false;controller?.abort();if(timer!==undefined) clearInterval(timer)}
  },[api,path,interval,revision])
  return {...(state.key===path?state:{}),refresh}
}
export function usePreference(key:string,initial:string) {
  const [value,setValue]=useState(()=>localStorage.getItem(key)??initial)
  const change=useCallback((next:string)=>{
    localStorage.setItem(key,next);setValue(next)
    window.dispatchEvent(new Event('fabinspect-preferences'))
  },[key])
  useEffect(()=>{
    const update=()=>setValue(localStorage.getItem(key)??initial)
    window.addEventListener('fabinspect-preferences',update)
    return ()=>window.removeEventListener('fabinspect-preferences',update)
  },[initial,key])
  return [value,change] as const
}
