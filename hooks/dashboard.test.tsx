import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'the-local-guy',
  component: 'Pane',
  requestId: 'local-ai',
  props: { title: 'Local AI', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 60 }, view: {} },
} as const

const STATUS = {
  engines: [
    { id: 'ollama', name: 'Ollama', installed: true, running: true, version: '0.40.0' },
    { id: 'vllm', name: 'vLLM', installed: false, running: false },
  ],
  models: [
    { engine: 'ollama', name: 'qwen3:4b', size_mb: 2382 },
    { engine: 'unsloth', name: 'unsloth/Inkling-2-Mini-GGUF', file: 'a.gguf', size_mb: 384 },
    { engine: 'unsloth', name: 'unsloth/Inkling-2-Mini-GGUF', file: 'b.gguf', size_mb: 11123 },
  ],
  loaded: [{ engine: 'ollama', name: 'qwen3:4b', gpu_mb: 1649, ram_mb: 1713, ssd_mb: 0, ctx: 4096 }],
  memory: { gpu: [{ name: 'RTX', used_mb: 2710, total_mb: 8188 }], ram: { used_mb: 17277, total_mb: 32477 } },
  leftovers: [{ pid: 48812, name: 'llama-server.exe', cmd: 'llama-server', rss_mb: 2095 }],
  notes: [],
}

test('the pane opens when the desktop app attaches after session start', async ($, on) => {
  const opened: string[] = []
  on('process.run', () => ({ value: { exitCode: 0, stdout: JSON.stringify(STATUS), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('command.register', () => ({ value: { command: 'local-ai' } }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.surfaces', () => ({ value: [] }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('clock.every', () => ({ value: undefined }))
  on('session.attach', (_, e) => ({ clientId: e.clientId }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opened).toEqual([])
  await $.session.attach({ surface: 'desktop', clientId: 'desktop:default' })
  expect(opened).toEqual(['local-ai'])
})

test('pane shows engines, placement, and kills leftovers only after confirming', async ($, on) => {
  const calls: string[][] = []
  on('process.run', (_, e) => {
    calls.push([...e.argv.slice(2)])
    const out = e.argv[2] === 'kill' ? { killed: ['48812'], refused: [], cache: { ok: true, freed_mb: 10240 } } : STATUS
    return { value: { exitCode: 0, stdout: JSON.stringify(out), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('command.register', () => ({ value: { command: 'local-ai' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.surfaces', () => ({ value: ['desktop'] }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('clock.every', () => ({ value: undefined }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /Ollama 0\.40\.0/ }))?.text).toContain('running')
    expect((await ui.find({ type: 'Text', text: /vLLM/ }))?.text).toContain('not installed')
    expect((await ui.find({ type: 'Text', text: /GPU 1\.6 GB/ }))?.text).toContain('ctx 4096')
    await ui.unmount()
  }

  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'kill' })
  expect(calls.some(c => c[0] === 'kill')).toBe(false)
  await ui.press({ key: 'kill-yes' })
  expect(calls.find(c => c[0] === 'kill')).toEqual(['kill', '[48812]'])
  expect((await ui.find({ type: 'Text', text: /Killed 1/ }))?.text).toBe('Killed 1. Freed 10.0 GB of cached RAM.')
  await ui.unmount()
})
