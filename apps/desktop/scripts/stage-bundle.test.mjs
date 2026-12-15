import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { test } from 'vitest'

test('stages runtime files while excluding local caches and release output', () => {
  const repo = mkdtempSync(join(tmpdir(), 'hebri-source-stage-'))
  const scriptPath = join(repo, 'apps/desktop/scripts/stage-bundle.mjs')
  const output = join(repo, 'apps/desktop/build/hebri-source')
  const artifacts = ['release', 'release2', 'release4', 'release5', 'release12', 'release-frozen', 'release_qa'].map(
    directory => `apps/desktop/${directory}/win-unpacked/resources/app.asar`
  )
  artifacts.push('.env', '.env.production', 'apps/desktop/.env.local', '.hermes/auth.json', '.aws/credentials')
  artifacts.push('apps/desktop/test-results/trace.zip', 'apps/desktop/playwright-report/index.html', 'apps/desktop/blob-report/report.zip', 'apps/desktop/tsconfig.e2e.tsbuildinfo')
  artifacts.push('.uv-cache/archive-v0/debugpy/inject.exe', 'apps/desktop/.uv-cache/archive-v0/debugpy/inject.exe')
  artifacts.push('.ruff_cache/cache.db', 'apps/desktop/.ruff_cache/cache.db')
  artifacts.push('test_durations.json', '%SystemDrive%/ProgramData/Microsoft/Windows/Caches/cversions.2.db')
  artifacts.push('hermes_agent.egg-info/PKG-INFO', 'apps/desktop/local.egg-info/PKG-INFO')
  const runtime = [
    'apps/desktop/electron/release-updater.ts',
    'apps/desktop/release-notes.md',
    'skills/release2/SKILL.md',
    '.env.example',
    'apps/desktop/.env.test.sample'
  ]
  try {
    mkdirSync(dirname(scriptPath), { recursive: true })
    copyFileSync(new URL('./stage-bundle.mjs', import.meta.url), scriptPath)
    for (const name of [
      ...artifacts,
      ...runtime,
      'scripts/install.sh',
      'scripts/install.ps1',
      'cli.py',
      'pyproject.toml',
      'plugins/memory/keelindex/cli.py',
      'plugins/memory/keelindex/README.md'
    ]) {
      mkdirSync(dirname(join(repo, name)), { recursive: true })
      writeFileSync(join(repo, name), name)
    }
    writeFileSync(join(repo, 'plugins/memory/keelindex/UPSTREAM.json'), JSON.stringify({ files: [] }))
    execFileSync(process.execPath, [scriptPath])

    for (const name of artifacts) assert.equal(existsSync(join(output, name)), false, name)
    for (const name of runtime) assert.equal(readFileSync(join(output, name), 'utf8'), name)
  } finally {
    rmSync(repo, { recursive: true, force: true })
  }
})
