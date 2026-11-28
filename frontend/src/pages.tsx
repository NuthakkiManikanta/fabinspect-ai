import { Activity, Clock3, Files, ShieldCheck, ScanLine } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, Line, LineChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis, Tooltip } from 'recharts'
import { useAuth, useResource } from './state'
import { Decision, Empty, ErrorNotice, Loading, PageTitle, Panel, ProtectedImage, Records, num, pct, sec } from './ui'
import type { Latency, Model, Research, Summary, System } from './types'

export function Dashboard(){
  const {user}=useAuth()
  const {data,error}=useResource<Summary>('/api/v1/analytics/summary',30000)
  const latency=useResource<Latency>('/api/v1/analytics/latency',30000)
  const models=useResource<Model[]>('/api/v1/models',60000)
  const usage=useResource<Record<string,number>>('/api/v1/analytics/models',30000)
  const ready=useResource<{status:string}>('/ready',30000)
  const tiles=[
    {label:'Total inspections',value:data?.total,icon:Files},
    {label:'Today (UTC)',value:data?.today_inspections,icon:Activity},
    {label:'Rejection rate',value:data?pct(data.rejection_rate):null,icon:ShieldCheck},
    {label:'Mean inspection duration',value:data?sec(data.average_processing_seconds):null,icon:Clock3},
  ]
  return <><PageTitle title="Inspection dashboard" description="Monitor fabric quality and review recent inspections.">
    {user?.role!=='VIEWER'&&<Link className="primary" to="/inspect"><ScanLine size={18}/> New inspection</Link>}</PageTitle>
    {(error||latency.error||models.error)&&<ErrorNotice message={error||latency.error||models.error||"Request failed."}/>}
    <div className="metric-grid">{tiles.map(({label,value,icon:Icon})=><div className="metric" key={label}><span><Icon size={19}/></span><p>{label}</p><strong>{value??'—'}</strong></div>)}</div>
    <div className="dashboard-grid"><Panel title="Inspection volume" sub="Daily totals in UTC">
      {data&&Object.keys(data.utc_day_counts).length?<div className="chart" role="img" aria-label="Daily inspection totals"><ResponsiveContainer width="100%" height={220}><BarChart data={Object.entries(data.utc_day_counts).sort().map(([day,count])=>({day,count}))}><CartesianGrid vertical={false} stroke="var(--border)"/><XAxis dataKey="day" tick={{fill:'var(--muted)',fontSize:12}}/><YAxis allowDecimals={false} tick={{fill:'var(--muted)',fontSize:12}}/><Tooltip/><Bar dataKey="count" name="Inspections" fill="#2563eb" radius={[4,4,0,0]}/></BarChart></ResponsiveContainer></div>:<Empty text="Daily totals appear after the first inspection."/>}
    </Panel><Panel title="Fabric condition and decisions">{data&&data.total>0&&<div className="decision-chart" role="img" aria-label={`PASS ${data.decisions.PASS}, REJECT ${data.decisions.REJECT}, HOLD ${data.decisions.HOLD}`}>{(['PASS','REJECT','HOLD'] as const).map(key=><span key={key} className={key.toLowerCase()} style={{flexGrow:data.decisions[key]}}/>)}</div>}<div className="breakdown">{(['PASS','REJECT','HOLD'] as const).map(decision=><div key={decision}><span><Decision value={decision}/> {decision==="PASS"?"Normal":decision==="REJECT"?"Defective":"Held"}</span><strong>{data?.decisions[decision]??'—'}</strong></div>)}</div><p className="muted">{models.data?.filter(m=>m.available).length??'—'} models ready · API {ready.error?'unavailable':ready.data?.status??'checking'}</p><p className="muted">Inference p95: {sec(latency.data?.p95_seconds)}</p></Panel></div>
    <div className="dashboard-grid"><Panel title="Model usage">
      {usage.error?<ErrorNotice message={usage.error}/>:usage.data&&Object.keys(usage.data).length?<div className="chart" role="img" aria-label="Inspection count by model"><ResponsiveContainer width="100%" height={220}><BarChart data={Object.entries(usage.data).map(([id,count])=>({model:models.data?.find(m=>m.id===id)?.name??id,count}))} layout="vertical" margin={{right:10}}><XAxis type="number" allowDecimals={false} tick={{fill:'var(--muted)'}}/><YAxis type="category" dataKey="model" width={125} tick={{fill:'var(--muted)',fontSize:12}}/><Tooltip/><Bar dataKey="count" name="Inspections" fill="#2563eb"/></BarChart></ResponsiveContainer></div>:<Empty text="Model usage appears after inspections."/>}
    </Panel><Panel title="Inference latency" sub="Daily mean on the local server">
      {data&&Object.keys(data.utc_day_mean_inference_seconds).length?<div className="chart" role="img" aria-label="Daily mean inference latency in milliseconds"><ResponsiveContainer width="100%" height={220}><LineChart data={Object.entries(data.utc_day_mean_inference_seconds).sort().map(([day,value])=>({day,ms:Math.round(value*10000)/10}))}><XAxis dataKey="day" tick={{fill:'var(--muted)',fontSize:12}}/><YAxis tick={{fill:'var(--muted)',fontSize:12}}/><Tooltip/><Line dataKey="ms" name="Mean (ms)" stroke="#2563eb" strokeWidth={2}/></LineChart></ResponsiveContainer></div>:<Empty text="Latency trends appear after successful inspections."/>}
    </Panel></div>
    <Panel title="Defect type predictions" sub="Persisted operational predictions from complete inspections">
      <div className="batch-stats"><span>{data?.manual_review??'—'} require manual review</span><span>{data?.unknown_types??'—'} unknown types</span></div>
      {data?.defect_types&&Object.keys(data.defect_types).length>0?<div className="chart" role="img" aria-label="Count of recorded provisional defect types"><ResponsiveContainer width="100%" height={220}><BarChart data={Object.entries(data.defect_types).map(([type,count])=>({type,count}))} layout="vertical"><XAxis type="number" allowDecimals={false}/><YAxis type="category" dataKey="type" width={120}/><Tooltip/><Bar dataKey="count" fill="#2563eb"/></BarChart></ResponsiveContainer></div>:<Empty text="No defect types are recorded yet."/>}
    </Panel>
    <Panel title="Recent inspections">{data?<Records rows={data.recent} compact/>:!error&&<Loading/>}<Link className="text-link" to="/history">View inspection history</Link></Panel>
  </>
}

