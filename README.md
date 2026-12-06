# The Local Guy

Save Claude (or Codex, or OpenCode) usage: a free model on your own machine writes the code, and your agent reviews it and fixes the mistakes. Works through [Ollama](https://ollama.com) and [Unsloth Studio](https://unsloth.ai).

- **Local model writes, your agent reviews.** The code an agent writes is the most expensive part of its usage. Here the agent writes a short spec; the local model reads the files it needs and writes the file itself; the agent gets back only a diff, reviews it, and fixes what is wrong with small edits. See [How it saves usage](#how-it-saves-usage).
- Hand other cheap, private or offline work (summaries, drafts, classifying) to the local model too.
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

## How it saves usage

For your agent, writing text costs far more than reading it (about 5× on Claude's pricing). So the agent should write as little as possible:

| Step | Who | Cost to your agent |
|---|---|---|
| Spec: what to build, which files matter, which file to write | Agent | A few lines written |
| Read the context files, write the code to the target file | Local model, via `local_ask` with `files` and `write_to` | Nothing: files are passed by path |
| Review the diff (or the new file) | Agent | Reading only |
| Fix mistakes | Agent, with small edits; or `local_ask` again | A few lines written |
| Run the tests | Agent | As usual |

The agent never pastes code into the prompt and never re-types the model's output. In Claude Code the `local-guy` skill makes this the default for code changes. In Codex and OpenCode the `local_ask` tool description explains it; you can also ask for it ("have the local model write it").

It saves the most on boilerplate, tests and straightforward functions. On tricky logic a small model needs more fixes, and the agent writes it itself after a second failed try. A bigger coder model (e.g. `qwen3-coder:30b`, or Qwen3-Coder-30B-A3B split between GPU and RAM) means fewer fixes. Set it with `LOCAL_GUY_MODEL`.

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
