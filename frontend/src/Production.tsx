import { useRef, useState } from 'react'
import type { InputHTMLAttributes } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Bar, BarChart, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { download } from './api'
import { errorMessage, useAuth, useResource } from './state'
import { Artifacts, Decision, Empty, ErrorNotice, PageTitle, Panel, ProtectedImage, Records, Result, dateTime, pct, sec } from './ui'
import type { Counts, Inspection, Limits, Verdict } from './types'

type Status='IDLE'|'RUNNING'|'PAUSING'|'PAUSED'|'STOPPING'|'COMPLETED'|'FAILED'|'INTERRUPTED'
type Session={
  id:string; owner:string; status:Status; rate:number; cycles:number; created:string; started:string|null; ended:string|null
  failure:string|null; input_count:number; planned:number; processed:number; remaining:number; skipped:number; counts:Counts
  unknown:number; review:number; categories:Record<string,number>; rejection_rate:number|null; elapsed_seconds:number
  actual_ipm:number|null; mean_seconds:number|null; median_seconds:number|null; p95_seconds:number|null
  items?:Inspection[]; queue?:{position:number;cycle:number;status:string;filename:string}[]
  timeline?:{timestamp:string;decision:Verdict;processing_seconds:number}[]
}
const actions:Record<Status,string[]>={
  IDLE:['start','stop'],RUNNING:['pause','stop'],PAUSING:['stop'],PAUSED:['resume','stop'],
  STOPPING:[],COMPLETED:[],FAILED:[],INTERRUPTED:[],
}
const names:Record<string,string>={start:'Start Production',pause:'Pause Production',resume:'Resume Production',stop:'Stop Production'}

