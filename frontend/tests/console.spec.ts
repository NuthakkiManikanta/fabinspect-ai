import { browserEvidence } from './browser-evidence'
import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { writeFile, readFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { execFileSync } from 'node:child_process'
import type { Inspection, Batch } from '../src/types'

const root=process.env.P8_TEST_ROOT!
const evidence=browserEvidence
const secret=process.env.P8_TEST_PASSWORD!
const models=['cnn','resnet18','patchcore','padim','enhanced_patchcore']
const fixtures=['normal.jpg','defective.png']
async function login(page:Page,username:string){
  await page.goto('/')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password',{exact:true}).fill(secret)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Inspection dashboard'})).toBeVisible()
}
async function go(page:Page,name:string){
  await page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('link',{name,exact:true}).click()
}
const saved=(page:Page,path:string)=>page.waitForResponse(response=>response.url().endsWith(path)&&response.request().method()==='POST',{timeout:30000})
test('real APIs, five-model uploads, localisation, batch, history, responsive layouts and roles',async({page})=>{
  const errors:string[]=[]
  page.on('pageerror',error=>errors.push(error.message))
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('Username').fill('phase8-admin')
  await page.getByLabel('Password',{exact:true}).fill(secret+'-wrong')
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await login(page,'phase8-admin')
  const discoveries:object[]=[]
  await go(page,'Fabric Inspection')
  await page.getByRole('combobox',{name:'Inspection mode',exact:true}).selectOption('individual')
  for(const model of models){
    await page.getByLabel('Inspection model').selectOption(model)
    for(const filename of fixtures){
      await expect(page.getByLabel('Fabric file')).toBeEnabled()
  await page.getByLabel('Fabric file').setInputFiles(join(root,filename))
      const response=saved(page,'/api/v1/inspections')
      await page.getByRole('button',{name:'Inspect Fabric',exact:true}).click()
      const result=await response
      expect(result.ok()).toBeTruthy()
      const row=await result.json() as Inspection
      expect(row.model).toBe(model)
      expect(row.decision).not.toBe('HOLD')
      expect(Number.isFinite(row.score)).toBeTruthy()
      expect(Number.isFinite(row.threshold)).toBeTruthy()
      expect(row.decision).toBe(row.score!>=row.threshold!?'REJECT':'PASS')
      await expect(page.getByText('Saved threshold',{exact:true})).toBeVisible()
      if(models.indexOf(model)>=2){
        expect(row.localisation_available).toBeTruthy()
        for(const alt of ['Anomaly heatmap','Heatmap overlay']){
          const image=page.getByRole('img',{name:alt,exact:true})
          await expect.poll(()=>image.evaluate((element:HTMLImageElement)=>element.naturalWidth)).toBeGreaterThan(0)
        }
      }
      discoveries.push({model,filename,decision:row.decision,score:row.score,threshold:row.threshold,
        score_type:row.score_type,probability:row.defective_probability,calibrated:row.calibrated_defective_probability,
        localisation:row.localisation_available,id:row.id})
      if(model==='resnet18'&&filename==='defective.png')
        await page.screenshot({path:join(evidence,'phase8-inspection.png'),fullPage:true})
    }
    await writeFile(join(evidence,'phase8-browser-inspections.json'),JSON.stringify(discoveries,null,2))
  }
  await go(page,'Defect Localisation')
  await expect(page.getByLabel('Fabric file')).toBeEnabled()
  await page.getByLabel('Fabric file').setInputFiles(join(root,'defective.png'))
  await page.getByRole('checkbox',{name:/compare standard/i}).check()
  await page.getByRole('button',{name:'Inspect Fabric',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Exploratory localisation',exact:true})).toHaveCount(2)
  await expect.poll(()=>page.getByRole('img',{name:'Heatmap overlay',exact:true}).evaluateAll(images=>images.filter(el=>(el as HTMLImageElement).naturalWidth>0).length)).toBe(2)
  await page.screenshot({path:join(evidence,'phase8-localisation.png'),fullPage:true})
  await go(page,'Fabric Inspection')
  await page.getByRole('combobox',{name:'Inspection mode',exact:true}).selectOption('individual')
  await expect(page.getByLabel('Fabric file')).toBeEnabled()
  await page.getByLabel('Fabric file').setInputFiles({name:'corrupt.jpg',mimeType:'image/jpeg',buffer:Buffer.from('invalid image')})
  const hold=saved(page,'/api/v1/inspections')
  await page.getByRole('button',{name:'Inspect Fabric',exact:true}).click()
  expect((await (await hold).json()).decision).toBe('HOLD')
  await go(page,'Batch Inspection')
  await expect(page.getByRole('heading',{name:'Batch Inspection',exact:true})).toBeVisible()
  await page.getByRole('combobox',{name:'Inspection mode',exact:true}).selectOption('individual')
  await expect(page.getByLabel('Batch files')).toBeEnabled()
  await page.getByLabel('Batch files').setInputFiles([...fixtures.map(file=>join(root,file)),join(root,'corrupt.jpg')])
  const batch=saved(page,'/api/v1/inspections/batch')
  await page.getByRole('button',{name:'Inspect batch',exact:true}).click()
  const result=await (await batch).json() as Batch
  expect(result.total).toBe(3)
  expect(result.successful).toBe(2)
  expect(result.counts.HOLD).toBe(1)
  const batchCsv=page.waitForEvent('download')
  await page.getByRole('button',{name:'Download batch CSV'}).click()
  expect(await readFile((await (await batchCsv).path())!,'utf8')).toContain('defective.png')
  await go(page,'Inspection History')
  await expect(page.getByRole('link',{name:'Open defective.png',exact:true}).first()).toBeVisible()
  await page.getByRole('link',{name:'Open defective.png',exact:true}).first().click()
  await expect(page.getByRole('heading',{name:'Inspection Details'})).toBeVisible()
  await go(page,'Inspection History')
  await page.getByRole('button',{name:'Next',exact:true}).click()
  await expect(page.getByText('Page 2',{exact:true})).toBeVisible()
  await expect(page.getByRole('button',{name:'Previous',exact:true})).toBeEnabled()
  await page.getByLabel('Filename or ID').fill('defective.png')
  await page.getByRole('button',{name:'Apply filters'}).click()
  await expect(page.getByText('Page 1',{exact:true})).toBeVisible()
  await expect(page.getByRole('link',{name:'Open defective.png',exact:true}).first()).toBeVisible()
  await expect(page.getByRole('link',{name:'Open normal.jpg',exact:true})).toHaveCount(0)
  const csv=page.waitForEvent('download')
  await page.getByRole('button',{name:'Export CSV'}).click()
  expect(await readFile((await (await csv).path())!,'utf8')).toContain('defective.png')
  await go(page,'Model Comparison')
  await expect(page.getByRole('heading',{name:'Development evaluation'})).toBeVisible()
  await go(page,'Research & Dataset')
  await expect(page.getByRole('heading',{name:'Dataset provenance'})).toBeVisible()
  await go(page,'System Monitoring')
  await expect(page.getByRole('heading',{name:'Model readiness'})).toBeVisible()
  await go(page,'Settings')
  await page.getByRole('combobox',{name:'Theme',exact:true}).selectOption('dark')
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark')
  await page.getByRole('combobox',{name:'Theme',exact:true}).selectOption('light')
  await go(page,'Dashboard')
  await expect(page.getByRole('link',{name:'Open defective.png',exact:true}).first()).toBeVisible()
  const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze()
  await page.screenshot({path:join(evidence,'phase8-dashboard.png'),fullPage:true})
  const layouts=[]
  for(const width of [768,390]){
    await page.setViewportSize({width,height:900})
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),{message:'Horizontal overflow at '+width+' px'}).toBeLessThanOrEqual(0)
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)
    layouts.push({width,overflow})
    expect(overflow).toBeFalsy()
    await page.getByRole('button',{name:'Toggle navigation'}).click()
    await expect(page.getByRole('navigation',{name:'Workspace navigation'})).toBeVisible()
    await page.getByRole('button',{name:'Close navigation'}).click()
    await page.screenshot({path:join(evidence,'phase8-'+width+'.png'),fullPage:true})
  }
  await page.setViewportSize({width:1440,height:1000})
  await go(page,'User Management')
  await page.getByLabel('Username').fill('phase8-viewer')
  await page.getByLabel('Password',{exact:true}).fill(secret)
  await page.getByRole('button',{name:'Create account'}).click()
  await expect(page.getByText('Created account phase8-viewer')).toBeVisible()
  expect(await page.evaluate(()=>Object.keys(localStorage).filter(key=>!['fabinspect.theme','fabinspect.model'].includes(key)))).toEqual([])
  await page.getByRole('button',{name:'Sign out'}).click()
  await login(page,'phase8-viewer')
  await expect(page.getByRole('link',{name:'User Management'})).toHaveCount(0)
  // Trigger a client-side route transition without refreshing the in-memory session.
  await page.evaluate(()=>{history.pushState({},'','/users');window.dispatchEvent(new PopStateEvent('popstate'))})
  await expect(page.getByRole('heading',{name:'Access restricted'})).toBeVisible()
  await page.evaluate(()=>{history.pushState({},'','/missing');window.dispatchEvent(new PopStateEvent('popstate'))})
  await expect(page.getByRole('heading',{name:'Page not found'})).toBeVisible()
  execFileSync(resolve('../.venv/Scripts/python.exe'),['-B','-c',
    'import sqlite3,sys; conn=sqlite3.connect(sys.argv[1]); conn.execute("UPDATE sessions SET expires=0"); conn.commit(); conn.close()',
    join(root,'fabinspect.sqlite3')])
  await go(page,'Model Comparison')
  await expect(page.getByText('Your session has expired. Sign in again.')).toBeVisible()
  await login(page,'phase8-viewer')
  const fixturePid=Number(await readFile(join(root,'api.pid'),'utf8'))
  process.kill(fixturePid)
  await go(page,'Model Comparison')
  await expect(page.getByRole('alert').first()).toContainText('Backend unavailable')
  await writeFile(join(evidence,'phase8-browser-summary.json'),JSON.stringify({layouts,axe:axe.violations.map(({id,nodes})=>({id,nodes:nodes.map(node=>node.target)})),errors,batch:{counts:result.counts,successful:result.successful},hold:true,csv:true,roleGuard:true},null,2))
  expect(errors).toEqual([])
  expect(axe.violations.map(violation=>violation.id)).toEqual([])
})











