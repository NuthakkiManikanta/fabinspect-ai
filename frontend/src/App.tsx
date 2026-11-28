import { Component, Suspense, lazy, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Activity, ArrowRight, BarChart3, Database, Eye, EyeOff, Files, FlaskConical, History, LayoutDashboard, LogOut, Menu, Moon, PanelLeftClose, ScanLine, Settings, ShieldCheck, Sun, UsersRound } from 'lucide-react'
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, errorMessage, useAuth, usePreference } from './state'
import { Brand, Empty, ErrorNotice, Loading, PageTitle } from './ui'

import type { Role } from './types'

const Dashboard=lazy(()=>import('./pages').then(module=>({default:module.Dashboard})))
const ModelsPage=lazy(()=>import('./pages').then(module=>({default:module.ModelsPage})))
const ResearchPage=lazy(()=>import('./pages').then(module=>({default:module.ResearchPage})))
const SystemPage=lazy(()=>import('./pages').then(module=>({default:module.SystemPage})))
const BatchPage=lazy(()=>import('./workflows').then(module=>({default:module.BatchPage})))
const HistoryPage=lazy(()=>import('./workflows').then(module=>({default:module.HistoryPage})))
const InspectionDetail=lazy(()=>import('./workflows').then(module=>({default:module.InspectionDetail})))
const InspectionPage=lazy(()=>import('./workflows').then(module=>({default:module.InspectionPage})))
const SettingsPage=lazy(()=>import('./settings').then(module=>({default:module.SettingsPage})))
const UsersPage=lazy(()=>import('./settings').then(module=>({default:module.UsersPage})))
const DefectTypesPage=lazy(()=>import('./DefectTypes').then(module=>({default:module.DefectTypesPage})))
const ProductionHistory=lazy(()=>import('./Production').then(module=>({default:module.ProductionHistory})))
const ProductionLine=lazy(()=>import('./Production').then(module=>({default:module.ProductionLine})))

