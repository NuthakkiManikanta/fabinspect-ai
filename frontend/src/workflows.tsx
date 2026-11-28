import { useRef, useState } from 'react'
import type { ChangeEvent, FormEvent, ReactNode } from 'react'
import { ChevronLeft, ChevronRight, Download, FileImage, RotateCcw, ScanLine, UploadCloud } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { download } from './api'
import { errorMessage, useAuth, usePreference, useResource } from './state'
import { Artifacts, Empty, ErrorNotice, Loading, ModelSelect, PageTitle, Panel, Records, Result, sec, useObjectUrl } from './ui'
import type { Batch, Inspection, Limits, Model } from './types'

const accepted=['image/jpeg','image/png']
export function validFile(file:File, limit:number) {
  if(!/\.(jpg|jpeg|png)$/i.test(file.name)||(file.type&&!accepted.includes(file.type)))return 'Choose a JPEG or PNG file.'
  if(!file.size)return 'Empty image.'
  if(file.size>limit)return 'Image exceeds the configured upload limit.'
  return ''
}
export function historyQuery(filters:Record<string,string>,page:number,size:number) {
  const query=new URLSearchParams(Object.entries(filters).filter(([,value])=>value))
  return new URLSearchParams({...Object.fromEntries(query),offset:String(page*size),limit:String(size)}).toString()
}
function Dropzone({onFiles,multiple=false,disabled=false}:{onFiles:(files:File[])=>void;multiple?:boolean;disabled?:boolean}) {
  const input=useRef<HTMLInputElement>(null)
  const [drag,setDrag]=useState(false)
  function select(event:ChangeEvent<HTMLInputElement>){
    onFiles(Array.from(event.target.files??[]));event.target.value=''
  }
  return <div className={'drop'+(drag?' dragging':'')} onDragOver={event=>{event.preventDefault();if(!disabled)setDrag(true)}}
    onDragLeave={()=>setDrag(false)} onDrop={event=>{event.preventDefault();setDrag(false);if(!disabled)onFiles(Array.from(event.dataTransfer.files))}}>
    <span className="drop-icon"><UploadCloud size={26}/></span><strong>Drop fabric {multiple?'images':'image'} here</strong>
    <span className="muted">JPEG or PNG</span>
    <button className="secondary" type="button" disabled={disabled} onClick={()=>input.current?.click()}>Browse files</button>
    <input className="sr-only" aria-label={multiple?'Batch files':'Fabric file'} type="file" accept=".jpg,.jpeg,.png" disabled={disabled}
      multiple={multiple} tabIndex={-1} ref={input} onChange={select}/>
  </div>
}
function useInputs(localisation=false) {
  const models=useResource<Model[]>('/api/v1/models')
  const limits=useResource<Limits>('/api/v1/limits')
  const [preference]=usePreference('fabinspect.model','resnet18')
  const [requested,setModel]=useState('')
  const list=(models.data??[]).filter(model=>!localisation||model.localisation)
  const exists=(key:string)=>list.some(item=>item.id===key&&item.available)
  const selected=requested|| (exists(preference)?preference:list.find(item=>item.default&&item.available)?.id
    ??list.find(item=>item.available)?.id??'')
  const model=list.find(item=>item.id===selected&&item.available)
  return {models,limits,list,selected,model,setModel}
}
function FormStatus({busy,error,children}:{busy:boolean;error:string;children:ReactNode}) {
  return <>{error&&<ErrorNotice message={error}/>}<div className="button-row">{children}</div>
    {busy&&<p role="status" className="muted">Processing on the local server. Keep this page open.</p>}</>
}
function ModeSelect({mode,setMode,localiser,setLocaliser,models}:{mode:'complete'|'individual';setMode:(value:'complete'|'individual')=>void;localiser:string;setLocaliser:(value:string)=>void;models:Model[]}) {
  return <><label>Inspection mode<select value={mode} onChange={event=>setMode(event.target.value==='individual'?'individual':'complete')}><option value="complete">Complete Fabric Inspection (recommended)</option><option value="individual">Individual model</option></select></label>
  {mode==='complete'&&<label>Localisation model<select value={localiser} onChange={event=>setLocaliser(event.target.value)}><option value="patchcore">PatchCore</option><option value="enhanced_patchcore" disabled={!models.some(model=>model.id==='enhanced_patchcore'&&model.available)}>Enhanced PatchCore (research)</option></select></label>}</>
}

