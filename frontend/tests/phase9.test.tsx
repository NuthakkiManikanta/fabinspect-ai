import { afterEach, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { DefectTypeResult } from '../src/DefectTypes'

afterEach(cleanup)
it('displays manual review and uncalibrated scores without inspection decisions',()=>{
  render(<DefectTypeResult result={{category:null,status:'UNKNOWN',score:.12,score_type:'Uncalibrated softmax score',
    threshold:.8,message:'Unknown defect type — Manual review required.',model:'Multiclass ResNet18',
    version:'phase9-provisional-v1',inference_seconds:.03}}/>)
  expect(screen.getByRole('status').textContent).toMatch(/Manual review required/)
  expect(screen.getByText('Uncalibrated softmax score')).toBeTruthy()
  expect(screen.queryByText(/^(PASS|REJECT)$/)).toBeNull()
})
