---
name: local-guy
description: Delegate work to a local AI model through Ollama (local_ask) or Unsloth Studio, and fine-tune or export models with Unsloth. Use when the user asks to use a local, offline, private or free model, mentions Ollama or Unsloth, or wants cheap bulk work (summarising many files, drafting, classifying, boilerplate, a second opinion) done without spending cloud tokens.
---
# The Local Guy

Tools from the `local-guy` MCP server (Ollama): `local_models`, `local_ask`, `local_pull`.
Tools from the `unsloth-studio` MCP server (Unsloth Studio, when running): load and chat with models, fine-tune, export, track jobs. Use these for training, exporting, or a model loaded in Studio.

- The local model sees only the prompt you send. Paste in the code or text it needs and state the exact output format.
- Small local models make mistakes. Check their output before you use it or show it as fact; redo anything that matters yourself.
- Good jobs: summaries, first drafts, renames, test-data, commit messages, classification, translation, a second opinion. Keep hard reasoning, multi-file edits and anything security-critical with Claude.
- Data the user marked private: send it only to `local_ask`; it never leaves the machine (skip models whose name contains `cloud`, which run remotely).
- No model installed: run `/the-local-guy:setup`. For Unsloth models: `/the-local-guy:unsloth`.