export function InspectionPage({localisation=false}:{localisation?:boolean}) {
  const {api}=useAuth()
  const {models,limits,list,selected,model,setModel}=useInputs(localisation)
  const [mode,setMode]=useState<'complete'|'individual'>(localisation?'individual':'complete')
  const [localiser,setLocaliser]=useState('patchcore')
  const [file,setFile]=useState<File|null>(null)
  const [dimensions,setDimensions]=useState('')
  const [results,setResults]=useState<Inspection[]>([])
  const [busy,setBusy]=useState(false)
  const lock=useRef(false)
  const [compare,setCompare]=useState(false)
  const [error,setError]=useState('')
  const url=useObjectUrl(file)
  const readyCompare=['patchcore','enhanced_patchcore'].every(key=>list.some(item=>item.id===key&&item.available))
  function reset(){setFile(null);setDimensions('');setResults([]);setError('')}
  function choose(files:File[]){
    reset()
    if(!files[0]||!limits.data)return
    const issue=validFile(files[0],limits.data.upload_bytes)
    if(issue){setError(issue);return}
    setFile(files[0])
  }
  async function submit(event:FormEvent){
    event.preventDefault();if(!file||(mode==="individual"&&!model)||lock.current)return
    lock.current=true;setBusy(true);setResults([]);setError('')
    try {
      if(mode==="complete"){setResults([await api.inspect(file,"resnet18",true,mode,localiser)]);return}
      const keys=localisation&&compare?['patchcore','enhanced_patchcore']:[model!.id]
      for (const key of keys) {
        const result=await api.inspect(file,key)
        setResults(previous=>[...previous,result])
      }
    }catch(caught){setError(errorMessage(caught))}
    finally{lock.current=false;setBusy(false)}
  }
  return <><PageTitle title={localisation?'Defect Localisation':mode==='complete'?'Complete Fabric Inspection':'Fabric Inspection'} description={localisation?'Inspect spatial anomaly responses on fabric. Pixel-level scoring is pending.':mode==='complete'?'One upload for detection, experimental defect typing and localisation.':'Upload a fabric image and run a trained model on the local CPU.'}/>
  <div className="inspection-grid"><Panel title="Fabric input">
    {(models.error||limits.error)&&<ErrorNotice message={models.error??limits.error??''}/>}
    <form onSubmit={event=>void submit(event)} className="stack">
      <Dropzone onFiles={choose} disabled={busy||!limits.data}/>
      {file&&<div className="file-note"><FileImage size={18}/><div><strong>{file.name}</strong><small>{(file.size/1024).toFixed(0)} KB{dimensions?' · '+dimensions:''}</small></div></div>}
      {url&&<img src={url} className="preview" alt="Uploaded fabric preview" onLoad={event=>setDimensions(event.currentTarget.naturalWidth+' × '+event.currentTarget.naturalHeight+' px')}/>}
      <fieldset disabled={busy}>{!localisation&&<ModeSelect mode={mode} setMode={next=>{setMode(next);setResults([])}} localiser={localiser} setLocaliser={setLocaliser} models={list}/>}{mode==="individual"&&<ModelSelect models={list} value={selected} onChange={setModel}/>}
      {mode==="individual"&&model&&<small className="muted">{model.limitations}</small>}
      {localisation&&<label className="check"><input type="checkbox" checked={compare} disabled={!readyCompare} onChange={event=>setCompare(event.target.checked)}/> Compare standard and Enhanced PatchCore</label>}</fieldset>
      {limits.data&&<small className="muted">Upload limit {(limits.data.upload_bytes/1048576).toFixed(0)} MB per image</small>}
      <FormStatus busy={busy} error={error}><button className="primary" disabled={!file||(mode==="individual"&&!model)||busy}><ScanLine size={18}/>{busy?'Inspecting…':'Inspect Fabric'}</button><button className="secondary" type="button" disabled={busy} onClick={reset}><RotateCcw size={17}/>Clear</button></FormStatus>
    </form></Panel>
    <div className="stack">{results.length?results.map(row=><Result key={row.id} value={row} model={list.find(item=>item.id===row.model)}/>)
      :<Panel title="Inspection result"><Empty text="The decision, model score and saved threshold will appear here."/></Panel>}</div>
  </div>
  {compare&&results.length>0&&<p className="muted">Standard and Enhanced PatchCore raw scores use different scales. These heatmaps do not establish comparative segmentation accuracy.</p>}
  <div className={results.length>1?'grid-two':''}>{results.filter(result=>result.localisation_available||result.original).map(row=><Artifacts key={row.id} result={row} input={url}/>)}</div>
  </>
}
export function BatchPage() {
  const {api}=useAuth()
  const {models,limits,list,selected,model,setModel}=useInputs()
  const [mode,setMode]=useState<'complete'|'individual'>('complete')
  const [localiser,setLocaliser]=useState('patchcore')
  const [files,setFiles]=useState<File[]>([])
  const [result,setResult]=useState<Batch|null>(null)
  const [filter,setFilter]=useState('')
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const lock=useRef(false)
  function choose(items:File[]){
    if(!limits.data)return
    setResult(null)
    const constraints=limits.data
    const valid=items.filter(file=>!validFile(file,constraints.upload_bytes))
    const limited=valid.slice(0,constraints.batch_limit)
    setFiles(limited)
    setError(limited.length!==items.length?'Some files were omitted because of type, size, or batch limits.':'')
  }
  async function submit(event:FormEvent){
    event.preventDefault()
    if((mode==="individual"&&!model)||!files.length||!limits.data||lock.current)return
    if(files.reduce((sum,file)=>sum+file.size,0)+files.length*1024>limits.data.request_bytes){setError('The combined files exceed the batch request limit.');return}
    lock.current=true;setBusy(true);setResult(null);setError('');setFilter('')
    try{setResult(await api.batch(files,model?.id??"resnet18",mode,localiser))}catch(caught){setError(errorMessage(caught))}
    finally{lock.current=false;setBusy(false)}
  }
  async function save(){if(!result)return;try{download(await api.blob('/api/v1/exports/batches/'+result.id+'.csv'),'inspection-batch.csv')}catch(caught){setError(errorMessage(caught))}}
  return <><PageTitle title="Batch Inspection" description="Process a set of images sequentially using complete inspection or an individual model."/>
    <Panel title="Configure batch"><form onSubmit={event=>void submit(event)} className="stack">
      {(models.error||limits.error)&&<ErrorNotice message={models.error??limits.error??''}/>}
      <Dropzone multiple onFiles={choose} disabled={busy||!limits.data}/>
      <small className="muted">{limits.data?'Up to '+limits.data.batch_limit+' images per batch':'Checking batch limits…'}</small>
      {files.length>0&&<ul className="file-list">{files.map((file,index)=><li key={index}><FileImage size={15}/>{file.name}<span>{(file.size/1024).toFixed(0)} KB</span></li>)}</ul>}
      <fieldset disabled={busy}><ModeSelect mode={mode} setMode={setMode} localiser={localiser} setLocaliser={setLocaliser} models={list}/>{mode==="individual"&&<ModelSelect models={list} value={selected} onChange={setModel}/>}</fieldset>
      <FormStatus busy={busy} error={error}><button className="primary" disabled={!files.length||(mode==="individual"&&!model)||busy}>Inspect batch</button></FormStatus>
    </form></Panel>
    {result&&<Panel title="Batch results" sub={result.id+' · '+sec(result.seconds)}>
      <div className="batch-stats"><span>{result.total} submitted</span><span>{result.successful} processed successfully</span><span>{result.counts.PASS} PASS</span><span>{result.counts.REJECT} REJECT</span><span>{result.counts.HOLD} HOLD</span></div>
      <div className="filters"><label>Result filter<select value={filter} onChange={event=>setFilter(event.target.value)}><option value="">All decisions</option><option>PASS</option><option>REJECT</option><option>HOLD</option></select></label><button className="secondary" type="button" onClick={()=>void save()}><Download size={17}/>Download batch CSV</button></div>
      <div className="batch-stats"><span>{result.unknown_types??0} unknown types</span><span>{result.manual_review??0} require manual review</span>{Object.entries(result.defect_types??{}).map(([type,count])=><span key={type}>{type} {count}</span>)}</div>
      <Records rows={result.items.filter(row=>!filter||row.decision===filter)}/>
    </Panel>}</>
}
const initialFilters={search:'',model:'',decision:'',mode:'',defect_type:'',classification_status:'',manual_review_required:'',since:'',until:'',order:'newest'}
export function HistoryPage() {
  const {api}=useAuth()
  const [draft,setDraft]=useState(initialFilters)
  const [filters,apply]=useState(initialFilters)
  const [page,setPage]=useState(0)
  const [error,setError]=useState('')
  const categories=useResource<{classes:string[]}>("/api/v1/defect-types")
  const pageSize=10
  const resource=useResource<Inspection[]>('/api/v1/inspections?'+historyQuery(filters,page,pageSize))
  const models=useResource<Model[]>('/api/v1/models')
  function update(name:keyof typeof draft,value:string){setDraft(current=>({...current,[name]:value}))}
  async function save(){try{download(await api.blob('/api/v1/exports/inspections.csv?'+new URLSearchParams(Object.entries(filters).filter(([,v])=>v)).toString()),'inspection-history.csv')}catch(caught){setError(errorMessage(caught))}}
  return <><PageTitle title="Inspection History" description="Review persisted inspections and export filtered records."><button className="secondary" onClick={()=>void save()}><Download size={17}/> Export CSV</button></PageTitle>
  {error&&<ErrorNotice message={error}/>}
  <Panel title="Search and filters"><form className="filters" onSubmit={event=>{event.preventDefault();apply(draft);setPage(0);resource.refresh()}}>
    <label>Filename or ID<input value={draft.search} onChange={e=>update('search',e.target.value)} maxLength={180} placeholder="Search records"/></label>
    <label>Model<select value={draft.model} onChange={e=>update('model',e.target.value)}><option value="">All models</option>{models.data?.map(model=><option key={model.id} value={model.id}>{model.name}</option>)}</select></label>
    <label>Decision<select value={draft.decision} onChange={e=>update('decision',e.target.value)}><option value="">All decisions</option><option>PASS</option><option>REJECT</option><option>HOLD</option></select></label>
    <label>Inspection mode<select value={draft.mode} onChange={e=>update('mode',e.target.value)}><option value="">All modes</option><option value="complete">Complete</option><option value="individual">Individual</option></select></label>
    <label>Defect category<select value={draft.defect_type} onChange={e=>update('defect_type',e.target.value)}><option value="">All categories</option>{categories.data?.classes.map(category=><option key={category}>{category}</option>)}</select></label>
    <label>Classification status<select value={draft.classification_status} onChange={e=>update('classification_status',e.target.value)}><option value="">All statuses</option>{['CLASSIFIED','UNKNOWN','UNAVAILABLE','NOT_APPLICABLE','NOT_RUN'].map(status=><option key={status} value={status}>{status.replaceAll('_',' ')}</option>)}</select></label>
    <label>Manual review<select value={draft.manual_review_required} onChange={e=>update('manual_review_required',e.target.value)}><option value="">All records</option><option value="true">Required</option><option value="false">Not required</option></select></label>
    <label>From (UTC)<input type="date" value={draft.since} onChange={e=>update('since',e.target.value)}/></label>
    <label>To (UTC)<input type="date" value={draft.until} onChange={e=>update('until',e.target.value)}/></label>
    <label>Sort<select value={draft.order} onChange={e=>update('order',e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
    <button className="primary">Apply filters</button>
  </form></Panel>
  <Panel title="Stored inspections">{resource.error?<ErrorNotice message={resource.error}/>:resource.data?<Records rows={resource.data}/>:<Loading/>}
    <div className="pagination"><button className="secondary" disabled={!page} onClick={()=>setPage(page-1)}><ChevronLeft size={16}/>Previous</button><span>Page {page+1}</span>
      <button className="secondary" disabled={(resource.data?.length??0)<pageSize} onClick={()=>setPage(page+1)}>Next<ChevronRight size={16}/></button></div>
  </Panel></>
}
export function InspectionDetail() {
  const id=useParams().id??''
  const resource=useResource<Inspection>('/api/v1/inspections/'+encodeURIComponent(id))
  return <><PageTitle title="Inspection Details"><Link className="secondary" to="/history"><ChevronLeft size={17}/> History</Link></PageTitle>
    {resource.error?<ErrorNotice message={resource.error}/>:resource.data?<><Result value={resource.data}/>{resource.data.mode!=="complete"&&<p className="muted">Defect type: Not Available for this individual inspection.</p>}<Artifacts result={resource.data}/></>:<Loading/>}</>
}



