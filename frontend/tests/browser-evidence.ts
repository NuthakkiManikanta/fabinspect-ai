import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

export const browserEvidence=resolve(process.env.FABINSPECT_BROWSER_EVIDENCE??'../results/evidence/browser-regressions')
mkdirSync(browserEvidence,{recursive:true})
