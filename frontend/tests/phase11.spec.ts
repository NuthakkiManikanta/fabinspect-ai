import { browserEvidence } from './browser-evidence'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import { spawn } from 'node:child_process'
import { readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const output=browserEvidence
const demoFixture=process.env.P8_TEST_ROOT!
function nav(page:Page,label:string){
  return page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('link',{name:label,exact:true}).click()
}
async function login(page:Page,user='phase8-admin'){
  await page.getByLabel('Username').fill(user)
  await page.getByLabel('Password',{exact:true}).fill(process.env.P8_TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Inspection dashboard'})).toBeVisible()
}
function control(page:Page,name:string) {
  return page.getByRole('button',{name,exact:true}).click()
}
function state(page:Page,name:string,timeout=30000){
  return expect(page.locator('section').filter({has:page.getByRole('heading',{name:'Production controls',exact:true})})
    .getByRole('status')).toContainText(new RegExp('^'+name+' ·'),{timeout})
}
async function screen(page:Page,name:string){
  await page.screenshot({path:resolve(output,'phase11-'+name+'.png'),fullPage:true})
}

test('Phase 11 live conveyor, controls, persisted counters, exports and authorization',async({page})=>{
  test.setTimeout(240000)
  await page.goto('/production')
  await expect(page).toHaveURL(/\/login$/)
  await login(page)
  await nav(page,'Production Line')
  await expect(page.getByRole('heading',{name:'Virtual conveyor'})).toHaveCount(0)
  await page.getByLabel('Target inspections per minute').fill('30')
  await control(page,'Start New Session')
  await control(page,'Add validation demonstration')
  await expect(page.getByText('T1-D12-032.jpg').first()).toBeVisible()
  await control(page,'Start Production')
  await state(page,'RUNNING')
  await expect(page.getByRole('img',{name:'Cumulative processed'})).toBeVisible({timeout:75000})
  await screen(page,'running-conveyor')
  await control(page,'Pause Production')
  await state(page,'PAUSED')
  const processed=(await page.getByText('Processed',{exact:true}).locator('..').locator('dd').textContent())!
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
  await login(page)
  await nav(page,'Production Line')
  await state(page,'PAUSED')
  await expect(page.getByText('Processed',{exact:true}).locator('..').locator('dd')).toHaveText(processed)
  await control(page,'Resume Production')
  await state(page,'RUNNING')
  await control(page,'Stop Production')
  await state(page,'COMPLETED')
  await expect(page.getByText('Stopped by operator.')).toBeVisible()

  await page.getByLabel('Target inspections per minute').fill('120')
  await control(page,'Start New Session')
  await control(page,'Add validation demonstration')
  const files=page.getByLabel('Queue JPEG or PNG files')
  await expect(files).toBeEnabled()
  await files.setInputFiles([resolve(demoFixture,'corrupt.jpg'),resolve(demoFixture,'defective.png')])
  await expect(page.getByText('Input images',{exact:true}).locator('..').locator('dd')).toHaveText('12')
  await control(page,'Start Production')
  await state(page,'RUNNING')
  const final=page.waitForResponse(async response=>{
    if(!response.url().includes('/api/v1/production/')||!response.url().includes('?live=true')||!response.ok())return false
    return (await response.json()).status==='COMPLETED'
  },{timeout:90000})
  await state(page,'COMPLETED',90000)
  const run=await (await final).json()
  expect(run.processed).toBe(12)
  expect(run.counts.HOLD).toBe(1)
  expect(run.processed).toBe(run.items.length)
  expect(new Set(run.items.map((item:{id:string})=>item.id)).size).toBe(run.processed)
  expect(run.counts.PASS+run.counts.REJECT+run.counts.HOLD).toBe(12)
  expect(run.items.some((item:{defect_type?:string})=>item.defect_type==='Dirty')).toBeTruthy()
  await expect(page.getByRole('img',{name:'Heatmap overlay',exact:true})).toBeVisible()
  await screen(page,'completed')
  await nav(page,'Production History')
  await page.getByLabel('Status').selectOption('COMPLETED')
  await control(page,'View '+run.id.slice(0,8))
  const csv=page.waitForEvent('download')
  await control(page,'Export inspections CSV')
  const records=await readFile((await (await csv).path())!,'utf8')
  expect(records).toContain(run.items[0].id)
  expect(records).toContain('corrupt.jpg')
  const summary=page.waitForEvent('download')
  await control(page,'Export session CSV')
  expect(await readFile((await (await summary).path())!,'utf8')).toContain('actual_ipm')
  await writeFile(resolve(output,'phase11-browser-session.json'),JSON.stringify(run,null,2))
  await screen(page,'history')
  await page.setViewportSize({width:390,height:900})
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(0)
  await screen(page,'mobile')
  await page.setViewportSize({width:1440,height:1000})
  const swagger=await page.context().newPage()
  await swagger.goto('http://127.0.0.1:'+(process.env.P8_API_PORT??'8018')+'/docs')
  await expect(swagger.getByText('/api/v1/production',{exact:true}).first()).toBeVisible()
  await swagger.getByText('/api/v1/production',{exact:true}).first().scrollIntoViewIfNeeded()
  await screen(swagger,'swagger')
  await swagger.close()
  await nav(page,'User Management')
  await page.getByLabel('Username').fill('production-viewer')
  await page.getByLabel('Password',{exact:true}).fill(process.env.P8_TEST_PASSWORD!)
  await control(page,'Create account')
  await expect(page.getByText('Created account production-viewer')).toBeVisible()
  await control(page,'Sign out')
  await expect(page).toHaveURL(/\/login$/)
  await login(page,'production-viewer')
  await expect(page.getByRole('link',{name:'Production Line'})).toHaveCount(0)
  await page.evaluate(()=>{history.pushState({},'','/production');window.dispatchEvent(new PopStateEvent('popstate'))})
  await expect(page.getByRole('heading',{name:'Access restricted'})).toBeVisible()
})


test('Phase 11 process restart preserves linked results without resuming',async({page})=>{
  test.setTimeout(180000)
  await page.goto('/')
  await login(page)
  await nav(page,'Production Line')
  await page.getByLabel('Target inspections per minute').fill('1')
  await control(page,'Start New Session')
  await control(page,'Add validation demonstration')
  await control(page,'Start Production')
  await state(page,'RUNNING')
  await expect(page.getByText('Processed',{exact:true}).locator('..').locator('dd')).toHaveText('1',{timeout:75000})
  const session=new URL(page.url()).searchParams.get('session')!
  const original=Number(await readFile(resolve(demoFixture,'api.pid'),'utf8'))
  process.kill(original)
  await expect.poll(async()=> (await page.request.get('/ready')).status()).not.toBe(200)
  const project=resolve('..')
  const child=spawn(resolve(project,'.venv/Scripts/python.exe'),['-B','-m','scripts.phase8_test_server'],
    {cwd:project,env:{...process.env,FABINSPECT_RUNTIME:demoFixture,FABINSPECT_TEST_RESTART:'1'},stdio:'ignore',windowsHide:true})
  try{
    await expect.poll(async()=> (await page.request.get('/ready')).status(),{timeout:90000}).toBe(200)
    await state(page,'INTERRUPTED')
    await expect(page.getByText('Processed',{exact:true}).locator('..').locator('dd')).toHaveText('1',{timeout:75000})
    await expect(page.getByText('Skipped',{exact:true}).locator('..').locator('dd')).toHaveText('9')
    await expect(page.getByRole('button',{name:'Resume Production'})).toHaveCount(0)
    await expect(page.getByText('Backend restarted. Completed inspections remain available.')).toBeVisible()
    await screen(page,'backend-recovery')
    await writeFile(resolve(output,'phase11-browser-recovery.json'),JSON.stringify({session,prior:'RUNNING',recovered:'INTERRUPTED',processed:1,skipped:9},null,2))
  }finally{
    const latest=Number(await readFile(resolve(demoFixture,'api.pid'),'utf8'))
    if(latest!==original){try{process.kill(latest)}catch{ /* Isolated API already stopped. */ }}
    child.kill()
  }
})



