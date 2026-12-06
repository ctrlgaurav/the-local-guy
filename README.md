# The Local Guy

Use the AI models on your own machine from **Claude Code**, **Codex** and **OpenCode**, through [Ollama](https://ollama.com) and [Unsloth Studio](https://unsloth.ai).

- Hand cheap, private or offline work to a local model while your main agent stays in charge.
- Run, fine-tune and export models with Unsloth Studio from the chat.
- In Claude Code, a **Local AI dashboard** shows your engines, models and GPU/RAM use, lets you reload a model with your own GPU layers and context, and clears memory that engines leave behind.
- Every local model follows four coding principles ([guidelines.md](guidelines.md)): think first, keep it simple, change only what is needed, verify the goal.

No installs beyond Python: the MCP server is a single stdlib script.

## What works where

| Feature | Claude Code | Codex | OpenCode |
|---|---|---|---|
| `local_models`, `local_ask`, `local_pull` tools (Ollama) | ✓ | ✓ | ✓ |
| Unsloth Studio tools (load, chat, fine-tune, export) | ✓ | ✓ | ✓ |
| Coding guidelines on local models | ✓ | ✓ | ✓ |
| Local AI dashboard pane | ✓ | CLI only (`python server/dashboard.py status`) | CLI only |
| `/setup`, `/unsloth` commands and the delegation skill | ✓ | – | – |

## Requirements

- [Ollama](https://ollama.com/download) running (`ollama serve`, default `http://localhost:11434`), and/or
- [Unsloth Studio](https://unsloth.ai) running (`unsloth studio`, default `http://127.0.0.1:8888`) with an API key from Studio's **Settings > API**
- Python 3.8+ on `PATH` as `python` (use `python3` in the commands below if that is your command)

## Install in Claude Code

```
/plugin marketplace add ctrlgaurav/the-local-guy
/plugin install the-local-guy@the-local-guy
```

Then run `/the-local-guy:setup`. Open the dashboard any time with `/local-ai`.

For development: `claude --plugin-dir /path/to/the-local-guy`.

## Install in Codex

Clone the repo, then add the server (use the full path to your clone):

```
git clone https://github.com/ctrlgaurav/the-local-guy
codex mcp add local-guy -- python /path/to/the-local-guy/server/local_guy.py
```

Unsloth Studio (optional), in `~/.codex/config.toml`:

```toml
[mcp_servers.unsloth-studio]
url = "http://127.0.0.1:8888/mcp/"
bearer_token_env_var = "UNSLOTH_API_KEY"
tool_timeout_sec = 600
```

## Install in OpenCode

Clone the repo, then add the servers to `~/.config/opencode/opencode.json` (or a project's `opencode.json`), using the full path to your clone. This is the OpenCode 1.x layout; OpenCode 2 nests servers under `mcp.servers`, or run `opencode mcp add`.

```
git clone https://github.com/ctrlgaurav/the-local-guy
```

```json
{
  "mcp": {
    "local-guy": { "type": "local", "command": ["python", "/path/to/the-local-guy/server/local_guy.py"] },
    "unsloth-studio": {
      "type": "remote",
      "url": "http://127.0.0.1:8888/mcp/",
      "headers": { "Authorization": "Bearer {env:UNSLOTH_API_KEY}" }
    }
  }
}
```

## The guidelines

`local_ask` always sends [guidelines.md](guidelines.md) as the system prompt, in every tool. When the whole agent runs on a local model (see below), add them to its instructions too:

- **Claude Code:** automatic. A SessionStart hook adds them when `ANTHROPIC_BASE_URL` points at localhost.
- **Codex:** append `guidelines.md` to `~/.codex/AGENTS.md`.
- **OpenCode:** append `guidelines.md` to `~/.config/opencode/AGENTS.md`.

Edit `guidelines.md` to change them.

## Two ways to go local

**Helper mode (this project):** your main agent stays in charge and sends sub-tasks to the local model with `local_ask`.

**Fully local:** the agent itself runs on a local model, with no cloud calls. Use a model with tool calling and 32k+ context (Codex and OpenCode want 64k+):

```
ollama launch claude --model qwen3-coder:30b
ollama launch codex
ollama launch opencode
unsloth start claude --model unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF
```

## The dashboard (Claude Code)

A pane beside the chat (`/local-ai`):

- **Engines:** Ollama, Unsloth Studio, llama.cpp, vLLM: installed, running, version.
- **Models:** everything installed in Ollama and Unsloth Studio.
- **Memory:** GPU and RAM use, plus Windows' cached files. For each loaded model, how much sits on the GPU, in RAM, and only on disk, and its context length.
- **Load / tune:** reload a model with your own GPU layers, context length, and (Studio) MoE expert layers kept in RAM (`--n-cpu-moe`) and mmap/mlock.
- **Clear RAM & GPU:** unload all models; kill leftover engine processes and servers that still hold memory (after you confirm); free Windows' cached RAM through an admin (UAC) prompt.

The same backend works from any terminal:

```
python server/dashboard.py status
python server/dashboard.py unload-all
python server/dashboard.py free-cache
```

## Settings (environment variables)

| Variable | Default | What it does |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama address |
| `LOCAL_GUY_MODEL` | first local (non-cloud) model | Model `local_ask` uses |
| `UNSLOTH_API_KEY` | – | Unsloth Studio API key (`sk-unsloth-...`); required by Studio's MCP server |
| `UNSLOTH_URL` | `http://127.0.0.1:8888` | Studio address (Claude Code plugin) |
| `MCP_TOOL_TIMEOUT` | – | Set to `300000` in Claude Code for long training and export jobs |

## Unsloth models

Pull an Unsloth GGUF straight into Ollama:

```
ollama pull hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q4_K_M
```

Fine-tune your own with the Unsloth CLI, then serve it with Ollama:

```
unsloth train --model unsloth/Qwen3-4B-Instruct-2507 --dataset <hf-dataset> --output-dir out
unsloth export out/<checkpoint> gguf-out -f gguf -q q4_k_m
ollama create my-model -f gguf-out/Modelfile   # no Modelfile? write one: FROM ./<file>.gguf
```

## Platform notes

The tools work on Windows, macOS and Linux. The dashboard's memory readings and cache clearing are built for Windows with an NVIDIA GPU; on other systems those parts show less detail.

## License

[MIT](LICENSE)
