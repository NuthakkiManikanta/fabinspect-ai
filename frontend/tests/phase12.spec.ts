import { browserEvidence } from './browser-evidence'
import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

test('Phase 12 keyboard, protected routes and responsive accessibility',async({page})=>{
  const evidence=browserEvidence
  await page.goto('/inspect')
  await expect(page).toHaveURL(/\/login$/)
  const gate=await page.request.get('/api/v1/production')
  expect(gate.status()).toBe(401)
  expect(gate.headers()['x-frame-options']).toBe('DENY')
  expect(gate.headers()['referrer-policy']).toBe('no-referrer')
  expect(gate.headers()['content-security-policy']).toContain("frame-ancestors 'none'")
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Username')).toBeFocused()
  await page.keyboard.type('phase8-admin')
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Password',{exact:true})).toBeFocused()
  await page.keyboard.type(process.env.P8_TEST_PASSWORD!)
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading',{name:'Inspection dashboard'})).toBeVisible()
  await page.getByRole('link',{name:'Skip to content'}).focus()
  await page.keyboard.press('Enter')
  await expect(page.locator('#main-content')).toBeFocused()
  await page.getByRole('link',{name:'Fabric Inspection',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Complete Fabric Inspection'})).toBeVisible()
  const desktop=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze()
  await page.screenshot({path:resolve(evidence,'phase12-inspection-desktop.png'),fullPage:true})
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.setViewportSize({width:390,height:900})
  await page.getByRole('button',{name:'Toggle navigation'}).click()
  await page.getByRole('link',{name:'Production Line',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Production Line'})).toBeVisible()
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(0)
  const mobile=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze()
  await page.screenshot({path:resolve(evidence,'phase12-production-mobile.png'),fullPage:true})
  const nav=await page.evaluate(()=>performance.getEntriesByType('navigation').map(entry=>{
    const row=entry as PerformanceNavigationTiming
    return {duration_ms:row.duration,dom_interactive_ms:row.domInteractive}
  }))
  await writeFile(resolve(evidence,'phase12-accessibility.json'),JSON.stringify({
    scopes:['Complete Fabric Inspection desktop','Production Line empty state at 390px'],keyboard:true,
    requestedReducedMotion:true,desktop:desktop.violations.map(row=>row.id),mobile:mobile.violations.map(row=>row.id),
    developmentServerNavigation:nav,
  },null,2))
  expect(desktop.violations).toHaveLength(0)
  expect(mobile.violations).toHaveLength(0)
})

