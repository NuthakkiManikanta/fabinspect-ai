import { browserEvidence } from './browser-evidence'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { readFile, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import type { Batch, Inspection } from '../src/types'

type Expected = {sample_id:string; binary_label:string; observed_caption:string; supported_type:string|null} & Pick<Inspection,'decision'|'defect_type'|'classification_status'>
const evidence=browserEvidence
const fixture=process.env.P8_TEST_ROOT!
const project=resolve('..')

async function go(page:Page, label:string) {
  await page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('link',{name:label,exact:true}).click()
}
function image(row:Expected) {
  if(row.supported_type){
    const demo=resolve(project,'DEMO_IMAGES','DEFECTIVE',row.supported_type.replaceAll(' ','_'),row.sample_id+'.jpg')
    if(existsSync(demo))return demo
  }
  return resolve(project,'dataset/raw/LangFabric/LangFabric',row.binary_label==='normal'?'normal':'defect',row.sample_id+'.jpg')
}
async function login(page:Page,user='phase8-admin') {
  await page.getByLabel('Username').fill(user)
  await page.getByLabel('Password',{exact:true}).fill(process.env.P8_TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Inspection dashboard'})).toBeVisible()
}
async function upload(page:Page,path:string) {
  const field=page.getByLabel('Fabric file')
  await expect(field).toBeEnabled()
  await field.setInputFiles(path)
  const network=page.waitForResponse(response=>response.url().endsWith('/api/v1/inspections')&&response.request().method()==='POST')
  await page.getByRole('button',{name:'Inspect Fabric',exact:true}).click()
  const response=await network
  expect(response.status()).toBe(201)
  const row=await response.json() as Inspection
  await expect(page.locator('.result-head').getByText(row.decision,{exact:true})).toBeVisible()
  return row
}
async function shot(page:Page,name:string) {
  await page.screenshot({path:join(evidence,'phase10-'+name+'.png'),fullPage:true})
}

test('Phase 10 complete inspection, failures, persisted history and restart',async({page})=>{
  // Browser uses the development evaluation only to choose fixtures and compare observed results.
  test.setTimeout(180000)
  const evaluation=JSON.parse(await readFile(resolve('../results/evidence/phase10-evaluation.json'),'utf8')) as {predictions:Expected[]}
  const rows=evaluation.predictions
  const classNames=[...new Set(rows.flatMap(row=>row.supported_type?[row.supported_type]:[]))]
  expect(classNames).toHaveLength(8)
  const normal=rows.find(row=>row.binary_label==='normal'&&row.decision==='PASS')!
  const reject=rows.find(row=>row.supported_type&&row.decision==='REJECT'&&row.classification_status==='CLASSIFIED')!
  const unknown=rows.find(row=>row.binary_label==='defective'&&!row.supported_type&&row.classification_status==='UNKNOWN')!
  const unsupportedAssigned=rows.find(row=>row.binary_label==='defective'&&!row.supported_type&&row.classification_status==='CLASSIFIED')!
  const line=rows.find(row=>row.observed_caption==='line'&&row.decision==='REJECT')!
  const missed=rows.find(row=>row.supported_type&&row.decision==='PASS')
  await page.goto('/inspect')
  await expect(page).toHaveURL(/\/login$/)
  await login(page)
  await go(page,'Fabric Inspection')
  await expect(page.getByRole('heading',{name:'Complete Fabric Inspection'})).toBeVisible()
  await shot(page,'upload')
  const outcomes=[]
  const inspectPosts:string[]=[]
  page.on('request',request=>{
    if(request.method()==='POST'&&request.url().includes('/api/v1/inspections'))inspectPosts.push(request.url())
  })
  for(const sample of [normal,...classNames.map(name=>rows.find(row=>row.supported_type===name)!),reject,unknown,unsupportedAssigned,line,...(missed?[missed]:[])]){
    const before=inspectPosts.length
    const result=await upload(page,image(sample))
    expect(inspectPosts.length-before).toBe(1)
    expect(result.mode).toBe('complete')
    expect(result.decision).toBe(sample.decision)
    expect(result.classification_status).toBe(sample.classification_status)
    expect(result.defect_type??null).toBe(sample.defect_type??null)
    if(result.decision==='PASS'){
      expect(result.classification_model).toBeNull()
      expect(result.localisation_status).toBe('NOT_REQUIRED')
    } else {
      expect(result.localisation_status).toBe('AVAILABLE')
      const original=page.getByRole('img',{name:'Uploaded fabric preview'})
      await expect.poll(()=>original.evaluate((element:HTMLImageElement)=>element.naturalWidth)).toBeGreaterThan(0)
      const dimensions=await original.evaluate((element:HTMLImageElement)=>[element.naturalWidth,element.naturalHeight])
      for(const name of ['Anomaly heatmap','Heatmap overlay']){
        const img=page.getByRole('img',{name,exact:true})
        await expect.poll(()=>img.evaluate((element:HTMLImageElement)=>[element.naturalWidth,element.naturalHeight])).toEqual(dimensions)
      }
    }
    if(sample===normal)await shot(page,'pass')
    if(sample===reject)await shot(page,'reject')
    if(sample===unknown)await shot(page,'unknown')
    if(sample===reject){
      await page.getByRole('button',{name:'Fullscreen Heatmap overlay'}).click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await shot(page,'localisation-enlarged')
      await page.getByRole('button',{name:'Close image'}).click()
    }
    outcomes.push({sample:sample.sample_id,provisional_target:sample.supported_type,caption:sample.observed_caption,...result})
  }
  const hold=await upload(page,join(fixture,'corrupt.jpg'))
  expect(hold.decision).toBe('HOLD')
  await shot(page,'hold')
  const fault=join(fixture,'phase10-fault.txt')
  try{
    for(const stage of ['classification','localisation']){
      await writeFile(fault,stage)
      const result=await upload(page,image(reject))
      expect(result.decision).toBe('REJECT')
      expect(result.secondary_errors).toHaveLength(1)
      expect(stage==='classification'?result.classification_status:result.localisation_status).toBe('UNAVAILABLE')
      expect(stage==='classification'?result.localisation_status:result.classification_status).toBe(stage==='classification'?'AVAILABLE':'CLASSIFIED')
      outcomes.push({fault:stage,...result})
    }
  }finally{await writeFile(fault,'')}
  await page.getByLabel('Localisation model').selectOption('enhanced_patchcore')
  const enhanced=await upload(page,image(reject))
  expect(enhanced.localisation_model).toContain('Enhanced PatchCore')
  expect(enhanced.decision).toBe('REJECT')
  expect(enhanced.localisation_status).toBe('AVAILABLE')
  await go(page,'Batch Inspection')
  const files=page.getByLabel('Batch files')
  await expect(files).toBeEnabled()
  await files.setInputFiles([image(normal),image(reject),join(fixture,'corrupt.jpg')])
  const incoming=page.waitForResponse(response=>response.url().endsWith('/api/v1/inspections/batch')&&response.request().method()==='POST')
  await page.getByRole('button',{name:'Inspect batch'}).click()
  const batch=await (await incoming).json() as Batch
  expect(batch.counts).toEqual({PASS:1,REJECT:1,HOLD:1})
  expect(batch.manual_review).toBe(2)
  await expect(page.getByText('2 require manual review')).toBeVisible()
  await shot(page,'batch')
  await go(page,'Inspection History')
  await page.getByRole('combobox',{name:'Inspection mode',exact:true}).selectOption('complete')
  await page.getByLabel('Manual review').selectOption('true')
  await page.getByRole('button',{name:'Apply filters'}).click()
  await expect(page.getByRole('link',{name:'Open corrupt.jpg'}).first()).toBeVisible()
  const download=page.waitForEvent('download')
  await page.getByRole('button',{name:'Export CSV'}).click()
  const csv=await readFile((await (await download).path())!,'utf8')
  expect(csv).toContain('classification_status')
  expect(csv).toContain(batch.items[1].id)
  expect(csv).not.toContain(batch.items[0].id)
  await writeFile(join(evidence,'phase10-browser-filtered.csv'),csv)
  await shot(page,'history')
  await go(page,'Dashboard')
  await expect(page.getByRole('heading',{name:'Defect type predictions'})).toBeVisible()
  await expect(page.getByRole('img',{name:'Count of recorded provisional defect types'})).toBeVisible()
  await shot(page,'dashboard')
  await page.setViewportSize({width:390,height:900})
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(0)
  await page.getByRole('button',{name:'Toggle navigation'}).click()
  await go(page,'Fabric Inspection')
  await shot(page,'mobile')
  await page.setViewportSize({width:1440,height:1000})

  // Restart only the isolated test backend, preserving its database and session.
  const original=Number(await readFile(join(fixture,'api.pid'),'utf8'))
  process.kill(original)
  await expect.poll(async()=> (await page.request.get('/ready')).status()).not.toBe(200)
  const restarted=spawn(resolve(project,'.venv/Scripts/python.exe'),['-B','-m','scripts.phase8_test_server'],
    {cwd:project,env:{...process.env,FABINSPECT_RUNTIME:fixture,FABINSPECT_TEST_RESTART:'1'},stdio:'ignore',windowsHide:true})
  try {
    await expect.poll(async()=> (await page.request.get('/ready')).status(),{timeout:35000}).toBe(200)
    await go(page,'Inspection History')
    await expect(page.getByRole('link',{name:'Open '+reject.sample_id+'.jpg'}).first()).toBeVisible()
    await page.getByRole('link',{name:'Open '+reject.sample_id+'.jpg'}).first().click()
    await expect(page.getByRole('heading',{name:'Inspection Details'})).toBeVisible()
    await expect(page.getByRole('img',{name:'Heatmap overlay',exact:true})).toBeVisible()
    await go(page,'User Management')
    await page.getByLabel('Username').fill('phase10-viewer')
    await page.getByLabel('Password',{exact:true}).fill(process.env.P8_TEST_PASSWORD!)
    await page.getByRole('button',{name:'Create account'}).click()
    await expect(page.getByText('Created account phase10-viewer')).toBeVisible()
    await page.getByRole('button',{name:'Sign out'}).click()
    await expect(page).toHaveURL(/\/login$/)
    await login(page,'phase10-viewer')
    await expect(page.getByRole('link',{name:'Fabric Inspection',exact:true})).toHaveCount(0)
    await page.evaluate(()=>{history.pushState({},'','/inspect');window.dispatchEvent(new PopStateEvent('popstate'))})
    await expect(page.getByRole('heading',{name:'Access restricted'})).toBeVisible()
    await writeFile(join(evidence,'phase10-browser-results.json'),JSON.stringify({outcomes,batch,enhanced,hold,backendRestart:true,roleGuard:true},null,2))
  }finally {
    const pid=Number(await readFile(join(fixture,'api.pid'),'utf8'))
    if(pid!==original){try{process.kill(pid)}catch{ /* Test API already stopped. */ }}
    restarted.kill()
  }
})



