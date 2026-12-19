import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const currentDir = path.dirname(fileURLToPath(import.meta.url))
const backendDir = path.resolve(currentDir, '../../backend')
const python = path.join(backendDir, '.venv', 'Scripts', 'python.exe')

export default async function globalTeardown() {
  execFileSync(python, ['tests/e2e_support.py', 'cleanup'], {
    cwd: backendDir,
    env: { ...process.env, DB_NAME: 'campus_venue_test' },
    stdio: 'inherit',
  })
}

