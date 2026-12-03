# The Local Guy

A Claude Code plugin that lets Claude use local AI models through [Ollama](https://ollama.com), including [Unsloth](https://unsloth.ai) GGUF models and your own Unsloth fine-tunes.

## What you get

| Piece | What it does |
|---|---|
| MCP server `local-guy` | Tools `local_models`, `local_ask`, `local_pull`. Pure Python stdlib, no installs. |
| Skill `local-guy` | Tells Claude when to hand work to the local model and how to check it. |
| `/the-local-guy:setup` | Checks Ollama, pulls a model, explains helper vs fully-local mode. |
| `/the-local-guy:unsloth` | Gets an Unsloth model into Ollama (from Hugging Face or your own fine-tune). |

## Requirements

- Ollama running (`ollama serve`, default `http://localhost:11434`)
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

## Two ways to go local

**Helper mode (this plugin):** Claude stays in charge and sends cheap or private sub-tasks to your local model.

**Fully local:** Claude Code itself runs on a local model, no cloud calls:

```
ollama launch claude --model qwen2.5-coder:7b
```

## Unsloth models

```
ollama pull hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q4_K_M
```

Own fine-tune: export with `model.save_pretrained_gguf("out", tokenizer, quantization_method="q4_k_m")`, then `ollama create my-model -f out/Modelfile`.
