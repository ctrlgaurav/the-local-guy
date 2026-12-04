import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Form, Status } from '../types'

const PANE = 'local-ai'
const TITLE = 'Local AI'
const status = atom({ plugin: 'the-local-guy', key: 'status' } as const, null)
const busy = atom({ plugin: 'the-local-guy', key: 'busy' } as const, '')
const message = atom({ plugin: 'the-local-guy', key: 'message' } as const, '')
const confirmKill = atom({ plugin: 'the-local-guy', key: 'confirmKill' } as const, false)
const form = atom({ plugin: 'the-local-guy', key: 'form' } as const, {
  model: '', gpuLayers: '', cpuMoe: '', ctx: '', loadMode: '',
} as Form)

const cacheText = (r: any) =>
  r?.error ? `Cached RAM not freed: ${r.error}.` : r?.skipped ? '' : `Freed ${gb(r?.freed_mb ?? 0)} of cached RAM.`
const gb = (mb: number | null | undefined) => (mb == null ? '?' : `${(mb / 1024).toFixed(1)} GB`)

// Runs server/dashboard.py, which does the engine calls; answers its parsed JSON.
async function helper($: EngineInterface, args: string[]): Promise<any> {
  const root = $.plugin.root
  const ran = await $.process.run(['python', `${root}/server/dashboard.py`, ...args], { timeoutMs: 600_000 })
  try {
    return JSON.parse(ran.stdout)
  } catch {
    return { error: (ran.stderr || ran.stdout || `exit ${ran.exitCode}`).slice(0, 300) }
  }
}

async function refresh($: EngineInterface) {
  const s: Status = await helper($, ['status'])
  await update($, status, () => s)
}

