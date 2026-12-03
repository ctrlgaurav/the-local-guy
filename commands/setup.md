---
description: Check Ollama, list local models, and explain how to run Claude Code fully on a local model
---
Help the user set up The Local Guy.

1. Check both backends: Unsloth Studio (`unsloth --version`; on Windows `%USERPROFILE%\.unsloth\studio\bin\unsloth.exe`; for its setup follow `/the-local-guy:unsloth`), then run `ollama --version` and the `local_models` tool. If Ollama is missing, point to https://ollama.com/download. If no local models, suggest one sized for their hardware and pull it with `local_pull` (an Unsloth GGUF such as `hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q4_K_M` for ~8 GB VRAM, `hf.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF:Q4_K_M` for 24 GB+).
2. Run a one-line `local_ask` to prove the model answers.
3. Explain the modes:
   - **Helper mode (this plugin):** Claude stays the main model and hands cheap or private sub-tasks to the local model via `local_ask`. Set `LOCAL_GUY_MODEL` to pick the default model.
   - **Unsloth Studio tools:** with Studio running and `UNSLOTH_API_KEY` set, Claude can load, chat with, fine-tune and export models through the `unsloth-studio` MCP server.
   - **Fully local mode:** Claude Code itself runs on the local model, no cloud calls. Run `ollama launch claude --model <model>` or `unsloth start claude --model <org/name>`, or set `ANTHROPIC_BASE_URL=http://localhost:11434`, `ANTHROPIC_AUTH_TOKEN=ollama`, `ANTHROPIC_API_KEY=` and start `claude --model <model>`. Recommend a model with tool calling and 32k+ context.
