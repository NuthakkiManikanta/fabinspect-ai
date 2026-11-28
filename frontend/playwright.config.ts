import { defineConfig } from '@playwright/test'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { randomBytes, randomUUID } from 'node:crypto'

process.env.P8_TEST_PASSWORD ??= randomBytes(32).toString('hex')
process.env.P8_TEST_ROOT ??= resolve('../runtime/phase8-browser',randomUUID())
const apiPort=process.env.P8_API_PORT??'8018'
const webPort=process.env.P8_WEB_PORT??'5188'
const apiUrl='http://127.0.0.1:'+apiPort
const webUrl='http://127.0.0.1:'+webPort
const edge='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
export default defineConfig({
  testDir:'./tests',testMatch:'*.spec.ts',workers:1,timeout:120000,
  expect:{timeout:20000},
  use:{baseURL:webUrl,actionTimeout:15000,acceptDownloads:true,viewport:{width:1440,height:1000},
    launchOptions:{executablePath:existsSync(edge)?edge:undefined}},
  webServer:[
    {command:'.venv\\Scripts\\python.exe -B -m scripts.phase8_test_server',cwd:'..',
      env:{FABINSPECT_TEST_FAULTS:process.env.FABINSPECT_TEST_FAULTS??"0",P8_API_PORT:apiPort,FABINSPECT_RUNTIME:process.env.P8_TEST_ROOT,P8_TEST_PASSWORD:process.env.P8_TEST_PASSWORD},
      url:apiUrl+'/ready',timeout:120000,reuseExistingServer:false},
    {command:'npm.cmd run dev -- --port '+webPort,env:{FABINSPECT_DEV_API:apiUrl},
      url:webUrl,timeout:30000,reuseExistingServer:false},
  ],
})


