import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertCircle, ArrowUpRight, Box, CircleHelp, Layers3, LoaderCircle, ScanLine } from 'lucide-react'
import { Link } from 'react-router-dom'
import { download } from './api'
import { errorMessage, useAuth } from './state'
import type { Inspection, Model, Verdict } from './types'

export const sec=(value:number|null|undefined)=>value==null?'Unavailable':(value*1000).toFixed(1)+' ms'
export const num=(value:number|null|undefined,digits=3)=>value==null?'Unavailable':value.toFixed(digits)
export const pct=(value:number|null|undefined)=>value==null?'Unavailable':(value*100).toFixed(1)+'%'
const modelNames:Record<string,string>={cnn:'Custom CNN',resnet18:'ResNet18',patchcore:'PatchCore',padim:'PaDiM',enhanced_patchcore:'Enhanced PatchCore'}
export const dateTime=(value:string)=>new Date(value).toLocaleString()
export function Brand() { return <span className="brand"><span className="brand-icon"><ScanLine size={23}/></span><span>FabInspect <b>AI</b></span></span> }
export function PageTitle({title,description,children}:{title:string;description?:string;children?:ReactNode}) {
  return <div className="page-heading"><div><h1>{title}</h1>{description&&<p>{description}</p>}</div>{children}</div>
}
export function Panel({title,sub,children}:{title:string;sub?:string;children:ReactNode}) {
  return <section className="panel"><h2>{title}</h2>{sub&&<p className="muted section-note">{sub}</p>}{children}</section>
}
export function ErrorNotice({message}:{message:string}) { return <div role="alert" className="alert"><AlertCircle size={19}/><span>{message}</span></div> }
export function Loading() { return <p role="status" className="loading"><LoaderCircle size={18}/> Loading data</p> }
export function Empty({text,icon='box'}:{text:string;icon?:'box'|'help'}) { const Icon=icon==='box'?Box:CircleHelp; return <div className="empty"><Icon size={27}/><p>{text}</p></div> }
export function Decision({value}:{value:Verdict}) { return <span className={'decision '+value.toLowerCase()}><span aria-hidden className="decision-dot"/>{value}</span> }
export function ModelSelect({models,value,onChange}:{models:Model[];value:string;onChange:(s:string)=>void}) {
  return <label>Inspection model<select value={value} onChange={event=>onChange(event.target.value)}><option value="">Select a model</option>{models.map(model=><option key={model.id} value={model.id} disabled={!model.available}>{model.name}{model.id==='enhanced_patchcore'?' (research)':''}{model.available?'':' (unavailable)'}</option>)}</select></label>
}
export function fabricCondition(row:Inspection) {
  return row.predicted_class==='normal'?'Normal Fabric':row.predicted_class==='defective'?'Defective Fabric':'Not Available'
}
export function defectType(row:Inspection) {
  if(row.defect_type)return row.defect_type
  if(row.classification_status==='NOT_APPLICABLE')return 'Not Applicable'
  if(row.classification_status==='UNKNOWN')return 'Unknown defect type — Manual review required.'
  return 'Not Available'
}
export function reviewLabel(value:boolean|null|undefined) {
  return value==null?'Not Available':value?'Required':'Not required'
}
export function Result({value,model}:{value:Inspection;model?:Model}) {
  return <Panel title="Inspection result"><div className="result-head" role="status"><Decision value={value.decision}/><strong>{value.mode==='complete'?fabricCondition(value):value.predicted_class??'Review required'}</strong></div>
    {value.error_message&&<ErrorNotice message={value.error_message}/>}
    <dl className="facts">
    <div><dt>Model</dt><dd>{model?.name??(modelNames[value.model]??value.model)}</dd></div>
    <div><dt>{value.score_type??'Decision score'}</dt><dd>{num(value.score,4)}</dd></div>
    <div><dt>Saved threshold</dt><dd>{num(value.threshold,4)}</dd></div>
    <div><dt>Model inference</dt><dd>{sec(value.inference_seconds)}</dd></div>
    <div><dt>Processing</dt><dd>{sec(value.processing_seconds)}</dd></div>
    <div><dt>Localisation</dt><dd>{value.localisation_status==='NOT_REQUIRED'?'Not Required':value.localisation_available?'Available':'Unavailable'}</dd></div>
    {value.defective_probability!=null&&<div><dt>Uncalibrated defect probability</dt><dd>{pct(value.defective_probability)}</dd></div>}
    {value.calibrated_defective_probability!=null&&<div><dt>Calibrated defect probability</dt><dd>{pct(value.calibrated_defective_probability)}</dd></div>}
    <div><dt>Inspection time</dt><dd>{dateTime(value.timestamp)}</dd></div>
    {value.mode==='complete'&&<>
      <div><dt>Predicted defect type</dt><dd>{defectType(value)}</dd></div>
      <div><dt>Classification status</dt><dd>{value.classification_status?.replaceAll('_',' ')??'Not Available'}</dd></div>
      {value.classification_score!=null&&<div><dt>{value.classification_score_type}</dt><dd>{num(value.classification_score,4)}</dd></div>}
      {value.classification_threshold!=null&&<div><dt>Type review threshold</dt><dd>{num(value.classification_threshold,4)}</dd></div>}
      <div><dt>Manual review</dt><dd>{reviewLabel(value.manual_review_required)}</dd></div>
      <div><dt>Detection duration</dt><dd>{sec(value.detection_seconds)}</dd></div>
      <div><dt>Type classification duration</dt><dd>{sec(value.classification_seconds)}</dd></div>
      <div><dt>Localisation duration</dt><dd>{sec(value.localisation_seconds)}</dd></div>
      <div><dt>Detection model</dt><dd>{value.detection_model}</dd></div>
      <div><dt>Type classifier</dt><dd>{value.classification_model??'Not Applicable'}</dd></div>
      <div><dt>Localisation model</dt><dd>{value.localisation_model??'Not Required'}</dd></div>
      <div className="full"><dt>Recommended action</dt><dd>{value.recommended_action}</dd></div>
      {value.experimental_classification&&<div className="full"><dt>Experimental defect typing</dt><dd>{value.annotation_provenance}</dd></div>}
      {value.secondary_errors?.map(message=><div className="full" key={message}><ErrorNotice message={message}/></div>)}
    </>}
    <div className="full"><dt>Inspection ID</dt><dd className="mono">{value.id}</dd></div>
    </dl></Panel>
}
export function Records({rows,compact=false}:{rows:Inspection[];compact?:boolean}) {
  if (!rows.length) return <Empty text="No inspections match this view."/>
  return <div className="table-wrap"><table><thead><tr><th>Fabric / ID</th><th>Decision</th><th>Model</th>{!compact&&<><th>Operator</th><th>Fabric condition</th><th>Defect type</th><th>Type status</th><th>Manual review</th><th>Mode</th><th>Processing</th><th>Localisation</th></>}<th>Inference</th><th>Timestamp</th><th><span className="sr-only">Open inspection</span></th></tr></thead>
    <tbody>{rows.map(row=><tr key={row.id}><td><strong>{row.filename}</strong><small className="mono">{row.id.slice(0,8)}</small></td><td><Decision value={row.decision}/></td><td>{row.model}</td>
      {!compact&&<><td>{row.operator??'—'}</td><td>{fabricCondition(row)}</td><td>{defectType(row)}</td><td>{row.classification_status?.replaceAll('_',' ')??'Not Available'}</td><td>{reviewLabel(row.manual_review_required)}</td><td>{row.mode==='complete'?'Complete':'Individual'}</td><td>{sec(row.processing_seconds)}</td><td>{row.localisation_available?'Available':'—'}</td></>}
      <td>{sec(row.inference_seconds)}</td><td>{dateTime(row.timestamp)}</td><td><Link className="table-link" to={'/history/'+row.id} aria-label={'Open '+row.filename}><ArrowUpRight size={17}/></Link></td></tr>)}</tbody>
  </table></div>
}
export function useObjectUrl(blob:Blob|null) {
  const [state,setState]=useState<{blob:Blob;url:string}|null>(null)
  useEffect(()=>{if(!blob) return; const url=URL.createObjectURL(blob);setState({blob,url});return ()=>URL.revokeObjectURL(url)},[blob])
  return state?.blob===blob?state?.url??null:null
}
export function ProtectedImage({path,title}:{path:string|null;title:string}) {
  const {api}=useAuth()
  const [state,setState]=useState<{path:string;blob?:Blob;error?:boolean}|null>(null)
  useEffect(()=>{
    if(!path)return
    const controller=new AbortController()
    api.blob(path,controller.signal).then(blob=>{if(!controller.signal.aborted)setState({path,blob})})
      .catch(()=>{if(!controller.signal.aborted)setState({path,error:true})})
    return ()=>controller.abort()
  },[api,path])
  const current=state?.path===path?state:null
  const url=useObjectUrl(current?.blob??null)
  if(!path||current?.error)return <Empty text={title+' unavailable or expired.'}/>
  return url?<figure><img className="chart-image" src={url} alt={title}/><figcaption>{title}</figcaption></figure>:<Loading/>
}
export function Artifacts({result,input}:{result:Inspection;input?:string|null}) {
  const {api}=useAuth()
  const [blobs,setBlobs]=useState<{id:string;original?:Blob;heatmap?:Blob;overlay?:Blob;errors:string[]}>()
  const [error,setError]=useState('')
  const [zoom,setZoom]=useState(1)
  const [opacity,setOpacity]=useState(.65)
  const [full,setFull]=useState<{url:string;alt:string}|null>(null)
  useEffect(()=>{
    const controller=new AbortController()
    const kinds=['original','heatmap','overlay'] as const
    Promise.all(kinds.map(async kind=>{
      const path=result[kind]
      if(!path)return [kind,null,false] as const
      try{return [kind,await api.blob(path,controller.signal),false] as const}
      catch{return [kind,null,true] as const}
    })).then(entries=>{
      if(controller.signal.aborted)return
      const next:{id:string;original?:Blob;heatmap?:Blob;overlay?:Blob;errors:string[]}={id:result.id,errors:[]}
      for(const [kind,blob,failed] of entries){if(blob)next[kind]=blob;if(failed)next.errors.push(kind)}
      setBlobs(next)
    })
    return ()=>controller.abort()
  },[api,result])
  const current=blobs?.id===result.id?blobs:undefined
  const original=useObjectUrl(current?.original??null)
  const heatmap=useObjectUrl(current?.heatmap??null)
  const overlay=useObjectUrl(current?.overlay??null)
  const photo=original??input??null
  const layer=result.mode!=='complete'&&photo&&heatmap
  const displayedOverlay=layer?heatmap:overlay
  async function save(path:string,name:string){try{download(await api.blob(path),name);setError('')}catch(caught){setError(errorMessage(caught))}}
  if(!result.localisation_available&&!result.original)return <Empty text="No localisation artifacts are available for this inspection."/>
  return <Panel title="Exploratory localisation" sub="Anomaly responses and candidate regions. RGB mask interpretation is unresolved.">
    {error&&<ErrorNotice message={error}/>}
    {!current&&<Loading/>}
    {current?.errors.length?<ErrorNotice message={'Unavailable or expired: '+current.errors.join(', ')}/>:null}
    <div className="image-controls"><label>Zoom <input type="range" min="1" max="2.5" step=".1" value={zoom} onChange={e=>setZoom(+e.target.value)}/></label>
    {layer&&<label>Overlay opacity <input type="range" min="0" max="1" step=".05" value={opacity} onChange={e=>setOpacity(+e.target.value)}/></label>}</div>
    <div className="artifact-grid">
    {([[photo,'Original fabric'],[heatmap,'Anomaly heatmap'],[displayedOverlay,'Heatmap overlay']] as const).map(([url,label],index)=><figure key={label}>
      {url?<button className="artifact-figure" type="button" aria-label={'Fullscreen '+label} onClick={()=>setFull({url:index===2?(overlay??url):url,alt:label})}>
        <span style={{transform:'scale('+zoom+')'}}>{index===2&&layer&&<img className="layer-base" src={photo} alt=""/>}
        <img src={url} alt={label} className={index===2&&layer?'layer-top':''} style={index===2&&layer?{opacity}:undefined}/></span></button>:<Empty text={label+' unavailable.'}/>}
      <figcaption>{label}</figcaption></figure>)}</div>
    <div className="button-row">{(['original','heatmap','overlay','raw_map'] as const).map(kind=>result[kind]&&<button key={kind} type="button" className="secondary" onClick={()=>void save(result[kind]!,kind+(kind==='raw_map'?'.npy':'.png'))}>Download {kind.replace('_',' ')}</button>)}</div>
    {result.regions.length>0&&<details><summary><Layers3 size={16}/> {result.regions.length} candidate regions</summary><ul>{result.regions.map((r,i)=><li key={i}>Box {r.xyxy.join(', ')} · {r.pixels} pixels</li>)}</ul></details>}
    {full&&<dialog ref={node=>{if(node&&!node.open)node.showModal()}} onClose={()=>setFull(null)} aria-label={full.alt}><button className="secondary" autoFocus onClick={()=>setFull(null)}>Close image</button><img src={full.url} alt={full.alt}/></dialog>}
  </Panel>
}