export function Stats({run}:{run:Session}) {
  const values=[
    ['Input images',run.input_count],['Planned inspections',run.planned],['Processed',run.processed],['Remaining',run.remaining],
    ['PASS',run.counts.PASS],['REJECT',run.counts.REJECT],['HOLD',run.counts.HOLD],['Skipped',run.skipped],
    ['Unknown types',run.unknown],['Manual review',run.review],['Predicted rejection rate',pct(run.rejection_rate)],
    ['Elapsed',run.elapsed_seconds.toFixed(1)+' s'],['Target inspections/min',run.rate],
    ['Actual inspections/min',run.actual_ipm?.toFixed(1)??'Unavailable'],['Average processing',sec(run.mean_seconds)],
    ['Median processing',sec(run.median_seconds)],['p95 processing',sec(run.p95_seconds)],
  ]
  return <Panel title="Live session statistics" sub="Local simulation. Rejection rate is based on model decisions.">
    <dl className="facts">{values.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
  </Panel>
}

function Conveyor({run}:{run:Session}) {
  const current=run.queue?.find(input=>input.status==='PROCESSING')
  const queued=run.queue?.find(input=>input.status==='QUEUED')
  const last=run.items?.at(-1)
  return <Panel title="Virtual conveyor" sub="The animation follows actual queue and inspection state.">
    <div className={'conveyor'+(current?' moving':'')} aria-live="polite">
      <div><h3>Incoming</h3>{queued?<ProtectedImage key={queued.position} path={'/api/v1/production/'+run.id+'/preview/'+queued.position} title={queued.filename}/>:<p>Queue empty</p>}</div>
      <div><h3>Inspection position</h3>{current?<><p>AI processing</p><ProtectedImage key={current.position} path={'/api/v1/production/'+run.id+'/preview/'+current.position} title={current.filename}/></>:<p>{run.status==='RUNNING'?'Waiting for the next image':run.status.toLowerCase()}</p>}</div>
      <div><h3>Completed</h3>{last?<><Decision value={last.decision}/><p>{last.filename}</p>{last.manual_review_required&&<p>Manual review required</p>}</>:<p>No results yet</p>}</div>
    </div>
    <div className="batch-stats"><span>{run.counts.PASS} accepted</span><span>{run.counts.REJECT} rejected</span><span>{run.review} for manual review</span></div>
  </Panel>
}

function Charts({run}:{run:Session}) {
  let reject=0, valid=0
  const start=Date.parse(run.started??run.created)
  const rows=(run.timeline??[]).map((point,index)=>{
    if(point.decision!=='HOLD')valid++
    if(point.decision==='REJECT')reject++
    const elapsed=Math.max(.001,(Date.parse(point.timestamp)-start)/1000+point.processing_seconds)
    return {index:index+1,processed:index+1,ipm:(index+1)*60/elapsed,latency:point.processing_seconds*1000,
      rejection:valid?reject/valid*100:null}
  })
  const trends=[['Cumulative processed','processed'],['Throughput over time (inspections/min)','ipm'],
    ['Processing latency (ms)','latency'],['Rejection rate over time (%)','rejection']]
  if(!rows.length)return <Panel title="Live charts"><Empty text="Charts appear after the first saved inspection."/></Panel>
  return <div className="dashboard-grid">{trends.map(([label,key])=><Panel key={key} title={label}>
    <div className="chart" role="img" aria-label={label}><ResponsiveContainer width="100%" height={220}><LineChart data={rows}>
      <XAxis dataKey="index"/><YAxis/><Tooltip/><Line dataKey={key} stroke="#2563eb" dot={rows.length<15}/>
    </LineChart></ResponsiveContainer></div></Panel>)}
    {[['Decision distribution',run.counts],['Predicted defect types',run.categories]].map(([label,counts])=>
      <Panel key={String(label)} title={String(label)}>
        {Object.keys(counts).length?<div className="chart" role="img" aria-label={String(label)}><ResponsiveContainer width="100%" height={220}>
          <BarChart data={Object.entries(counts).map(([name,total])=>({name,total}))}><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="total" fill="#2563eb"/></BarChart>
        </ResponsiveContainer></div>:<Empty text="No defect types recorded."/>}
      </Panel>)}
  </div>
}

export function ProductionLine(){
  const {api}=useAuth()
  const [params,setParams]=useSearchParams()
  const sessions=useResource<Session[]>('/api/v1/production')
  const key=params.get('session')??sessions.data?.find(run=>['IDLE','RUNNING','PAUSING','PAUSED','STOPPING'].includes(run.status))?.id
  return <><PageTitle title="Production Line" description="Software simulation using actual fabric inspections."/>
    {sessions.error&&<ErrorNotice message={sessions.error}/>}
    <Live key={key??'new'} session={key} create={async(rate,repeat)=>{
      const result=await api.post<{id:string}>('/api/v1/production',{rate,repeat})
      setParams({session:result.id})
      sessions.refresh()
    }}/>
  </>
}

function Live({session,create}:{session?:string;create:(rate:number,repeat:boolean)=>Promise<void>}){
  const {api}=useAuth()
  const [rate,setRate]=useState(60)
  const [repeat,setRepeat]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const lock=useRef(false)
  const limits=useResource<Limits>('/api/v1/limits')
  // Only poll the selected session, with bounded recent records and a compact series.
  const resource=useOptionalProduction(session)
  const run=resource.data
  async function operate(work:()=>Promise<unknown>){
    if(lock.current)return
    lock.current=true;setBusy(true);setError('')
    try{await work();resource.refresh()}catch(caught){setError(errorMessage(caught))}
    finally{lock.current=false;setBusy(false)}
  }
  async function enqueue(files:File[]){
    if(!run||!limits.data||!files.length)return
    if(files.some(file=>!/\.(jpe?g|png)$/i.test(file.name)||file.size>limits.data!.upload_bytes))
      throw new Error('Choose JPEG or PNG files within the image size limit.')
    if(run.input_count+files.length>120||files.reduce((sum,file)=>sum+file.size,0)>120*1024*1024)
      throw new Error('The queue accepts up to 120 images and 120 MiB.')
    const limit=limits.data
    let body=new FormData(), count=0, bytes=0
    async function send(){
      if(count)await api.post('/api/v1/production/'+run!.id+'/inputs',body)
      body=new FormData();count=0;bytes=0
    }
    for(const file of files){
      if(count>=Math.min(8,limit.batch_limit)||bytes+file.size+1024>limit.request_bytes)await send()
      body.append('images',file);count++;bytes+=file.size+1024
    }
    await send()
  }
  const canCreate=!session||Boolean(run&&['COMPLETED','FAILED','INTERRUPTED'].includes(run.status))
  const latest=run?.items?.at(-1)
  return <>
    {(error||resource.error)&&<ErrorNotice message={error||resource.error||'Production unavailable.'}/>}
    {canCreate&&<Panel title="New simulation"><form className="filters" onSubmit={event=>{event.preventDefault();void operate(()=>create(rate,repeat))}}>
      <label>Target inspections per minute<input type="number" min="1" max="120" value={rate} onChange={event=>setRate(+event.target.value)} required/></label>
      <label className="check"><input type="checkbox" checked={repeat} onChange={event=>setRepeat(event.target.checked)}/> Repeat queue up to 3 cycles</label>
      <button className="primary" disabled={busy}>Start New Session</button>
    </form></Panel>}
    {run&&<>
      <Panel title="Production controls"><p role="status">{run.status} · Target {run.rate} inspections/min · {run.cycles===3?'Repeat enabled (3 cycles)':'Repeat off'}</p>
        {run.failure&&<p>{run.failure}</p>}
        {run.status==='IDLE'&&<div className="filters">
          <label>Queue JPEG or PNG files<input type="file" accept=".jpg,.jpeg,.png" multiple disabled={busy||!limits.data} onChange={event=>{
            const files=Array.from(event.target.files??[]);event.target.value='';void operate(()=>enqueue(files))
          }}/></label>
          <label>Choose image folder<input {...({webkitdirectory:''} as InputHTMLAttributes<HTMLInputElement>)} type="file" multiple disabled={busy||!limits.data} onChange={event=>{
            const files=Array.from(event.target.files??[]).filter(file=>/\.(jpe?g|png)$/i.test(file.name));event.target.value='';void operate(()=>enqueue(files))
          }}/></label>
          <button className="secondary" disabled={busy} onClick={()=>void operate(()=>api.post('/api/v1/production/'+run.id+'/demo',undefined))}>Add validation demonstration</button>
        </div>}
        <div className="button-row">{actions[run.status].map(action=><button key={action} className={action==='start'?'primary':'secondary'}
          disabled={busy||(action==='start'&&!run.input_count)} onClick={()=>void operate(()=>api.post('/api/v1/production/'+run.id+'/control/'+action,undefined))}>{names[action]}</button>)}</div>
      </Panel>
      <Conveyor run={run}/><Stats run={run}/><Charts run={run}/>
      {latest&&<><Result value={latest}/>{latest.localisation_available?<Artifacts result={latest}/>:latest.original&&<ProtectedImage path={latest.original} title="Original fabric"/>}</>}
      <Panel title="Recent production inspections"><Records rows={[...(run.items??[])].reverse()}/></Panel>
    </>}
    {!run&&!session&&<Empty text="Create a session to queue fabric images or start the validation demonstration."/>}
  </>
}

function useOptionalProduction(session?:string,live=true){
  // The list endpoint provides an inexpensive initial request when no session is selected.
  const resource=useResource<Session|Session[]>(session?'/api/v1/production/'+session+(live?'?live=true':''):'/api/v1/production',session&&live?1200:0)
  return {...resource,data:Array.isArray(resource.data)?undefined:resource.data}
}

export function ProductionHistory(){
  const {api}=useAuth()
  const [status,setStatus]=useState('')
  const [key,setKey]=useState('')
  const [error,setError]=useState('')
  const resource=useResource<Session[]>('/api/v1/production'+(status?'?status='+status:''))
  const selection=useOptionalProduction(key||undefined,false)
  const run=selection.data
  async function save(kind:string){
    try{download(await api.blob('/api/v1/production/'+key+'/export?kind='+kind),'production-'+kind+'.csv')}
    catch(caught){setError(errorMessage(caught))}
  }
  return <><PageTitle title="Production History" description="Review saved local simulation sessions."/>
    {(resource.error||selection.error||error)&&<ErrorNotice message={resource.error||selection.error||error}/>}
    <Panel title="Sessions"><label>Status<select value={status} onChange={event=>setStatus(event.target.value)}><option value="">All states</option>{Object.keys(actions).map(value=><option key={value}>{value}</option>)}</select></label>
      {resource.data?.length?<div className="table-wrap"><table><thead><tr><th>Session</th><th>Owner</th><th>Started</th><th>Ended</th><th>Status</th><th>Images</th><th>PASS / REJECT / HOLD</th><th>Rejection</th><th>Actual/min</th><th>Elapsed</th></tr></thead>
      <tbody>{resource.data.map(row=><tr key={row.id}><td><button type="button" className="secondary" onClick={()=>setKey(row.id)}>View {row.id.slice(0,8)}</button></td><td>{row.owner}</td>
        <td>{row.started?dateTime(row.started):'—'}</td><td>{row.ended?dateTime(row.ended):'—'}</td><td>{row.status}</td><td>{row.input_count}</td>
        <td>{row.counts.PASS} / {row.counts.REJECT} / {row.counts.HOLD}</td><td>{pct(row.rejection_rate)}</td><td>{row.actual_ipm?.toFixed(1)??'—'}</td><td>{row.elapsed_seconds.toFixed(1)} s</td></tr>)}</tbody>
      </table></div>:<Empty text="No production sessions match this view."/>}
    </Panel>
    {run&&<><Stats run={run}/><Panel title="Session results"><div className="button-row">
      <button className="secondary" onClick={()=>void save('summary')}>Export session CSV</button>
      <button className="secondary" onClick={()=>void save('results')}>Export inspections CSV</button>
      <Link className="secondary" to={'/production?session='+run.id}>Open conveyor view</Link>
    </div><Records rows={[...(run.items??[])].reverse()}/></Panel></>}
  </>
}


