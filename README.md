# The Local Guy

A Claude Code plugin that lets Claude use local AI models through [Ollama](https://ollama.com), and [Unsloth Studio](https://unsloth.ai) (run, fine-tune and export models).

## What you get

| Piece | What it does |
|---|---|
| MCP server `local-guy` | Tools `local_models`, `local_ask`, `local_pull`. Pure Python stdlib, no installs. |
| MCP server `unsloth-studio` | Connects to Unsloth Studio's own MCP server: load and chat with models, fine-tune, export, jobs. |
| [guidelines.md](guidelines.md) | Four coding principles (think first, simplicity, surgical changes, goal-driven) every local model follows: the system prompt of `local_ask`, the `system` argument Claude passes to Studio's `chat`, and a SessionStart hook in fully-local sessions (`ANTHROPIC_BASE_URL` on localhost/127.0.0.1). Edit the file to change them. |
| Local AI dashboard (`/local-ai`) | Pane beside the chat: installed engines (Ollama, Unsloth Studio, llama.cpp, vLLM), installed models, GPU/RAM use, each loaded model's GPU / RAM / disk-only split and context. Reload a model with your own GPU layers, MoE expert layers in RAM (`--n-cpu-moe`, Studio), context length and mmap/mlock. Unload all models; kill leftover engine processes and servers that still hold memory (after you confirm); free Windows' cached RAM (standby list, where model files stay cached after reading) through an admin (UAC) prompt. Backed by [server/dashboard.py](server/dashboard.py). |
| Skill `local-guy` | Tells Claude when to hand work to the local model and how to check it. |
| `/the-local-guy:setup` | Checks Ollama and Unsloth Studio, pulls a model, explains the modes. |
| `/the-local-guy:unsloth` | Runs, fine-tunes and exports with Unsloth Studio, and moves Unsloth models into Ollama. |

## Requirements

- Ollama running (`ollama serve`, default `http://localhost:11434`), and/or
- Unsloth Studio running (`unsloth studio`, default `http://127.0.0.1:8888`) with an API key from Studio's Settings > API
- Python 3.8+ on `PATH` as `python` (on macOS/Linux without a `python` command, change it to `python3` in `.mcp.json`)

## Install

This repo is private, so your git must be able to clone it (`gh auth login`).

```
/plugin marketplace add ctrlgaurav/the-local-guy
/plugin install the-local-guy@the-local-guy
```

Or for development: `claude --plugin-dir /path/to/the-local-guy`.

## Settings (environment variables)

- `OLLAMA_HOST`: Ollama URL, default `http://localhost:11434`
- `LOCAL_GUY_MODEL`: default model for `local_ask`, otherwise the first local (non-cloud) model
- `UNSLOTH_API_KEY`: Unsloth Studio API key (`sk-unsloth-...`); without it the `unsloth-studio` server is refused
- `UNSLOTH_URL`: Studio address, default `http://127.0.0.1:8888`
- `MCP_TOOL_TIMEOUT=300000`: recommended for long training and export jobs

## Ways to go local

**Helper mode (this plugin):** Claude stays in charge and sends cheap or private sub-tasks to your local model.

**Fully local:** Claude Code itself runs on a local model, no cloud calls:

```
ollama launch claude --model qwen2.5-coder:7b
unsloth start claude --model unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF
```

## Unsloth models

```
ollama pull hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q4_K_M
```

Own fine-tune with the Unsloth CLI, then into Ollama:

```
unsloth train --model unsloth/Qwen3-4B-Instruct-2507 --dataset <hf-dataset> --output-dir out
unsloth export out/<checkpoint> gguf-out -f gguf -q q4_k_m
ollama create my-model -f gguf-out/Modelfile   # no Modelfile? write one: FROM ./<file>.gguf
```
