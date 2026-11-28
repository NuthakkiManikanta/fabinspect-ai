import { cleanup, render, screen } from '@testing-library/react'
import type { ComponentProps } from 'react'
import { afterEach, expect, it } from 'vitest'
import { Stats } from '../src/Production'

afterEach(cleanup)
it('shows target and measured throughput separately and withholds p95 on an empty session',()=>{
  const run={
    input_count:0,planned:0,processed:0,remaining:0,skipped:0,counts:{PASS:0,REJECT:0,HOLD:0},
    unknown:0,review:0,rejection_rate:null,elapsed_seconds:0,rate:60,actual_ipm:null,
    mean_seconds:null,median_seconds:null,p95_seconds:null,
  } as ComponentProps<typeof Stats>['run']
  render(<Stats run={run}/>)
  expect(screen.getByText('Target inspections/min').nextElementSibling?.textContent).toBe('60')
  expect(screen.getByText('Actual inspections/min').nextElementSibling?.textContent).toBe('Unavailable')
  expect(screen.getByText('p95 processing').nextElementSibling?.textContent).toBe('Unavailable')
})