export function ModelsPage(){
  const models=useResource<Model[]>('/api/v1/models')
  const research=useResource<Research>('/api/v1/research')
  return <><PageTitle title="Model comparison" description="Compare the five model artifacts and their development evaluation."/>
    {(models.error||research.error)&&<ErrorNotice message={models.error||research.error||"Request failed."}/>}
    {!models.data&&!models.error&&<Loading/>}
    <div className="model-grid">{models.data?.map(model=><Panel key={model.id} title={model.name} sub={model.evidence_set}>
      <dl className="facts"><div><dt>Status</dt><dd>{model.available?'Ready':'Unavailable'}</dd></div><div><dt>Threshold</dt><dd>{num(model.threshold,4)}</dd></div>
      <div><dt>Score type</dt><dd>{model.score_type}</dd></div><div><dt>Version</dt><dd>{model.model_version}</dd></div>
      <div><dt>Localisation</dt><dd>{model.localisation?'Available':'Unavailable'}</dd></div><div><dt>Calibration</dt><dd>{model.calibrated?'Available':'Unavailable'}</dd></div></dl><p className="muted">{model.limitations}</p></Panel>)}</div>
    {research.data&&<Panel title="Development evaluation" sub="Reported metrics describe the development comparison. Independent acceptance evidence remains sealed."><div className="table-wrap"><table><thead><tr><th>Model</th><th>AUROC (95% CI)</th><th>AP</th><th>F1</th><th>Model p95</th><th>HTTP p95</th><th>Artifact MB</th><th>Train / fit</th></tr></thead><tbody>{Object.entries(research.data.models).map(([name,row])=><tr key={name}><th scope="row">{models.data?.find(m=>m.id===name)?.name??name}</th><td>{num(row.metrics.auroc)} ({row.auroc_interval.map(value=>num(value)).join(' to ')})</td><td>{num(row.metrics.average_precision??row.metrics.ap)}</td><td>{num(row.metrics.f1)}</td><td>{num(row.model_p95_ms,1)} ms</td><td>{num(row.http_p95_ms,1)} ms</td><td>{num(row.artifact_bytes/1e6,1)}</td><td>{num(row.duration_seconds,1)} s · {row.duration_type}</td></tr>)}</tbody></table></div></Panel>}
    {research.data&&<Panel title="Measured CPU latency" sub="p95 of model inference and authenticated HTTP requests"><div className="chart" role="img" aria-label="p95 model and HTTP latency comparison"><ResponsiveContainer width="100%" height={220}><BarChart data={Object.entries(research.data.models).map(([id,row])=>({model:models.data?.find(m=>m.id===id)?.name??id,modelMs:row.model_p95_ms,httpMs:row.http_p95_ms}))}><XAxis dataKey="model" tick={{fill:'var(--muted)',fontSize:11}}/><YAxis unit=" ms" tick={{fill:'var(--muted)',fontSize:12}}/><Tooltip/><Bar dataKey="modelMs" name="Model p95 (ms)" fill="#2563eb"/><Bar dataKey="httpMs" name="HTTP p95 (ms)" fill="#4e948a"/></BarChart></ResponsiveContainer></div></Panel>}
    <div className="dashboard-grid">{[['roc','Development ROC'],['precision_recall','Development precision–recall'],['confusion','Baseline confusion matrices']].map(([key,title])=><Panel key={key} title={title}><ProtectedImage path={'/api/v1/research/figures/'+key} title={title}/></Panel>)}</div>
  </>
}
export function ResearchPage(){
  const {data,error}=useResource<Research>('/api/v1/research')
  return <><PageTitle title="Research & dataset" description="Development evidence, annotation limitations and Phase 6 results."/>
    {error&&<ErrorNotice message={error}/>} {!data&&!error&&<Loading/>}
    {data&&<><div className="dashboard-grid"><Panel title="Dataset provenance"><p>{data.provenance}</p><p><a className="text-link" href={data.provenance_url}>Dataset publication</a></p><p>{data.samples.toLocaleString()} images · {Object.entries(data.labels).map(([key,value])=>value+' '+key).join(' · ')}</p><p className="muted">Verified binary labels support classification. Multiclass labels and segmentation mask semantics remain unresolved.</p></Panel>
    <Panel title="Development partitions"><dl className="facts">{Object.entries(data.partitions).map(([name,row])=><div key={name}><dt>{name}</dt><dd>{row.total} images</dd></div>)}</dl><p>{Object.entries(data.textures).map(([name,total])=>name+' '+total).join(' · ')}</p><p className="muted">Capture groups and duplicates informed partitioning. Independent acceptance evidence remains sealed.</p></Panel></div>
    <Panel title="Methods and research questions"><p>The custom CNN and ResNet18 learn binary image labels. PatchCore searches a normal-feature memory bank, and PaDiM estimates spatial feature distributions. Enhanced PatchCore combines multiscale feature embeddings and Gabor texture information.</p><p className="muted">Phase 6 tests whether texture and scale improve anomaly discrimination and tiny-defect response while controlling border false positives and laptop CPU latency.</p></Panel>
    <Panel title="Enhanced PatchCore" sub="Phase 6 exploratory research"><p>Selected variant: <strong>{data.selected_variant}</strong> · Development comparison: {data.development_count} images</p>
      <div className="table-wrap"><table><thead><tr><th>Model</th><th>Tiny defects detected</th><th>Normal border false positives</th></tr></thead><tbody>{Object.entries(data.models).map(([key,row])=><tr key={key}><th scope="row">{key}</th><td>{row.tiny.detected} / {row.tiny.count}</td><td>{data.border[key]?data.border[key].fp_border+' / '+data.border[key].count:'Unavailable'}</td></tr>)}</tbody></table></div>
      <dl className="facts">{Object.entries(data.ablations).map(([key,score])=><div key={key}><dt>{key} AUROC</dt><dd>{num(score)}</dd></div>)}</dl></Panel>
      <Panel title="Research targets"><div className="table-wrap"><table><thead><tr><th>Target</th><th>Observed status</th><th>Evidence</th></tr></thead><tbody>{data.kpis.map(row=><tr key={row.KPI}><th scope="row">{row.KPI}</th><td>{row.Status}</td><td>{row.Evidence}</td></tr>)}</tbody></table></div></Panel>
      <div className="dashboard-grid">{[['ablation','Ablation results'],['tiny','Tiny-defect diagnostic'],['border','Border false positives'],['localisation','Exploratory localisation']].map(([key,title])=><Panel key={key} title={title}><ProtectedImage path={'/api/v1/research/figures/'+key} title={title}/></Panel>)}</div>
    </>}
  </>
}
export function SystemPage(){
  const {data,error,refresh}=useResource<System>('/api/v1/system/status',15000)
  const health=useResource<{status:string}>('/health',30000)
  const ready=useResource<{status:string}>('/ready',30000)
  const latency=useResource<Latency>('/api/v1/analytics/latency',30000)
  return <><PageTitle title="System monitoring" description="Local backend status and model readiness."><button className="secondary" onClick={refresh}>Refresh status</button></PageTitle>
    {error&&<ErrorNotice message={error}/>} {!data&&!error&&<Loading/>}
    {data&&<><Panel title="Backend status"><dl className="facts"><div><dt>Liveness</dt><dd>{health.error?'Unavailable':health.data?.status??'Checking'}</dd></div><div><dt>Readiness</dt><dd>{ready.error?'Unavailable':ready.data?.status??'Checking'}</dd></div><div><dt>Inference p95</dt><dd>{sec(latency.data?.p95_seconds)}</dd></div><div><dt>HTTP request latency</dt><dd>Historical p95 is shown in Model Comparison</dd></div><div><dt>Database</dt><dd>{data.database}</dd></div><div><dt>Device</dt><dd>{data.device}</dd></div><div><dt>Uptime</dt><dd>{num(data.uptime_seconds,0)} s</dd></div><div><dt>Python</dt><dd>{data.python}</dd></div><div><dt>CPU usage</dt><dd>{num(data.cpu_percent,1)}%</dd></div><div><dt>Memory usage</dt><dd>{num(data.memory_percent,1)}%</dd></div><div><dt>Working set</dt><dd>{num(data.working_set_bytes/1e6,1)} MB</dd></div><div><dt>Warnings in last hour</dt><dd>{data.warnings_last_hour}</dd></div></dl></Panel>
    <Panel title="Inspection counters"><div className="breakdown">{Object.entries(data.inspection_counts).map(([status,count])=><div key={status}><span>{status}</span><strong>{count}</strong></div>)}</div></Panel>
    <Panel title="Model readiness"><div className="table-wrap"><table><thead><tr><th>Model</th><th>Status</th><th>Version</th><th>Artifact SHA-256</th></tr></thead><tbody>{data.models.map(model=><tr key={model.id}><th scope="row">{model.name}</th><td>{model.available?'Ready':'Unavailable'}</td><td>{model.model_version}</td><td className="mono">{model.artifact_sha256??'Unavailable'}</td></tr>)}</tbody></table></div></Panel></>}
  </>
}





