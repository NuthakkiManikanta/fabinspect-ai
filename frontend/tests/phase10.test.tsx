import { afterEach, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { Result, defectType, reviewLabel } from '../src/ui'
import type { Inspection } from '../src/types'

afterEach(cleanup)
const row={id:'test',model:'resnet18',mode:'complete',decision:'REJECT',predicted_class:'defective',
  timestamp:'2026-01-01T00:00:00Z',processing_seconds:.2,score:.5,threshold:.33,
  classification_status:'UNKNOWN',manual_review_required:true,localisation_status:'UNAVAILABLE'} as Inspection

it('preserves REJECT and announces manual review when type or maps are unavailable',()=>{
  render(<Result value={{...row,secondary_errors:['Defect localisation unavailable.']}}/>)
  expect(screen.getByRole('status').textContent).toContain('REJECT')
  expect(screen.getByText(/Unknown defect type/)).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toContain('Defect localisation unavailable.')
  expect(screen.queryByText('PASS')).toBeNull()
})

it('indicates skipped stages on PASS and unavailable historical typing',()=>{
  const passed={...row,decision:'PASS',predicted_class:'normal',classification_status:'NOT_APPLICABLE',
    localisation_status:'NOT_REQUIRED',manual_review_required:false} as Inspection
  render(<Result value={passed}/>)
  expect(screen.getByText('Localisation',{exact:true}).nextElementSibling?.textContent).toBe('Not Required')
  expect(defectType(passed)).toBe('Not Applicable')
  expect(defectType({...row,mode:'individual',classification_status:null})).toBe('Not Available')
  expect(reviewLabel(null)).toBe('Not Available')
})

