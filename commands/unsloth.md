---
description: Use Unsloth Studio from Claude - run, fine-tune and export models, or get an Unsloth model into Ollama
argument-hint: "<what you want - a model to run, a fine-tune, an export>"
---
Help with Unsloth for: $ARGUMENTS

**1. Check Unsloth Studio.** The CLI is `unsloth` (Windows: `%USERPROFILE%\.unsloth\studio\bin\unsloth.exe`). Run `unsloth doctor` if anything looks wrong. Studio must be running (`unsloth studio`, default http://127.0.0.1:8888) for its tools to work.
- If the `unsloth-studio` MCP tools are missing or fail with 401: tell the user to create an API key in Studio (Settings > API) and set `UNSLOTH_API_KEY` in the environment Claude Code starts from, then restart Claude Code. Never ask them to paste the key into chat. For long training or export jobs also suggest `MCP_TOOL_TIMEOUT=300000`.
- No Studio installed: point to https://unsloth.ai/docs (Studio install).

**2. Do the job.** Prefer the `unsloth-studio` MCP tools (models, text chat, training, export, jobs). Fallback CLI:
- Fine-tune: `unsloth train --model <hf model> --dataset <hf dataset or --local-dataset path> --output-dir <dir>` (see `unsloth train --help`; add `--load-in-4bit` on small GPUs).
- Export: `unsloth export <checkpoint> <out> -f gguf -q q4_k_m` (or `merged-16bit`, `lora`).
- List results: `unsloth list-checkpoints`.

**3. Optional: hand the model to Ollama** so `local_ask` can use it:
- Published Unsloth GGUF: `local_pull` with `hf.co/unsloth/<Repo>-GGUF:<quant>` (Q4_K_M default, Q8_0 if memory allows, UD-Q2_K_XL / IQ quants for tight memory).
- Your exported GGUF: `ollama create <name> -f <out>/Modelfile`. If there is no Modelfile, write one with `FROM ./<file>.gguf` and the model's chat TEMPLATE.

**4. Fully local Claude Code on Unsloth:** `unsloth start claude --model <org/name>` points Claude Code at the running Studio server.

Finish by showing the model is loaded and answers a one-line prompt.
