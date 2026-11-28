import { browserEvidence } from './browser-evidence'
import { test, expect } from '@playwright/test'
import { readFile, writeFile } from 'node:fs/promises'
import { resolve, basename } from 'node:path'

test('Phase 9 experimental predictions for all eight provisional classes', async ({page})=>{
  await page.goto('/')
  await page.getByLabel('Username').fill('phase8-admin')
  await page.getByLabel('Password',{exact:true}).fill(process.env.P8_TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await page.getByRole('link',{name:'Defect Type Classification'}).click()
  await expect(page.getByText('Experimental predictions based on provisional LangFabric annotations.')).toBeVisible()
  const file=page.getByLabel('Defective fabric image')
  await expect(file).toBeEnabled()
  const reports=browserEvidence
  const rows=(await readFile(resolve('../DEMO_IMAGES/predictions.csv'),'utf8')).trim().split(/\r?\n/).slice(1)
    .map(row=>row.split(',')).filter(([path])=>path.startsWith('DEMO_IMAGES/DEFECTIVE/'))
  const findings: {file:string; target:string; status:string}[]=[]
  for(const [path,,target,expected,, ,status] of rows){
    const response=page.waitForResponse(res=>res.url().endsWith('/api/v1/defect-types')&&res.request().method()==='POST')
    await file.setInputFiles(resolve('..',path))
    await page.getByRole('button',{name:'Classify defect'}).click()
    const res=await response
    expect(res.ok()).toBeTruthy()
    const result=await res.json()
    expect(result.status).toBe(status)
    expect(result.category??'').toBe(expected)
    await expect(page.getByRole('status')).toHaveText(result.category??result.message)
    expect(await page.getByRole('img',{name:'Uploaded defective fabric'}).evaluate((im:HTMLImageElement)=>im.naturalWidth)).toBeGreaterThan(0)
    if(!findings.some(row=>row.status===result.status))
      await page.screenshot({path:resolve(reports,'phase9-'+result.status.toLowerCase()+'.png'),fullPage:true})
    findings.push({file:basename(path),target,...result})
  }
  expect(new Set(findings.map(row=>row.target)).size).toBe(8)
  await writeFile(resolve(reports,'phase9-browser-predictions.json'),JSON.stringify(findings,null,2))
  await file.setInputFiles(resolve('../DEMO_IMAGES/NORMAL/T12-D0-369.jpg'))
  await page.getByRole('button',{name:'Classify defect'}).click()
  await expect(page.getByRole('status')).toHaveText(/Unknown defect type.*Manual review required/)
  await page.screenshot({path:resolve(reports,'phase9-unknown.png'),fullPage:true})
  await file.setInputFiles({name:'invalid.jpg',mimeType:'image/jpeg',buffer:Buffer.from('damaged')})
  await page.getByRole('button',{name:'Classify defect'}).click()
  await expect(page.getByRole('status')).toHaveText('Upload a complete JPEG or PNG image.')
})



