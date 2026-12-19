import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const currentDir = path.dirname(fileURLToPath(import.meta.url))
const backendDir = path.resolve(currentDir, '../../backend')
const python = path.join(backendDir, '.venv', 'Scripts', 'python.exe')
const env = { ...process.env, DB_NAME: 'campus_venue_test' }

export default async function globalSetup() {
  execFileSync(python, ['-m', 'alembic', 'upgrade', 'head'], {
    cwd: backendDir,
    env,
    stdio: 'inherit',
  })
  execFileSync(python, ['tests/e2e_support.py', 'setup'], {
    cwd: backendDir,
    env,
    stdio: 'inherit',
  })
}