const navigation=[
  {url:'/', label:'Dashboard',icon:LayoutDashboard},
  {url:'/inspect',label:'Fabric Inspection',icon:ScanLine,roles:['ADMIN','OPERATOR']},
  {url:'/defect-types',label:'Defect Type Classification',icon:ScanLine,roles:['ADMIN','OPERATOR']},
  {url:'/localise',label:'Defect Localisation',icon:FlaskConical,roles:['ADMIN','OPERATOR']},
  {url:'/production',label:'Production Line',icon:Activity,roles:['ADMIN','OPERATOR']},
  {url:'/production-history',label:'Production History',icon:History,roles:['ADMIN','OPERATOR']},
  {url:'/batch',label:'Batch Inspection',icon:Files,roles:['ADMIN','OPERATOR']},
  {url:'/history',label:'Inspection History',icon:History},
  {url:'/models',label:'Model Comparison',icon:BarChart3},
  {url:'/research',label:'Research & Dataset',icon:Database},
  {url:'/system',label:'System Monitoring',icon:Activity,roles:['ADMIN']},
  {url:'/users',label:'User Management',icon:UsersRound,roles:['ADMIN']},
  {url:'/settings',label:'Settings',icon:Settings},
]
export function canInspect(role:Role) { return role==='ADMIN'||role==='OPERATOR' }
export function validateLogin(username:string,password:string) {
  if(!/^[a-z0-9._-]{3,64}$/i.test(username.trim()))return 'Enter a valid username (3 to 64 characters).'
  if(!password||password.length>256)return 'Enter your password (up to 256 characters).'
  return ''
}
export function Login() {
  const {user,expired,signIn}=useAuth()
  const [username,setUsername]=useState('')
  const [password,setPassword]=useState('')
  const [visible,setVisible]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  if(user)return <Navigate to="/" replace/>
  async function submit(event:FormEvent){
    event.preventDefault();if(busy)return
    const problem=validateLogin(username,password)
    if(problem){setError(problem);return}
    setError('');setBusy(true)
    try { await signIn(username.trim(),password) }catch(caught){setError(errorMessage(caught))}finally{setBusy(false)}
  }
  return <main className="login">
    <section className="login-aside"><Brand/><div><h1>Fabric quality,<br/>in focus.</h1><p>Intelligent Fabric Quality Inspection System</p></div><span className="local-tag"><ShieldCheck size={17}/> Local inspection console</span></section>
    <section className="login-form"><div className="login-inner"><h2>Sign in</h2><p className="muted">Use your FabInspect AI account.</p>
      {expired&&<ErrorNotice message="Your session has expired. Sign in again."/>}{error&&<ErrorNotice message={error}/>}
      <form onSubmit={event=>void submit(event)} noValidate>
        <label>Username<input autoComplete="username" value={username} onChange={event=>setUsername(event.target.value)} required maxLength={64}/></label>
        <label>Password<span className="password-field"><input type={visible?'text':'password'} autoComplete="current-password" value={password} onChange={event=>setPassword(event.target.value)} required maxLength={256}/>
        <button type="button" className="icon" aria-label={visible?'Hide password':'Show password'} onClick={()=>setVisible(!visible)}>{visible?<EyeOff size={17}/>:<Eye size={17}/>}</button></span></label>
        <button type="submit" className="primary" disabled={busy}>{busy?'Signing in…':'Sign in'}<ArrowRight size={18}/></button>
      </form>
    </div></section>
  </main>
}
export function RequireRole({roles,children}:{roles:Role[];children:ReactNode}) {
  const {user}=useAuth()
  if(!user)return <Navigate to="/login" replace/>
  return roles.includes(user.role)?children:<><PageTitle title="Access restricted"/><Empty text="Your account cannot access this page." icon="help"/><Link className="secondary" to="/">Return to dashboard</Link></>
}
function Shell() {
  const {pathname}=useLocation()
  const {user,signOut}=useAuth()
  const [collapsed,setCollapsed]=useState(false)
  const [mobile,setMobile]=useState(false)
  const [theme,setTheme]=usePreference('fabinspect.theme','light')
  useEffect(()=>{document.documentElement.dataset.theme=theme},[theme])
  if(!user)return <Navigate to="/login" replace/>
  const routes=navigation.filter(route=>!route.roles||route.roles.includes(user.role))
  return <div className={'shell'+(collapsed?' collapsed':'')+(mobile?' mobile-menu':'')}>
    <a href="#main-content" className="skip">Skip to content</a>
    <aside className="sidebar">
      <Link to="/" className="side-brand" aria-label="FabInspect AI dashboard"><Brand/></Link>
      <button type="button" className="mobile-close icon" aria-label="Close navigation" onClick={()=>setMobile(false)}><PanelLeftClose size={20}/></button>
      <nav aria-label="Workspace navigation">{routes.map((route,index)=><NavLink key={route.url} to={route.url} end={route.url==='/'} onClick={()=>setMobile(false)}
        title={route.label} className={index===5?'nav-divider':''}><route.icon size={19}/><span>{route.label}</span></NavLink>)}</nav>
      <div className="side-footer"><span className="small-avatar">{user.username.slice(0,2).toUpperCase()}</span><div><strong>{user.username}</strong><small>{user.role}</small></div>
        <button type="button" className="icon" title="Sign out" aria-label="Sign out" onClick={()=>void signOut().catch(()=>{})}><LogOut size={18}/></button></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div className="crumb"><button type="button" className="icon desktop-toggle" aria-label={collapsed?'Expand sidebar':'Collapse sidebar'} onClick={()=>setCollapsed(!collapsed)}><PanelLeftClose size={21}/></button>
        <button type="button" className="icon mobile-toggle" aria-label="Toggle navigation" aria-expanded={mobile} onClick={()=>setMobile(!mobile)}><Menu size={21}/></button>
        <span>Inspection workspace</span></div><div className="top-right"><span className="local-pill"><ShieldCheck size={15}/> Local CPU</span>
        <button type="button" className="icon" aria-label="Toggle colour theme" onClick={()=>setTheme(theme==='dark'?'light':'dark')}>{theme==='dark'?<Sun size={20}/>:<Moon size={20}/>}</button></div></header>
      <main id="main-content" tabIndex={-1} className="content"><Suspense key={pathname} fallback={<Loading/>}><Outlet/></Suspense></main>
    </div>
  </div>
}
export function AppRoutes(){
  const allowed=(child:ReactNode)=><RequireRole roles={['ADMIN','OPERATOR']}>{child}</RequireRole>
  const admin=(child:ReactNode)=><RequireRole roles={['ADMIN']}>{child}</RequireRole>
  return <Routes><Route path="/login" element={<Login/>}/><Route element={<Shell/>}>
      <Route index element={<Dashboard/>}/><Route path="inspect" element={allowed(<InspectionPage key="inspect"/>)}/>
      <Route path="defect-types" element={allowed(<DefectTypesPage/>)}/><Route path="localise" element={allowed(<InspectionPage key="localise" localisation/>)}/><Route path="production" element={allowed(<ProductionLine/>)}/><Route path="production-history" element={allowed(<ProductionHistory/>)}/><Route path="batch" element={allowed(<BatchPage/>)}/>
      <Route path="history" element={<HistoryPage/>}/><Route path="history/:id" element={<InspectionDetail/>}/>
      <Route path="models" element={<ModelsPage/>}/><Route path="research" element={<ResearchPage/>}/>
      <Route path="system" element={admin(<SystemPage/>)}/><Route path="users" element={admin(<UsersPage/>)}/>
      <Route path="settings" element={<SettingsPage/>}/>
      <Route path="*" element={<><PageTitle title="Page not found"/><Empty text="This workspace page does not exist." icon="help"/><Link to="/" className="primary">Back to dashboard</Link></>}/>
    </Route></Routes>
}
class Boundary extends Component<{children:ReactNode},{failed:boolean}> {
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?<main className="content"><PageTitle title="The console could not load"/><p>Reload the page to start a fresh session.</p><button type="button" className="primary" onClick={()=>location.reload()}>Reload</button></main>:this.props.children}
}
export function App(){return <Boundary><BrowserRouter><AuthProvider><AppRoutes/></AuthProvider></BrowserRouter></Boundary>}



