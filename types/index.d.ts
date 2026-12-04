export type Engine = { id: string; name: string; installed: boolean; running: boolean; version?: string }
export type Model = { engine: string; name: string; size_mb: number; file?: string; params?: string; quant?: string }
export type Loaded = { engine: string; name: string; gpu_mb: number; ram_mb: number; ssd_mb: number | null; ctx?: number }
export type Proc = { pid: number | string; name: string; cmd: string; rss_mb: number | null }
export type Status = {
  engines: Engine[]
  models: Model[]
  loaded: Loaded[]
  memory: { gpu: { name: string; used_mb: number; total_mb: number }[]; ram: { used_mb: number; total_mb: number; cache_mb?: number | null } | null }
  leftovers: Proc[]
  notes: string[]
  error?: string
}
/** The load form: model is "<engine>|<name>"; numbers kept as typed text, blank = engine default. */
export type Form = { model: string; gpuLayers: string; cpuMoe: string; ctx: string; loadMode: string }

declare module 'claude-code' {
  interface PluginState {
    'the-local-guy': {
      status: Status | null
      busy: string
      message: string
      form: Form
      confirmKill: boolean
    }
  }
}