// One action at a time; shows what it is doing, then the result, then fresh status.
async function act($: EngineInterface, label: string, args: string[], done: (r: any) => string) {
  if (await read($, busy)) return
  await update($, busy, () => label)
  try {
    const r = await helper($, args)
    await update($, message, () => (r?.error ? `Failed: ${r.error}` : done(r)))
  } finally {
    await update($, busy, () => '')
    await refresh($)
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'local-ai', description: 'Open the Local AI dashboard (engines, models, memory)' })
    // In the desktop app no surface is attached yet here; session.attach opens it then.
    if ((await $.session.surfaces()).length) void $.ui.open({ id: PANE, title: TITLE })
    void refresh($)
    $.clock.every(30_000, () => {
      void read($, busy).then(b => (b ? undefined : refresh($)))
    })
    return next(e)
  })

  on('session.attach', async ($, e, next) => {
    const joined = await next(e)
    void $.ui.open({ id: PANE, title: TITLE })
    return joined
  })

  on('command.run', { command: 'local-ai' }, async $ => {
    await $.ui.open({ id: PANE, title: TITLE })
    void refresh($)
    return { text: 'Local AI dashboard opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Input, Select, Progress } = $.ui.resolve(e)
    const s = await read($, status)
    const b = await read($, busy)
    const msg = await read($, message)
    const f = await read($, form)
    const sure = await read($, confirmKill)

    if (e.props.placement === 'widget') {
      const g = s?.memory.gpu[0]
      return <Text>{s ? `GPU ${gb(g?.used_mb)} · ${s.loaded.length} loaded` : 'Local AI…'}</Text>
    }
    if (!s) return <Text dimColor>Reading local engines…</Text>
    if (s.error) return <Text color="red">Dashboard error: {s.error}</Text>

    const setForm = (patch: Partial<Form>) => update($, form, v => ({ ...v, ...patch }))
    const [engine, name] = f.model ? f.model.split(/\|(.*)/s) : ['', '']
    const isStudio = engine === 'unsloth'
    // One option per engine+model: a Studio repo can hold several GGUF files, and Select refuses repeated values.
    const byModel = new Map<string, typeof s.models>()
    for (const m of s.models) byModel.set(`${m.engine}|${m.name}`, [...(byModel.get(`${m.engine}|${m.name}`) ?? []), m])
    const options = [...byModel].map(([value, ms]) => ({
      value,
      label: `${ms[0]!.engine === 'ollama' ? 'Ollama' : 'Unsloth'} · ${ms[0]!.name}` +
        (ms.some(m => m.file) ? ` (${ms.map(m => m.file).join(', ')})` : '') + ` · ${gb(ms[0]!.size_mb)}`,
    }))

    const load = () => {
      if (!f.model) return update($, message, () => 'Pick a model first.')
      const args = isStudio
        ? { engine, model: name, gpu_layers: f.gpuLayers, n_cpu_moe: f.cpuMoe, ctx: f.ctx, load_mode: f.loadMode }
        : { engine, model: name, num_gpu: f.gpuLayers, num_ctx: f.ctx }
      return act($, `Loading ${name}…`, ['load', JSON.stringify(args)], () => `Loaded ${name}.`)
    }

    return (
      <Box flexDirection="column" gap={1}>
        <Box flexDirection="row" justifyContent="space-between" alignItems="center">
          <Text dimColor>{b || msg || 'Up to date'}</Text>
          <Button key="refresh" label="Refresh" onPress={() => refresh($)} />
        </Box>

        <Box flexDirection="column">
          <Text weight="semibold">Memory</Text>
          {s.memory.gpu.map(g => (
            <Progress label={`GPU · ${g.name}`} value={g.used_mb} max={g.total_mb}
              valueText={`${gb(g.used_mb)} / ${gb(g.total_mb)}`} />
          ))}
          {s.memory.ram && (
            <Progress label="RAM" value={s.memory.ram.used_mb} max={s.memory.ram.total_mb}
              valueText={`${gb(s.memory.ram.used_mb)} / ${gb(s.memory.ram.total_mb)}`} />
          )}
          {s.memory.ram?.cache_mb != null && (
            <Text dimColor size="footnote">Plus {gb(s.memory.ram.cache_mb)} of cached files (standby), e.g. model weights already read.</Text>
          )}
        </Box>

        <Box flexDirection="column">
          <Text weight="semibold">Engines</Text>
          {s.engines.map(x => (
            <Text dimColor={!x.installed}>
              {x.running ? '●' : '○'} {x.name}{x.version ? ` ${x.version}` : ''} ·{' '}
              {x.running ? 'running' : x.installed ? 'installed, stopped' : 'not installed'}
            </Text>
          ))}
        </Box>

        <Box flexDirection="column">
          <Text weight="semibold">Loaded models</Text>
          {s.loaded.length === 0 && <Text dimColor>Nothing loaded.</Text>}
          {s.loaded.map(m => (
            <Box flexDirection="column">
              <Text>{m.name} <Text dimColor>({m.engine})</Text></Text>
              <Text dimColor size="footnote">
                GPU {gb(m.gpu_mb)} · RAM {gb(m.ram_mb)} · disk-only {gb(m.ssd_mb)}{m.ctx ? ` · ctx ${m.ctx}` : ''}
              </Text>
              <Box flexDirection="row" gap={1}>
                <Button key={`tune-${m.engine}-${m.name}`} label="Tune" variant="secondary"
                  onPress={() => setForm({ model: `${m.engine}|${m.name}`, ctx: m.ctx ? String(m.ctx) : '' })} />
                <Button key={`unload-${m.engine}-${m.name}`} label="Unload" variant="secondary"
                  onPress={() => act($, `Unloading ${m.name}…`, ['unload', JSON.stringify({ engine: m.engine, model: m.name })],
                    () => `Unloaded ${m.name}.`)} />
              </Box>
            </Box>
          ))}
        </Box>

        <Box flexDirection="column" gap={1}>
          <Text weight="semibold">Load / tune a model</Text>
          <Select key="model" label={`Installed models (${s.models.length})`} options={options} value={f.model || undefined}
            onSelect={v => setForm({ model: v })} />
          <Input key="gpu" label="GPU layers (blank = auto)" value={f.gpuLayers} placeholder="auto"
            onInput={v => setForm({ gpuLayers: v })} onSubmit={v => setForm({ gpuLayers: v })} />
          {isStudio && (
            <Input key="moe" label="MoE expert layers kept in RAM (--n-cpu-moe)" value={f.cpuMoe} placeholder="0"
              onInput={v => setForm({ cpuMoe: v })} onSubmit={v => setForm({ cpuMoe: v })} />
          )}
          <Input key="ctx" label="Context length (sets KV cache size)" value={f.ctx} placeholder="model default"
            onInput={v => setForm({ ctx: v })} onSubmit={v => setForm({ ctx: v })} />
          {isStudio && (
            <Select key="mode" label="Weights from disk" value={f.loadMode || 'default'}
              options={[
                { value: 'default', label: 'Default' },
                { value: 'mmap', label: 'mmap: unread weights stay on SSD' },
                { value: 'mlock', label: 'mlock: pin all weights in RAM' },
                { value: 'mmap+mlock', label: 'mmap + mlock' },
              ]}
              onSelect={v => setForm({ loadMode: v === 'default' ? '' : v })} />
          )}
          {engine === 'ollama' && (
            <Text dimColor size="footnote">Ollama has no per-expert offload: fewer GPU layers moves whole layers (experts included) to RAM.</Text>
          )}
          <Button key="load" label={b ? 'Working…' : 'Load with these settings'} variant="primary" onPress={load} />
        </Box>

        <Box flexDirection="column" gap={1}>
          <Text weight="semibold">Clear RAM & GPU</Text>
          <Button key="unload-all" label="Unload all models" variant="secondary"
            onPress={() => act($, 'Unloading all models…', ['unload-all'],
              r => `Unloaded ${r.unloaded.length}${r.errors.length ? `; failed: ${r.errors.join('; ')}` : ''}.`)} />
          <Button key="free-cache" label="Free cached RAM (asks for admin)" variant="secondary"
            onPress={() => act($, 'Freeing cached RAM… approve the Windows prompt', ['free-cache'], cacheText)} />
          {s.leftovers.length === 0 && <Text dimColor>No leftover engine processes.</Text>}
          {s.leftovers.map(p => (
            <Text dimColor size="footnote">{p.name} · pid {String(p.pid)}{p.rss_mb != null ? ` · ${gb(p.rss_mb)} RAM` : ''}</Text>
          ))}
          {s.leftovers.length > 0 && !sure && (
            <Button key="kill" label={`Kill ${s.leftovers.length} leftover process(es)…`} variant="secondary"
              onPress={() => update($, confirmKill, () => true)} />
          )}
          {sure && (
            <Box flexDirection="column" gap={1}>
              <Text color="red">This unloads every model, force-kills the processes above (engine servers included: restart them to use them again), then frees cached RAM after a Windows admin prompt.</Text>
              <Box flexDirection="row" gap={1}>
                <Button key="kill-yes" label="Kill them" variant="primary"
                  onPress={async () => {
                    await update($, confirmKill, () => false)
                    await act($, 'Killing leftovers…', ['kill', JSON.stringify(s.leftovers.map(p => p.pid))],
                      r => `Killed ${r.killed.length}${r.refused.length ? `; skipped ${r.refused.length} no longer listed` : ''}. ${cacheText(r.cache)}`)
                  }} />
                <Button key="kill-no" label="Cancel" role="dismiss" onPress={() => update($, confirmKill, () => false)} />
              </Box>
            </Box>
          )}
        </Box>

        {s.notes.map(n => <Text dimColor size="footnote">{n}</Text>)}
      </Box>
    )
  })
}
