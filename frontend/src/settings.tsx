import { useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage, useAuth, usePreference, useResource } from './state'
import { Empty, ErrorNotice, Loading, PageTitle, Panel, dateTime } from './ui'
import type { Model, Role, User } from './types'

export function UsersPage(){
  const {api}=useAuth()
  const [offset,setOffset]=useState(0)
  const {data,error,refresh}=useResource<User[]>('/api/v1/users?limit=20&offset='+offset)
  const [username,setUsername]=useState('')
  const [password,setPassword]=useState('')
  const [role,setRole]=useState<Role>('VIEWER')
  const [formError,setFormError]=useState('')
  const [notice,setNotice]=useState('')
  const [busy,setBusy]=useState(false)
  async function create(event:FormEvent){
    event.preventDefault()
    if(busy)return
    setFormError('');setNotice('');setBusy(true)
    try {
      const added=await api.post<User>('/api/v1/users',{username:username.trim(),password,role})
      setNotice('Created account '+added.username);setUsername('');setPassword('');setOffset(0);refresh()
    }catch(caught){setFormError(errorMessage(caught))}finally{setBusy(false)}
  }
  return <><PageTitle title="User management" description="Create and review local console accounts."/>
    <Panel title="Create account"><form className="filters" onSubmit={event=>void create(event)}>
      <label>Username<input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="off" minLength={3} maxLength={64} required/></label>
      <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="new-password" minLength={12} maxLength={256} required/></label>
      <label>Role<select value={role} onChange={e=>setRole(e.target.value as Role)}><option>VIEWER</option><option>OPERATOR</option><option>ADMIN</option></select></label>
      <button className="primary" disabled={busy}>Create account</button>
    </form>{formError&&<ErrorNotice message={formError}/>} {notice&&<p role="status">{notice}</p>}</Panel>
    <Panel title="Accounts">{error&&<ErrorNotice message={error}/>} {!data&&!error&&<Loading/>}
      {data?.length?<div className="table-wrap"><table><thead><tr><th>Username</th><th>Role</th><th>Status</th><th>Created</th></tr></thead><tbody>
      {data.map(user=><tr key={user.id}><th scope="row">{user.username}</th><td>{user.role}</td><td>{user.active?'Active':'Inactive'}</td><td>{dateTime(user.created)}</td></tr>)}</tbody></table></div>:data&&<Empty text="No accounts on this page."/>}
      <div className="pagination"><button disabled={offset===0} className="secondary" onClick={()=>setOffset(offset-20)}>Previous</button><span>Page {offset/20+1}</span><button disabled={(data?.length??0)<20} className="secondary" onClick={()=>setOffset(offset+20)}>Next</button></div></Panel>
  </>
}

export function SettingsPage(){
  const {user}=useAuth()
  const [theme,setTheme]=usePreference('fabinspect.theme','light')
  const [model,setModel]=usePreference('fabinspect.model','')
  const {data,error}=useResource<Model[]>('/api/v1/models')
  const available=data?.filter(item=>item.available)??[]
  return <><PageTitle title="Settings" description="Manage preferences for this browser."/>
    <Panel title="Preferences"><div className="filters">
      <label>Theme<select value={theme} onChange={e=>setTheme(e.target.value)}><option value="light">Light</option><option value="dark">Dark</option></select></label>
      <label>Default inspection model<select value={available.some(item=>item.id===model)?model:''} onChange={e=>setModel(e.target.value)}><option value="">Use server default</option>{available.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
    </div>{error&&<ErrorNotice message={error}/>}</Panel>
    <Panel title="Account"><dl className="facts"><div><dt>Username</dt><dd>{user?.username}</dd></div><div><dt>Role</dt><dd>{user?.role}</dd></div></dl><p className="muted">Reloading the console requires a fresh sign-in.</p></Panel></>
}
