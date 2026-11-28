import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { ApiError, localPath, makeClient } from '../src/api'
import { validateLogin } from '../src/App'
import { historyQuery, validFile } from '../src/workflows'
import { ModelSelect, Result } from '../src/ui'
import type { Inspection, Model } from '../src/types'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})
describe('validation',()=>{
  it('accepts a normal username and requires a password',()=>{
    expect(validateLogin('wrong username','password')).toContain('username')
    expect(validateLogin('staff','')).toContain('password')
    expect(validateLogin('staff','valid')).toBe('')
  })
  it('rejects empty, oversized, and incompatible uploads',()=>{
    expect(validFile(new File([],'empty.jpg'),10)).toMatch(/empty/i)
    expect(validFile(new File(['data'],'fabric.jpg',{type:'image/png'}),3)).toMatch(/exceeds/i)
    expect(validFile(new File(['data'],'fabric.gif'),10)).toMatch(/JPEG/)
    expect(validFile(new File(['data'],'fabric.png',{type:'image/png'}),10)).toBe('')
  })
  it('encodes history filter values and pages',()=>{
    const query=new URLSearchParams(historyQuery({filename:'a & b',decision:''},2,25))
    expect(Object.fromEntries(query)).toEqual({filename:'a & b',offset:'50',limit:'25'})
  })
  it('rejects external and malformed API paths',()=>{
    expect(()=>localPath('//example.org/api/v1/models')).toThrow()
    expect(()=>localPath('/api/v1/\\other')).toThrow()
    expect(localPath('/api/v1/models')).toBe('/api/v1/models')
  })
})
describe('authenticated network',()=>{
  it('sends bearer in a header and clears session on 401',async()=>{
    const fetch=vi.fn().mockResolvedValue(new Response('{}',{status:401}))
    vi.stubGlobal('fetch',fetch)
    const expire=vi.fn()
    await expect(makeClient('session-sample',expire).get('/api/v1/models')).rejects.toMatchObject({status:401})
    expect(fetch.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer session-sample')
    expect(expire).toHaveBeenCalledOnce()
  })
  it('preserves the session on role denial and does not retry network failures',async()=>{
    const fetch=vi.fn().mockResolvedValueOnce(new Response('{}',{status:403})).mockRejectedValueOnce(new Error('offline'))
    vi.stubGlobal('fetch',fetch)
    const expire=vi.fn()
    const client=makeClient('session-sample',expire)
    await expect(client.get('/api/v1/users')).rejects.toBeInstanceOf(ApiError)
    await expect(client.get('/api/v1/models')).rejects.toThrow(/backend unavailable/i)
    expect(fetch).toHaveBeenCalledTimes(2)
    expect(expire).not.toHaveBeenCalled()
  })
})
const row:Inspection={id:'abc',request_id:'r',timestamp:'2026-01-01T00:00:00Z',filename:'fabric.jpg',model:'patchcore',model_version:'1',predicted_class:'normal',decision:'PASS',score:2.4,score_type:'raw_anomaly_score',threshold:3,defective_probability:null,calibrated_defective_probability:null,localisation_available:true,original:null,heatmap:null,overlay:null,raw_map:null,regions:[],inference_seconds:.05,processing_seconds:.08,error_code:null,error_message:null}
describe('inspection rendering',()=>{
  it('does not invent probabilities for raw anomaly scores',()=>{
    render(<Result value={row}/>)
    expect(screen.getByText('2.4000')).toBeTruthy()
    expect(screen.queryByText('Calibrated defect probability')).toBeNull()
    expect(screen.queryByText('Uncalibrated defect probability')).toBeNull()
  })
  it('distinguishes genuine probability from calibration and preserves zero when present',()=>{
    render(<Result value={{...row,defective_probability:0,calibrated_defective_probability:.3}}/>)
    expect(screen.getByText('0.0%')).toBeTruthy()
    expect(screen.getByText('30.0%')).toBeTruthy()
  })
  it('shows HOLD with a safe failure message',()=>{
    render(<Result value={{...row,decision:'HOLD',predicted_class:null,score:null,error_message:'Invalid image'}}/>)
    expect(screen.getByRole('alert').textContent).toBe('Invalid image')
    expect(screen.getByText('Review required')).toBeTruthy()
  })
  it('disables unavailable checkpoints',()=>{
    render(<ModelSelect value="" onChange={vi.fn()} models={[{id:'cnn',name:'Custom CNN',available:false} as Model]}/>)
    expect((screen.getByRole('option',{name:/unavailable/}) as HTMLOptionElement).disabled).toBeTruthy()
  })
})

it('preserves search parameters on canonical API URLs and rejects fragments',()=>{
  expect(localPath('/api/v1/inspections?search=sample%20fabric')).toBe('/api/v1/inspections?search=sample%20fabric')
  expect(()=>localPath('/api/v1/models#fragment')).toThrow('Invalid API path.')
})
