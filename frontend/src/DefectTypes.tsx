import { useState } from 'react'
import { useAuth, useResource, errorMessage } from './state'
import { Empty, ErrorNotice, Loading, PageTitle, Panel, num, sec, useObjectUrl } from './ui'
import { validFile } from './workflows'
import type { Limits } from './types'

type Metadata = {name:string; version:string; classes:string[]; available:boolean}
type Classification = {
  category:string|null; status:'CLASSIFIED'|'UNKNOWN'|'INVALID_IMAGE'; score:number|null
  score_type:string; threshold:number|null; message:string|null; model:string; version:string
  inference_seconds:number
}

export function DefectTypeResult({result}:{result:Classification}){
  return <Panel title="Classification result">
    <p role="status"><strong>{result.category??result.message}</strong></p>
    <dl className="facts">
      <div><dt>Status</dt><dd>{result.status}</dd></div>
      <div><dt>{result.score_type}</dt><dd>{num(result.score,4)}</dd></div>
      <div><dt>Review threshold</dt><dd>{num(result.threshold,4)}</dd></div>
      <div><dt>Inference</dt><dd>{sec(result.inference_seconds)}</dd></div>
      <div><dt>Model</dt><dd>{result.model}</dd></div>
      <div><dt>Version</dt><dd>{result.version}</dd></div>
    </dl>
  </Panel>
}

export function DefectTypesPage(){
  const {api}=useAuth()
  const model=useResource<Metadata>('/api/v1/defect-types')
  const limits=useResource<Limits>('/api/v1/limits')
  const [file,setFile]=useState<File|null>(null)
  const [result,setResult]=useState<Classification|null>(null)
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const preview=useObjectUrl(file)
  async function submit(){
    if(!file||busy)return
    setError('');setResult(null);setBusy(true)
    try{
      const data=new FormData()
      data.set('image',file)
      setResult(await api.post<Classification>('/api/v1/defect-types',data))
    }catch(caught){setError(errorMessage(caught))}finally{setBusy(false)}
  }
  return <><PageTitle title="Defect Type Classification" description="Experimental predictions based on provisional LangFabric annotations."/>
    <Panel title="Classify a defective fabric image">
      <p>Use an image already known to contain a defect. This standalone classifier does not make PASS or REJECT decisions.</p>
      {(error||model.error||limits.error)&&<ErrorNotice message={error||model.error||limits.error||'Request failed.'}/>}
      {!model.data&&!model.error&&<Loading/>}
      {model.data&&!model.data.available&&<Empty text="The experimental checkpoint is unavailable."/>}
      <form className="stack" onSubmit={event=>{event.preventDefault();void submit()}}>
        <label>Defective fabric image<input type="file" accept=".jpg,.jpeg,.png" disabled={busy||!limits.data||!model.data?.available}
          onChange={event=>{
            setResult(null)
            const next=event.target.files?.[0]
            const invalid=next?validFile(next,limits.data?.upload_bytes??0):''
            setError(invalid);setFile(invalid?null:next??null)
            if(invalid)event.target.value=''
          }}/></label>
        {preview&&<img className="preview" src={preview} alt="Uploaded defective fabric"/>}
        <div><button className="primary" disabled={busy||!file||!model.data?.available}>{busy?'Classifying…':'Classify defect'}</button></div>
      </form>
    </Panel>
    {result&&<DefectTypeResult result={result}/>}
    {model.data&&<Panel title="Supported defect categories"><ul>{model.data.classes.map(category=><li key={category}>{category}</li>)}</ul></Panel>}
  </>
}
