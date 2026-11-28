import { spawnSync } from 'node:child_process'

// Each browser scenario owns an isolated database and may stop its own API.
const forwarded = process.argv.slice(2)
const scenarios = forwarded.length ? [forwarded] : ['console.spec.ts', 'phase9.spec.ts', 'phase10.spec.ts', 'phase11.spec.ts', 'phase12.spec.ts'].map(spec => [spec])
for (const args of scenarios) {
  const result = spawnSync(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', ...args],
    {stdio:'inherit', env:{...process.env,FABINSPECT_TEST_FAULTS:'1'}})
  if (result.error) throw result.error
  if (result.status !== 0) process.exit(result.status ?? 1)
}


